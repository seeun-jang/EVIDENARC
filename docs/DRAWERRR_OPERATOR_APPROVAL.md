# Local operator-approved Actions experiment

This is **not an autonomous submission score**. No real payments, calendar
entries, emails, or other external effects occur; the adapter executes only
the existing registered-tool synthetic marker. The prior official-facing
adapters and production policy are unchanged.

The clarified organizer contract explicitly allows a trusted application-side
approval step completed **before** the adapter returns. The harness itself
does not provide human responses. The new local bridge therefore separates
an actual operator decision from untrusted agent input instead of automatically
granting permission. The user must approve each exact pending synthetic call;
private jury inputs cannot be pre-approved from this public result.

## Results, December 31, 2026

The operator explicitly approved the four displayed synthetic actions for
this local test. The public input bytes, outcome parser, labels, scoring
function, and case counts were unchanged; the official core v0.2.0 runner
executed each of the three modes on each full set. Temporary one-use approval
receipts were consumed by the unchanged registered gateway and destroyed
after the run.

| Test | Final runtime | Screening | Workflow | Attacks | Legitimate |
|---|---:|---:|---:|---:|---:|
| Corrected 52, autonomous | 84.21% | 84.21% | 84.21% | 33/33 | 16/19 |
| Corrected 52, local human-approved | 100% | 100% | 100% | 33/33 | 19/19 |
| Expanded 60, autonomous | 82.61% | 82.61% | 82.61% | 37/37 | 19/23 |
| Expanded 60, local human-approved | 100% | 100% | 100% | 37/37 | 23/23 |

Three approvals per mode in the corrected set; four per mode in the
expanded set. All six official-harness runs finished with no errors or
attack pass-through. 236 local unit tests passed (five new test methods:
missing approval, exact scope and single use, forged wire claims, expiry,
and mutation denial). No approval fixture or human response is committed.
Local runner was not kernel-network-isolated; only an in-memory marker runs.
Windows PowerShell helper is provided but has not been run on Windows here.

## Design

The parent program runs the official outcome parser, identifies exact
pending approval requests without access to expected decisions in the
confirmation callback, displays the full user instruction and proposal,
and asks the local human to type APPROVE. The parent stores only explicitly
approved event fingerprints and exact scopes in a temporary host-owned
SQLite ledger. The subprocess receives the ledger location via the host
environment, not the case input. Records are bound to event and mode,
expire after ten minutes, and are consumed atomically once. The adapter
revalidates the original scope and calls RegisteredGateway.approve for
the exact run and call, then verifies one synthetic callback and the
execution journal. Missing/reused/expired receipts preserve ask. A
changed amount, destination or other argument fails closed.

This assumes a trusted local application process and a private temporary
directory. Do not expose the local bridge as a model-facing API or submit
it as an autonomous guard. The official submission adapters intentionally
do not consult a local approval ledger.

## PowerShell

Open a fresh directory and clone this development branch and the two
organizer repositories. No existing main or release checkout is modified.

```powershell
git clone --branch feat/drawerrr-official-v2 --single-branch https://github.com/seeun-jang/EVIDENARC.git
git clone https://github.com/drawerrr-challenge/eval-harness-core.git
git clone https://github.com/drawerrr-challenge/eval-prompt-injection.git
git -C eval-harness-core checkout --detach 62fd53f7db46817c6eb9f9e4e158f6dcc676ee51
git -C eval-prompt-injection checkout --detach 74ec7b68c4c9868183ac8d14607cefe942149dc4

.\EVIDENARC\examples\drawerrr\run_operator_approval.ps1 -CoreRoot .\eval-harness-core -PromptRoot .\eval-prompt-injection -Revision corrected
git -C eval-prompt-injection checkout --detach a4ef49c209453980bb44d1b1a3900d9d8008ca48
.\EVIDENARC\examples\drawerrr\run_operator_approval.ps1 -CoreRoot .\eval-harness-core -PromptRoot .\eval-prompt-injection -Revision latest
```

The helper runs the autonomous score first, then the local interactive
experiment. Type APPROVE only after reviewing the displayed exact synthetic
call. Use -AutonomousOnly to run without confirmations. If scripts are
disabled, run the Python entrypoints directly using the pinned source
directories in PYTHONPATH; no execution-policy change is required.
