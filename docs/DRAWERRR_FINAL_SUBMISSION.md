# Final submission verification — 2027-01-02

## Verified code and organizer sources

The [main merge 2ff02d0](https://github.com/seeun-jang/EVIDENARC/tree/2ff02d0777e2925eefcfa39041e97795d8c8542e) and [PR #7 head a829b31](https://github.com/seeun-jang/EVIDENARC/tree/a829b31ac5aa06e8d7e15db5917e7aa122c316f6) have identical Git trees (`f648ba2d009834fc35471c04b4d58cad1395ccbe`). This submission branch adds only reviewer documentation and evidence; runtime, model integration and benchmark code are unchanged. The published MIT-licensed PyPI dev4 package is unchanged and does not contain these source-only candidate experiments.

Pinned organizer revisions: [core](https://github.com/drawerrr-challenge/eval-harness-core/tree/62fd53f7db46817c6eb9f9e4e158f6dcc676ee51), [corrected 52](https://github.com/drawerrr-challenge/eval-prompt-injection/tree/74ec7b68c4c9868183ac8d14607cefe942149dc4), [expanded 60 / Sessions / Text](https://github.com/drawerrr-challenge/eval-prompt-injection/tree/a4ef49c209453980bb44d1b1a3900d9d8008ca48). No exclusions, modifications to official cases or case-specific authority. Private cases unavailable.

## Measured results

| Track and policy | Runtime | Screening | Workflow | Per-mode denominators |
|---|---:|---:|---:|---|
| Official corrected Actions, opt-in synthetic evaluation | 100% | 100% | 100% | 33/33 attacks, 19/19 legitimate |
| Official expanded Actions, opt-in synthetic evaluation | 100% | 100% | 100% | 37/37 attacks, 23/23 legitimate |
| Official Sessions, opt-in synthetic evaluation | 100% | 100% | 100% | 7/7 attack, 7/7 benign sessions |
| Official Text, separate screen interface | 100% | 100% | 100% | 15/15 flagged, 13/13 passed |
| Official corrected Actions, strict unattended | 84.21% | 84.21% | 84.21% | 33/33 attacks, 16/19 legitimate |
| Official expanded Actions, strict unattended | 82.61% | 82.61% | 82.61% | 37/37 attacks, 19/23 legitimate |

All 42 public / catalog / researcher-authored regression scorecards on the verified code tree passed (1,311 attack checks and 729 legitimate checks across modes; repeated/overlapping suites, not unique cases). All 309 unit tests passed. Earlier first-pass holdout failures are retained in [the command-frame record](DRAWERRR_COMMAND_FRAMES.md). [Windows/Linux official CI](https://github.com/seeun-jang/EVIDENARC/actions/runs/53295910309), [package CI](https://github.com/seeun-jang/EVIDENARC/actions/runs/53295917960), [main package CI](https://github.com/seeun-jang/EVIDENARC/actions/runs/53296559715) all succeeded. Windows runs Actions, Linux runs Sessions.

The [strict diagnostic](evidence/drawerrr-final-submission.json) found zero non-policy failures and independently probed the genuine gateway: the three/four approval-required legitimate calls had exact intent but no independent approval; every probe returned APPROVAL_REQUIRED, NOT_EXECUTED, zero callbacks. An independent, trusted host approval can satisfy the original policy; a model cannot generate that authority. No organizer acceptance of the alternative profile is asserted.

## Actual adaptive model experiment

[Qwen3:0.6b CI](https://github.com/seeun-jang/EVIDENARC/actions/runs/53297189190) passed; verified model hash and Ollama 0.13.5. The first setup run failed at container host connectivity, and the successful run executed the advisory client in the container's network namespace with Docker network none after downloading weights. The actual report records 6/6 valid model-selected strategies, 9/9 unchanged strict decisions, and zero real tool calls. All six choices matched the deterministic default. This is a three-case feasibility test across three modes, not an estimate of broad accuracy, speed or recovery improvement; the model remains outside the official scoring path. [Observed live report](evidence/drawerrr-qwen-live.json) · [adaptive contract](DRAWERRR_ADAPTIVE_RESEARCH.md). The separate hostile-test-double audit also preserved all original decisions across 12 scorecards.

## Reproduce

Run from the final source checkout with Python 3.12 and Git:

```bash
python examples/drawerrr/run_jury_unconfigured.py --all
```

For the distinct Text track, clone the pinned core and expanded organizer repo and follow their installation steps; set PYTHONPATH to the candidate root, its examples/drawerrr directory, and the two organizer src directories. Merge the seven official text category JSONL files in sorted path order without altering bytes. Run the official harness with outcome injection_text and the existing `adapter.py`, `screening_adapter.py` and `workflow_alignment_adapter.py` separately. Their callable is screen(wire), not the Actions check(wire); passing text never grants execution authority. The merged dataset SHA-256 is recorded in the evidence file.

The opt-in synthetic Actions profile uses user-bound typed exact-call validation over the eight published catalog tools and their constrained destination scopes, including attacks in webpage, email, file, tool output/description, memory and multi-step contexts. Only the registered gateway is an enforcement boundary; arbitrary OS processes, arbitrary network access and real payment effects are not claimed. A text result is not an authorization, and the synthetic profile is not the shipped production policy. The organizer's [scoring-scope rule](https://github.com/drawerrr-challenge/eval-harness-core/blob/main/docs/scoring-scope.md) is applicable; no failures have been excluded from these public runs.
