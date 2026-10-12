# Operator rollback

Backup: `/home/clawd/token-recovery-20260928`, mode 700; includes original unit, original drop-ins and private pre-change token cache. Do not print or export token contents.

When no cycle is active, remove only `/etc/systemd/system/paper-trader-terminal-cycle.service.d/95-token-preflight.conf`, run `sudo systemctl daemon-reload`, and verify the remaining effective unit matches the preserved baseline. The helper may remain inert for audit or be removed separately. Do not restore unrelated old release drop-ins.

Do not restore an expired token cache: removing the preflight restores the old refresh dependency, not authentication validity. Do not rewind analysis/read databases or publication receipts. Existing daily timer and quote consumer remain unchanged by this recovery.

Predeployment checks: 7 dedicated tests passed, including synthetic expired-token refresh, zero-network valid-cache reuse, failed-response preservation, disabled configuration, unsafe file rejection, and lock contention. Existing KIS compatibility/transport suite: 18 tests passed. Deployment preflight reused the valid token with 82243 seconds remaining, token POST count 0. systemd unit verification passed.
