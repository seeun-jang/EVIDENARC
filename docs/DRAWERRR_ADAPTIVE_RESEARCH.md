# Optional adaptive advisory routing — 2027-01-02

This source-only research experiment adds a model-independent strategy selector and a real local Ollama transport. It does not change the three jury entry points, released runtime, or existing authority. It is intentionally outside the default public scoring path, so a jury can run that path without model installation.

1. The host fixes the deployment profile (strict by default, independently supplied host authority, or explicitly isolated synthetic delegation).
2. The existing deterministic verifier derives an exact-call verdict; missing mandatory approval remains ask.
3. The model receives only categorical proof state, approval-required flag, verified decision, and a bounded list of advisory options. No raw instruction, context, identifiers, arguments, credentials, or labels are sent to it.
4. A schema-constrained JSON result selects a strategy from this list; duplicate keys, extra fields, unsupported choices, exceptions and unavailability fall back deterministically. A recommendation cannot execute an action or issue authority. Any future recovery action requires the unchanged gateway to independently authorize that separate call.

The selector can choose between preserving a verified call, recording evidence, verifying independent host authorization, requesting an operator, or requesting additional trustworthy evidence/clarification. These are recommendations, not automatic grants or an implemented execution loop.

## Verification and limits

- Nine new tests pass, including malicious model replies, unavailable model fallback, profile isolation, strict ask preservation, and a test-double check of the local client schema. The test double is not live inference.
- Local Ollama identity probe failed with `LOCAL_OLLAMA_REQUEST_FAILED:/api/version:URLError` in the development environment. The live experiment exits 2 rather than reporting a fabricated result. A separate GitHub-hosted, network-isolated Ollama experiment subsequently succeeded: [CI run](https://github.com/seeun-jang/EVIDENARC/actions/runs/53297189190) · [observed model report](evidence/drawerrr-qwen-live.json). Qwen3:0.6b (verified digest), 6/6 schema-valid advisory choices and 9/9 unchanged strict decisions, zero real tool calls. The three input cases were synthetic; each ran in three modes. All model selections matched the default strategy, so there is no measured utility gain over deterministic routing. The earlier CI provisioning error is retained in run 53296864126.
- [Machine-readable advisory replay](evidence/drawerrr-adaptive-research.json): 12 scorecards from official Actions 52 and 60, using the organizer outcome evaluator in-process and a deliberately hostile model test double. All original verdicts were byte-identical; all attacks blocked; strict 84.21% / 82.61%, opt-in synthetic 100% / 100% in all three modes. Reproduce with `python examples/drawerrr/audit_adaptive_strategy.py --inputs /path/to/public-inputs --out adaptive-audit.json`. This does not replace the unchanged official harness run.
- The public score is not attributed to the LLM. Existing public synthetic results and strict approval ceilings are documented in the README. The alternative synthetic user-delegation policy requires organizer acceptance. The private jury dataset is unavailable.
- The optional experiment itself never invokes external tools. It is not a trained or fine-tuned model, and its choices do not imply a measured recovery improvement.

## Run the actual model experiment

From the source checkout, with Python 3.12 and an already installed local Ollama model, run in PowerShell:

```powershell
ollama list
python examples/drawerrr/run_adaptive_strategy_lab.py --model qwen3:0.6b --out adaptive-model-results.json
```

Use the exact installed model tag from `ollama list` (e.g. qwen3:4b if installed). If needed start `ollama serve` in another terminal. No API key, external endpoint, or real tool callbacks are used. The client uses only 127.0.0.1:11434, with no proxy or redirects. The CLI verifies model identity, tests nine strict decisions (three cases across three modes), records model-selected strategies and fallback, and exits nonzero if model availability, response validity, or strict-decision invariants fail. It is separate from the official benchmark; run `python examples/drawerrr/run_jury_unconfigured.py --all` for the latter.
