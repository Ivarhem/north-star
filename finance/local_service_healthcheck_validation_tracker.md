# Local Service Healthcheck Validation Tracker

Use this to decide whether the mini-kit has enough real demand to justify
building a read-only local collector.

## Gate

Do not build real collectors until at least one conversation scores `7/10` or
higher and includes either a price anchor, a concrete outage/security story, or
permission for a follow-up pilot.

## Summary

| Metric | Current |
|---|---:|
| Conversations logged | 0 |
| Highest score | 0/10 |
| Strong pilot candidates | 0 |
| Build collector? | no |

## Conversation Log

| Date | Persona | Score | Strongest signal | Follow-up | Decision |
|---|---|---:|---|---|---|
| | | | | | |

## Evidence To Capture

- A specific service-operation problem they have had in the last 90 days
- What they currently do instead, including any manual checklist or paid tool
- Whether read-only local review feels safer than giving a vendor access
- A concrete price anchor or budget range
- Whether they would review the fake sample report or try a manual pilot

## Anti-Signals

- They only want a free repository to clone.
- They describe enterprise monitoring, compliance, or incident response needs.
- They cannot name a recent stale backup, noisy log, exposed port, or service
  health problem.
- They would need remote access, credentials, or private screenshots before
  finding the idea useful.

## Decision Notes

If the first three scored conversations are all below `4/10`, park the
mini-kit and return focus to the finance analyzer and May money-flow review.
