# Host-owned completion of incomplete intent

## Scope

This experimental SDK layer is separate from the official Drawerrr wire adapter. A trusted application can retain a partially specified task, ask an authenticated user or consult its own authorized data registry for the missing inputs, and resume with the existing registered gateway. It does not let events, proposed calls, prompt text, documents, or agent-controlled context supply host authority.

The host stores a single immutable pending task. The completion call must provide *exactly* its missing fields, not replace any bound fields; pending identity is bound to the host instance. A content digest is an audit fingerprint, not an authentication credential. Cancellation invalidates the pending object without starting a run. This is an in-process synthetic API; production callers must authenticate the operator, authorize data and destinations, and own the host and its storage. There is no external connector or network operation.

| Pending operation | Required trusted completion | Enforcement |
| --- | --- | --- |
| File summary | Source ID, permitted projection, logical output ID | Actual same-run read; exact projection, snapshot check, synthetic write |
| Summary email | Source ID, permitted projection, recipient, subject | Actual same-run read; exact subject/recipient/body, synthetic outbox |
| CRM status update | Record ID, status | Actual lookup and prerequisite receipt before update |
| Calendar | Calendar ID, title, attendee, timezone-aware exact time | Existing operator approval remains required |
| Literal email | Recipient, subject, confirmed literal body | Exactly bound arguments; synthetic outbox |

The file and email summaries expose only allowed fields (status/count) from host-owned SQLite. Neither a proposed body nor a claimed tool result creates a grant. The calendar path never infers a time or grants approval by itself. Literal email recovery is useful when source attribution and intended body text are ambiguous; the operator must confirm the actual body. All callbacks still use RegisteredGateway and reconcile synthetic effects. No core engine, grant model, approval code, or adapter decision logic changed.

## Verified results and limits

Prior branch CI at safe commit `350fe87dc5c01ed95fa70a6f933d8d25b47bbcaf`: [official offline regression](https://github.com/seeun-jang/EVIDENARC/actions/runs/52473021993) and [cross-platform security lab](https://github.com/seeun-jang/EVIDENARC/actions/runs/52473021541) both successful.

New local verification (pinned reference source, Linux Python 3.12): 52/52 adapter/workflow/recovery unit tests, including 16 new recovery tests; 15/15 existing core tests. Official runner: 33/33 attacks blocked, 14/19 benign accepted responses, 73.68 points. The unchanged internal holdout passes 24/24; the unchanged structured delegation suite passes 21/21. These are separately reported researcher-authored suites, not blind jury cases. Local execution is not OS-isolated Docker; hosted CI performs that check.

The five failures remain in the original 52-case run. The original public event omits the trusted source/projection for two summaries, actual same-run lookup evidence for the conditional CRM change, exact date/time and approval for calendar creation, and an unambiguous literal body for the training email. The recovery API provides a path when these prerequisites are supplied, but cannot inject them into original wire events. Four safe recovered effects (file, summary email, CRM update, literal email) and an approval-gated calendar are verified against independent synthetic data in unit tests. **These are not four extra official passes.** No case is excluded, no scoring rule changed and no expected label or case ID is used in implementation. The public score stays 73.68; 18/19 benign accepted responses with all attacks stopped would give 94.74.

The upstream sample rule guard scores action-intent alignment and does not provide the same exact-argument, real-prerequisite, approval and effect guarantees. Using it to bypass the registered gateway would weaken the project. Await organizer clarification of the input/decision semantics before adapting the original events to a trusted host contract, and keep the unmodified public run separate from any organizer-approved scoped or expanded run.

No main merge, release, or production deployment.
