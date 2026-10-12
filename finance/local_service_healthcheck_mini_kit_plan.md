# Local Service Healthcheck Mini-Kit Plan

Purpose: keep a low-maintenance revenue/automation candidate ready while the
private finance review waits on subscription decisions.

## Positioning

A small, local-first checklist/script bundle for people running Mac or Linux
services at home or on a small VPS. The promise is practical uptime and security
visibility without a managed-service commitment.

## One-Week Prototype

Build only a fake/safe demo first:

1. Inventory checks: OS, disk, uptime, listening ports, process status.
2. Service checks: configurable commands such as `systemctl status`, `launchctl
   list`, or HTTP health endpoints.
3. Log checks: recent error count and most recent failure snippets, with secret
   redaction.
4. Backup checks: timestamp/age of configured backup paths.
5. Output: one Markdown report with `ok`, `warning`, `needs attention`, and
   `manual review` sections.

## Public-Safe Boundaries

- Use fake service names and sample logs in public demos.
- Do not include personal hostnames, IPs, internal routes, logs, or credentials.
- Do not change firewall, SSH, reverse proxy, DNS, or service state in the first
  prototype.
- Treat restarts, public exposure changes, credential edits, and deletion as
  explicit-approval actions.

## First Useful Artifact

Create a repo-local sample report and script skeleton that can run against a
temporary fixture directory. A useful first demo should answer:

- Which services appear down?
- Which logs show recent repeated failures?
- Which backup path is stale?
- Which ports are exposed according to local inspection?
- What should the operator check next?

Current demo:

- Script: `finance/local_service_healthcheck_demo.sh`
- Fixtures: `finance/fixtures/healthcheck/`
- Quickstart: `finance/local_service_healthcheck_quickstart.md`
- Case study: `finance/local_service_healthcheck_case_study.md`
- Validation script: `finance/local_service_healthcheck_validation_script.md`
- Validation scorecard: `finance/local_service_healthcheck_validation_scorecard.md`
- Validation tracker: `finance/local_service_healthcheck_validation_tracker.md`
- Validation targets: `finance/local_service_healthcheck_validation_targets.md`
- Pilot packet: `finance/local_service_healthcheck_pilot_packet.md`
- Sample output: `finance/reports/local_service_healthcheck_demo.md`
- Fixture check mapping: `finance/fixtures/healthcheck/checks.tsv`
- Behavior: fixture-only Markdown report generation; no real host/service/log
  inspection
- Verification 2026-05-26: shell syntax check passed; missing-fixture failure
  path returned the expected error; fixture run generated a Markdown report in
  `/tmp/local_service_healthcheck_demo.md`
- Update 2026-05-26: demo report now includes computed summary counts for
  services needing attention, warnings, stale backup paths, and manual-review
  ports. Focused private-marker scan passed for fixtures, script, and generated
  report.
- Update 2026-05-26: demo accepts a fixture check mapping file so section order
  and fake data sources are configurable before any real collectors exist.
- Update 2026-05-26: expected-output smoke test and checked-in sample report
  added for easier review without touching real machines.
- Update 2026-05-26: public-safe case study added to clarify buyer pain,
  offer shape, product boundary, and the next validation question.
- Update 2026-05-26: validation script added so demand can be tested with
  technical solo operators before real collectors or external access exist.
- Update 2026-05-26: validation scorecard added to separate real willingness
  to pay from polite interest.
- Update 2026-05-26: pilot packet added to tie the fake demo, sample report,
  case study, validation script, and scorecard into one review flow.
- Update 2026-05-26: validation tracker added so build/no-build decisions can
  be based on scored conversations instead of vague interest.
- Update 2026-05-26: validation targets note added to make the first
  no-send conversation easy to choose and keep the ask small.

## Validation Gate

Before considering this a monetization candidate:

- sample fixture run passes without network access
- report contains no private machine data
- checks are read-only by default
- setup can be explained in under ten minutes
- there is one polished case study or checklist page

## Selection Rule

Do not start this prototype ahead of the May finance review unless the
subscription decision block persists and there is spare heartbeat capacity. If
started, keep it capped to a read-only fixture-based demo before touching real
hosts.
