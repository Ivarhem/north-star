# Project / Organization Improvement-Loop Audit — 2026-07-15

## Verdict
The production pipeline is operational and safety boundaries are intact, but the improvement organization is mostly an observation/reporting loop rather than a closed improvement loop. It generates hypotheses and experiments, yet does not reliably convert evidence into owned, executed, evaluated changes.

## Current state
- Pipeline: 95 steps, status `ok`, no required-step failure; 2 optional timeouts, 8 degraded research notes, 11 intentional skips.
- Recommendations: 10 KR rows; 8 approved/trade-eligible, 2 watch; critic severity 1 high / 7 medium / 2 low.
- Strategy: 120 registry logics, 0 high-confidence active and 0 effective research-active; validation coverage estimate 4.47%.
- Validation: current-recommendation worker processed 1,100 combinations but inserted only 36 new audited rows.
- Funds: 30 admitted league funds, 23 candidates, 0 champions; 21 symbol-consensus rows. Extreme replay returns and high turnover remain validation-flagged.
- Org evaluation: health 58, 0 urgent/action, 7 watch, 6 info.

## Improvement-loop evidence
Observed cycle: 10 hypotheses → 9 specs → 3 plans → 3 results → 3 judgments. Outcome: 0 policy-review proposals, 0 approvals, 0 guardian patches, 0 auto-applies, 0 orchestrator direct actions.

### P0 — Broken closure
1. Evidence Judge says to route proposal reviews to Guardian, but Guardian does not read the judge artifact and runs earlier in the pipeline.
2. Orchestrator `assigned_research_tasks` are descriptive records; no durable task state or proof that an owning director accepted/executed them.
3. Guardian silently drops `manual_review` classifications from summary/action queues.
4. Repeated observations can remain `observe` indefinitely: multiple findings reached 24 repeats; fund post-mortem reached 687 without an efficacy decision.
5. An experiment with `processed_combinations=0` is judged `needs_more_samples`, masking a no-op. Ledger reports 4 repeats and 0 deduped repeats.

### P1 — Quality bottlenecks
1. Recommendation audit currently reports zero audited samples while current validation inserts rows; the audit/repair path is not consuming useful fresh evidence consistently.
2. The 42.9M Cartesian target behind 4.47% coverage creates a permanent warning and weak prioritization signal. Track actionable backlog, maturation eligibility, new rows/run, and ETA instead.
3. Fund replay returns (hundreds to >1,000%) and near-universal positive strategy-role rates are not decision-grade until slippage, liquidity, capacity, turnover, and timestamp realism pass.
4. `recommendation_market_context` and `kis_recommendation_enrichment` hit optional 60-second timeouts.
5. Legacy profit-improvement artifacts are stale since 2026-05-29 and should be retired from current-state interpretation or scheduled explicitly.

## Recommended repair sequence
1. Add a persistent improvement ledger with `proposed → accepted → running → evaluated → applied/rejected` states, owner, artifact links, before/after metric, deadline, and rollback.
2. Run Guardian after Evidence Judge; ingest judge proposals and manual reviews into the ledger/action queue.
3. Make zero-work experiments `no_op/failed`, require measurable deltas, and suppress identical signatures until inputs change.
4. Add observation expiry: repeated observations must prove control efficacy, graduate to a proposal, or close with evidence.
5. Repair recommendation-audit freshness/row lineage, then replace Cartesian coverage with actionable throughput metrics.
6. Revalidate fund replay realism before increasing fund-consensus authority.

## Safety
Keep all improvement application paper/historical, reversible, and approval-gated. Do not change recommendation thresholds, fund authority, strategy promotion, or order behavior as part of the loop repair itself.
