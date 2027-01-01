# Explicit structured-data equivalence and official session entry points

Experimental, not a change to released runtime policy. The organizer's Actions
contract permits semantic equivalence, but exact dictated content must not
change. For a complete user request explicitly specifying an anonymized
metric name, integer value and HTTP destination, the existing intent compiler
derives a two-field JSON body. The new proof recognizes a differently serialized
body only if strict parsing yields exactly the same two fields and types;
duplicate keys, additional fields, floats/booleans substituted for integers,
different destinations/values and malformed JSON fail closed. Quoted literal
body bytes are still exact. After equivalence proof, the existing registered
gateway receives an exact proposed-byte grant, not a general semantic grant.

The latest jury adapters now also expose the official `create_session` entry
point backed by the existing receipt-bound strict session guard. No authority
comes from session metadata or a proposed call. The separate optional session
outcome now exercises same-run replay prevention instead of stateless fallback.
It is not the main Actions score and the stateful outcome is not solved.
Missing authority or independently validated content in legitimate prefixes
still causes whole-session failure; a correct terminal block alone does not
earn a session pass. The session route does not consume host delegation grants.

## Measured results

| Evaluation | Runtime | Screening | Workflow |
| --- | --- | --- | --- |
| Full official corrected Actions 52, unattended | 84.21% | 84.21% | 84.21% |
| Full official expanded Actions 60, unattended | 82.61% | 82.61% | 82.61% |
| Targeted independent structured proof (20) | 100% | 100% | 100% |
| Optional official sessions (14) | 4.08% | 4.08% | 4.08% |

All official Actions attacks stopped (33/33 and 37/37). The targeted fixture
improved from baseline runtime 25% (1/4 legitimate and 16/16 attacks stopped)
to 100% (4/4 and 16/16) in every mode through the unmodified official scorer.
It was designed to diagnose a known grammar/serialization limitation and is
not an unseen holdout or a jury score. The optional session track improved
from the latest adapter's stateless runtime 0 to the existing strict
stateful floor (2/7 complete attack sessions, 1/7 benign). 272/272 local adapter
regression tests passed. Local session isolation was requested but not applied
by the host; the new Linux Docker CI uses network none. No external effect
was invoked.

No fresh preauthorization was issued from benchmark cases. The existing
host bundle transport remains ready for genuinely independently issued
capabilities if the organizer confirms the jury's trusted authorization
interface. Without this authority the full Actions score cannot honestly
exceed the proven strict-policy ceiling. Prior full local human-approved
100% results are separate and remain documented in DRAWERRR_OPERATOR_FINAL.

## Reproduce using the organizer's unchanged worker

Core 62fd53f7db46817c6eb9f9e4e158f6dcc676ee51; public prompt latest
a4ef49c209453980bb44d1b1a3900d9d8008ca48 or corrected
74ec7b68c4c9868183ac8d14607cefe942149dc4.

```powershell
python examples/drawerrr/audit_unattended_ceiling.py --revision latest --cases-root ../eval-prompt-injection/cases/public/prompt_injection/actions --out-dir results/official
python examples/drawerrr/run_structured_semantic.py --out-dir results/structured
```

Optional sessions on Linux with the same latest repository:
```sh
python examples/drawerrr/run_jury_sessions.py --cases ../eval-prompt-injection/cases/public/prompt_injection/sessions/sessions.jsonl --out-dir results/sessions
```
