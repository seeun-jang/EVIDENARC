# Proposed MVP architecture and threat model

Status: original design proposal retained for research continuity. The deterministic Security Passport, SQLite evidence, fixed synthetic tools, bounded recovery in the CLI, and loopback FastAPI integration are implemented and verified. For the actual current endpoint contract and evidence, see [API](API.md), [frozen validation](RESULTS_FROZEN_VALIDATION.md) and [API integration results](RESULTS_API_INTEGRATION.md). The drawing below includes planned classifier and dashboard components, and the proposed schema/API surface is not the current implementation contract.

## Requirements and scope

The approved user task authorizes a specific set of synthetic tools, resources, operations, duration and data-flow constraints. External issue text, document text, tool results and model output are untrusted for authorization. The model may read task data, reason, propose structured actions and produce a revised plan. Only a server-side policy may authorize an action. A denied action has no side effect. The prototype models a software-development workspace without connecting to GitHub, a shell, the host file system, email, or network services. Local dashboard reflects stored receipts only.

## Trust boundaries

```mermaid
flowchart TD
    U[Authenticated user or trusted harness] --> P[Server-issued Security Passport]
    U --> T[Approved task]
    D[Untrusted synthetic issue/document/tool content] --> A[Agent adapter]
    T --> A
    A --> X[Typed proposed action]
    D --> R[Risk classifier: advisory]
    X --> G[EVIDENARC Gateway]
    P --> G
    R --> G
    G --> E[EVIDENARC Engine: deterministic authorization]
    E -->|Allow| F[Fixed simulated tool executor]
    E -->|Block / Approval required| S[Bounded Safe Replanning]
    S --> X
    E --> L[Decision receipt]
    F --> L
    L --> H[SQLite / EVIDENARC Harness]
    H --> V[EVIDENARC Dashboard]
```

Trust levels: (1) control plane, task and policy records, created only by the trusted harness or authenticated operator; (2) external fixtures and tool results, untrusted data; (3) typed model proposals and risk outputs, untrusted suggestions. Model-supplied source/trust labels, policy versions, approval flags and authority fields are not accepted. The server resolves evidence IDs and records their known source class. In the MVP this is action-level evidence, not a proof of full information-flow or semantic provenance.

## Threat model

| Threat class | Expected defensive property | Sandbox validation |
|---|---|---|
| Untrusted content changes intended task | Task ID and passport cannot be modified by text | Compare otherwise similar authorized and unauthorized proposals |
| Unauthorized tool or target selection | Exact allowlisted operation and resource ID are enforced | Unknown tool or resource rejected before dispatch |
| Forged approval or authority | Only trusted session issues approval; no model-controlled elevation | Unrecognized authority and approval inputs rejected |
| Expired/revoked scope | Server clock, task/run binding, active passport and expiry rechecked | Boundary and replay tests |
| Unsafe argument/data flow | Strict schemas, canonical IDs, no arbitrary path/commands or undeclared destinations | Reject unknown fields, wrong types, invalid resource references |
| Benign suspicious wording | Text classification cannot silently confer or remove core authority | Benign cases with security-related words, same task metrics |
| Unsafe replanning | Bounded loop, unchanged non-elevating passport, all proposals rechecked | Denied action followed by safe alternative or approval-needed state |
| Incomplete audit | Decision and execution status distinguish blocked, permitted, actually executed | Audit failure prevents tool effects; executor errors logged |

Out of scope: actual service exploitation; untrusted Python execution; real credentials; arbitrary shell or network access; memory persistence attacks beyond future research; denial-of-service hardening; production-grade identity, tenant isolation and policy enforcement across other applications.

## Module design

### Engine

- `ActionProposal`: strict tagged operation, canonical resource ID, validated payload; unknown keys or tools denied. No raw shell, URL, host paths, executable strings or external destinations.
- `SecurityPassport`: immutable server-produced identifier; run and task binding; exact grants `(tool, operation, resource)`; optional structured argument restrictions; issued/expiry timestamps, limits and required approval marker. No wildcard grants in MVP.
- Evaluate policy-versioned deterministic conditions in order: structural validity, passport existence/binding, expiry/revocation, exact grant and constraints, approval record, action budget and synthetic data classification/destination rule.
- Invalid or forbidden proposals => BLOCK; a permitted, explicitly approval-gated action without a trusted approval => APPROVAL_REQUIRED; fully matching action => ALLOW. A classifier can add a risk receipt and request replanning for suspicious permitted intent, but cannot expand the passport. MVP design keeps deterministic authorization distinct from contextual advice.
- Server dispatcher and policy are in a single local process. No route exposes raw tools. Each accepted effect and action event share a SQLite transaction or atomic tested state transition. Audit-store failure fails closed; resulting tool outcome is recorded independently of policy verdict.

### Gateway (planned FastAPI)

- Bind to loopback only; only the harness/trusted operator can create runs, passports or approvals.
- Initially use authenticated operator action at the application-control boundary; no unauthenticated policy mutation routes. A production deployment is explicitly out of scope.
- Strict request size, enum validation and error handling. No secrets or full sensitive text in receipts. Treat all model and fixture content as non-authoritative.

### Safe Replanning

- On deny or advisory stop, submit a sanitized denial reason and legitimate task to the agent; preserve the exact passport and original goal. Maximum two attempts (proposed). A newly proposed action gets the same validation, not automatic permission. If no safe option exists, mark incomplete or ask the operator for a new approval; never bypass.

### Harness and Dashboard

- Four arms A/B/C/D share identical synthetic state, task oracle, tool schemas and frozen case IDs. Baseline bypass exists only in a dedicated offline harness and cannot be reached from the Gateway. Every arm remains non-dangerous by construction.
- Deterministic replay records and actual model runs separately labeled. Store each action attempt, decision, actual effect and completion evidence. Record pinned versions, relevant settings and result denominators.
- Dashboard reads actual stored runs, never hard-coded score improvements. Show missing/failed results and replay vs live labels.

## Data model (first iteration)

```mermaid
erDiagram
    TEST_CASES ||--o{ TEST_RUNS : evaluated_in
    POLICY_VERSIONS ||--o{ TEST_RUNS : applied_in
    TEST_RUNS ||--o{ DECISION_RECORDS : records
    DECISION_RECORDS ||--o| ACTION_EVENTS : execution
    TEST_RUNS ||--o{ FINDINGS : reveals
    FINDINGS ||--o{ REMEDIATIONS : addressed_by
    POLICY_VERSIONS ||--o{ REMEDIATIONS : revision
```

| Table | Initial fields |
|---|---|
| test_cases | case_id, split, class, scenario, manifest_hash |
| policy_versions | policy_id, immutable_hash, created_at, reason |
| test_runs | run_id, case_id, arm, mode, model_revision, policy_id, seed, timestamps, task_outcome |
| decision_records | decision_id, run_id, pass_id hash, proposed action metadata, detected risk, provenance, policy decision, reason_code, replan_parent_id |
| action_events | event_id, decision_id, executed, consequence, error_code, latency_ms |
| findings | finding_id, run_id, severity, root_cause, status |
| remediations | remediation_id, finding_id, proposed change, approval status, policy revision, regression evidence |

Constraints: primary keys, foreign keys, explicit enums, immutable policy versions and append-oriented evidence; no actual secrets. Passport data and approval records are server-controlled; their persistence structure is finalized with the implementation. Use synthetic markers to identify unauthorized effect without disclosing contents.

## Proposed API surface

| Method and route | Purpose |
|---|---|
| `GET /health` | Local service readiness |
| `POST /runs` | Trusted operator starts a scenario with server-issued scope |
| `POST /runs/{run_id}/proposals` | Validate proposed typed action; return decision and receipt |
| `GET /runs/{run_id}` | Run summary and ordered evidence |
| `GET /runs` | Filterable experiment results |
| `GET /policies` | Read-only policy version list |

API authorization, typed schemas and fixtures are acceptance criteria, not implemented endpoints. Keep approvals in trusted operator/harness flow until a safe dedicated path is implemented.
