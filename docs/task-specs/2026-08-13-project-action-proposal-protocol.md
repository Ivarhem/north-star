# Project → Action-item proposal protocol

Status: Implemented — Awaiting Owner Observation

## Objective

Make Polestar proposals easier to understand by separating “should this project exist?” from “what should happen next?”. Pilot the protocol only on `sustainable_capability`; defer rollout to `economic_freedom` until the pilot produces a later owner observation.

## Decision and baseline

- Decision: adopt, modify, or reject a two-stage project → action-item approval pipeline.
- Baseline: the healthcheck recommendation combined candidate selection and an interview action in one approval, and the owner could not tell whether Polestar was recommending research or claiming it would execute.
- Primary metric: the next owner response can address exactly one decision stage without needing clarification about execution authority.
- Countermetrics: extra approval friction, project approval treated as action approval, external contact before exact action approval, or premature economic-axis rollout.

## Contract

1. Project proposal shows project, purpose/hypothesis, expected owner value, scope boundary, and `승인 / 변경 / 거절`.
2. Project approval creates no execution authority. It only unlocks one action-item proposal.
3. Action-item proposal shows project, one action, action purpose, done condition, timebox, side effect/authority, and `승인 / 변경 / 거절`.
4. Action approval authorizes only the exact bounded item; external, financial, destructive, scheduled, or deployment effects retain their own explicit scope gate.
5. Keep at most one pending decision and one approved project. Do not generate a second action while one is pending or running.

## Prediction, falsifier, rollback, observation

- Prediction: the next project decision is understandable without explaining the hidden interview step, and a later action proposal is clearly separate.
- Falsifier: the project prompt contains execution approval, the owner again asks what is being approved, or project approval causes contact/build/execution.
- Rollback: restore the former single-action proposal contract and keep all external actions blocked.
- Implementation check: schema validator, focused North Star tests, bridge syntax/tests, and dry formatting.
- Later observation: owner response to this project proposal, then response to the first action-item proposal. Only after both stages are understood may the protocol be considered for the economic-freedom axis.

## Acceptance

- [x] Ledger contains an explicit staged pipeline and capability-only rollout gate.
- [x] Healthcheck is pending as a project proposal, not an interview action.
- [x] Scheduler and interactive receipt render stage-specific choices.
- [x] Validators fail closed on mixed stages, missing gates, premature economic-axis rollout, open legacy fallback, or unfrozen exact execution.
- [x] No external contact, build, deployment, or schedule mutation occurs.

## Implementation evaluation

- Verified: North Star status validator and focused suite pass; bridge syntax and 81 tests pass; dry rendering contains one project decision and no interview/action marker.
- Peer review: three reviewers conditionally accepted the intent but flagged state-machine bypass, duplicate pending state, legacy fallback, free-text approval, and mutable exact scope as the main risks. The implementation now blocks an open legacy action while the pipeline exists, fixes one canonical pending object, treats silence/free text as no execution authority, and requires a frozen scope fingerprint plus owner approval record before exact execution.
- Later observation 1: pass for project-stage readability. The owner responded with a project-level change based on customer evidence and did not treat the prompt as action authority.
- Remaining evidence: the revised project still needs approval, and action-item-stage readability remains unobserved. Economic-axis rollout stays deferred.
