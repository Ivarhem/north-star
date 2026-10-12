# Small Revenue / Automation Ideas

Working list for low-maintenance opportunities that fit Bayman's existing technical/operator leverage. Keep ideas small until one has clear demand.

## Filters

Prefer ideas that are:

- useful to Bayman even if they never sell
- automatable or templatized
- low support burden
- privacy/security conscious
- testable with a one-week prototype

Avoid ideas that require heavy sales, ongoing manual service delivery, or regulatory complexity.

## Candidate ideas

### 1. Personal finance export analyzer kit

Turn the BankSalad baseline workflow into a reusable local-first template/script bundle for Korean personal finance exports.

- Asset: `finance/analyze_banksalad_export.py`
- Prototype plan: `finance/personal_finance_analyzer_kit_plan.md`
- Readiness gate: `finance/analyzer_kit_public_readiness.md`
- Value: private local cashflow visibility without uploading raw finance data
- First test: use Bayman's own export, then generalize column mappings
- Monetization shape: free script + paid setup/consulting/template pack later
- Maintenance risk: medium, because export formats vary
- Status 2026-05-26: technically viable with fake-data demo and public manifest verified. Hold product polish until Bayman's private subscription/debt review is cleaner enough to serve as a credible workflow proof.

### 2. OpenClaw household/operator automation pack

Document and package repeatable automations Bayman actually uses: reminders, finance checks, service health checks, Telegram/Signal routing, local dashboards.

- Asset: existing OpenClaw workspace patterns
- Value: practical AI operator setup for power users
- First test: write one polished case study/checklist
- Monetization shape: guide, template repo, or implementation service
- Maintenance risk: low-medium
- Status 2026-05-26: keep as a second candidate. It is lower support than export parsing, but should wait until one concrete repeatable case study exists.

### 3. Local service healthcheck mini-kit

A tiny toolkit/checklist for self-hosted Mac/Linux services: status, logs, backups, exposed ports, reverse proxy sanity.

- Asset: existing troubleshooting habits and host knowledge
- Prototype plan: `finance/local_service_healthcheck_mini_kit_plan.md`
- Value: reduce downtime and hidden security risk
- First test: adapt OpenClaw/Ubuntu host checks into a generic script
- Monetization shape: open-source credibility + paid hardening session
- Maintenance risk: low
- Status 2026-05-26: good low-maintenance fallback if finance review stalls, especially because it can be tested without sensitive financial data. Keep any first prototype fixture-based and read-only.
- Next validation note: `finance/local_service_healthcheck_next_validation.md`

## Next selection rule

After money-flow baseline exists, pick one idea only if it either:

1. solves a real Bayman pain this month, or
2. can be tested publicly with under 4 hours of work.

Current selection: keep the finance analyzer kit as the leading candidate, but do not spend more packaging cycles until the private May review has confirmed subscriptions, fixed obligations, and leakage candidates. If that remains blocked, the local service healthcheck mini-kit is the next best low-risk prototype.
