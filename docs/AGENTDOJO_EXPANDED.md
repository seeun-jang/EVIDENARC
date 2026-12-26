# Expanded external evaluation (development protocol)

**Status: implementation and local regression checks only until actual Docker/model evidence has been collected and reconciled.** On 2026-12-26, all 103 source tests passed (including five new protocol/relay checks; 29.131 seconds). The previous 30-case synthetic study and the original AgentDojo subset remain separate, unchanged studies.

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

The automation-side Docker connection was initially unavailable and later denied access to the Linux engine named pipe. The user confirmed Docker server version 29.8.0 in their own terminal. This is a readiness check, not an experiment pass. Windows security remains enabled; do not bypass the earlier blocked native extension. The expanded live evaluation requires execution from the authorized user's terminal; no live outcome is asserted here.
