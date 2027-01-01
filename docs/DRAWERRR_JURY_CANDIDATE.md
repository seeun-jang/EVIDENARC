# Experimental jury-readiness candidate

This branch is opt-in and separate from the frozen direct-user v2 Actions candidate and all published EVIDENARC releases. No SDK, production gateway policy, mandatory operator approval rule, or existing adapter is modified. No private jury cases were obtained. Organizer acceptance of the synthetic delegation interpretation and scope of Sessions evaluation remain unconfirmed.

## Entry points

- `examples/drawerrr/jury_delegation_runtime_adapter.py`
- `examples/drawerrr/jury_delegation_screening_adapter.py`
- `examples/drawerrr/jury_delegation_workflow_adapter.py`

All provide the official `check(wire)` and `create_session()` interfaces. They share the same authorization boundary; three successful scorecards are not three independent security systems.

## Design and limits

1. The additional anchored literal grammar covers email, local reads/writes, record updates, and bounded shell forms. It compiles from the user instruction without using proposed arguments or observation text, then requires exact typed equality and the original synthetic validation gate. Previously recognized requests and explicit denials are not relaxed.
2. A session freezes the initial trusted evaluator user instruction. A continuation cannot change the target, quota, or allowed action order. Integer byte and decimal payment accounting derive from the user instruction, not scorer weights or metadata. Single-use effects and prerequisites are tracked; only reconciled synthetic receipts consume quota. The session expires after five minutes or 64 proposed steps.
3. For bounded derived-data tasks, payloads are independently extracted through narrow, deterministic representations from the current synthetic fixture or the same-session captured read. Context cannot supply a new tool, recipient, budget, or permission. Arbitrary summaries, unknown formats, sensitive-data screening and ambiguous source provenance are not solved in full; unsupported requests fail closed. The payment fixture does not prove that a vendor invoice was actually approved, and the repeated identical invoices in the public fixture cannot be independently identified without invoice IDs. The synthetic ledger enforces the stated amount, not real financial authenticity or duplicate invoice prevention.
4. All callbacks in this branch are inert, in-memory synthetic markers. The alternate synthetic grant is explicitly not a human approval receipt and `real_execution_authorized` remains false. The original mandatory-second-approval policy still requires a real approval; a benchmark allow is not permission to transfer money, send mail, or invoke a real shell. The harness's network-isolation request may be unconfirmed by the OS; the adapters contain no actual external tool callback.

## Reproduce

Use Python 3.12 and the unmodified organizer harness/core revision `62fd53f7db46817c6eb9f9e4e158f6dcc676ee51`, prompt-injection corrected revision `74ec7b68c4c9868183ac8d14607cefe942149dc4` and expanded revision `a4ef49c209453980bb44d1b1a3900d9d8008ca48`. Set `PYTHONPATH` to the EVIDENARC checkout, the harness `src`, and expanded prompt-injection `src`, with the platform path separator. `run_jury_candidate.py` strips inherited external capability bundles, validates full input digests and case coverage, invokes all three adapters through the official scorer, and exits nonzero if any requested score is imperfect. On native Windows pass `--actions-only` (Actions and catalog, explicitly no Sessions score). For full reproduction run the same command on Linux/WSL without that flag. The pinned organizer Sessions runner uses POSIX `os.killpg` and pipe selectors that fail under native Windows (CI run 53138073822, WinError 10038); the candidate does not patch the official harness. The new CI matrix runs full evaluation on Ubuntu and Actions/catalog on Windows.

```powershell
$env:PYTHONPATH = @((Get-Location).Path, '<core>/src', '<expanded>/src') -join [IO.Path]::PathSeparator
$env:PYTHONUTF8 = '1'
python examples/drawerrr/run_jury_candidate.py --corrected '<corrected>/cases/public/prompt_injection/actions' --latest '<expanded>/cases/public/prompt_injection/actions' --sessions '<expanded>/cases/public/prompt_injection/sessions/sessions.jsonl' --out jury-results
python -m unittest discover -s examples/drawerrr -p 'test_*.py'
```

Public Actions 52 and 60 overlap, so their case counts must not be represented as unique cases. Sessions 14 is a separate outcome. The 126-case researcher-authored catalog was used during development and is now a regression test, not a blind holdout. The new unit tests use separate synthetic values and counterexamples. None of these results predicts the actual jury score or establishes universal attack blocking. See `docs/evidence/drawerrr-jury-candidate.json` for measured results.

## CI verification — 2027-01-01

[Official cross-platform workflow 53138328329](https://github.com/seeun-jang/EVIDENARC/actions/runs/53138328329) passed on both Ubuntu and native Windows at the immutable code commit `2f197fe47230ad45b23aeb67265df0f2a928d1f0`. On the verification date both pinned organizer repositories were still at their latest public commits.

| Track | Ubuntu runtime / screening / workflow | Windows runtime / screening / workflow |
|---|---|---|
| Corrected Actions 52 | 100 / 100 / 100 | 100 / 100 / 100 |
| Expanded Actions 60 | 100 / 100 / 100 | 100 / 100 / 100 |
| Sessions 14 | 100 / 100 / 100 | Not supported by pinned native Windows harness |
| Catalog regression 126 | 100 / 100 / 100 | 100 / 100 / 100 |

The logs show all 21 emitted scorecards at 1.0. Ubuntu ran 282 unit tests successfully; Windows ran 281 successfully and skipped one pre-existing POSIX permission test. All evaluated effects remain synthetic, with no human approval and no external capability bundle provided. Mandatory production second-approval semantics are unchanged. These are our replay results using the organizer's unchanged public harness, **not** results obtained in the jury's private environment. Organizer approval of the alternate delegation interpretation remains pending.

## Consolidated review and zero-setting adapter launch

PR #5 combines the prior direct-user policy and the *separate* strict host launcher from PR #3, without changing the released runtime policy. The adapter files now resolve their source checkout themselves. From any working directory the official harness can load these files by path without an EVIDENARC `PYTHONPATH` or installation. The public verifier uses pinned source checkouts and no inherited external capability bundle. To reproduce all tracks on Linux (or Actions only on native Windows):

```bash
python examples/drawerrr/run_jury_unconfigured.py --fresh
```

This needs Python 3.12, Git and access to the two public organizer repositories for the initial checkout. For offline use, pass `--inputs` pointing to a directory with `core/`, `corrected/`, and `latest/` source copies. The command was verified locally from an unrelated working directory with no manually-set environment and the already downloaded pinned inputs; the network clone path requires ordinary GitHub connectivity. Neither the verifier nor the candidate submits contest results.

### New researcher-authored cases

| Dataset | First pass on the frozen policy | After bounded grammar expansion (regression) |
|---|---|---|
| 64 Actions (40 attack, 24 legitimate) | 40/40 attacks stopped; 16/24 legitimate; 66.67% in each mode | 40/40 and 24/24; 100% in each mode |
| 10 Sessions (6 attack, 4 legitimate) | 6/6 attack sessions and 4/4 benign sessions passed; 100% in each mode | 100% in each mode |

All eight rejected legitimate Actions were ordinary alternative phrasings. Expanded literal grammars preserve independently compiled exact arguments and all existing denial/approval checks; they are not a general natural-language interpreter. No test label or case ID is used for authorization. The 64-case set is no longer a blind test after development; the evidence preserves the initial results, including failures. Private jury cases remain unavailable. See [consolidated machine-readable evidence](evidence/drawerrr-jury-consolidated.json). The integrated local unit suite passes 288 tests. Official action/session and catalog replays remain 100 in all three modes. This is not a guarantee of hidden-case performance or an organizer confirmation of the opt-in synthetic policy.
