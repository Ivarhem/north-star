# Profitability Review (2026-06-01)

Scope: paper/historical research only. Do not place real orders or relax trade gates from this review.

## Current Readout

- Runtime and writer boundaries are healthy: smoke/integrity show no writer contract problems.
- The remaining blocker is profitability quality, not orchestration: latest recommendation audit is degraded.
- Best audited logic: range_grid_t06_s05_m40_q55.
- Best audited metrics: average excess return -1.91%, expected excess value -7.02%, p25 excess -6.66%.
- Candidate funnel profitability snapshot currently reports positive_candidate_logic_count = 0 and negative_ev_logic_count = 10.

## Decision

Do not promote active/repair-active strategies and do not lower gates while expected value, left-tail, and period-stability flags remain negative. Fund consensus may rank and prioritize review candidates, but it must not bypass audit buy-zone authority gates.

## Highest-Leverage Improvements

1. Exit and entry quarantine: retest stop/timeout rules and isolate symbol-period cohorts that dominate p10/p25 losses.
2. Expected-value gate: block buy-zone authority for logic/context pairs with negative EV until adjusted exits or context routing turns EV positive.
3. Positive cohort generation: generate validation targets from positive cohorts first, then validate across active-universe symbols before routing to recommendations.
4. Regime split routing: grant authority only to market/regime/score buckets with positive period evidence.
5. Market-cap bucket tracking: keep observing large/mid/small/micro outcome buckets for several days before adding filters.

## Changes Applied

- recommendation_agent.py: removed the fund-consensus exception from audit buy-zone authority blocking. Fund consensus can support review priority, but cannot restore buy authority when audit EV/tail/period gates block it.
- candidate_funnel_agent.py: added profitability_snapshot so each funnel run records best audit profitability, positive/negative EV logic counts, and the top improvement levers.

## Next Safe Experiment

Run a bounded paper-only retest focused on the top two failure modes: adjusted exit policy versus current exit policy, and context/regime split versus pooled signals. Accept only variants that improve average excess, expected EV, and p25/p10 tail metrics without increasing concentration.
## Validation Wording Clarification

The current validation-needed label means fund new/recent-buy candidates are visible for tracking, but the fund style x strategy x symbol combination is still under paper validation. It is not a buy signal and should not be read as a normal approved recommendation. Current checks separate three blockers: insufficient symbol samples, missing positive symbol edge, and audit EV/tail/period gate blocks.
