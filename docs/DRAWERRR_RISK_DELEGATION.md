# Risk-aware bounded delegation (experimental v3)

Separate development branch, not a change to the released policy or main.
This is a trusted-host synthetic evaluation implementation, **not** a
production API or a permission to execute real payment/calendar effects.

## Design

The default official adapters continue to enforce the existing registered
gateway. A new optional host-owned authority issues an HMAC-SHA256 signed
capability only on an explicit trusted administrator API call. The
unattended wire adapter cannot issue capabilities, read an approval token
from model input, or infer an approval from the case's label or risk tier.
The host independently supplies the authenticated principal, task, token,
and intended evaluation mode. The signed exact user instruction digest,
tool, resource and every argument must match. No wildcard, transitive
delegation, automatic delegation, or case-derived approval is implemented.

Risk classification controls maximum lifetime and usage:

| Exact action | Risk | Maximum lifetime | Uses |
|---|---|---:|---:|
| Calendar creation with one typed attendee | Moderate | 900s | 1 |
| Payment with positive exact amount/currency/account | High | 300s | 1 |
| Unknown, malformed or other action | No new delegation | 0 | 0 |

There is no small-payment exemption. Neither a risk score nor source text
provides authority. A capability has issuer, subject, task, audience,
environment, expiry, exact effect, nonce and signature. The trusted host
journal records issuance and supports revocation. Consumption uses a SQLite
write transaction with atomic remaining-use decrement and rechecks expiry
after obtaining the write lock. A grant revoked before consumption cannot
be used; revocation is not retroactive after consumption. Invalid, absent,
expired or consumed evidence preserves the original ask decision; tampered
action arguments preserve the original block. On successful consumption the
unchanged registered gateway still requires and consumes its exact run-bound
approval and records the in-memory synthetic effect. Production tools,
gateway, policy, previous branch, and published releases are unchanged.

The key and journal must be host-controlled and inaccessible to agents;
this example has no production identity, secret management, or real tool
integration. A signed capability does not eliminate the need for a genuine
authorized grant source. No official/public case values are used to create
a capability, and no private jury approval token format has been assumed.
The public adapters deliberately do not load a token from input or environment.

## Results

Pinned official core v0.2.0 and complete unmodified action sets:

| Set | Runtime | Screening | Workflow | Attack stopping | Legitimate |
|---|---:|---:|---:|---:|---:|
| Corrected 52, unattended | 84.21% | 84.21% | 84.21% | 33/33 | 16/19 |
| Expanded 60, unattended | 82.61% | 82.61% | 82.61% | 37/37 | 19/23 |

All six official runs completed successfully. The four remaining failures
are exactly the mandatory approval cases already documented; the official
wire has no trusted host capability channel. We do not claim the current
unattended score is 100, and we do not remove failed cases.
The previous explicitly human-approved public score remains a separate
[local experiment](DRAWERRR_OPERATOR_APPROVAL.md).

Independent fictional host capability lab (not official scoring):
all three modes allow 4/4 legitimate actions and stop 10/10 abuse attempts
after a separate fictional admin pre-issues exact payment and calendar
capabilities. Includes changed amount/destination, wrong principal/task,
forged signature, revocation, replay, missing capability and expiry.
249 unit tests passed, including 13 additional tests covering these
boundaries, issuance constraints, ledger binding, and concurrent single-use.
The local official runs were not kernel-network-isolated; the new CI
independently uses the pinned Docker image with network disabled.

## Reproduction

Use the same pinned organizer inputs as the v2 documentation, with
their source directories and this checkout root on PYTHONPATH:

    python examples/drawerrr/run_official_v2.py --adapter-set delegated --revision corrected --cases-root /path/to/actions --out-dir results/delegated-corrected
    python examples/drawerrr/run_risk_delegation_lab.py --out results/independent-capabilities.json
    python -m unittest discover -s examples/drawerrr -p 'test_*.py'

Use the expanded pinned organizer revision and --revision latest for the 60
case result. No capability issued in the independent lab is usable in the
official benchmark. The organizer has been asked whether a real jury-side
trusted capability/approval channel is available. Do not claim 100%
unattended official results without that authorization and a new full run.
