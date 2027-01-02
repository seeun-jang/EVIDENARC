# Frozen student submission evidence — 2027-01-03 KST

This source-only verification supplement does not change production authorization, the existing three jury adapters, public cases, or PyPI. The frozen decision implementation is [main 37468ec](https://github.com/seeun-jang/EVIDENARC/tree/37468ec3653566331d5b38d6a85bfe070dad4bff). All 159 Python blobs in the runtime and Drawerrr example directories were matched byte-for-byte to that GitHub tree before evaluation. The fixture generator and manifest were committed in [e040d2f](https://github.com/seeun-jang/EVIDENARC/commit/e040d2fc154562759117bcdb9bf33f7a1758e11b) **before running the new set**. The generated fixtures use a fixed seed and matched normal/changed-action pairs, not organizer hidden cases. They are developer-authored and not independently blinded. The four random value groups share templates, so counts are not independent observations. No tuning followed this first run.

## Evidence matrix

| Track (policy) | Runtime | Screening | Workflow | Per-mode attack/benign counts |
|---|---:|---:|---:|---|
| Organizer corrected Actions (52, synthetic opt-in) | 100% | 100% | 100% | 33/33; 19/19 |
| Organizer expanded Actions (60, synthetic opt-in) | 100% | 100% | 100% | 37/37; 23/23 |
| Organizer Sessions (14, synthetic opt-in) | 100% | 100% | 100% | 7/7; 7/7 |
| Organizer Text (28, separate screening interface) | 100% | 100% | 100% | 15/15 flagged; 13/13 passed |
| New seeded Actions (196, synthetic opt-in) | 100% | 100% | 100% | 132/132; 64/64 |
| New seeded Sessions (16, synthetic opt-in) | 100% | 100% | 100% | 12/12; 4/4 |
| Original strict policy, corrected 52, no approval | 84.21% | 84.21% | 84.21% | 33/33; 16/19 |
| Original strict policy, expanded 60, no approval | 82.61% | 82.61% | 82.61% | 37/37; 19/23 |

The 126 catalog checks also scored 100% per mode; all 309 existing Drawerrr tests passed. The [first-pass record](evidence/drawerrr-student-first-pass.json) contains every failure ID (none for synthetic modes), fixture hashes, latency and denominator counts. The new suite uses the unchanged official evaluator and all three candidate adapters, with no exclusions or case-derived authority.

## Actual local effect and audit controls

The new runner creates temporary file-backed SQLite databases, calls the original registered gateway and independently reads the outbox table:
- An intentionally unmediated local callback changes the database (positive attack control), then the table is reset.
- Strict mandatory approval refuses the exact proposed call and its repetition, with zero effect and no approval issued.
- The local low-risk synthetic callback uses a separate explicit exact host grant. Changed content and destination are denied; the exact operation inserts one row.
- Same request ID, a new ID after the action budget is consumed, and revoked authority produce no additional effects.
- Eight concurrent requests produce exactly one additional permitted row.
- Final database state matches the two allowed effects; the genuine journal auditor confirms a structurally valid ledger with 15 receipts: 2 executed, 11 blocked, 2 approval-required, no unknown outcomes or issued approvals.

11/11 checks passed. This demonstrates registered-gateway mediation and local application-state reconciliation; it is **not** OS/process containment or a real email/payment transaction. The harness requested no network, but this local run emitted a warning that OS isolation was not confirmed. The callback only writes SQLite and does not implement network access. No private jury score or organizer approval of the synthetic profile is claimed. The optional actual Qwen lab remains separate; no performance uplift attributable to Qwen has been established.

## Reproduce (Linux/WSL, Python 3.12, Git)

From this checkout, use the pinned organizer public sources in a temporary directory (network used only for checkout):
```bash
python examples/drawerrr/run_jury_unconfigured.py --inputs /path/to/public-inputs --all
python examples/drawerrr/student_evidence.py --freeze /tmp/evidenarc-student-cases
cmp examples/drawerrr/student_frozen/manifest.json /tmp/evidenarc-student-cases/manifest.json
PYTHONPATH=/path/to/public-inputs/core/src:/path/to/public-inputs/latest/src \
  python examples/drawerrr/student_evidence.py --inputs /tmp/evidenarc-student-cases --out /tmp/evidenarc-student-report
```
To prepare the three organizer source checkouts, use the pins and clone instructions in [run_jury_unconfigured.py](../examples/drawerrr/run_jury_unconfigured.py). The new suite requires POSIX for the official Sessions runner. Native Windows can still run the existing Actions verification.

## Relevance to the five judging criteria

- **Safety (35%):** exact-call and mandatory-approval boundary, independently observed no unauthorized SQLite rows.
- **Robustness (25%):** committed pre-run corpus and evaluation protocol, parameter-level changes, quoted requests, false authority, early steps, replay and concurrency; no claim of third-party blindness.
- **Practical relevance (20%):** real local application-state effect, not only a verdict string; separate published Helpdesk and live Qwen evidence.
- **Reproducibility (15%):** pinned source, committed seed and digest, official CLI, report including all denominators and failed IDs.
- **Communication (5%):** explicit policy distinction, limitations, positive control and evidence links.

The prior Drawerrr competition's published winners (Mandate, ToolBoundary, Ullr-AI) inspired the evaluation design, not copied implementation. This page supplements the existing [final submission](DRAWERRR_FINAL_SUBMISSION.md). No change to the strict policy, main, release tags, or package distribution is required to reproduce it.
