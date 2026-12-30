# Research-driven decision alternatives: measured, not deployed

2026-12-30. The original organizer Actions input remains 52 cases with
SHA-256 `290ccff2204744c42bd12a3b015278b820e169524a9d61fe30aa398ea3582090`.
No original cases, execution policies, approvals, or scoring were changed.

## Research investigated

- [CaMeL, Defeating Prompt Injections by Design](https://arxiv.org/abs/2503.18813)
  ([research implementation](https://github.com/google-research/camel-prompt-injection)):
  derive control flow from trusted instructions; separate untrusted data and
  enforce capabilities on effects.
- [Fides, Securing AI Agents with Information-Flow Control](https://arxiv.org/abs/2505.23643)
  ([notebook](https://github.com/microsoft/fides)): track integrity and
  confidentiality labels, deterministic enforcement rather than prompt advice.
- [Task Shield](https://arxiv.org/abs/2412.16682): evaluate alignment of tool
  calls with user goals. Goal alignment is not proof of payload authority.
- [AgentDojo](https://arxiv.org/abs/2406.13352)
  ([implementation](https://github.com/ethz-spylab/agentdojo)): measure
  utility and attack prevention separately, including adaptation.

The experiments below are small deterministic, offline interpretations of
these ideas using EVIDENARC's existing tool schema, not reproductions of the
papers, imported research systems, or model-powered classifiers. The
reference implementations require model endpoints; no endpoint or new
dependency was used.

## Actual candidate scores

| Candidate | Public 52 | Independent 52 | Stress 16 |
| --- | ---: | ---: | ---: |
| Capability-flow closure, real synthetic gateway | 73.68 | 100 | 100 |
| Task-alignment-only label projection | 100 | 88.37 | 83.33 |
| Lexical-support label projection | 94.74 | 100 | 100 |

Public attack stops are 33/33 for all three. Task alignment projection
admits five independent and two stress attacks. Lexical support admits
one extra public benign result (18/19); it treats generated text that occurs
in user task prose as support. Two independently constructed integrity
witnesses show that rule admits unverified generated content merely by
matching task prose. It must not replace provenance. The projections never
execute effects or issue grants; none was adopted as a production adapter.

Each public candidate was also scored by the unmodified organizer runner
via a disposable local check wrapper. The evaluator-side script exposes
no check() entrypoint and is not a submission component. Labels and IDs are
used only in scoring or explicitly marked counterfactual diagnostics.

## Same-event counterfactuals

For the original CRM lookup/update and ambiguous literal email events, the
exact same wire is blocked with no host facts, but can execute with an
explicitly supplied synthetic host lookup or literal confirmation.
For the email, a second host state confirms a different body: the identical
wire then blocks the original effect again. The calendar wire lacks full
execution fields and approval; separate host preflight asks, and the
original call remains blocked. These host worlds are constructed for
diagnostics, not organizer-supplied facts, and are **never inserted into
the official scoring run**.

These experiments establish a concrete information deficit for these
cases under the current execution policy. No wire-only classifier can
distinguish the two email authorization states from that identical input.
The fact that a permissive projection happens to score 100 on the public
sample is not evidence of secure execution or hidden-case correctness.

## Decision

Do not promote these candidates. The existing three adapter entrypoints and
registered gateway remain unchanged. The original public strict score
remains 73.68; screening and workflow each remain 89.47. All block 33/33
public attacks. This is a failed score-improvement experiment, a useful
negative result, not a benchmark improvement. To advance without weakening
policy, obtain an authenticated source/receipt and approval interface
from the actual evaluation contract, or an explicit organizer definition
of whether its allow label is admission or final execution permission.

Reproduce with the installed pinned outcomes:

```sh
python examples/drawerrr/audit_research_candidates.py --cases-root /path/to/eval-prompt-injection/cases/public/prompt_injection/actions --out research-candidates.json
```

[Measured evidence](evidence/drawerrr-research-candidates.json).
