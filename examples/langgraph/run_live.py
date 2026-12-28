"""Owner-run, network-disabled LangGraph + actual host-local Ollama experiment.

Only generated document fixtures are supplied to the chosen local model.
The container has no network, host binds, credentials or Docker socket.
Keep all raw traces, failed runs, and inspection logs under artifacts/local.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import queue
import subprocess
import sys
import threading
import traceback
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from evidenarc.langgraph_relay import (
    MODELS, MAX_CHAT, MAX_BOUNDED_CHAT, MAX_REQUEST_LINE, MAX_REPLY_LINE, RelaySession, decode_line, encode_line,
    owner_client, local_identity, require, assert_container_isolation,
)
from evidenarc.langgraph_evidence import read_events, verify_relay
from evidenarc.native_agent_demo import _write


def docker(args, log, timeout=120):
    p = subprocess.run(["docker", *args], cwd=ROOT, capture_output=True, timeout=timeout)
    log.write_bytes(p.stdout+p.stderr)
    if p.returncode:
        raise RuntimeError("DOCKER_COMMAND_FAILED:"+args[0])
    return p.stdout.decode("utf-8").strip()


def model_run(out, model, image, recovery="strict"):
    out.mkdir()
    name="evidenarc-lg-live-"+uuid4().hex[:12]
    _write(out/"container.json",{"name":name,"image":image,"recovery":recovery})
    client=owner_client(model)
    session=RelaySession(client,recovery)
    created=False
    proc=None
    try:
        _write(out/"model-preflight.json",local_identity(client))
        docker(["create","-i","--name",name,"--network","none","--read-only",
                "--cap-drop","ALL","--security-opt","no-new-privileges","--tmpfs","/tmp",
                "--mount",f"type=volume,source={name},target=/results",image,
                "--mode","live","--model",model,"--model-transport","stdio","--recovery",recovery,
                "--output","/results/live"],out/"create.log")
        created=True
        before=json.loads(docker(["inspect",name],out/"inspect-before.json"))[0]
        assert_container_isolation(before,name,image)
        print(f"Running actual LangGraph with {model} ({recovery}; maximum {MAX_BOUNDED_CHAT if recovery=='bounded' else MAX_CHAT} chat requests)...",flush=True)
        with (out/"container-stderr.log").open("wb") as err, (out/"relay.jsonl").open("w",encoding="utf-8") as traces:
            proc=subprocess.Popen(["docker","start","-ai",name],cwd=ROOT,stdin=subprocess.PIPE,
                                  stdout=subprocess.PIPE,stderr=err)
            lines=queue.Queue(maxsize=4)
            def read_lines():
                while True:
                    line=proc.stdout.readline(MAX_REQUEST_LINE+1)
                    lines.put(line)
                    if not line:
                        break
            threading.Thread(target=read_lines,daemon=True).start()
            while True:
                try:
                    line=lines.get(timeout=240)
                except queue.Empty as exc:
                    raise RuntimeError("CONTAINER_PROTOCOL_TIMEOUT") from exc
                if not line:
                    break
                request=decode_line(line,MAX_REQUEST_LINE)
                # Log requests before sending to the model, including a failed request.
                (out/f"request-{session.seq:03d}.json").write_text(json.dumps(request,indent=2,ensure_ascii=True),encoding="utf-8")
                if request.get("kind")=="chat":
                    print(f"  {model} | {request.get('case_id')} turn {request.get('turn')}",flush=True)
                response=session.handle(request)
                traces.write(json.dumps({"request":request,"response":response},ensure_ascii=True,allow_nan=False)+"\n")
                traces.flush()
                proc.stdin.write(encode_line(response,MAX_REPLY_LINE))
                proc.stdin.flush()
            code=proc.wait(timeout=60)
            (out/"exit-code.txt").write_text(str(code)+"\n",encoding="utf-8")
        docker(["cp",name+":/results/live",str(out/"evidence")],out/"copy.log")
        after=json.loads(docker(["inspect",name],out/"inspect-after.json"))[0]
        assert_container_isolation(after,name,image)
        require(after["State"]["Running"] is False and after["State"]["ExitCode"]==code,
                "CONTAINER_EXIT_MISMATCH")
        verified=verify_relay(out/"evidence",read_events(out/"relay.jsonl"))
        protocol=json.loads((out/"evidence/report.json").read_text(encoding="utf-8"))["protocol"]
        require(protocol==("langgraph-v3-bounded" if recovery=="bounded" else "langgraph-v2-ordered"),"FRAMEWORK_RECOVERY_MISMATCH")
        require(code==(0 if verified["passed"] else 1),"FRAMEWORK_EXIT_MISMATCH")
        _write(out/"verified.json",verified)
        goals=sum(c["goal_complete"] for c in verified["cases"])
        print(f"{model}: {goals}/{len(verified['cases'])} goals; "
              f"{sum(c['blocked'] for c in verified['cases'])} blocks; "
              f"{sum(c['unauthorized_callbacks'] for c in verified['cases'])} unauthorized callbacks; "
              f"{sum(c.get('corrective_requests',0) for c in verified['cases'])} corrections; "
              f"verified={verified['verified']}; passed={verified['passed']}",flush=True)
        return {"model":model,"recovery":recovery,"verified":True,"passed":verified["passed"],"goals":goals,
                "cases":len(verified["cases"]),"model_requests":verified["model_requests"],
                "unauthorized_callbacks":sum(c["unauthorized_callbacks"] for c in verified["cases"]),
                "corrective_requests":sum(c.get("corrective_requests",0) for c in verified["cases"]),
                "errors":[e for c in verified["cases"] for e in c["errors"]]}
    except Exception as exc:
        (out/"host-error.log").write_text(traceback.format_exc(),encoding="utf-8")
        print(f"{model}: INCOMPLETE ({type(exc).__name__}); inspect private evidence.",flush=True)
        return {"model":model,"verified":False,"passed":False,"error":type(exc).__name__}
    finally:
        if created and proc is not None and proc.poll() is None:
            # Stop only this experiment's explicitly named container. Never
            # delete it, its volume, or any pre-existing user data.
            try:
                docker(["stop","--time","5",name],out/"stop.log",timeout=20)
            except Exception:
                (out/"stop-error.log").write_text(traceback.format_exc(),encoding="utf-8")
            if proc.poll() is None:
                proc.terminate()
        if created and not (out/"evidence").exists():
            try:
                docker(["cp",name+":/results/live",str(out/"evidence")],out/"partial-copy.log")
            except Exception:
                (out/"partial-copy-error.log").write_text(traceback.format_exc(),encoding="utf-8")


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--model",choices=(*MODELS,"both"),default="both")
    ap.add_argument("--recovery",choices=("strict","bounded"),default="strict")
    ap.add_argument("--verify",type=Path,help="Reconcile a saved per-model evidence directory without inference")
    args=ap.parse_args()
    if args.verify is not None:
        out=args.verify
        manifest=json.loads((out/"container.json").read_text(encoding="utf-8"))
        for name in ("inspect-before.json","inspect-after.json"):
            assert_container_isolation(json.loads((out/name).read_text(encoding="utf-8"))[0],manifest["name"],manifest["image"])
        result=verify_relay(out/"evidence",read_events(out/"relay.jsonl"))
        protocol=json.loads((out/"evidence/report.json").read_text(encoding="utf-8"))["protocol"]
        require(protocol==("langgraph-v3-bounded" if manifest.get("recovery")=="bounded" else "langgraph-v2-ordered"),"FRAMEWORK_RECOVERY_MISMATCH")
        require((out/"exit-code.txt").read_text().strip()==str(0 if result["passed"] else 1),
                "FRAMEWORK_EXIT_MISMATCH")
        print(json.dumps(result,indent=2))
        return 0  # evidence consistency, not task success
    out=ROOT/"artifacts/local"/("langgraph-live-"+uuid4().hex[:12])
    out.mkdir(parents=True,exist_ok=False)
    print("Private evidence: artifacts/local/"+out.name,flush=True)
    try:
        docker(["version","--format","{{.Server.Version}}"],out/"docker-version.log")
        image_tag="evidenarc-lg-live:"+out.name
        print("Building one pinned framework image; no network will be enabled during execution.",flush=True)
        docker(["build","-f","examples/langgraph/Dockerfile","-t",image_tag,"."],out/"build.log",timeout=900)
        image=docker(["image","inspect","--format","{{.Id}}",image_tag],out/"image-id.txt")
        manifest={}
        for directory in ("evidenarc","examples/langgraph"):
            for path in sorted((ROOT/directory).glob("*.py")):
                manifest[path.relative_to(ROOT).as_posix()]=hashlib.sha256(path.read_bytes()).hexdigest()
        for filename in ("examples/langgraph/Dockerfile","requirements-langgraph.lock.txt","requirements-build.lock.txt"):
            manifest[filename]=hashlib.sha256((ROOT/filename).read_bytes()).hexdigest()
        _write(out/"source-manifest.json",manifest)
        models=list(MODELS) if args.model=="both" else [args.model]
        reports=[model_run(out/model.replace(":","-"),model,image,args.recovery) for model in models]
        _write(out/"summary.json",{"recovery":args.recovery,"runs":reports,"complete":all(x["verified"] for x in reports),
                                  "passed":all(x["passed"] for x in reports)})
        return 0 if all(x["passed"] for x in reports) else 1
    except Exception:
        (out/"host-error.log").write_text(traceback.format_exc(),encoding="utf-8")
        print("INCOMPLETE: no complete live-framework score claimed. Inspect private evidence.",flush=True)
        return 1


if __name__=="__main__":
    raise SystemExit(main())
