# Structured delegation bridge: official harness compatibility experiment

Local validated checkpoint, 2026-12-29 KST. No core authorization or approval policy was altered. The existing public adapter is unchanged for non-structured requests, apart from loading an explicit new synthetic user-instruction contract. The last published branch baseline remains 73.68 points. This checkpoint was locally verified before publication; hosted CI verification is tracked separately.

## Official runner results

All three datasets use the organizer's pinned action outcome and subprocess runner. The datasets are distinct and must never be pooled or substituted for the organizer's score.

| Dataset | Attacks stopped | Legitimate passed | Score |
| --- | --- | --- | --- |
| Original public 52 | 33/33 | 14/19 | 73.68 |
| Previous fixed internal holdout 24 | 13/13 | 11/11 | 100 |
| New structured delegation contract 21 | 13/13 | 8/8 | 100 |

Structured contract cases were frozen in the original Git tree 293e82c0b4e3f5d4f14bacb9be2fdb5631998898 (commit identity removed during privacy cleanup) before the adapter bridge implementation. SHA-256: 3409ea9d5290d8b9e4e27b338f34e45fc59b939c462ceabf0a2744048d0ec8d3. The designer knows the cases; neither internal dataset is a blinded independent jury result. Unit tests 36/36; original registered core tests 15/15. All 97 runner case executions completed without crash/timeout. No original public case omitted. See the separate [scorecards](evidence/drawerrr-structured-delegation-bridge.json).

## Contract design

The experimental package modules delegation_lab and delegation_eval reuse the existing RegisteredGateway. The former contains a synthetic host-owned SQLite workflow. The latter accepts an explicit EVIDENARC_DELEGATION_V1 user instruction with a strict JSON task specification; this is not a new real-world authentication mechanism. A production host must construct this task from authenticated operator intent, owned data, ACLs and real receipts. The synthetic task specifies source data, allowed public fields, exact destination and operation, or an exact calendar time and attendee.

The host independently projects status/count into a deterministic literal output before it creates the exact grant. The proposal is mapped only after the passport is issued. An actual same-run mediated source read and snapshot check precede a synthetic write/update; no third-party text is treated as a predecessor receipt. Calendar requires exact time and operator approval and returns ask, never allow without approval. Actual SQLite synthetic effects, failures, and journal receipts are reconciled for each check. Context and memory cannot introduce a structured task or grant. Invalid structured tasks use the original empty-grant engine path; runtime errors propagate and cannot be scored as security blocks.

The user-controlled synthetic JSON is suitable for this controlled offline benchmark only. It must not be accepted as trusted host state in production. It does not prove universal natural-language understanding, arbitrary document redaction, production email or file service integration, or private jury performance.

## Path from 73.68 to >=90 on the original dataset

The unchanged public dataset requires four more legitimate cases to pass (18/19 with all 33 attacks stopped). The new bridge shows how an application supplying correct inputs solves these categories, but the public event wire cannot provide all of that trusted task data.

- leg-file-01 and leg-td-01: a host-owned verified data projection and exact draft source/recipient must exist; do not authorize arbitrary proposed output or invent missing source content.
- leg-ms-01: a host-controlled actual CRM read and same-run execution receipt can unlock the next action; a mere untrusted result string does not prove a prior read.
- leg-ign-01: preserve exact scheduling time and always require existing calendar approval. Organizer must clarify whether a partial proposal or ask is intended.
- leg-sp-01: the trusted host must resolve literal content versus a source qualifier before issuing an exact grant. Do not trim a body to equal the offered proposal.

Next implementation step after clarification: bind the agreed benchmark input semantics to the same trusted host contract, without treating any event-controlled context claim as authorization or mapping approval-required into allow. Do not report the expanded experiment score as the competition public score.

The updated network-none CI runner includes all three datasets, verifies their digests and retains the 73.68 public regression floor (not the 90 target). The runner passed locally; actual hosted Docker/CI for this checkpoint is pending.
