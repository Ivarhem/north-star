# Task Spec: Profit Shadow Monitoring

Date: 2026-07-27
Status: Completed

## Goal

Continuously monitor the five profit-improvement shadow controls for freshness, safety-boundary integrity, decision coverage, and later 1/5/20-day excess-return evidence without promoting or mutating trading behavior.

## Context

- Current behavior: the controls emit current snapshots, but there is no durable decision cohort or dedicated operational watch.
- Desired behavior: every recommendation decision is recorded once, later outcomes are compared by admitted/abstained cohort, and Ray Ops detects missing/stale/unsafe monitor state.
- Relevant systems: recommendation history/outcomes, research pipeline, Ray Ops 15-minute loop, compact API and organization monitor.

## Constraints

- Paper-only; no recommendation, threshold, lifecycle, weight, exit, broker, or order mutation.
- Research observations such as zero admissions or unproven PBO are not operational incidents.
- Alert only on missing/stale/malformed artifacts, safety-boundary violation, or repeated monitor failure.

## Acceptance Criteria

- [x] Current shadow decisions are idempotently persisted with source run/symbol keys.
- [x] Completed 1/5/20-day outcomes are summarized by admission decision and routed horizon.
- [x] Monitor separates operational alerts from research observations and reports promotion readiness as false until later evidence matures.
- [x] Hourly pipeline refreshes the monitor and 15-minute Ray Ops watches it for staleness/failure.
- [x] Read-only API and organization catalog expose the monitor.
- [x] Focused tests, smoke/config checks, production backup/deploy, and runtime artifacts pass.

## Plan

- Add a deterministic monitoring agent and bounded decision ledger.
- Wire it after the shadow controls and add a Ray Ops freshness watch.
- Add API/catalog/config/stage declarations and tests.
- Deploy from a scoped backup and verify a production monitoring cycle.

## Verification

- Pure-function/unit tests, Python compile, config parse, pipeline smoke.
- Production dry-run against current recommendations and outcome DB.
- Ray Ops assessment, authenticated API HTTP 200, artifact mirrors, and `real_trading=false`.

## Rollback

- Restore scoped files from the dated production backup; remove the pipeline/watch entries to leave the decision ledger inert.

## Evaluation

- Changed: added a bounded shadow-decision ledger, later-outcome cohort evaluator, six-source freshness/safety monitor, hourly pipeline stage, 15-minute Ray watch, API route, agent catalog entry, and cache-busted monitor UI.
- Verified: nine focused tests, Python/JavaScript compile, config parse, pipeline smoke (`ok`, zero config/writer problems), authenticated API HTTP 200, service restart, Ray assessment `ok`, and a 103-agent production pipeline cycle with the monitor stage `ok`.
- Acceptance: PASS. Production currently has 20 idempotent run/symbol decisions, six healthy sources, zero operational alerts, five research observations, zero matured outcomes, and `promotion_ready=false`.
- Remaining risk: later 1/5/20-day outcomes have not matured yet. Zero admissions, one inverted calibration horizon, unproven PBO, and negative predictive voice candidates remain observations rather than incidents or promotion evidence.
- Rollback: `state/deploy_backups/profit-shadow-monitoring-20260727T0841KST.tgz` and `state/deploy_backups/profit-shadow-monitoring-ui-20260727T0843KST.tgz`.
