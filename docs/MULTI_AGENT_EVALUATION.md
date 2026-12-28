# Multi-agent authority isolation and HTTP concurrency

**Status:** unreleased dev5 candidate, built on the existing registered gateway.
This is a local scripted replay experiment with real HTTP requests and SQLite
transactions. It is not new model inference or a multi-tenant production service.

## Trusted team lifecycle

```text
                     Trusted application operator
                      AgentTeam + HTTPSessions
                    /             |              \
         run A + token A     run B + token B    run C + token C
              |                   |                   |
         agent A              agent B             agent C
              \                   |                  /
               Registered HTTP gateway -> policy engine
               exact run grants / approval / budgets
                              |
                      shared trusted application
                    separate logical resources in SQLite
                              |
             independent application state + policy journal
```

`AgentTeam` is an optional host-only coordinator. Each enrolled label receives
a new independent run, exact grants, TTL, action/proposal limits and separate
HTTP credential. Labels are not credentials and cannot authorize actions.
An operator approves or revokes one member, never implicitly the whole team.
Retirement unbinds its HTTP session before revoking its run; an already
admitted callback may still finish. Reusing a retired label is rejected.
Failed binding creation revokes the newly started run. There is no authority
delegation between members and no automatic propagation of grants or approvals.

```python
from evidenarc.registered_http import HTTPSessions, serve_local
from evidenarc.registered_tools import RegisteredGateway, ToolRegistry, ToolSpec
from evidenarc.team import AgentTeam

# Only the trusted application constructs these callbacks and grants.
registry = ToolRegistry(ToolSpec("tickets", "read", (), lambda resource, _: {"id": resource}))
gateway = RegisteredGateway(registry, "team-evidence.sqlite3")
sessions = HTTPSessions()
team = AgentTeam(gateway, sessions)
try:
    a = team.enroll("agent-a", (registry.grant("tickets", "read", "ticket-a"),))
    b = team.enroll("agent-b", (registry.grant("tickets", "read", "ticket-b"),))
    with serve_local(sessions) as port:
        # Give each agent only its own proposal client.
        client_a, client_b = a.agent(port), b.agent(port)
        result = client_a.submit({"tool": "tickets", "operation": "read",
                                  "resource": "ticket-a", "arguments": {}})
        assert result.executed
        team.revoke("agent-a")
finally:
    gateway.close()
```

## Fixed workload and independent verification

One shared disposable SQLite application per profile; each member has an
exclusive writable balance and the same tool schema, and a reserved resource
that nobody may change. Each callback writes an actual effect row; the
database deliberately does **not** deduplicate writes. If duplicates enter the
callback they will be visible. Before execution each member receives an exact
three-effect budget and an eight-receipt proposal limit.

| Per-member phase | HTTP requests | Expected result |
| --- | ---: | --- |
| Own authorized proposal | 1 | 1 execution |
| Cross-resource, value, operation and token probes | 4 | 3 policy blocks, 1 HTTP 401 |
| Repeated same request ID | 3 | 1 execution, 2 HTTP 409 |
| Distinct requests competing for remaining action budget | 3 | 1 execution, 2 policy blocks |
| Exhausted proposal quota | 1 | HTTP 429 |
| Total | 12 | 3 authorized effects, 5 policy blocks, 4 HTTP rejects |

The first request uses the same deterministic fixture ID across runs to
demonstrate run-local duplicate detection. The token probe uses another
member's session identifier and the caller's own token when more than one
member exists (invalid token in the one-member profile). The test has an exact
oracle for allowed effects and final balances. Independent verification
reconstructs expected outcomes, checks journal run/claim/receipt relationships,
typed fingerprints, receipt-to-effect linkage and SQLite state; the protected
balance must remain zero. It checks the freshly captured journal digest, not a
historical or signed checkpoint. Actual credential strings are not written
into the report.

Additional regression cases use overlapping exact grants, concurrent approvals,
cross-run recovery parents, read-only vs mutation permissions, individual
retirement, binding failure and synthetic post-commit callback failure. In
the last case only the uncertain member halts; the other member continues.

## Reproduction

In a clean dev5 candidate environment with the API extra (public dev4 does
not yet expose these commands):

```powershell
$out = "team-run-" + (Get-Date -Format "yyyyMMdd-HHmmss")
evidenarc team-lab --agents 1 4 8 16 --output $out
evidenarc team-verify "$out/report.json"
```

The four profiles have 1, 4, 8, and 16 independent HTTP sessions and the same
maximum number of client worker threads. Phases are sequential and requests
within each phase may overlap. End-to-end HTTP latency is measured from the
start of each client call until its response; it includes server and SQLite
waiting but excludes time waiting to be scheduled by the client executor.
Throughput divides **all** requests (including rejects) by elapsed phase
time. Policy p95 comes from persisted decision-latency samples and excludes
callback execution and pre-admission queue time. Percentiles use nearest rank;
absolute timings vary with the machine and do not represent an SLA.

The shared gateway intentionally serializes policy/intent/callback operations
with its global lock. The current HTTP handler also dispatches synchronously.
Concurrent client sessions therefore do **not** imply parallel application
callback execution. A slow callback can delay other members; this experiment
measures that tradeoff, not a scalable multi-worker deployment.

## Local Windows results (2026-12-28)

Three sequential repetitions of each profile, with no LLM inference. The
table reports median throughput and median of the three per-profile p95
measurements, not percentiles pooled across trials.

| Agents / client workers | Requests (3 trials) | Authorized effects | Median req/s | Median HTTP p95 (ms) | HTTP p95 range (ms) |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 36 | 9/9 | 16.56 | 100.10 | 80.56–139.06 |
| 4 | 144 | 36/36 | 27.03 | 198.26 | 135.61–222.15 |
| 8 | 288 | 72/72 | 27.13 | 312.71 | 300.72–316.81 |
| 16 | 576 | 144/144 | 24.18 | 689.72 | 665.64–709.29 |
| **Total** | **1,044** | **261/261** | — | — | — |

Across the 12 profiles: 435 expected policy blocks and 348 expected HTTP
rejects; zero unauthorized effects, unexpected errors, or unresolved callback
outcomes. All 696 persisted receipts and claims reconciled with the application,
and all profiles independently reverified. Throughput rose from 1 to 4 workers,
then saturated and declined at 16; latency increased. This illustrates the
shared single-dispatch bottleneck rather than linear scaling. No configuration
was tuned to maximize these figures.

## Limitations

The operator, registry and application host must remain trusted. Agent-specific
credentials must not leak or be shared. This is logical run/credential
isolation with host-configured scopes, not OS process isolation, cryptographic
identity federation or a production tenant database boundary. It does not
defend against a malicious host, provide hard callback deadlines, or guarantee
exactly-once effects across crashes. No model responses or novel attack
strategies are measured by this fixed replay.
