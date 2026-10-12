# SEED-lite Improvement Loop

Status: Complete

## Goal
Replace report-first improvement handling with an evidence-gated loop: observed execution trace → reusable hindsight lesson → bounded shadow/observational trial → next-run measurement → promote, reject, or roll back.

## Acceptance
- Paper-trader v2 receipts cannot jump from proposal to applied; `start_trial`, `evaluate`, and `promote` are separate audited decisions.
- Trials identify a compact source trace, falsifiable lesson, target behavior, metric, baseline, minimum sample count, and rollback.
- Evaluation requires a later observed run and enough samples. Behavioral changes promote only on improvement; control-integrity changes may promote on verified no-regression.
- Existing terminal v1 receipts remain readable/idempotent, but new daily work uses v2.
- North Star records the same trace/lesson/next-observation contract and cannot call an artifact a promoted improvement without evidence.
- Scheduled review prompts reject report-only activity and keep broker/order, strategy threshold, recommendation weight, credential, and raw-finance boundaries unchanged.
- Focused tests, full local suites, dry runs, peer review, and remote readback pass.

## Safety / Rollback
- Research/paper and aggregate finance only. No order path, broker call, credential, live strategy threshold, promotion gate, or fund/recommendation weight change.
- New behavior trials are shadow/observational. Executor records lifecycle only and never executes commands or patches.
- Back up remote files before deployment. Roll back the scoped files and keep v2 receipts as inert audit evidence if validation fails.

## Evaluation
- PASS: v2 receipts enforce separate trace-backed `start_trial`, later-run `evaluate`, and eligible `promote`/`reject`; direct v1 and manual lifecycle bypasses are blocked.
- PASS: source refs are typed data-only citations; lessons include direction, window, and failure condition; safety and rollback claims require evidence references.
- PASS: behavioral promotion requires improvement; no-regression is limited to allowlisted control-integrity work. Receipts are idempotent.
- PASS: North Star has one-candidate trace/trial/later-observation validation and scheduled prompts reject report-only or same-observation promotion.
- PASS: local paper-trader tests 60/60, focused deployment tests 4/4, North Star finance smoke, and bridge tests 41/41 passed.
- PASS: remote pipeline smoke is `ok` with 105 agents, zero compile/config/writer/canonical-artifact problems; executor reports `real_trading=false` and transition-only authority.
- PASS: remote pre-change files are backed up at `state/deploy_backups/seed-lite-20260723T1015KST.tgz`.
- REVIEW: Hermes concerns about weak trace, safety self-attestation, control-integrity scope, v1 bypass, deadlock, and rollback evidence were incorporated. Claude and Gemini were unavailable due to authentication.
- Residual: the machinery is verified, but no production candidate has yet completed a later-run trial; effectiveness must be earned by future observed outcomes, not inferred from this deployment.
