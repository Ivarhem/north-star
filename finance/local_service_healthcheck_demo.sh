#!/usr/bin/env bash
set -euo pipefail

fixture_dir="${1:-finance/fixtures/healthcheck}"
report_path="${2:-finance/reports/local_service_healthcheck_demo.md}"
checks_file="${3:-$fixture_dir/checks.tsv}"

if [[ ! -d "$fixture_dir" ]]; then
  echo "fixture directory not found: $fixture_dir" >&2
  exit 1
fi

mkdir -p "$(dirname "$report_path")"

emit_table() {
  local title="$1"
  local file="$2"

  printf '\n## %s\n\n' "$title"
  if [[ ! -f "$file" ]]; then
    printf 'missing fixture: `%s`\n' "$file"
    return
  fi

  awk -F '\t' '
    NR == 1 {
      printf "|";
      for (i = 1; i <= NF; i++) printf " %s |", $i;
      printf "\n|";
      for (i = 1; i <= NF; i++) printf "---|";
      printf "\n";
      next;
    }
    {
      printf "|";
      for (i = 1; i <= NF; i++) printf " %s |", $i;
      printf "\n";
    }
  ' "$file"
}

emit_configured_tables() {
  local config_file="$1"

  if [[ ! -f "$config_file" ]]; then
    echo "checks file not found: $config_file" >&2
    exit 1
  fi

  while IFS=$'\t' read -r title file_name; do
    [[ "$title" == "title" && "$file_name" == "file" ]] && continue
    [[ -z "$title" || -z "$file_name" ]] && continue
    emit_table "$title" "$fixture_dir/$file_name"
  done < "$config_file"
}

count_status() {
  local file="$1"
  local column_name="$2"
  local target="$3"

  awk -F '\t' -v column_name="$column_name" -v target="$target" '
    NR == 1 {
      for (i = 1; i <= NF; i++) {
        if ($i == column_name) column = i;
      }
      next;
    }
    column && $column == target { count++ }
    END { print count + 0 }
  ' "$file"
}

{
  printf '# Local Service Healthcheck Demo\n\n'
  printf 'Fixture-only readout. This demo uses fake data and does not inspect real services, logs, ports, hosts, or backups.\n'

  service_attention="$(count_status "$fixture_dir/services.tsv" status needs_attention)"
  service_warnings="$(count_status "$fixture_dir/services.tsv" status warning)"
  stale_backups="$(count_status "$fixture_dir/backups.tsv" status needs_attention)"
  manual_ports="$(count_status "$fixture_dir/ports.tsv" status manual_review)"

  printf '\n## Summary\n\n'
  printf -- '- Services needing attention: %s\n' "$service_attention"
  printf -- '- Service warnings: %s\n' "$service_warnings"
  printf -- '- Stale backup paths: %s\n' "$stale_backups"
  printf -- '- Ports needing manual review: %s\n' "$manual_ports"

  emit_configured_tables "$checks_file"

  printf '\n## Operator Next Checks\n\n'
  printf -- '- Confirm why `backup-sync` is stale before counting backup coverage as healthy.\n'
  printf -- '- Review `receipt-watcher` retry noise if it repeats in the next run.\n'
  printf -- '- Treat public SSH exposure as manual review, not automatically bad.\n'
} > "$report_path"

printf 'wrote %s\n' "$report_path"
