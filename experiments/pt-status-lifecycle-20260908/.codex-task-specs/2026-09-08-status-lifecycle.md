# Phase 1 implementation contract

Scope: GOAL_BRIEF.md and ROADMAP.md phase 1, owner_chatgpt_20260908_pt_refactor_roadmap.
Single writer in this isolated workspace. Existing 273-file snapshot and its git
baseline are authoritative; no production access, orders, external writes, installs,
controller changes or subsequent roadmap phases.

Acceptance: extend existing stage policy/manifest; inactive absent shadow is N/A,
executed/active missing or explicit unsafe remains blocked; shared versioned model
for writer, cron and API; preserve distinct attempts/results/history and original
timestamps; failed/unknown aggregation cannot mean confirmed zero. Required consumer
failures and runtime writer warnings remain visible. Existing recommendation,
evidence, DOM, HTTP/auth and close-related regression behavior stays intact.

Evidence: synthetic baseline reproduction in artifacts/before.json, targeted Python
and dependency-free Node tests, synthetic browser harness, source hash verification
and root-relative patch roundtrip. No actual pipeline invocation or production DB.
Temporary files and synthetic DBs remain under artifacts/tmp via TMPDIR.

Deliverables: README, implementation report, changed file hashes, patch and operator
deployment/backup/rollback instructions. Local completion is separate from operator
deployment, first natural run, long-term effect, demand and financial outcomes.

Review pt_status_lifecycle_review_20260908_01: reproduce the frozen monitor cache
literal failure; replace that obsolete literal with a content-bound executable
script loading contract, keeping all other existing UI assertions. Negative cases
cover missing, mismatched, stale, inert and wrong-path loading. Re-run the existing
monitor check, both DOM suites, phase tests and baseline-comparable Python suite;
regenerate patch/hash manifest. Generate smoke/view.json before Node explicitly.
Operator-reported browser success is separate from worker SIGTRAP and is not rerun.
