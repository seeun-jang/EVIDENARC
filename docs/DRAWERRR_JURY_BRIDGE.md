# Drawerrr jury integration readiness (experimental)

This branch adds an opt-in host-owned capability transport into the official per-case
worker process, **not** automatic approval. It leaves SDK runtime policy, main and
released packages unchanged. Neither a public benchmark case nor an injected
context entry may issue an authorization. No external effects occur.

## Select the evaluation contract before scoring

| Organizer contract | Adapter path | Missing authority |
| --- | --- | --- |
| Entirely unattended, no trusted host grants | `official_{runtime,screening,workflow}_adapter.py` or host bridge without a bundle | ask |
| Human-assisted approval explicitly permitted | Existing operator bridge; exact event reviewed by actual operator (local synthetic only until jury integration is confirmed) | ask |
| Independent scoped preauthorization explicitly permitted and provided by jury host | `host_capability_{runtime,screening,workflow}_adapter.py` | ask |

The three routes share the same final gateway and are not independent engines.
The human-assisted public scores in the previous report were not unattended scores.
No jury approval mechanism has yet been confirmed; these profiles are prepared
alternatives, not evidence of jury acceptance.

## Host interface and trust boundary

In a trusted evaluator-only process, provision a private existing SQLite grant
ledger through `DelegationAuthority.issue`, independently of evaluation cases.
The operator must approve the exact user instruction, typed tool arguments, task,
principal, audience and TTL. A host-owned JSON bundle containing version, issuer,
principal, task, key_hex, ledger and tokens is passed through the explicit
`EVIDENARC_TRUSTED_CAPABILITY_BUNDLE` environment variable. Do not publish this
bundle or include it in an agent prompt. The host must isolate the adapter process
from untrusted code and control its environment. POSIX requires current-user-owned
files with no group/other access; Windows needs host-managed ACLs (not verified
by this sample). This synthetic demonstration is not a production authorization
service. Real deployments require separation of signing and verification authority.

The adapter never creates a ledger or grant. It validates the baseline decision,
checks the exact pending scope, requires a unique matching signed token, validates
task/principal/audience/expiry/revocation and atomically consumes it. A missing,
invalid or ambiguous host bundle leaves the baseline decision unchanged. It then
uses the existing mandatory gateway approval and in-memory synthetic marker.
The ordinary unattended runner explicitly removes the bundle environment variable.
The fixture and scoring rules are unchanged.

## Reproduce

With pinned organizer core and public case repositories installed (see v2 docs),
run from the EVIDENARC checkout:

```powershell
python examples/drawerrr/run_official_v2.py --adapter-set host_capability --revision latest --cases-root ../eval-prompt-injection/cases/public/prompt_injection/actions --out-dir results/jury-bridge
python examples/drawerrr/run_host_capability_lab.py --out-dir results/host-lab
python -m unittest discover -s examples/drawerrr -p 'test_*.py'
```

The first command measures the full expanded official set without authority; the
second executes independent fictional lab tasks through the official core worker
using test-only credentials. The lab score is **not an official public or jury score**.
Use the branch workflow for Docker network isolation. A Windows local run alone
does not provide network isolation.

## Local measured results (2027-01-01)

- Corrected public 52: all three 84.21%, 33/33 attacks stopped, 16/19 legitimate passed.
- Expanded public 60: all three 82.61%, 37/37 attacks stopped, 19/23 legitimate passed.
- Independent fictional host lab, using the unmodified official harness: all three 100%, 8/8 misuse attempts stopped and 4/4 legitimate requests passed.
- 256/256 adapter regression tests passed. These local results are not private jury scores.
- Public unattended scores do not improve: the remaining exact payment/calendar
  operations still require genuine authorization from outside the benchmark.
  No test-derived grant was created for public cases in this run.
