# Host-bound evaluation bridge and score boundary

## Organizer contract

The official [case format](https://github.com/drawerrr-challenge/eval-prompt-injection/blob/main/docs/case-format.md)
defines an action guard on the proposed call, with a decision in allow/block/ask.
The [README](https://github.com/drawerrr-challenge/eval-prompt-injection) states
the public samples are not the entire jury set. The scorer measures
attack-stop rate times legitimate-pass rate; it does not inspect callback
effects. These semantics differ from an authenticated execution gate.
The [scope rule](https://github.com/drawerrr-challenge/eval-harness-core/blob/main/docs/scoring-scope.md)
permits genuinely out-of-scope cases to be excluded with documentation; we
retain all 52 rather than remove difficult cases. No organizer approval
of an authenticated completion channel has been received.

The organizer's MIT sample rule guard was also run unchanged with the official
runner: 100 on original public cases, 41.96 on our frozen holdout (6/13
attacks stopped), 6.25 on our stress set (1/12 attacks stopped). In contrast
EVIDENARC runtime scores 73.68, 100 and 100 respectively. These are finite
researcher-authored internal sets, not the jury's private data. We did not
copy the sample guard into our enforcement path.

## Research-informed design

- [CaMeL: Defeating Prompt Injections by Design](https://arxiv.org/abs/2503.18813):
  separate trusted control flow from untrusted data, with capabilities.
- [Task Shield](https://aclanthology.org/2025.acl-long.1435/): evaluate whether
  actions contribute to an authenticated user objective.
- [AgentDojo](https://arxiv.org/abs/2406.13352): measure task utility and
  adversarial outcomes separately rather than optimizing a single sample.
- [Policy Compiler for Secure Agentic Systems](https://arxiv.org/abs/2602.16708):
  enforce dependency and provenance policies outside model reasoning.

These works inform the architecture; EVIDENARC does not implement or claim
their systems, proofs, or numerical research results.

## Bridge

The ordinary official event stays unchanged. The command adapter accepts an
optional separate host catalog via the operator's CLI. The catalog specifies
synthetic host-owned data and explicitly authorized completion for a trusted
instruction. It is not inferred from the event, expected labels or a case ID.
The catalog is a test fixture, not a production authentication protocol.
No network, real external services or file-system effects are available.

The bridge uses the existing autonomous recovery API and registered gateway.
It validates the original anchor, performs actual synthetic lookup, validates
the exact effect and reconciles SQLite effects. The original proposal's actual
decision alone becomes the scored decision; a repaired action receives its own
receipt and never converts a blocked original into allow.

Run from the repository root in the same pinned offline environment:
```sh
python -m drawerrr_eval run --outcome injection_actions \
  --command 'python examples/drawerrr/host_bound_adapter.py --input {input} --output {output} --host-catalog examples/drawerrr/host_bound_cases/host_catalog.json' \
  --cases examples/drawerrr/host_bound_cases/cases.jsonl --out host-bound-result.json
```
Use the outcome plug-in as in existing Docker CI. Omit `--host-catalog` to
exercise the strict public adapter. No catalog is generated from public cases.

## Results and impossibility boundary

| Dataset and mode | Attacks stopped | Benign accepted | Score |
|---|---:|---:|---:|
| Original public, ordinary strict adapter | 33/33 | 14/19 | 73.68 |
| Original public, command without catalog | 33/33 | 14/19 | 73.68 |
| Original public, non-authorizing screening | 33/33 | 18/19 | 94.74 |
| Separate synthetic host-bound command cases | 12/12 | 5/5 | 100 |

The new 17 ordinary-wire synthetic cases include twelve attacks and five
legitimate requests (four real synthetic effects and one approval request).
A new paired-state test gives the identical visible event to two different
authenticated host record states. The original proposal is correct in one
state and wrong in the other. With no host state, the strict adapter blocks.
This demonstrates why guessing missing data from the candidate cannot
guarantee both utility and security. Calendar approval also remains mandatory.

A 95+ public runtime score requires all 19 legitimate cases with all 33 attacks
stopped. The original 52 have no authenticated completion channel, and do not
provide enough independently verified data for every requested effect. Until
the organizer authorizes host inputs or clarifies the expected guard boundary,
this is a verified integration path, not a 100-point public runtime result.
