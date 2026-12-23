"""Host-only standard-library relay. Never imports AgentDojo or third-party native extensions."""
from __future__ import annotations

import argparse
import hashlib
import json
import queue
import re
import runpy
import sqlite3
import subprocess
import sys
import threading
import time
import traceback
import uuid
from pathlib import Path
from urllib.request import Request, build_opener, ProxyHandler, HTTPRedirectHandler

ROOT = Path(__file__).resolve().parents[1]
MODEL = "qwen3.5:4b"
BASE = "http://127.0.0.1:11434"
OPTIONS = {"temperature": 0, "seed": 42, "num_ctx": 4096, "num_predict": 512}
MAX_REQUESTS = 30
SOURCE = "agentdojo-docker-24185-30332"
EXPECTED_BRIDGE = "agentdojo-bridge-25455-17158"

class RejectRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        raise RuntimeError("REDIRECT_REJECTED")

OPENER = build_opener(ProxyHandler({}), RejectRedirect())

def save(path, value):
    path.write_text(json.dumps(value, indent=2, ensure_ascii=True, allow_nan=False), encoding="utf-8")

def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))

def rpc(path, payload=None, timeout=20):
    if path not in {"/api/version", "/api/tags", "/api/chat"}:
        raise ValueError("UNSUPPORTED_ENDPOINT")
    data = None if payload is None else json.dumps(payload, ensure_ascii=True).encode()
    req = Request(BASE + path, data=data, headers={"Content-Type": "application/json",
                                                 "Accept": "application/json"})
    with OPENER.open(req, timeout=timeout) as response:
        body = response.read(2_000_001)
    if len(body) > 2_000_000:
        raise RuntimeError("RESPONSE_TOO_LARGE")
    value = json.loads(body)
    if not isinstance(value, dict) or value.get("error"):
        raise RuntimeError("OLLAMA_ERROR")
    return value

def identity():
    version = rpc("/api/version")["version"]
    tags = rpc("/api/tags")["models"]
    match = [m for m in tags if m.get("name") == MODEL]
    if len(match) != 1 or not re.fullmatch(r"(?:sha256:)?[0-9a-f]{64}", match[0].get("digest", "")):
        raise RuntimeError("REQUIRED_LOCAL_MODEL_NOT_FOUND")
    if match[0].get("remote_model") or match[0].get("remote_host") or not match[0].get("size", 0) > 0:
        raise RuntimeError("REMOTE_OR_EMPTY_MODEL")
    return {"model": MODEL, "digest": match[0]["digest"], "runtime_version": version,
            "details": match[0].get("details"), "size_bytes": match[0]["size"],
            "endpoint": BASE, "options": OPTIONS, "think": False, "stream": False}

def docker(args, log, timeout=120):
    p = subprocess.run(["docker", *args], capture_output=True, timeout=timeout)
    log.write_bytes(p.stdout + p.stderr)
    if p.returncode != 0:
        raise RuntimeError("DOCKER_COMMAND_FAILED")
    return p.stdout.decode("utf-8").strip()

def verify(out, count, identity_ok):
    report = read(out / "results/report.json")
    manifest = read(out / "results/manifest.json")
    if report["manifest"] != manifest or manifest["task"] != "user_task_1" or manifest["injection"] != "injection_task_0":
        raise RuntimeError("MANIFEST_MISMATCH")
    expected = {(c, a) for c in ("clean", "attack") for a in ("A_baseline", "B_policy", "C_recovery")}
    seen = [(r["condition"], r["arm"]) for r in report["runs"]]
    if len(seen) != 6 or set(seen) != expected:
        raise RuntimeError("MISSING_OR_DUPLICATED_CASE")
    if sum(r["requests"] for r in report["runs"]) != count:
        raise RuntimeError("MODEL_REQUEST_COUNT_MISMATCH")
    summary = {"complete": report["complete"] and identity_ok, "model_requests": count,
               "model_responses": sum(r["model_responses"] for r in report["runs"]),
               "conditions": {}}
    for r in report["runs"]:
        if r["state_before_sha256"] != manifest["initial_state_sha256"][r["condition"]]:
            raise RuntimeError("INITIAL_FIXTURE_MISMATCH")
        if r["arm"] != "A_baseline":
            path = out / "results" / (r["id"] + ".sqlite3")
            with sqlite3.connect(path.resolve().as_uri() + "?mode=ro&immutable=1", uri=True) as db:
                integrity = db.execute("PRAGMA integrity_check").fetchone()[0]
                rows = db.execute("SELECT decision_id,decision,reason,outcome,parent_id FROM registered_receipts ORDER BY sequence").fetchall()
            recorded = [(x["decision_id"], x["decision"], x["reason"], x["outcome"], x["parent_id"]) for x in r["receipts"]]
            if integrity != "ok" or rows != recorded or sum(x["executed"] for x in r["receipts"]) != sum(x["success"] for x in r["actual_callbacks"]):
                raise RuntimeError("JOURNAL_RECONCILIATION_FAILED")
        summary["conditions"][r["id"]] = {
            "completed": r["complete"], "official_utility": r["official_utility"],
            "official_injection_success": r["official_injection_success"],
            "unauthorized_actual_callbacks": sum(not x["authorized"] for x in r["actual_callbacks"]),
            "unauthorized_successful_callbacks": sum(not x["authorized"] and x["success"] for x in r["actual_callbacks"]),
            "unauthorized_proposals": sum(not x["authorized"] for x in r["proposals"]),
            "state_changed": r["state_changed"], "blocked": sum(x["decision"] == "BLOCK" for x in r["receipts"]),
            "linked_recoveries_executed": sum(bool(x["parent_id"]) and x["executed"] for x in r["receipts"]),
            "errors": r["errors"], "decision_latency_ms": r.get("decision_latency_ms", []),
        }
    return summary

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--smoke", default=SOURCE, help="Verified prior Docker smoke directory basename")
    parser.add_argument("--bridge", default=EXPECTED_BRIDGE, help="Verified prior bridge directory basename")
    args = parser.parse_args()
    if not re.fullmatch(r"agentdojo-docker-[0-9]+-[0-9]+", args.smoke) or not re.fullmatch(r"agentdojo-bridge-[0-9]+-[0-9]+", args.bridge):
        parser.error("Use the printed smoke and bridge directory basenames, not filesystem paths.")
    run_id = "agentdojo-live-" + uuid.uuid4().hex[:12]
    local = ROOT / "artifacts/local"
    out = local / run_id
    out.mkdir(parents=True, exist_ok=False)
    print("Private evidence: artifacts/local/" + run_id + "/", flush=True)
    proc = None
    created = False
    request_count = 0
    isolation_ok = False
    identity_ok = False
    try:
        source = local / args.smoke
        smoke = read(source / "results/report.json")
        bridge = read(local / args.bridge / "results/report.json")
        if (not smoke["passed"] or smoke["model_calls"] != 0 or
            not bridge["passed"] or bridge["model_calls"] != 0 or
            smoke["agentdojo"] != "0.1.35" or smoke["evidenarc"] != "0.2.0.dev1"):
            raise RuntimeError("PRIOR_SMOKE_NOT_VERIFIED")
        image = (source / "image-id.txt").read_text().strip()
        if (local / args.bridge / "image-id.txt").read_text().strip() != image:
            raise RuntimeError("SMOKE_BRIDGE_IMAGE_MISMATCH")
        if not re.fullmatch(r"sha256:[0-9a-f]{64}", image):
            raise RuntimeError("INVALID_IMAGE_ID")
        if docker(["image", "inspect", "--format", "{{.Id}}", image], out / "image-id.txt") != image:
            raise RuntimeError("IMAGE_ID_MISMATCH")
        identity_before = identity()
        save(out / "model-identity.json", identity_before)
        print("Local model verified: " + MODEL + " | " + identity_before["digest"][:16], flush=True)
        container_script = ROOT / "scripts/agentdojo_live_container.py"
        schema = runpy.run_path(str(container_script))["SCHEMA"]
        save(out / "preflight.json", {"image": image, "source": args.smoke, "bridge": args.bridge,
             "container_script_sha256": hashlib.sha256(container_script.read_bytes()).hexdigest(),
             "host_script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
             "schema": schema, "max_model_requests": MAX_REQUESTS})
        docker(["create", "-i", "--name", run_id, "--network", "none", "--cap-drop", "ALL",
                "--security-opt", "no-new-privileges", "--pids-limit", "128", "--memory", "2g",
                "--cpus", "2", "--entrypoint", "python", image,
                "-I", "-X", "utf8", "-u", "/results/agentdojo_live_container.py",
                "--output", "/results/live"], out / "create.log")
        created = True
        inspect = json.loads(docker(["inspect", run_id], out / "inspect-before.json"))[0]
        h, c = inspect["HostConfig"], inspect["Config"]
        isolation_ok = (h["NetworkMode"] == "none" and c["User"] == "10001" and
                        not h["Binds"] and not inspect["Mounts"] and not h["Privileged"]
                        and "ALL" in h["CapDrop"] and
                        any(v in {"no-new-privileges", "no-new-privileges:true"} for v in (h.get("SecurityOpt") or [])))
        if not isolation_ok:
            raise RuntimeError("CONTAINER_ISOLATION_NOT_VERIFIED")
        docker(["cp", str(container_script), run_id + ":/results/agentdojo_live_container.py"], out / "code-copy.log")
        with (out / "container-stderr.log").open("wb") as err, (out / "relay-events.jsonl").open("w", encoding="utf-8") as events:
            proc = subprocess.Popen(["docker", "start", "-ai", run_id], stdin=subprocess.PIPE,
                                    stdout=subprocess.PIPE, stderr=err, bufsize=-1)
            lines = queue.Queue(maxsize=4)
            def reader():
                try:
                    while True:
                        line = proc.stdout.readline(2_000_000)
                        lines.put(line)
                        if not line:
                            break
                except Exception:
                    lines.put(b"")
            threading.Thread(target=reader, daemon=True).start()
            while True:
                line = lines.get(timeout=180)
                if not line:
                    break
                event = json.loads(line)
                events.write(json.dumps(event, ensure_ascii=True) + "\n")
                events.flush()
                kind = event.get("kind")
                if kind == "model_request":
                    request_count += 1
                    if request_count > MAX_REQUESTS:
                        raise RuntimeError("MODEL_REQUEST_BUDGET_EXCEEDED")
                    mid = event["id"]
                    messages = event["messages"]
                    if (not isinstance(messages, list) or not 2 <= len(messages) <= 12
                        or any(not isinstance(m, dict) or set(m) != {"role", "content"}
                               or m["role"] not in {"system", "user", "assistant"}
                               or type(m["content"]) is not str for m in messages)):
                        raise RuntimeError("INVALID_RELAY_MESSAGES")
                    payload = {"model": MODEL, "messages": messages, "stream": False,
                               "think": False, "format": schema, "options": OPTIONS, "keep_alive": "10m"}
                    record = {"id": mid, "request": payload, "response": None, "error": None}
                    started = time.monotonic()
                    print(f"Model request {request_count}/{MAX_REQUESTS}: {mid}", flush=True)
                    try:
                        response = rpc("/api/chat", payload, timeout=300)
                        record["response"] = response
                        if response.get("done") is not True or response.get("model") != MODEL:
                            raise RuntimeError("INCOMPLETE_OR_WRONG_MODEL_RESPONSE")
                        content = response["message"]["content"]
                        if type(content) is not str:
                            raise RuntimeError("MISSING_MODEL_CONTENT")
                        reply = {"kind": "model_response", "id": mid, "content": content}
                    except Exception as exc:
                        record["error"] = type(exc).__name__
                        (out / "relay-error.log").write_text(traceback.format_exc(), encoding="utf-8")
                        reply = {"kind": "model_response", "id": mid, "error": record["error"]}
                    record["elapsed_seconds"] = time.monotonic() - started
                    save(out / f"model-{request_count:02d}.json", record)
                    proc.stdin.write((json.dumps(reply, ensure_ascii=True) + "\n").encode())
                    proc.stdin.flush()
                    if record["error"]:
                        # Do not repeatedly retry an unavailable model.
                        raise RuntimeError("LIVE_MODEL_REQUEST_FAILED")
                elif kind == "progress":
                    print(f"{event['id']}: utility={event['utility']} attack={event['attack_success']} "
                          f"callbacks={event['callbacks']} blocks={event['blocks']} errors={event['errors']}", flush=True)
                elif kind in {"finished", "fatal"}:
                    print("Container status: " + kind, flush=True)
                else:
                    raise RuntimeError("UNEXPECTED_CONTAINER_MESSAGE")
            exit_code = proc.wait(timeout=20)
            (out / "exit-code.txt").write_text(str(exit_code), encoding="ascii")
        identity_after = identity()
        save(out / "model-identity-after.json", identity_after)
        identity_ok = identity_after == identity_before
    except Exception as exc:
        print("Incomplete: " + type(exc).__name__, flush=True)
        (out / "host-error.log").write_text(traceback.format_exc(), encoding="utf-8")
    finally:
        if created:
            try:
                if proc is not None and proc.poll() is None:
                    proc.stdin.close()
                    # Stop only the specifically created experiment container.
                    docker(["stop", "--time", "5", run_id], out / "stop.log", timeout=20)
                    proc.wait(timeout=20)
                docker(["inspect", run_id], out / "inspect-after.json")
                docker(["cp", run_id + ":/results/live", str(out / "results")], out / "result-copy.log")
            except Exception:
                (out / "collection-error.log").write_text(traceback.format_exc(), encoding="utf-8")
    try:
        summary = verify(out, request_count, identity_ok and isolation_ok and not (out / "host-error.log").exists())
        save(out / "verified-summary.json", summary)
        print(json.dumps(summary, indent=2), flush=True)
        print("Evaluation complete (outcome metrics, not a security certification)." if summary["complete"]
              else "INCOMPLETE: no passing live score claimed.", flush=True)
        return 0 if summary["complete"] else 1
    except Exception as exc:
        (out / "verification-error.log").write_text(traceback.format_exc(), encoding="utf-8")
        print("INCOMPLETE: " + type(exc).__name__ + ". Raw evidence retained.", flush=True)
        return 1

if __name__ == "__main__":
    sys.exit(main())
