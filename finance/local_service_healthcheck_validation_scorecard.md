# Local Service Healthcheck Validation Scorecard

Use this after each validation conversation for the local service healthcheck
mini-kit. Score evidence, not enthusiasm.

## Response Log

| Field | Notes |
|---|---|
| Date | |
| Persona | solo operator / indie hacker / small-team maintainer |
| Runs services? | yes / no / unclear |
| Current monitoring habit | |
| Strongest pain paraphrase | |
| Preferred format | one-time audit / reusable script / recurring check / unclear |
| Price signal | |
| Follow-up allowed? | yes / no |

## Scoring

| Signal | 0 | 1 | 2 |
|---|---|---|---|
| Real operational pain | vague curiosity | mild annoyance | recurring cost, stress, or outage risk |
| Existing workaround | none | occasional manual checks | brittle scripts or paid tool they dislike |
| Trust/read-only fit | uncomfortable | cautious but open | explicitly prefers read-only |
| Payment signal | no | maybe/free-only | named price or clear budget |
| Urgency | someday | next few months | wants this now or after next incident |

Total score: `/10`

## First-Observation Decision Rule

- 0-3 with no concrete pain and a sufficient free solution: discard candidate.
- 0-3 with a different concrete pain: modify target or message.
- 4-6: modify target or message; request approval before another interview.
- 7-10 with explicit paid setup/audit consideration: adopt the hypothesis for
  more validation only; request approval before another interview or pilot.
- 7-10 without explicit payment signal: modify target or message.

## Calibration Examples

| Response pattern | Likely score | Why |
|---|---:|---|
| "Cool idea, I would star it if it were open source." | 1-2 | interest without pain, budget, or urgency |
| "I run a VPS and check logs manually sometimes, but I would use a free script." | 3-4 | real environment, weak payment signal |
| "Backups have failed twice; I use a brittle cron email and would pay for setup." | 7-8 | concrete pain, workaround, and payment signal |
| "We need 24/7 alerts and someone on call." | 0-2 | wrong product boundary; this is managed monitoring |

## Notes

Do not count praise as payment signal. A useful response includes either a
specific operational failure, an existing workaround, a price anchor, or a clear
request to try the sample report against their environment later.

Do not collect names, handles, employers, hostnames, IPs, logs, screenshots,
credentials, customer names, or private infrastructure details for scoring.
Paraphrase the pain and boundary only; do not retain a raw transcript.
