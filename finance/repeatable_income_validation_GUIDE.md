# Repeatable Income Validation Guide

## Decision

Recommended learning candidate: **local service healthcheck mini-kit**.

This is not a claim that it has the best revenue ceiling. It is the cheapest
safe way to test whether a narrow operator pain has any paid value. The personal
finance kit remains technically ready but carries higher privacy, trust, and
export-format costs. The OpenClaw pack has no package artifact and conflicts
with the completed migration direction.

Existing alternatives make the hypothesis deliberately narrow. Uptime Kuma is
[free and open source](https://uptimekuma.co/about/), Better Stack offers both a
[free tier and paid plans](https://betterstack.com/pricing), and Netdata keeps
monitoring data local while providing unified access
([official documentation](https://learn.netdata.cloud/docs/welcome-to-netdata)).
The proposed value is therefore not “another uptime monitor”; it is a quick,
read-only setup/audit that turns stale backups, noisy logs, exposed ports, and
unhealthy services into one operator checklist.

Public issue evidence shows the pain can exist but does not establish demand:
an Uptime Kuma user described variable-duration daily backups making heartbeat
timing ambiguous ([issue #3599](https://github.com/louislam/uptime-kuma/issues/3599)),
and another thread describes custom scripts used to expose latest-backup status
([issue #1117](https://github.com/louislam/uptime-kuma/issues/1117)). These are
existence examples only, not prevalence or willingness-to-pay evidence.

## Frozen First Test

- Unit: one qualified solo operator, homelab operator, or small-service
  maintainer with a relevant concern in the last 90 days.
- Channel: one private 1:1, non-sales conversation selected by the owner.
- Cost cap: 0 KRW and 15 minutes.
- Show: fake sample report only.
- Ask: last late-discovered issue; current workaround; read-only fit; preferred
  format; whether any one-time setup/audit price would be reasonable.
- Record: persona class, paraphrased problem, current workaround, five scores,
  and follow-up permission. No name or infrastructure detail.
- Authority: the exact recipient and message require owner approval. A second
  contact, public post, deployment, or paid-pilot offer requires new approval.
- Exact message, questions, record, and stop rule:
  `finance/local_service_healthcheck_first_validation_packet.md`.

## Metrics

Score each 0–2; praise alone scores zero.

1. Concrete problem within 90 days
2. Existing workaround and dissatisfaction
3. Read-only/local fit
4. Urgency
5. Explicit price or paid-pilot signal

## Prediction, Falsifier, and Labels

Prediction: at least one of the first three qualified observations scores 7/10
or higher, and at least one explicitly considers a paid setup/audit.

Falsifier: all three qualified observations score below 4/10, or all describe a
free existing tool as sufficient with no setup/audit pain. Then discard the
candidate without building collectors.

After the approved first observation:

- `adopt`: 7–10 **and** explicit price/paid-pilot consideration. Adopt only the
  hypothesis for further validation, not the product or revenue claim.
- `modify`: 4–6, or 7–10 without payment signal. Revise target/message and ask
  before any additional contact.
- `discard`: 0–3 when the qualified respondent has no concrete pain and their
  current free solution is sufficient.

If a 0–3 response contains a different concrete pain, label `modify`, not
`discard`. Never request or retain credentials, raw logs, hostnames, IPs,
internal URLs, screenshots, or customer data.
