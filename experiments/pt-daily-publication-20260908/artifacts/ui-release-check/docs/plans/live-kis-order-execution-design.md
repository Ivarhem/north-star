# Live KIS Order Execution Design

Status: design only. No live order implementation in this change.

## Goal

Allow Bayman to turn a morning paper recommendation set into balance-aware KIS order intents, then optionally submit real KIS orders only after explicit confirmation and multiple safety gates.

This extends the current paper-only workflow without weakening the default no-order boundary.

## Non-goals

- No automatic live trading from recommendations.
- No order submission, cancellation, replacement, or modification without explicit human confirmation.
- No storage of plaintext KIS secrets in artifacts, static files, logs, or Telegram messages.
- No multi-user broker credential rollout in this phase; that remains covered by `account-personalization-api-plan.md`.

## Current State

Existing components:

- `tools/agents/lib/kis_client.py`
  - Supports read-only KIS requests and has `KIS_ENABLE_TRADING` in settings.
  - `post()` can call broker POST endpoints, so order agents must add their own strict authority checks before using it.
- `tools/agents/morning_recommendation_report_agent.py`
  - Builds read-only account context, pretrade conflict gates, and paper bracket plans.
  - Explicitly emits `proposal_only_no_order_submission` and blocks KIS order actions without separate approval.
- `tools/agents/kis_real_position_monitor_agent.py`
  - Reads holdings and emits alerts only.
- `tools/agents/kis_stop_loss_watcher_agent.py`
  - Has a protected sell-order skeleton with dry-run default, `KIS_AUTO_STOP_ENABLE_LIVE`, and `KIS_ENABLE_TRADING` checks.

Recent correction:

- `aftermarket_recovery_stop_hit_cluster` is now a hard committee blocker, so weak recent outcome cohorts cannot be re-promoted by the committee gate.

## Required Artifacts

### 1. Account Snapshot Contract

Path: `/tmp/kis_account_trade_capacity_latest.json`

Purpose: private read-only account capacity for sizing. Never mirror to static unless values are masked/aggregated.

Fields:

```json
{
  "run_at": "...",
  "mode": "kis_account_trade_capacity",
  "real_trading": false,
  "authority": "read_only_private_account_capacity_no_orders",
  "status": "ok|disabled|error",
  "account_masked": "****1234-01",
  "cash_available_krw": 1000000,
  "orderable_cash_krw": 950000,
  "total_asset_krw": 3000000,
  "holding_count": 3,
  "open_order_count": 0,
  "warnings": []
}
```

Rules:

- Read from KIS read-only balance/orderable-cash endpoints only.
- Write private artifacts under `/tmp` only unless a separately secured private state path is configured.
- Telegram summaries may show rounded capacity bands, not full account numbers or secrets.

### 2. Order Intent Contract

Path: `/tmp/kis_order_intents_latest.json`

Purpose: deterministic order proposals derived from recommendations, account capacity, holdings, and pretrade guards.

Fields per intent:

```json
{
  "intent_id": "20260713-KR-000500-buy-001",
  "symbol": "000500.KS",
  "code": "000500",
  "side": "buy",
  "order_type": "limit",
  "limit_price": 254500,
  "preferred_price": 252500,
  "quantity": 1,
  "notional_krw": 254500,
  "source_recommendation_run_at": "...",
  "risk_plan": {
    "take_profit": [263500, 271000, 284000],
    "scale_out": [40, 30, 30],
    "stop_loss": 238000,
    "trailing_stop_pct": 3
  },
  "guards": [
    "skip_if_open_at_or_above_target_1",
    "skip_if_gap_up_ge_4pct",
    "skip_if_expected_edge_below_31bps",
    "skip_if_existing_position_or_open_order"
  ],
  "status": "preview_only",
  "authority": "order_intent_preview_no_submission"
}
```

### 3. Execution Receipt Contract

Path: `/tmp/kis_order_execution_receipts_latest.json`

Purpose: append-only private record of any live submission attempt.

Minimum fields:

- `intent_id`
- `confirmation_id`
- `submitted_at`
- `request_body_redacted`
- `kis_response_redacted`
- `result`: `submitted|rejected|blocked|error`
- `broker_order_id` if provided
- `followup_monitoring_plan`

## Sizing Policy

Inputs:

- `orderable_cash_krw`
- existing holdings and open orders
- latest `trade_eligible` recommendations
- target buy price / acceptable upper price
- score and risk bucket
- max position concentration

Defaults:

- Reserve cash buffer: 20% of orderable cash.
- Max new position notional: min(15% of orderable cash, 10% of total assets, 500,000 KRW) until enough forward results exist.
- Max total new orders per morning: 3 by default.
- Rank by score, then reward/risk, then liquidity/price feasibility.
- Skip stocks that are already held or have open orders unless the intent is explicitly a position-management intent.
- Floor quantity to integer shares and skip intents below 1 share.

Example quantity:

```text
usable_cash = orderable_cash_krw * 0.80
per_trade_cap = min(usable_cash * 0.20, total_asset_krw * 0.10, 500000)
quantity = floor(per_trade_cap / limit_price)
```

For high-priced names like Samsung Fire, the design must allow quantity 0 when capacity is insufficient; do not force fractional or cash-exceeding orders.

## Pretrade Gates

Every order intent must pass all gates:

1. `KIS_ENABLE_READONLY=true` and account capacity snapshot fresh.
2. `KIS_ENABLE_TRADING=true` for live submission, but this alone is not enough.
3. `PAPER_TRADER_LIVE_ORDER_MODE=armed` for the specific process.
4. `confirmation_id` generated from the exact intent set and approved by Bayman.
5. Market session and stale quote checks pass.
6. Open price is below target 1 and gap-up is below configured threshold.
7. Existing position/open-order conflict check passes.
8. Recommendation still `trade_eligible=true` after committee and recovery guards.
9. Total notional is within cash, concentration, and daily order caps.
10. Kill switches are not active.

Kill switches:

- `PAPER_TRADER_DISABLE_LIVE_ORDERS=true` blocks all live orders.
- `PAPER_TRADER_DISABLE_BUYS=true` blocks live buys.
- `PAPER_TRADER_DISABLE_SELLS=true` blocks live sells except separately approved protective exits.

## Approval UX

Two-step flow:

1. Preview
   - Agent produces order intents and monitoring plan.
   - No broker POST calls.
2. Confirm
   - Bayman replies with exact `confirmation_id` and scope, e.g. `approve live KIS buy intents CONFIRM-... allow-once`.
   - Executor re-reads recommendations, account capacity, holdings, open orders, and quotes before submitting.

Confirmation must include:

- Intent IDs or `all listed intents`
- Max total notional
- Max number of orders
- Expiry time
- Whether sells/stop orders are included

Do not infer confirmation from casual language like "진행" or "반영".

## Proposed Agents

### `kis_account_capacity_agent.py`

Read-only. Produces private account capacity artifact.

Inputs:

- KIS read-only settings
- account number/product code

Outputs:

- `/tmp/kis_account_trade_capacity_latest.json`
- optional private artifact mirror outside the repo worktree

### `kis_order_intent_agent.py`

No broker order calls. Produces order intents from latest recommendations and account capacity.

Inputs:

- `/tmp/recommendations_latest.json`
- `/tmp/morning_pretrade_guard_policy_latest.json`
- `/tmp/kis_account_trade_capacity_latest.json`
- latest holdings/open orders

Outputs:

- `/tmp/kis_order_intents_latest.json`
- Telegram preview summary

### `kis_order_executor_agent.py`

Live order submitter. Disabled by default.

Inputs:

- order intents
- explicit confirmation id
- fresh account capacity
- fresh quote/open-order check

Execution checks:

- Require `KIS_ENABLE_TRADING=true`.
- Require `PAPER_TRADER_LIVE_ORDER_MODE=armed`.
- Require matching confirmation id.
- Recalculate quantities and reject drift beyond tolerance.
- Submit only limit orders for buys in v1.
- Store redacted receipts.

### `kis_position_monitor_agent.py` extension

Unify existing monitoring:

- Current holdings PnL and alert thresholds.
- Recommendation overlap.
- Stop-loss proximity.
- Take-profit proximity.
- New order receipt follow-up.
- Existing `kis_stop_loss_watcher_agent.py` can remain the protective-sell specialist.

## API/UI Surface

Private endpoints only:

- `GET /api/private/kis/account-capacity`
- `GET /api/private/kis/order-intents`
- `POST /api/private/kis/order-preview`
- `POST /api/private/kis/order-confirm` (live disabled unless all gates pass)
- `GET /api/private/kis/order-receipts`

UI rules:

- Show order intents as preview cards, not as recommendations.
- Red badge for live mode.
- Require typed confirmation for live order submission.
- Display exact notional, quantity, limit price, stop, and expiry.
- Display every skipped candidate with reason.

## Security And Privacy

- Never write secrets or full account numbers to static artifacts.
- Keep account capacity and receipts private.
- Redact request/response bodies in logs.
- Audit every preview, confirmation, submission, block, and kill-switch state.
- Do not expose private artifacts through public static hosting.

## Implementation Phases

### Phase 0: Design and guards

- Add this document.
- Keep current no-order boundary.
- Make `KisClient.post()` callers pass explicit order authority context in future work.

### Phase 1: Read-only capacity

Status: implemented as `tools/agents/kis_account_capacity_agent.py`.

- Produces `/tmp/kis_account_trade_capacity_latest.json` and `/tmp/kis_account_trade_capacity_private_latest.json` by default.
- Reads KIS balance and open-order context only.
- Emits disabled/private artifact when KIS read-only credentials are not enabled.
- No order intent generation yet.

### Phase 2: Preview-only order intents

- Implement `kis_order_intent_agent.py`.
- Generate balance-aware quantities.
- Telegram/UI preview only.
- Store artifacts with `real_trading=false`.

### Phase 3: Paper execution mirror

- Simulate the exact live intent lifecycle in a paper ledger.
- Validate sizing, skipped orders, brackets, monitoring, and notifications for at least several cycles.

### Phase 4: Manual live executor

- Implement live executor behind all gates.
- Limit v1 to buy limit orders only.
- One-shot confirmation id and strict expiry.
- Redacted receipts and post-order monitor.

### Phase 5: Protective exits

- Integrate or refactor `kis_stop_loss_watcher_agent.py` with shared receipts and confirmation rules.
- Consider separately approved protective sells after v1 buys are stable.

## Immediate Next Step

Build Phase 1 only: fresh read-only orderable cash and private account capacity artifact. Do not add live order submission yet.
