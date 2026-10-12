# North Star Accountability Mode

Status: Complete

## Goal
Turn North Star from quiet evidence monitoring into firm, respectful execution coaching that keeps one high-value action visible until the owner completes, defers, declines, or reaches a bounded follow-up cap.

## Contract
- One active action at a time, normally under 10 minutes.
- Weekday 09:20 KST follow-up, never overnight or on weekends.
- Accept `완료`, `보류 <date>`, `거절`, or `막힘 <reason>` as closure/progress signals.
- Reframe after two unanswered nudges; cap at five per action, then cool down for 14 days and rotate.
- One strong, short DC-like tease may target delay/excuses/wasteful behavior/inaction only. Family, protected identity, appearance, health, trauma, intelligence, personal worth, and threats are forbidden; `톤 낮춰` or `조롱 중단` disables teasing immediately.
- Keep bank/account access and financial decisions with the owner.

## Acceptance
- Status schema has an active accountability action, cadence, response states, reframe point, cap, and cooldown.
- Validator fails closed on an over-cap action or an active action whose track cannot prompt.
- Daily scheduler persists bounded nudge state and cannot return `NO_REPLY` while an action is due; model failure cannot suppress a due nudge.
- Weekly prompt reports completion/accountability evidence rather than manufactured artifacts.
- Existing finance and bridge tests pass; dry-run produces the intended firm action without writes or Telegram delivery.

## Rollback
Restore the prior quiescent status, prompt wording, `NEXT_ACTION.md`, and workspace operation rule. The existing weekday schedule itself is unchanged.

## Evaluation
- PASS: One active two-minute action is tracked with weekday cadence, two-nudge reframe, five-nudge cap, and 14-day cooldown.
- PASS: Done, two bounded dated deferrals, permanent decline, non-sensitive blocked reason, and immediate global opt-out are explicit.
- PASS: Due-state and atomic counter changes are scheduler-owned; a model failure cannot turn a due action into silence.
- PASS: Validator rejects over-cap nudges, excess deferrals, unsafe tone, missing opt-out, and prompt-disabled active tracks.
- PASS: Finance suite and bridge syntax checks pass; bridge tests pass 41/41 including daily, weekend, cap, and cooldown boundaries.
- PASS: Dry-run emitted the intended first nudge while leaving nudge count, scheduled state, and Telegram delivery unchanged.
- PASS: Claude Fable and Hermes reviews completed; opt-out, decline, deferral, sensitive-data, and cap recommendations were incorporated.
- PASS: Owner-approved strong teasing is bounded to one behavior-only sentence with explicit forbidden targets and immediate tone-disable phrases.
