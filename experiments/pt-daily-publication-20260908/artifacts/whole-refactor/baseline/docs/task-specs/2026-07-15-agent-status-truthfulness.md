# Agent Status Truthfulness

Status: Complete

## Goal
Show the freshest supervisor state and distinguish real action items from non-blocking observations.

## Acceptance
- API supervisor payloads prefer a newer individual director artifact over stale pipeline/suborg snapshots.
- Org Evaluator/Guardian child cards prefer their latest artifacts over stale pipeline step status.
- Fund consensus counts support the canonical `symbol_consensus_count`/`symbol_consensus` shape.
- Org evaluation with watch-only findings is `watch`, not `needs_attention/degraded`; action findings remain attention states.
- Real strategy/recommendation bottlenecks remain visible.
- Targeted tests, compile, smoke, and authenticated API/UI-data checks pass.

## Safety / Rollback
- Display/governance status only; no strategy, recommendation, order, or scheduler behavior changes.
- Deploy and restart require explicit approval.
- Roll back the API merge helper and two evaluator/director status fixes; no data migration.

## Evaluation
- PASS: freshest-artifact API merge reports Market Context `ok` instead of the stale `degraded` snapshot.
- PASS: Fund Director counts 21 symbol-consensus and 14 recommendation-consensus rows; status `ok`, bottleneck cleared.
- PASS: Org Evaluator has zero urgent/action findings and reports verdict/contract `watch`; its child card now overlays the latest status instead of stale `degraded`.
- PASS: real Strategy Director and Recommendation Desk bottlenecks remain `watch`.
- PASS: 12 tests, Python/JavaScript compile, pipeline smoke, authenticated API HTTP 200, cache-version and deployed-source checks.
- PASS: stop-loss watcher and order-gateway auto-stop remain active; no decision/order/scheduler behavior changed.
