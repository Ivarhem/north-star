# Local Service Healthcheck Validation Targets

Use this to pick the first validation conversation without broadcasting or
selling the mini-kit.

## Best First Personas

| Persona | Why they fit | What to avoid |
|---|---|---|
| Indie hacker with one VPS | likely has services, logs, and backup anxiety | pitching a product before hearing pain |
| Homelab operator | understands local-first and read-only checks | over-indexing on hobby features |
| Solo consultant with client scripts | may value a checklist before client work breaks | asking about client data or credentials |
| Small-team maintainer | likely too small for a full monitoring stack | implying managed monitoring |

## Selection Rule

Choose one person who has mentioned running services, scripts, backups, or a
small VPS. Do not start with someone whose main problem is enterprise uptime,
compliance, or incident response.

## Bayman Selection Prompt

Do not send this during a heartbeat. Use it only if Bayman asks for the revenue
fallback or the finance classification remains blocked and a low-pressure next
step is appropriate.

```text
헬스체크 미니킷 수요검증을 딱 1명에게만 해본다면, 최근에 VPS/홈랩/백업/자동화 얘기한 사람이나 채널 하나만 골라줘.
```

## Short No-Send Note

```text
I’m testing a tiny read-only healthcheck idea for local or small-VPS services:
stale backups, noisy logs, exposed ports, and unhealthy services summarized as a
short checklist. No access/credentials needed; I’m only validating the pain.

If you run anything like that, would this be useful enough as a one-time setup
or audit? What would make it trustworthy vs annoying?
```

## Follow-Up Only If They Bite

Ask only two questions first:

1. What is the last service, backup, or log issue you noticed later than you
   wanted?
2. Would a read-only local report have helped, or would you still prefer your
   current setup?

After the conversation, score it in
`finance/local_service_healthcheck_validation_tracker.md`.

## Quick Score Hints

Use these immediately after a reply so the conversation does not drift into
free consulting.

| Reply signal | Next move |
|---|---|
| Names a recent backup/log/port/service problem | Ask whether a read-only report would have helped |
| Says "cool" but gives no concrete problem | Ask for the last issue; score weak if none appears |
| Wants alerts/on-call/compliance | Mark wrong boundary; do not pitch the mini-kit |
| Mentions paying for setup or audit | Ask for rough one-time price anchor, then score |
| Offers to try a sample report later | Record follow-up as pilot candidate |
