# Paper Trader Guide

## Product requirements first
- Canonical requirements: [PRD v0.1](docs/PRD.md); current responsibilities and evidence: [requirement/module map](docs/PRD.md#module-map).
- Start a task with PRD version, requirement IDs and its acceptance boundary. P0/P1 rounding-01 evidence is preserved. Current authorized CR-010 (PT-002/003/007/010) adds the separate research-close-low20-2r-v1 scenario and immutable display record, while preserving recommendation selection, risk, source/calendar/TTL,429, paper/order/accounting and readonly/auth. Selection and orders must never consume research_price_plan. See docs/research-price-plan.md. Required recommendation/price/date/target/stop/evidence/market-context functions are intermediate verification tools for the final investment objective; deletion/hiding/semantic changes are regressions requiring impact and replacement explanation first. Existing P2-A composes finite synthetic isolated plans, first input binding, durable command reconciliation and readonly status. P2-B/P3 and operating cycle activation are excluded. Historical WHOLE/M5 briefs are evidence, not the active task queue.
- Current CR-011 / 2026-09-14 retains recommendation status/results even when empty, makes recommendation links primary, and improves shared terminal presentation. Explicit owner scope supersedes empty-recommendation omission, article-first CTA and frozen common CSS. Preserve price/plan/qualification/publication/backend/config boundaries. See docs/task-specs/2026-09-14-recommendation-visibility.md and README. Chrome and production are operator-only.
- Preserved binding-01 freezes future observation boundaries at first plan storage: trading day strictly after basis day AND session close strictly after generated_at. Never retrofit bound historical plans or implement an evaluator under this fix. See docs/research-price-plan.md.
- Follow explicit owner scope changes; record replaced scope/reason and affected IDs. New ideas go to the next candidate; defects within the authorized requirement stay tied to that ID. Inspect only affected modules/tests unless a concrete dependency requires more.
- Keep criteria and prior evidence. Requirement meaning changes need a dated PRD revision with affected IDs. No repeated approval for ordinary choices within the authorized scope; live trading/new account access requires its own concrete authority.
- Batch execution is not order execution. Price-change observations are not fills, cash/positions or portfolio profit. Separate implementation, local tests, deployment, dated operation observations and investment results.

## Current CR-012 / 2026-09-15
- GOAL_BRIEF.md authorizes explicit quote-only KIS daily ingestion. See docs/kis-quotes.md. Native uses synthetic transport only; operator alone handles actual credentials/API/production. Keep CR011 and existing qualification/source/time/TTL/429/paper/order/auth contracts. No automatic provider rotation.
- Route: kis_transport owns exact quote GET/token POST capabilities; kis_prices owns provider/date/ownership normalization; price_observations separates calendar completion from provider timestamp. acquisition selects explicitly; qualification replays KIS normalization. Unknown corporate action comparability keeps research levels unavailable. No order/account endpoints.
- Current compat-01 adds kis_credentials for bounded private-file reads and quote-key filtering. legacy_readonly reuses the existing cache without writes/locks/token POST; managed is separate opt-in. Preserve exact request snapshot before collection and evaluate freshness separately. See docs/task-specs/2026-09-15-kis-compat.md.
- Run tests_terminal/test_kis_compat.py, test_kis_prices.py and test_kis_transport.py. Unchanged UI can reuse prior renderer evidence; when UI changes, fresh build_kis_fixture then test_kis_ui.mjs. Existing price/plan/provider-throttle regressions cover shared boundaries. No unrelated whole-project audit.

## Safety
- Paper research only: no real orders, broker order calls, or exchange credentials.
- Production: `/service/services/paper_trader`; service: `/paper-trader`.
- Inspect instructions/worktree; preserve unrelated work.

## Routing
- Current product: `terminal/`; explicit inputs/policies: `configs/`; contracts: `docs/`.
- RSS/company names: `acquisition`, `news_entities`, `events`, `producer`; independent eligibility: `analysis`, `qualification`, `policy`.
- Publication/time/receipts: `publication`, `service`, `analysis_store`; automatic paper observations: `auto_performance`, `paper_store`. Readonly APIs: `query`, `archive`, `web`; UI: `terminal/assets`.
- P1 synthetic paper orders: `paper_simulation` composes commands; `paper_risk` owns capital limits, `paper_execution` simulated fills, `paper_portfolio` pure accounting, `paper_order_store` analysis-side events/outbox. `assets/paper-simulation.js` only renders the published projection. See `docs/paper-simulation.md`; never call this path from daily `cycle` or GET without a separately scoped task.
- P2-A repeat plans: `paper_plan` is the finite contract, `paper_run_store` owns plan/evaluation ownership and first slot bindings, `paper_runner` invokes P1 outside parent write transactions and reconciles the exact stored event. The stable evaluation lock is never unlinked. `assets/paper-repeat.js` renders only the published summary. See `docs/paper-repeat.md`; `paper-repeat --isolated` is explicit synthetic invocation, not a scheduler. Preserve P1 limits and its rounding-01 price/fee contract.
- Use the corresponding `tests_terminal/test_*.py`, fresh fixture generators and actual renderer tests. Run wider regression only for affected contracts. Deleted `app/`, `tools/agents/`, `static/` are not current entrypoints.
- One Native Goal writes product code. Operator validates a frozen candidate and owns operational access/activation. No model calls are required for name matching or research qualification.

## Gates
- Recommendations require the current independent source/provenance/time/quality/risk/counterevidence/producer-integrity checks plus publication, lifecycle and execution protections. See `docs/m5-input-contracts.md` and `docs/eod-research.md`. Legacy critic/regime/committee labels are not live organizations or LLM checks; do not claim they ran. No external pass boolean or fund signal bypasses the implemented checks.
- Improvement: trace → falsifiable lesson → shadow/observational trial → later metric → promote/reject. Reports and same-run checks are not progress. Behavior must improve safely; control-integrity may prove no-regression.
- Verify domain eligibility, implemented integrity checks and publication outcomes, not only exit codes.
