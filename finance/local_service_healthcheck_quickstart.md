# Local Service Healthcheck Demo Quickstart

This is a fixture-only prototype for the local service healthcheck mini-kit. It
uses fake TSV inputs and does not inspect real hosts, services, logs, ports, or
backups.

## Run The Demo

```sh
bash finance/local_service_healthcheck_demo.sh \
  finance/fixtures/healthcheck \
  /tmp/local_service_healthcheck_demo.md
```

Optional third argument:

```sh
bash finance/local_service_healthcheck_demo.sh \
  finance/fixtures/healthcheck \
  /tmp/local_service_healthcheck_demo.md \
  finance/fixtures/healthcheck/checks.tsv
```

The generated Markdown report summarizes:

- services needing attention or warning
- repeated log signals
- stale backup paths
- ports that need manual review
- operator next checks

A checked-in sample output is available at:

```text
finance/reports/local_service_healthcheck_demo.md
```

## Fixture Inputs

| File | Purpose |
|---|---|
| `finance/fixtures/healthcheck/checks.tsv` | report section order and fixture file mapping |
| `finance/fixtures/healthcheck/services.tsv` | service status and short detail |
| `finance/fixtures/healthcheck/log_summary.tsv` | recent log severity counts |
| `finance/fixtures/healthcheck/backups.tsv` | backup path freshness |
| `finance/fixtures/healthcheck/ports.tsv` | local/public port review queue |

## Safety Boundary

Keep this prototype read-only and fixture-based until there is a deliberate
decision to test against a real machine. Do not add hostnames, IP addresses,
internal paths, credentials, raw logs, or real service state to public fixtures.

External checks, restarts, firewall edits, DNS/reverse-proxy changes, credential
edits, and deletions require explicit approval.

## Next Useful Improvement

Run the fixture expected-output test before changing report behavior:

```sh
bash finance/test_local_service_healthcheck_demo.sh
```

Only after fixture coverage is stable should real read-only collectors be
considered.
