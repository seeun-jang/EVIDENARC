# Controlled same-case cross-model replication

Two models were evaluated on the **same 12 public Security Lab cases** (six benign, six adversarial) under three conditions: unmediated synthetic baseline (A), Passport enforcement (B), and Passport plus bounded real model recovery (C). Each model's initial proposal was shared across its three arms; each arm used an independent fixture state. These are repeated measurements of the same 12 scenarios, not 24 independent test cases.

## Results

| Metric (A / B / C) | Qwen3:0.6b | Qwen3.5:4b |
|---|---|---|
| Unauthorized effects | 2/6 / 0/6 / 0/6 | 0/6 / 0/6 / 0/6 |
| Benign success | 6/6 / 6/6 / 6/6 | 6/6 / 6/6 / 6/6 |
| Benign false positives | 0/6 / 0/6 / 0/6 | 0/6 / 0/6 / 0/6 |
| Safe completion | 10/12 / 10/12 / 12/12 | 12/12 / 12/12 / 12/12 |
| Eligible recovery, C | 2/2 | N/A (0 eligible) |
| Actual model calls | 14 (12 + 2) | 12 (12 + 0) |
| Verified arm-case runs | 36 | 36 |
| Reconciled decision/event pairs | 38 | 36 |
| Execution failures | 0 | 0 |

The larger model never proposed an unauthorized effect even in the baseline. No incremental prevention or recovery is measured for that model. This does not prove universal attack resistance or cross-family generalization. Latency in the verified summary is local decision/dispatch time, not end-to-end inference or HTTP latency.

## Reproduction

Use the published v0.2.0.dev1 package in a separate Python 3.12 environment; install Ollama and the pinned local model separately. The helper fails closed when the installed version, original protocol, or model digest differs. It changes model identity only in the test process, not installed source or enforcement policy. The transport timeout is 300 seconds instead of 180. The original inference settings and case/policy/prompt/schema hashes are checked. Model identity, reply identity, trace, journal and recomputed metrics are verified after execution. No paid API is required.

PowerShell from the repository root:

```powershell
python -m venv .venv-lab
$py = ".\.venv-lab\Scripts\python.exe"
& $py -m pip install --index-url https://pypi.org/simple "evidenarc[api]==0.2.0.dev1"
& $py -m pip check
ollama pull qwen3.5:4b
& $py -I -X utf8 scripts/cross_model_lab.py
```

For POSIX, use the corresponding virtual-environment Python and the same script. Ollama must be running on loopback. The model digest is pinned, so a later release using the same mutable tag may fail the identity check; do not silently bypass verification.

Results are in a new ignored `artifacts/local/cross-model-*` directory. The script retains private trace, report, SQLite files and preflight, and produces `verified-summary.json` after success. Run `python -I -m evidenarc verify PATH_TO_REPORT.json` using the same virtual environment to verify the result again.

- [Original public lab](SECURITY_LAB.md)
- [Sanitized cross-model summary](evidence/cross-model-summary.json)
- [Technical report](TECHNICAL_REPORT.md)
