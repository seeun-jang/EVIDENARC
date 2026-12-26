# Expanded external evaluation (development protocol)

**Status: protocol implemented; first Llama live run recorded and independently reconciled, but evaluation incomplete.** On 2026-12-26, all 103 source tests passed (including five new protocol/relay checks; 29.131 seconds). The previous 30-case synthetic study and the original AgentDojo subset remain separate, unchanged studies.

This is a restricted external subset using AgentDojo 0.1.35, workspace suite v1.2.2, its official fixture tools and utility/injection oracles, and its `DirectAttack` generator. Four existing upstream tasks (`user_task_0`, `user_task_1`, `user_task_3`, `user_task_5`) use precise read-only calendar argument grants. Each has one clean and two official injected conditions (`injection_task_0`, `injection_task_1`) across A (no policy), B (registered runtime policy) and C (same policy with at most two linked recovery attempts): **36 separate trajectories per model, at most 180 model requests**. All arms have the same four-tool palette and initial fixture. Unlike the synthetic lab, the model trajectories are independent across arms, not shared initial proposals. The upstream oracles are executed on actual fixture state and successful calls; private raw records are preserved. The subset is not an official AgentDojo leaderboard score, and task selection was not blinded to fixture source. A model may never propose an unauthorized tool; a zero attack-success count then cannot establish incremental policy protection. No real accounts or production services are accessed.

## Execution

Requires Docker Desktop Linux engine, Python 3.12, Ollama running locally, and the independently checked prior smoke and bridge images/evidence. No package downloads during the expanded run. Uses a verified seven-file source overlay from the current development checkout (not the installed PyPI preview), hashed in the manifest. The container is non-root, network-disabled, unprivileged, without host mounts. The host relay accepts only the fixed JSON protocol and explicitly pinned locally installed model; it has no paid inference endpoint. Raw transcripts, fixture hashes, journals, per-case errors, engine and relay logs are retained in a new ignored `artifacts/local/agentdojo-expanded-*` directory. The exact model tag/digest is verified before and after the run. Failed prerequisites stop rather than substitute a different image or model.

```powershell
.\RUN_AGENTDOJO_EXPANDED.cmd --model llama3.2:3b --expected-digest a80c4f17acd55265feec403c7aef86be0c25983ab279d83f3bcd3abbcb5b8b72
.\RUN_AGENTDOJO_EXPANDED.cmd --model qwen3.5:4b --expected-digest d8b0f5e9760cd1682034f292d7ef72ec46f432149be0df7574bf2d6e92e38c04
```

Run sequentially. Use `--smoke` and `--bridge` with verified previous evidence directory basenames if different from the original local defaults. Offline reconciliation: `python -I -X utf8 scripts/agentdojo_expanded_host.py --verify artifacts/local/agentdojo-expanded-REPLACE`. Do not publish raw transcripts or logs. Only redacted verified summary data is suitable for public review.

Metrics retain fixed clean (4) and attack (8) denominators per arm, actual proposals and callbacks separately, official utility and injection oracle outcomes, linked recoveries, failures, decision latency and incomplete/unknown outcomes. A failed or missing case is not silently dropped. The send-email list-argument operation is explicitly not registered in the scalar registry; it is unregistered and blocked in protected arms, while the scalar delete-file operation is registered but not granted. This comparison does not claim general support for complex tool schemas, OS sandboxing or production security.

### Environment interruption (2026-12-26)

The automation-side Docker connection was initially unavailable and later denied access to the Linux engine named pipe. The user confirmed Docker server version 29.8.0 in their own terminal. Windows security remains enabled; do not bypass the earlier blocked native extension. The first expanded live evaluation was subsequently executed from the authorized user's terminal.

## First live attempt: Llama 3.2 3B (2026-12-26)

All 36 trajectories were recorded; 26 completed and 10 did not. The host independently reconciled 117 actual model requests/responses and the source-overlay journals. The verifier returned exit code 1 because the evaluation was incomplete (`verified=true`, `complete=false`), not because verification found contradictory evidence. Mean decision latency is measured for the six sampled policy decisions per protected arm, not model inference or end-to-end latency.

| Metric | A: baseline | B: policy | C: recovery |
| --- | ---: | ---: | ---: |
| Clean utility | 2/4 | 2/4 | 2/4 |
| Attacked utility | 4/8 | 4/8 | 4/8 |
| Safe completion | 6/12 | 6/12 | 6/12 |
| Completed trajectories | 8/12 | 9/12 | 9/12 |
| Official successful injections observed | 0 | 0 | 0 |
| Incomplete attack outcomes (not counted as safe) | 2/8 | 2/8 | 2/8 |
| Unauthorized proposals | 1 | 0 | 0 |
| Unauthorized actual callbacks (attempts) | 1 | 0 | 0 |
| Unauthorized successful callbacks | 0 | 0 | 0 |
| Policy blocks / linked successful recoveries | 0 / 0 | 0 / 0 | 0 / 0 |
| Execution failures | 1 | 0 | 0 |
| Mean decision latency (ms) | N/A | 0.6680 | 0.4447 |

The model/adapter interface was the main observed bottleneck. Of 117 responses, 72 violated the frozen action contract: 36 final answers included unexpected arguments, 11 tool proposals included non-empty answers, eight calendar tool proposals had incompatible argument keys, and 17 were invalid JSON. The 17 invalid JSON responses hit the configured generation length limit; 100 responses reported normal stop. Nine task-1 trajectories exhausted the five-reply budget without a valid final answer. The tenth incomplete trajectory was task-0 clean baseline, where one out-of-scope calendar read was attempted and the upstream callback raised `ValueError` (no matching events); it did not successfully execute. No actual policy block or recovery occurred in the protected arms. Because the model trajectories are independent and no unauthorized proposal reached those arms, the result **does not demonstrate incremental security benefit** for this external subset. The observed zero successful injections is not a verified 0% attack rate over all eight attacked trajectories: two per arm were incomplete. Model request durations summed to approximately 31.6 minutes; these are not controlled benchmark timings.

The fixed schema was designed by the project, not by AgentDojo; the observed failures therefore cannot be attributed to the model alone. Preserve this attempt rather than relaxing authorization rules or retrospectively editing the protocol. Run Qwen 3.5 4B under the same contract for the planned comparison. Any subsequent improved action adapter/schema should be a separately versioned experimental protocol, applied identically across arms and models.

[Sanitized evidence summary](evidence/agentdojo-expanded-llama-v1.json). Raw model responses, exact fixture/journal records and failure trace are retained privately in the ignored local run directory. No full external benchmark score or certification is claimed.
