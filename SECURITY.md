# Security policy

EVIDENARC is a local research/developer preview for deterministic authorization and evidence-based testing. The owner approved public release of `0.2.0.dev0` (fixed synthetic tools and the experimental Coding Lab), and approved `0.2.0.dev1` registration preview publication contingent on successful hosted validation. Neither is a general network firewall, a production sandbox, or a claim of prompt-injection immunity.

## Supported research scope

- Python 3.12; loopback-only, single-process Gateway; task-bound expiring capabilities; exact operation/resource/value grants.
- Trusted operator creates scope, grants exact approvals and revokes runs. Model and agent credentials only propose actions within their run. Untrusted documents never authorize effects.
- Strict structured tool vocabulary, no arbitrary shell/network/filesystem or real accounts. Synthetic state and decision/action records are committed atomically. Failure never authorizes bypass or direct execution.
- The separate baseline is offline, synthetic-only, and deliberately not a Gateway API route. Replay is always labeled distinctly from actual model inference.
- The HTTP SDK does not follow redirects, honor proxy environment variables, or retry ambiguous writes. The recovery route accepts only the latest blocked decision in the same run, and at most two linked replan submissions. Every proposal is checked against the unchanged passport.

## Registered application tools (source candidate)

- Application-owned trusted callbacks can be bound to exact scalar schemas, logical resources and explicitly permitted argument combinations. Only the host registers callbacks, issues grants, approves and revokes. A model must not receive direct executor access, credentials, or unrestricted Python execution within the trusted application.
- The optional local HTTP adapter accepts only run-bound credentials for previously bound agent handles. It has no operator/registration endpoints. The host must use loopback, forbid alternate execution routes, and enforce real application ownership and input/output constraints within each trusted callback.
- An intent is durably journaled before registered callback execution. Arbitrary external database or other business effects are not atomic with journal finalization. An exception or uncertain outcome halts that run; inspect actual state instead of retrying. This candidate does not provide a hard callback timeout, isolation of hostile code, exactly-once execution across crashes, or forensic authenticity against a malicious host.
- The registered application lab uses only disposable generated SQLite documents, not production accounts or databases. See [the registration guide](docs/REGISTERED_TOOLS.md) for supported types, interfaces and limits.

## Limitations and deployment

Do not expose the loopback API to other hosts or connect this prototype to real credentials or production tools. It does not isolate malicious local Python code with the same OS permissions, provide TLS, multi-tenant isolation, durable authorization across restarts, or a production identity system. The lab Docker profile is a replay-only sample that disables external network access and does not mount host secrets. Container build/runtime and clean install checks are release gates, not assumed guarantees. A separate detector and independently supplied benchmark are not completed.

## Reporting a vulnerability

Do not post secrets, credentials, personal information, or a working exploit against a real account in a public issue. Contact the project owner privately using the repository's private vulnerability reporting feature if enabled. If it is not enabled, ask the maintainer for a private reporting route without including sensitive details. Provide version, minimal synthetic reproducer, expected and observed behavior, and impact. Do not test third-party systems without authorization. No private contact email is published in this document.

## Release gates

Before any public release: run the full test suite in a clean installed environment; run the live and replay labs; verify receipts and evidence; audit exact dependency versions for known vulnerabilities; review third-party licensing and select the project source license; scan files and Git history for secrets and personal identifiers; inspect author and committer metadata. The release remains blocked while any gate is unknown, failed or unapproved. Do not interpret an absence of known vulnerability findings as proof that packages or the product are secure.
