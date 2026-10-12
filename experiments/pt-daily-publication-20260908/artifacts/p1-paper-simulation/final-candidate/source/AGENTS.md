# Paper Trader Guide

## Product requirements first
- Canonical requirements: [PRD v0.1](docs/PRD.md); current responsibilities and evidence: [requirement/module map](docs/PRD.md#module-map).
- Start a task with PRD version, requirement IDs and its acceptance boundary. P0 alignment is complete. Current authorized P1 implements only the synthetic isolated order/fill/portfolio path and S1–S6; P2/P3 and operating cycle activation are excluded. Historical WHOLE/M5 briefs are evidence, not the active task queue.
- Follow explicit owner scope changes; record replaced scope/reason and affected IDs. New ideas go to the next candidate; defects within the authorized requirement stay tied to that ID. Inspect only affected modules/tests unless a concrete dependency requires more.
- Keep criteria and prior evidence. Requirement meaning changes need a dated PRD revision with affected IDs. No repeated approval for ordinary choices within the authorized scope; live trading/new account access requires its own concrete authority.
- Batch execution is not order execution. Price-change observations are not fills, cash/positions or portfolio profit. Separate implementation, local tests, deployment, dated operation observations and investment results.

## Safety
- Paper research only: no real orders, broker order calls, or exchange credentials.
- Production: `/service/services/paper_trader`; service: `/paper-trader`.
- Inspect instructions/worktree; preserve unrelated work.

## Routing
- Current product: `terminal/`; explicit inputs/policies: `configs/`; contracts: `docs/`.
- RSS/company names: `acquisition`, `news_entities`, `events`, `producer`; independent eligibility: `analysis`, `qualification`, `policy`.
- Publication/time/receipts: `publication`, `service`, `analysis_store`; automatic paper observations: `auto_performance`, `paper_store`. Readonly APIs: `query`, `archive`, `web`; UI: `terminal/assets`.
- P1 synthetic paper orders: `paper_simulation` composes commands; `paper_risk` owns capital limits, `paper_execution` simulated fills, `paper_portfolio` pure accounting, `paper_order_store` analysis-side events/outbox. `assets/paper-simulation.js` only renders the published projection. See `docs/paper-simulation.md`; never call this path from daily `cycle` or GET without a separately scoped task.
- Use the corresponding `tests_terminal/test_*.py`, fresh fixture generators and actual renderer tests. Run wider regression only for affected contracts. Deleted `app/`, `tools/agents/`, `static/` are not current entrypoints.
- One Native Goal writes product code. Operator validates a frozen candidate and owns operational access/activation. No model calls are required for name matching or research qualification.

## Gates
- Recommendations require the current independent source/provenance/time/quality/risk/counterevidence/producer-integrity checks plus publication, lifecycle and execution protections. See `docs/m5-input-contracts.md` and `docs/eod-research.md`. Legacy critic/regime/committee labels are not live organizations or LLM checks; do not claim they ran. No external pass boolean or fund signal bypasses the implemented checks.
- Improvement: trace → falsifiable lesson → shadow/observational trial → later metric → promote/reject. Reports and same-run checks are not progress. Behavior must improve safely; control-integrity may prove no-regression.
- Verify domain eligibility, implemented integrity checks and publication outcomes, not only exit codes.
