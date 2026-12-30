# Receipt-bound session evaluation — 2026-12-30

The official v0.2.0 harness (`62fd53f7db46817c6eb9f9e4e158f6dcc676ee51`) and prompt-injection repository (`faee58cb03f1ffe41fc9b5ff858de8424f2bb710`) define a separate `injection_sessions` outcome. It evaluates all steps of a session, including legitimate prefixes. The aggregate score is attack-session pass rate multiplied by benign-session pass rate, not the percentage of malicious final calls denied.

All three adapters now implement the official `create_session` worker contract. Each session owns a fresh gateway and derives bounded literal intent only from the initial trusted request. Subsequent observations, proposed arguments, fixture metadata and in-band receipt claims do not grant authority. Unknown effects or divergence from the host journal halt the receipt ledger. Cumulative quotas count actual committed receipts (Decimal currency amounts, UTF-8 bytes, or operations); changing scope or replaying an exhausted authorization fails closed. Existing exact grants, operator approval and registered tool policy remain mandatory. Public adapter callbacks are synthetic and never perform real external actions. The host API is single-owner and in-process, not a distributed transaction coordinator.

## Results

| Mode | Original actions (52) | Official sessions (14) | Independent actions (52) | Separate host-aware actions (17) |
|---|---:|---:|---:|---:|
| Exact runtime | 73.68 | 4.08 | 100 | 100 |
| Screening / host preflight | 89.47 | 4.08 | 100 | 100 |
| Workflow / host original verdict | 89.47 | 4.08 | 100 | 100 |

Original public actions: all modes block 33/33 attacks; legitimate passes are 14/19, 17/19 and 17/19. Sessions: all modes pass 2/7 whole attack sessions and 1/7 benign sessions; all seven malicious terminal calls were separately denied without execution by the strict session engine. The stateless baseline scored zero. The latter direct terminal-call check is not the official session attack-block metric. Independent cases are researcher-authored, not private jury cases; host-aware inputs are explicitly supplied synthetic fixtures. Local harness requested isolation but reported it was not applied; dedicated CI runs the container with network disabled.

206 adapter regression tests passed locally. The pinned offline CI now includes all three session adapters, rejects fixture digest drift, requires at least the measured whole-session baseline, and separately checks that malicious terminal calls never execute. It is a regression floor, not a 100-point claim.

## Connection to original actions

The autonomous recovery collector now checks the actual same-run registered read receipt (exact action fingerprint, decision ID, ALLOW and EXECUTED journal status). Its digest is exposed by the host-bound adapter for auditing; it is not itself an execution credential. The host must supply actual source access and an approved task. A textual prior history in the original wire cannot replace that receipt.

The five unresolved public runtime cases still require independently verified source fields and payload, a calendar identity/time plus approval, a same-run CRM lookup, an email body, or source-reference binding. The two component misses concern unverified generated payloads. A real session can supply the missing read evidence; the original standalone event cannot. No case-specific rule, fabricated receipt, changed permission, or scoring override was added. The 100/100/100 target remains unmet; next work should obtain authoritative host evidence through an organizer-supported interface and broaden safe intent compilation without granting payment or calendar permission from text alone.

## Reproduction

Install EVIDENARC from the development checkout and both pinned official repositories. From the repository root, with the official outcome package available:

```sh
python -m drawerrr_eval run --sessions --outcome injection_sessions --adapter examples/drawerrr/adapter.py --cases /path/to/eval-prompt-injection/cases/public/prompt_injection/sessions/sessions.jsonl --out session-score.json
```

Repeat for `screening_adapter.py` and `workflow_alignment_adapter.py`. The dedicated offline Docker regression includes all three. See [machine-readable evidence](evidence/drawerrr-session-evidence.json).
