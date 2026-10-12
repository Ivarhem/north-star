# Task Spec: Portfolio decision cockpit

Date: 2026-08-10
Status: Complete

## Goal

Turn existing read-only KIS account data into a compact, position-aware decision surface that connects holdings, recommendation context, data trust, and risk-cap rebalance scenarios without adding order authority.

## Context

- Existing `kis_account_capacity_agent` already normalizes holdings, cash, total assets, and open orders but is not scheduled or consumed by the UI.
- Recommendation, account, freshness, and portfolio-risk information currently live in separate artifacts.
- The monitor needs a user-facing portfolio flow, not another score or agent dashboard.

## Constraints

- Preserve `KIS_ENABLE_TRADING=false`; no submit/cancel/replace/modify calls.
- Never create a static mirror of private account data or expose account identifiers/secrets.
- Preserve unrelated dirty-worktree changes and deploy only narrow reviewed files.
- Stale or degraded data may be displayed but cannot support actionable labels.
- Rebalance output is a what-if risk-cap scenario, never an order proposal.

## Acceptance Criteria

- [x] Morning workflow refreshes the existing private account-capacity artifact in read-only mode.
- [x] A private authenticated API returns normalized portfolio summary, holdings decisions, trust metadata, and rebalance scenarios without account identifiers.
- [x] Each holding shows current weight, PnL, recommendation relationship, one review state, reason, and change conditions.
- [x] Stale/degraded account or recommendation inputs visibly force `판단 보류/재검증` rather than buy/sell language.
- [x] Open orders and concentration caps override add-review labels.
- [x] The monitor adds one single-column `내 포트폴리오` tab with no raw payload or duplicate widget dump.
- [x] UI and backend contracts prove read-only authority, privacy stripping, stale gating, and scenario-only rebalancing.
- [x] Capacity refresh is timeout-bounded and non-blocking for the morning report.
- [x] Private artifacts are mode `0600`; API responses use an explicit allowlist and `no-store` caching.

## Plan

- Obtain required peer review and lock decision precedence/privacy rules.
- Add a pure portfolio-decision composer and authenticated API.
- Schedule the existing capacity reader before the morning report.
- Add a compact lazy-loaded monitor tab and focused tests.
- Deploy with scoped backup and verify live private data shape and service health.

## Locked decisions

- Fresh-state precedence: concentration risk > open order > approved-under-cap review candidate > research watch > thesis refresh.
- Invalid/stale/partial account data forces the primary state to `판단 보류`; computable last-known concentration remains a secondary warning only.
- Open-order presence is a warning when concentration risk is primary; no order number or executable quantity/price is exposed.
- Recommendation eligibility requires explicit `trade_eligible=true`, authority, and gate state; labels alone never grant add-review status.
- API output is constructed from a field allowlist and contains no account id, order id, broker instruction, executable order action, quantity recommendation, or limit price.
- Rebalance numbers are reference exposure deltas under existing 25% position / 20% reserve caps, excluding fees, taxes, and slippage.
- Capacity refresh runs with a timeout and failure isolation; the morning report continues and the cockpit marks stale/unavailable data unusable.

## Verification

- Pure composer unit tests for fresh, stale, open-order, overlap, and concentration cases.
- `python3 scripts/check_order_boundary_contract.py`
- `python3 scripts/check_monitor_ui_contract.py`
- JavaScript/Python syntax and deployed health/hash checks.

## Pre-deploy prediction

- Prediction: a fresh read-only capacity refresh will make the authenticated endpoint `ready` (or `empty` for a genuinely empty account), expose no private identifiers, and leave the morning report runnable even if KIS refresh fails.
- Falsifier: service health fails, endpoint caching is not `no-store`, any account/order identifier leaks, stale/degraded input yields an add-review label, or the morning script exits before its report because capacity refresh failed.

## Rollback

Restore only the scoped API, composer, cron, monitor assets, contract tests, and cache tokens. Remove the new endpoint/tab; no database migration or account mutation is involved.

## Evaluation

- Changed: scheduled the existing KIS capacity reader, added an allowlisted decision composer/API, and added one lazy-loaded single-column portfolio tab.
- Verified: 8 composer tests, monitor/order-boundary contracts, JS/Python/shell syntax, live health, authenticated HTTP 200, fresh trust, `no-store`, mode 0600, and forbidden-field scan.
- Acceptance: pass. Live observation matched the prediction after correcting the recommendation artifact's canonical `contract.status` path.
- Remaining risk: in-app browser was unavailable, so visual QA is contract/DOM based rather than screenshot based; fees, tax, slippage, dividends, and multi-broker imports remain intentionally deferred.
