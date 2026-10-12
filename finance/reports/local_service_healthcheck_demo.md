# Local Service Healthcheck Demo

Fixture-only readout. This demo uses fake data and does not inspect real services, logs, ports, hosts, or backups.

## Summary

- Services needing attention: 1
- Service warnings: 1
- Stale backup paths: 1
- Ports needing manual review: 2

## Service Status

| service | status | detail |
|---|---|---|
| control-panel | ok | responding on local health endpoint |
| receipt-watcher | warning | 3 retries in the last hour |
| backup-sync | needs_attention | last successful run is stale |

## Recent Log Signals

| source | severity | count | latest |
|---|---|---|---|
| receipt-watcher | error | 3 | timeout while polling sample inbox |
| backup-sync | error | 1 | no recent snapshot marker found |
| control-panel | info | 12 | health checks passed |

## Backup Freshness

| path | age_hours | status |
|---|---|---|
| /sample/backups/control-panel | 6 | ok |
| /sample/backups/finance-export | 83 | needs_attention |

## Port Review

| port | process | exposure | status |
|---|---|---|---|
| 8080 | control-panel | local | ok |
| 5432 | postgres | local | manual_review |
| 2222 | sshd | public | manual_review |

## Operator Next Checks

- Confirm why `backup-sync` is stale before counting backup coverage as healthy.
- Review `receipt-watcher` retry noise if it repeats in the next run.
- Treat public SSH exposure as manual review, not automatically bad.
