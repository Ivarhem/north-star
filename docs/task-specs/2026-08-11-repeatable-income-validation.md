# Task Spec: Repeatable-income validation

Date: 2026-08-11
Status: Ready for owner approval

## Goal

Select one low-labor recurring-income hypothesis, freeze a cheap reversible
validation contract, then run one owner-approved real observation before
2026-09-10 and label the hypothesis adopt, modify, or discard from evidence.

## Context

- The finance-analyzer and healthcheck fake-data tests pass; the OpenClaw pack
  has no package artifact beyond its idea note.
- Readiness is not demand. The first test must learn about pain and payment,
  not reward the most-polished prototype.
- Free self-hosted monitoring already exists, while commercial monitoring has
  free and paid tiers. The offer must therefore test setup/audit value rather
  than generic uptime monitoring.

## Constraints

- Preserve: one active candidate, read-only/local boundary, owner decision.
- Avoid: builds, publishing, cold outreach, credentials, logs, host details,
  private URLs, and claiming recurring revenue before evidence.
- Assumption: the cheapest credible first sample is one qualified operator who
  had a service, log, port, or backup concern in the last 90 days.

## Acceptance Criteria

- [x] One recommended candidate, channel, metric, prediction, and falsifier are
  recorded before outreach.
- [x] Local artifacts and tests supporting the choice are directly inspected.
- [x] Claude, Agy, and Hermes independently review the non-secret proposal.
- [x] No external contact or product build occurs during preparation.
- [x] Exact consent message, questions, anonymous record, and stop rule are
  frozen before approval.
- [ ] Owner approves the exact recipient class, message, questions, and
  anonymized recording rule.
- [ ] One real response is scored and produces an evidence-backed adopt,
  modify, or discard label.

## Plan

- Recommend the healthcheck hypothesis as the cheapest learning experiment.
- Ask for one-tap owner approval; then contact exactly one qualified person.
- Score immediately and stop. Any second contact or paid pilot needs approval.

## Verification

- `bash finance/test_local_service_healthcheck_demo.sh`
- `bash finance/test_banksalad_analyzer.sh`
- `bash finance/run_sample_finance_kit.sh`
- `python3 finance/validate_north_star_status.py`

## Rollback

Revert this spec, the guide, and the recommendation fields in
`finance/north_star_status.json`. No external state exists to undo before owner
approval.

## Evaluation

- Changed: precommit packet prepared; owner-facing choice reduced to approval.
- Verified: local tests passed on 2026-08-11; peer review completed.
- Acceptance: preparation passes; real validation remains approval-gated.
- Remaining risk: readiness bias and a nonrepresentative first respondent.
