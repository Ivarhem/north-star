#!/usr/bin/env bash
set -euo pipefail

fixture_dir="${1:-finance/fixtures/healthcheck}"
report_path="$(mktemp "${TMPDIR:-/tmp}/local_service_healthcheck_demo.XXXXXX.md")"
trap 'rm -f "$report_path"' EXIT

bash finance/local_service_healthcheck_demo.sh "$fixture_dir" "$report_path" >/dev/null

assert_contains() {
  local expected="$1"

  if ! grep -Fq -- "$expected" "$report_path"; then
    echo "missing expected report text: $expected" >&2
    echo "report path: $report_path" >&2
    exit 1
  fi
}

assert_contains '# Local Service Healthcheck Demo'
assert_contains '- Services needing attention: 1'
assert_contains '- Service warnings: 1'
assert_contains '- Stale backup paths: 1'
assert_contains '- Ports needing manual review: 2'
assert_contains '## Service Status'
assert_contains '| backup-sync | needs_attention | last successful run is stale |'
assert_contains '## Recent Log Signals'
assert_contains '| receipt-watcher | error | 3 | timeout while polling sample inbox |'
assert_contains '## Backup Freshness'
assert_contains '| /sample/backups/finance-export | 83 | needs_attention |'
assert_contains '## Port Review'
assert_contains '| 2222 | sshd | public | manual_review |'
assert_contains '## Operator Next Checks'

echo "local service healthcheck demo test passed"
