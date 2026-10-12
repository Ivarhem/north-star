# Paper Trader Guide

## Safety
- Paper research only: no real orders, broker order calls, or exchange credentials.
- Production: `/service/services/paper_trader`; service: `/paper-trader`.
- Inspect instructions/worktree; preserve unrelated work.

## Routing
- Current product: `terminal/`; explicit inputs/policies: `configs/`; contracts: `docs/`.
- RSS/company names: `acquisition`, `news_entities`, `events`, `producer`; independent eligibility: `analysis`, `qualification`, `policy`.
- Publication/time/receipts: `publication`, `service`, `analysis_store`; automatic paper observations: `auto_performance`, `paper_store`. Readonly APIs: `query`, `archive`, `web`; UI: `terminal/assets`.
- Use the corresponding `tests_terminal/test_*.py`, fresh fixture generators and actual renderer tests. Run wider regression only for affected contracts. Deleted `app/`, `tools/agents/`, `static/` are not current entrypoints.
- One Native Goal writes product code. Operator validates a frozen candidate and owns operational access/activation. No model calls are required for name matching or research qualification.

## Gates
- Recommendations require the current independent source/provenance/time/quality/risk/counterevidence/producer-integrity checks plus publication, lifecycle and execution protections. See `docs/m5-input-contracts.md` and `docs/eod-research.md`. Legacy critic/regime/committee labels are not live organizations or LLM checks; do not claim they ran. No external pass boolean or fund signal bypasses the implemented checks.
- Improvement: trace → falsifiable lesson → shadow/observational trial → later metric → promote/reject. Reports and same-run checks are not progress. Behavior must improve safely; control-integrity may prove no-regression.
- Verify domain eligibility, implemented integrity checks and publication outcomes, not only exit codes.
