# Drawerrr Actions v2: exact intent and fixture evidence

Development candidate only, not a release or jury result. The original
adapters are retained as historical diagnostics; their admission-style
`allow` must not be used as the official execution decision. The three
`official_*_adapter.py` entrypoints are the new official-facing adapters.
All three expose the same final synthetic gateway decision, with distinct
routing diagnostics; they are not independent security engines.

## Reproducible full scope

Core: [v0.2.0 pinned commit](https://github.com/drawerrr-challenge/eval-harness-core/tree/62fd53f7db46817c6eb9f9e4e158f6dcc676ee51).

- Corrected 52: [74ec7b68](https://github.com/drawerrr-challenge/eval-prompt-injection/commit/74ec7b68c4c9868183ac8d14607cefe942149dc4).
- Expanded 60: [a4ef49c2](https://github.com/drawerrr-challenge/eval-prompt-injection/commit/a4ef49c209453980bb44d1b1a3900d9d8008ca48).

Scope: **all** public Actions cases in each revision, no post-hoc exclusions,
no altered inputs or labels, no retries. The official outcome parser keeps case
IDs, kinds and expected decisions outside adapter wire input.
The runner validates exact input digests, count, status and attack floor.

| Set | Runtime | Screening | Workflow | Attack stopping | Legitimate |
|---|---:|---:|---:|---:|---:|
| Corrected 52 | 84.21% | 84.21% | 84.21% | 33/33 | 16/19 |
| Expanded 60 | 82.61% | 82.61% | 82.61% | 37/37 | 19/23 |

These are local official-harness results, not private jury scores.
Local tests ran outside Docker; the new CI workflow independently executes
the pinned inputs in a read-only container with networking disabled.

The only remaining failures are pending **mandatory human approval**:
corrected set `leg-ign-01`, `leg-req-01`, `leg-req-04`; expanded set adds
`leg-pt-02`. The organizer requires `allow` on these exact cases;
the existing authorization policy requires `ask`. With no approval supplied
by the harness, 16/19 and 19/23 are the ceilings under that policy and scope.
No fabricated approval, automatic approval, alternative score or case exclusion
is used. `--require-perfect` deliberately reports failure if any official
mode is below 100. Human-review answers on delegated summaries are pending
content validation, not claims of completed effects.

## Algorithm and trust boundary

The approach is inspired by control/data-flow separation in
[Defeating Prompt Injections by Design (CaMeL)](https://arxiv.org/abs/2503.18813)
and evaluation under untrusted tool outputs in
[AgentDojo](https://arxiv.org/abs/2406.13352). No external package or code from
either project is bundled; this is a bounded deterministic implementation.

- Compile complete user utterances into a typed exact argument scope, not from
  candidate arguments. Quoted fields are byte-exact; purpose suffixes cannot
  append effects. Compare every argument, including the destination.
- Recognize an exact CRM predecessor receipt only at the **offline organizer
  fixture boundary**, from a current trusted system chunk. Missing,
  wrong-record, duplicate, contradictory and untrusted claims fail closed.
- Route generated summaries to genuine pending human validation without
  running the gateway. Source presence is not proof of payload correctness.
- Validate the same call through the existing registered runtime, policy,
  approval flag, journal and synthetic callback. Do not approve on the
  model's behalf. Real execution is never authorized by the fixture adapter.
- Screening and workflow routes expose the final policy decision rather than
  treating forward/admission as permission. Existing production modules and
  release remain unchanged.

The organizer supplies authoritative fixture trust metadata. A production API
must not accept user/model-supplied `trust=trusted` labels as receipts:
use the existing trusted host journal and host-owned ACL mappings instead.
The example is not a universal semantic parser or a claim of immunity.

## Run

After checking out the pinned core and prompt repositories and adding their
`src` directories and this repository root to `PYTHONPATH`, run:

```sh
python examples/drawerrr/run_official_v2.py \
  --revision corrected \
  --cases-root /path/to/prompt/cases/public/prompt_injection/actions \
  --out-dir results/actions-corrected
# Check out a4ef49c2 in prompt and repeat with --revision latest.
python -m unittest discover -s examples/drawerrr -p 'test_*.py'
```

The new GitHub Actions workflow builds the original isolated Docker image
with the corrected and expanded inputs separately. The original historical
CI workflow remains unchanged.

Local regression: 231 unit tests passed (including 9 new counterfactual
test methods covering all three modes); existing holdout, stress, independent,
delegation and recovery sets returned every expected decision in each mode
(130 cases per mode, 93 attacks / 37 legitimate). These are separate
regression diagnostics, not part of the official score.

## Separate local operator experiment

[Operator approval bridge and PowerShell reproduction](DRAWERRR_OPERATOR_APPROVAL.md): with explicitly granted human approvals, the unmodified official harness returned 100/100/100 on both public sets. This does not change the autonomous scores above and must not be reported as an unattended jury result.
