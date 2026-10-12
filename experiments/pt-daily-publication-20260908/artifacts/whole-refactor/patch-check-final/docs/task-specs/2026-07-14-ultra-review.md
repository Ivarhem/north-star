# Paper Trader Ultra Review

Status: Complete

## Goal
Remove live-order authority from the paper-only project and fix the highest-confidence reliability regressions without touching existing uncommitted work.

## Scope
- Disable and quarantine the live KIS stop-loss watcher; never inspect, cancel, or place orders.
- Block broker order POST calls in the shared KIS client.
- Store the KIS token cache atomically with mode `0600`.
- Treat validation-worker lock contention as a normal skip, not a failure.
- Prevent known independently-owned morning/Ray artifacts from causing KIS writer-audit false failures.
- Preserve existing edits in `scripts/check_monitor_ui_contract.py` and `tools/agents/kis_recommendation_enrichment_agent.py`.

## Acceptance
- KIS client order POST raises before token/network access.
- Watcher runner contains no `--live` or trading-enable setting.
- Token cache test proves mode `0600` and valid JSON.
- Lock contention uses a distinct return code and does not increment failures.
- Runtime-writer audit ignores only the named independently-owned artifacts while still rejecting an unknown write.
- Targeted tests and pipeline smoke check pass.

## Safety / Rollback
- No broker/order endpoints, account mutations, service deployment, or existing-order changes.
- The live watcher service is stopped and disabled with user approval.
- Roll back code with the resulting patch; re-enabling real trading is not an authorized rollback.

## Evaluation
- PASS at review time: the live-capable watcher was quarantined; the later service remains proposal-only with trading/live flags false.
- PASS: shared KIS client rejects broker POST before token or network access.
- PASS: existing token cache and future atomic writes use mode `0600`.
- PASS: validation lock contention has a distinct `skipped_lock` path that exits zero without changing failure counters.
- PASS: known morning/Ray concurrent artifacts are ignored while an unknown write remains blocking.
- PASS: 4 targeted tests, Python compile, shell syntax, diff checks, and production pipeline smoke (`status=ok`) passed.
- Deferred: replay lookahead/point-in-time leakage, misleading `trade_eligible`, and broader runtime-writer attribution need separate behavior-changing work.

## Live Execution Extension
- User clarified option 2 on 2026-07-14: fixed-watchlist protective sells are automatic; buys require explicit Telegram approval.
- The paper-only watcher creates atomic five-minute protective-sell proposals and never submits orders.
- The isolated gateway rechecks expiry, holding, quantity, stop and price drift, then submits one protective limit sell with no retry.
- Buys use two exact Telegram steps, block held/open-order symbols, enforce price freshness and a notional cap, and submit one limit order with no retry.
- Synthetic proposals are permanently non-executable; no real order is used for verification.
