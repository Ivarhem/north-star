# Task Spec: Polestar dual-purpose protocol

Date: 2026-08-12
Status: Implemented — Awaiting Scheduled Observation

## Goal

Separate Polestar's two owner-purpose axes from its evidence/improvement execution modes.

## Decision

- `economic_freedom` is the terminal axis: reduce labor-income dependence and expand verified economic choice.
- `sustainable_capability` is the enabling axis until that destination: preserve earning continuity and improve applied work and personal capacity.
- `current_state` and `improvement` remain execution modes inside either purpose axis, not owner-purpose axes.
- Evaluate both purposes, select at most one action, and never force alternation. Tie-break to economic freedom; capability may lead only under the evidenced 30-day prerequisite contract.

## Acceptance

- [x] Durable guide, working state, status ledger, validator, and tests encode exactly two purpose axes.
- [x] Current objectives and accountability actions identify one valid purpose axis.
- [x] Daily and weekly scheduled prompts compare both purposes before selecting an execution mode.
- [x] Bridge nudge/proposal validation fails closed on a missing or invalid purpose axis.
- [x] Existing finance approval gate, privacy rules, one-action cap, cooldown, and external-action authority remain unchanged.

## Prediction, falsifier, rollback, later observation

- Prediction: future Polestar proposals state whether they advance economic freedom or preserve/improve sustainable capability, while retaining one bounded action.
- Falsifier: purpose and execution mode are conflated, capability work becomes generic self-improvement, finance gates weaken, or multiple actions open.
- Rollback: restore the changed local documents, ledger, validator, scheduled prompt, and bridge formatter from the pre-change copies.
- Later observation: inspect the next daily proposal and weekly review for correct dual-purpose routing; adopt, modify, or reject after that separate scheduled run.

## Implementation evaluation

- Changed: Polestar purpose contract, ledger, validator, durable/current docs, scheduled mirrors/prompts, nudge formatter, and tests.
- Verified: North Star validator and finance suite pass; bridge syntax and canonical 78-test suite pass; all four historical/current accountability actions have a valid purpose axis.
- Peer review response: default ties to economic freedom; capability now requires an evidenced 30-day prerequisite bottleneck, bounded action, later observation, and overload/time/displacement countermetrics. Generic learning, vague wellness, and productivity tinkering are excluded.
- Remaining evidence: the next daily and weekly scheduled outputs have not yet occurred under this contract.
