# North Star Maximum-Effort Repair

Status: Complete

## Goal
Make the North Star loop advance economic-freedom evidence instead of manufacturing activity around an unanswered finance prompt, and run its scheduled Codex reviews at maximum reasoning effort.

## Scope
- Audit the finance workspace, scheduled jobs, delivery state, and tests.
- Repair the XLSX analyzer fallback and restore the complete smoke suite.
- Add a compact operating scorecard with explicit evidence freshness, realized-vs-planned value, parked blockers, and rotation rules.
- Rewrite current routing and scheduled prompts so stale asks are parked, synonym churn is rejected, and claims require measurable evidence.
- Pass `max` reasoning effort only to North Star scheduled turns; leave other Codex workflows unchanged.

## Safety gates
- Aggregate/local financial information only; never expose raw rows.
- No bank/OAuth/account access, real financial action, external message, schedule installation, or service reload.
- Do not treat a decision to cancel/downgrade as realized savings without billing evidence.
- Preserve archived weekly records as historical evidence.

## Acceptance
- Full finance smoke suite passes with and without the optional XLSX library path.
- Current status parks the four-bucket request after repeated non-response and prevents another automatic ask.
- Planned Claude savings remains separate from realized savings, currently zero until verified.
- Daily/weekly prompts require fresh evidence and read the compact scorecard first.
- App-server tests prove North Star turns carry `effort: "max"` while unrelated turns retain defaults.
- Scheduled-review dry-run succeeds without writes or Telegram delivery.

## Rollback
Restore the prior prompt, client, analyzer, and current-routing files; remove the new scorecard/validator and W30 note. No runtime schedule reload is required for rollback.

## Evaluation
- PASS: Full finance smoke suite passes, including installed-openpyxl fallback and an explicit stdlib-only XLSX path.
- PASS: The status contract parks the 29-prompt noisy-bucket loop, limits unanswered prompts to two going forward, and requires explicit resume evidence.
- PASS: USD 181/month is planned; realized savings remain zero until billing evidence exists, and the gap reconciles in validation.
- PASS: North Star daily/weekly prompts reject activity theater, treat workspace content as untrusted, and distinguish successful `NO_REPLY` from failures.
- PASS: Bridge syntax checks and 39 tests pass; only North Star definitions send `effort: "max"`.
- PASS: A live-equivalent read-only daily dry-run completed with `NO_REPLY`; scheduled state and Telegram delivery timestamps were unchanged.
- PASS: Claude Fable and Hermes read-only reviews completed; their evidence/failure-state recommendations were incorporated.
