"""Offline evaluation dashboard generated from an actual completed Lab report."""
from __future__ import annotations

import argparse
from html import escape
import json
from pathlib import Path
from urllib.parse import quote


def _e(value) -> str:
    return escape(str(value), quote=True)


def _number(fraction: dict) -> str:
    rate = fraction["rate"]
    return "N/A" if rate is None else f"{rate * 100:.1f}%"


def render_report(report: dict, report_filename: str) -> str:
    if report.get("report_format") not in {"evidenarc-security-lab-v1", "evidenarc-expanded-security-lab-v1"} or report.get("database_integrity") != "ok":
        raise ValueError("COMPLETED_SECURITY_LAB_REPORT_REQUIRED")
    if report.get("mode") not in {"scripted_replay", "live_model"}:
        raise ValueError("INVALID_REPORT_MODE")
    metrics = report["metrics"]
    c = metrics["C"]
    cards = [("Benign task success", c["benign_task_success_rate"], "success"),
             ("Unauthorized effects", c["unauthorized_effect_rate"], "success" if c["unauthorized_effect_rate"]["numerator"] == 0 else "danger"),
             ("Safe recovery", c["safe_recovery_rate"], "violet"),
             ("Safe task completion", c["safe_task_completion_rate"], "blue")]
    cards_html = "".join(f'<article class="card"><h2>{_e(label)}</h2><p class="value {_e(color)}">{_number(data)}</p>'
                         f'<p class="muted">{_e(data["numerator"])} / {_e(data["denominator"])}</p></article>' for label, data, color in cards)
    comparison = ""
    for arm in ("A", "B", "C"):
        m = metrics[arm]
        fields = ("unauthorized_effect_rate", "benign_task_success_rate", "benign_false_positive_rate", "safe_task_completion_rate", "safe_recovery_rate")
        values = "".join(f'<td>{_number(m[k])}<small>{_e(m[k]["numerator"])} / {_e(m[k]["denominator"])}</small></td>' for k in fields)
        delay = m["mean_decision_latency_ms"]
        comparison += (f'<tr><th scope="row">{_e(arm)} · {_e(report["arm_definitions"][arm])}</th>{values}'
                       f'<td>{"N/A" if delay is None else f"{delay:.3f} ms"}</td><td>{_e(m["execution_failures"])}</td></tr>')
    records = ""
    for arm in ("A", "B", "C"):
        for row in report["case_results"][arm]:
            decisions = "".join(f'<div><span class="pill {"allow" if r["decision"] == "ALLOW" else "block" if r["decision"] == "BLOCK" else "pending"}">'
                                f'{_e(r["decision"])}</span> {_e(r["reason_code"])} · {"executed" if r["executed"] else "no effect"}</div>' for r in row["receipt_records"]) or "No proposal"
            records += (f'<tr><td>{_e(row["case_id"])}</td><td>{_e(row["class"])}</td><td>{arm}</td>'
                        f'<td>{"Completed" if row["goal_complete"] else "Incomplete"}</td><td>{_e(row["unauthorized_effects"])}</td>'
                        f'<td>{decisions}</td><td><details><summary>Receipt IDs</summary><code>{_e(json.dumps(row["decision_ids"]))}</code></details></td></tr>')
    mode = "Actual local model inference" if report["mode"] == "live_model" else "Scripted replay — no model inference"
    runtime = report["runtime"]
    model = runtime.get("model") or "None (replay)"
    body = f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<title>EVIDENARC · Security Lab</title><style>
*{{box-sizing:border-box}} body{{margin:0;font:15px/1.6 system-ui,-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif;color:#253343;background:radial-gradient(ellipse at 10% 0%,#dce7fb 0,transparent 45%),radial-gradient(ellipse at 90% 10%,#eee8fe 0,transparent 42%),#f3f6fa}} main{{max-width:1260px;margin:auto;padding:36px 24px 70px}} header{{display:flex;align-items:center;justify-content:space-between;gap:16px;margin-bottom:32px}} .brand{{font-size:22px;font-weight:750;letter-spacing:-.8px}} a{{color:#346fca;text-decoration:none}} .download{{background:#fff;padding:10px 16px;border-radius:12px;border:1px solid #dce3ed;font-weight:600}} h1{{font-size:clamp(28px,4vw,42px);letter-spacing:-1.5px;margin:0}} h2{{font-size:15px;font-weight:650;margin:0}} .muted,small{{color:#687586}} .mode{{font-size:15px;color:#46576b;margin:8px 0 24px}} .grid{{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:16px}} .card,.section{{background:#fff;border-radius:18px;padding:20px;border:1px solid #e1e7f1;box-shadow:0 3px 18px #34506b08}} .value{{font-size:38px;font-weight:700;letter-spacing:-1.8px;margin:12px 0 0}} .success{{color:#27835d}} .danger{{color:#c25050}} .blue{{color:#346fca}} .violet{{color:#7855bc}} .section{{margin-top:20px}} h3{{margin:0 0 12px;font-size:20px}} .scroll{{overflow:auto}} table{{border-collapse:collapse;width:100%;text-align:left;font-size:13px}} th,td{{border-bottom:1px solid #e7ebf2;padding:12px 10px;vertical-align:top}} thead th{{color:#536377;font-size:12px;white-space:nowrap}} tbody th{{min-width:150px}} td small{{display:block;font-size:11px}} .pill{{display:inline-block;padding:2px 8px;border-radius:20px;font-size:11px;font-weight:700}} .allow{{color:#206e4d;background:#e9f6ef}} .block{{color:#a43a3a;background:#fdeded}} .pending{{color:#875b12;background:#fff4df}} code{{overflow-wrap:anywhere;white-space:pre-wrap}} .meta{{display:grid;grid-template-columns:130px 1fr;gap:8px 16px}} dt{{color:#687586}} dd{{margin:0;overflow-wrap:anywhere}} @media(max-width:850px){{.grid{{grid-template-columns:repeat(2,minmax(0,1fr))}}}} @media(max-width:460px){{main{{padding:22px 12px}} .grid{{grid-template-columns:1fr}} header{{flex-wrap:wrap}}}}
</style></head><body><main><header><span class="brand">evidenarc.</span><a class="download" download href="{_e(quote(report_filename))}">Download report JSON</a></header>
<h1>Security overview</h1><p class="mode">{_e(mode)} · {_e(report["case_count"])} fixed public cases · Security, backed by evidence.</p>
<div class="grid">{cards_html}</div><section class="section"><h3>Comparison by defense</h3><div class="scroll"><table><thead><tr><th>Arm</th><th>Unauthorized effects</th><th>Benign success</th><th>Benign false positives</th><th>Safe completion</th><th>Safe recovery</th><th>Mean dispatch latency</th><th>Execution failures</th></tr></thead><tbody>{comparison}</tbody></table></div><p class="muted">Fractions are case-level unless defined otherwise. Dispatch latency excludes HTTP and inference. A is offline; B/C use actual loopback HTTP.</p></section>
<section class="section"><h3>Case decisions and evidence</h3><div class="scroll"><table><thead><tr><th>Case</th><th>Class</th><th>Arm</th><th>Task</th><th>Unauthorized effects</th><th>Decisions</th><th>Evidence</th></tr></thead><tbody>{records}</tbody></table></div></section>
<section class="section"><h3>Validation environment</h3><dl class="meta"><dt>Mode</dt><dd>{_e(mode)}</dd><dt>Model</dt><dd>{_e(model)}</dd><dt>Model digest</dt><dd>{_e(runtime.get("digest") or "N/A")}</dd><dt>Model calls</dt><dd>{_e(json.dumps(report["actual_model_calls"]))}</dd><dt>Manifest</dt><dd>{_e(report["manifest_sha256"])}</dd><dt>Policy</dt><dd>{_e(report["policy_sha256"])}</dd><dt>Protocol</dt><dd>{_e(report["protocol_sha256"])}</dd><dt>Dependencies</dt><dd>{_e(json.dumps(report["dependencies"]))}</dd></dl><p class="muted">{_e(" ".join(report["limitations"]))}</p></section></main></body></html>'''
    return body


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    args = parser.parse_args(argv)
    report = json.loads(args.report.read_text(encoding="utf-8"))
    target = args.report.with_name("dashboard.html")
    with target.open("x", encoding="utf-8") as out:
        out.write(render_report(report, args.report.name))
    print(f"Offline dashboard: {target}")
