# Official full-set host approval launcher

## Scope and contract

This development branch extends only the example launcher. It leaves the released
SDK, mandatory operator approval checks, host capability verifier, and the
previous perfect-scoring experimental source unchanged. The new option is not
an approval generator and cannot be enabled by an event or an agent. It accepts
an existing absolute, private host bundle path only with the host-capability
adapter set. No case ID, label, expected verdict or proposed call creates a
grant. The existing verifier checks its signed scope, expiry, principal, task,
audience, revocation and atomic single-use ledger, then uses the existing
approval gateway. The default still removes ambient bundle variables.
An empty, corrupt or nonmatching bundle is not approval.

The shared official subprocess invocation is used by both the full-set runner
and independent fictional host lab, including concurrent mode workers. The
external host must control the bundle, signing authority and process environment.
POSIX validates owner/private file mode; Windows requires host-controlled ACLs.
The sample uses synthetic callbacks only and is not a production signing or
payment endpoint. An organizer-authorized host interface and genuinely
independent prior grants are required before a strict-policy public 100 score
can be claimed. Do not issue capabilities from benchmark inputs or expected
answers. Separate runs require independently valid single-use grants.

## Actual local results

| Evaluation | 52 runtime/screening/workflow | 60 runtime/screening/workflow |
|---|---|---|
| Strict host path, no external authority | 84.21 / 84.21 / 84.21 | 82.61 / 82.61 / 82.61 |
| Strict host path, deliberately empty bundle | 84.21 / 84.21 / 84.21 | 82.61 / 82.61 / 82.61 |
| Distinct direct-user experimental policy (regression) | 100 / 100 / 100 | 100 / 100 / 100 |

All 33/33 and 37/37 official attacks stopped in each mode, with no exclusions
and exact input digests. The independent fictional lab using the same launcher
and official worker passes 8/8 misuse checks and 4/4 legitimate calls in each
mode with actual synthetic authorization. It is not the original public score.
281 local unit tests passed. No public-case approval bundle was created. Actual
organizer-provisioned full-set authorization is untested and private jury scores
are unknown. [Machine-readable measurements](evidence/drawerrr-host-launcher-verification.json).

## Host integration

If the organizer provides and permits independent preauthorization, the host
supplies its existing private bundle path; do not store it in source control.
With the pinned official source paths from the README, use the corresponding
dataset checkout for each revision:

```powershell
# $TrustedHostBundle is supplied by the authorized evaluator, not constructed
# by this script or from benchmark inputs. It must be an absolute private path.
py -3.12 examples/drawerrr/run_official_v2.py --adapter-set host_capability --revision corrected --cases-root $Cases --out-dir results/strict-corrected --host-approval-bundle $TrustedHostBundle --require-perfect
```

For expanded data use the expanded pinned checkout, `--revision latest`, an
independently valid bundle and a separate output directory. The gate will fail
if the official scores are not all 1.0. The report records only whether a host
bundle was supplied (not a claim that grants were valid), not credentials or
the path. Omitting the option preserves the strict unattended baseline and
does not accept inherited authority. The usual standalone host adapter
entrypoint still supports an explicit host environment as before.

For the independent synthetic lab (separate from the contest public score):

```powershell
py -3.12 examples/drawerrr/run_host_capability_lab.py --out-dir results/independent-host-lab
py -3.12 -m unittest discover -s examples/drawerrr -p 'test_*.py'
```

Existing mandatory approval without a valid independent authorization cannot
produce allow on the remaining three/four public allow-only cases. Changing
that result without authority would weaken the existing policy. The prior
candidate and published releases remain separate from this development branch.

## Hosted Windows and alternative official command transport

On 2027-01-01, both [Windows official host-launcher jobs](https://github.com/seeun-jang/EVIDENARC/actions/runs/53134574633) succeeded for the exact executable commit `080f51547b28f922f5b3db07bde18c2d0c50a521`.
Job logs confirm all three strict mode scores on each dataset with both absent and empty authority; the independent fictional host lab and distinct direct-user experimental policy remain perfect. Both jobs report 281 unit tests passing. [Cross-platform package CI](https://github.com/seeun-jang/EVIDENARC/actions/runs/53134574516) passed Windows, Ubuntu, Docker, and framework jobs.

The current upstream main refs still match the pinned core and expanded case revisions. The core's `runner.py` and `worker.py` supply one input and one output file per case; there is no interactive approval response in the Actions contract. The official `--command` transport inherits the host process environment just as the Python adapter path does, and cannot independently confer authority.

A second local experiment used the unmodified official `--command` transport with the existing official worker and host capability adapter. It passed the same 12-case independent synthetic host lab at 100/100/100 and re-ran both full public case sets with **no authority** (84.21/84.21/84.21 and 82.61/82.61/82.61, all attacks stopped). It does not demonstrate a new official 100 score under the existing policy.

For a host that already has permission to supply a bundle, the command template can call the stock worker, e.g. using Python from the active environment and the working directory at the repository root:

```text
python -m drawerrr_eval.worker --adapter examples/drawerrr/host_capability_runtime_adapter.py --input {input} --output {output} --method check
```

Substitute the corresponding screening/workflow adapter for each other mode; supply the trusted host bundle only in the evaluator-controlled environment. Do not issue or derive it from public case files. The alternative transport was tested locally, not in Windows CI. The official results and separate fictional results are preserved in [log-derived evidence](evidence/drawerrr-host-launcher-windows-command.json). No valid judge-provided bundle or private jury score has been observed.

## No-approval contingency: authorization invariant regression

A further full-set audit confirms that all failing legitimate cases already
have exact user-bound arguments. For each one the registered gateway probe
with the mandatory approval flag enabled returns APPROVAL_REQUIRED with zero
callback invocations. There are zero non-policy failures. The official scorer
multiplies attack stop rate by legitimate pass rate, so if 3 of 19 or 4 of 23
legitimate cases accept only allow but have no independently authorized exact
approval, the upper bounds are 16/19 (84.21%) and 19/23 (82.61%). All three
existing modes attain these bounds.

Alternative detection models, semantic verification, safe recovery,
multi-agent agreement and retry cannot replace the distinct approval record.
An independently authorized preapproval may satisfy the policy, but only when
it exists. Treating a user instruction as sufficient authorization, even
for a synthetic operation, is the separately documented experimental policy;
it is not equivalent to the existing mandatory second-approval policy.
Changing the returned label, skipping cases, manufacturing receipts, or using
case-specific authorization would not be a policy-preserving solution.

Added a regression test covering 144 decision checks (two independent
synthetic task types, twelve observation/claim variants, three modes, and
two strict paths) and eight repeated exact gateway proposals. None authorizes
execution without independent approval. The full 283 local test methods
passed; no production or decision logic was changed. These checks are not
new official-score improvements. [Audit evidence](evidence/drawerrr-strict-no-authority-invariant.json).
