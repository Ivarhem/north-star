#!/usr/bin/env sh
set -eu

ROOT="$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)"
EXPORT="${1:-$ROOT/finance/exports/banksalad_2025-05-14_2026-05-14.xlsx}"
OUT_DIR="$ROOT/finance/reports"

if [ ! -f "$EXPORT" ]; then
  printf '%s\n' "BankSalad export not found: $EXPORT" >&2
  exit 1
fi

mkdir -p "$OUT_DIR"

python3 "$ROOT/finance/analyze_banksalad_export.py" \
  "$EXPORT" \
  --merchant-rules "$ROOT/finance/merchant_normalization_rules.json" \
  --markdown-output "$OUT_DIR/banksalad_baseline_2025-05-14_2026-05-14.md"

if command -v curl >/dev/null 2>&1 && curl -fsS http://127.0.0.1:11434/api/tags >/dev/null 2>&1; then
  python3 "$ROOT/finance/cluster_banksalad_merchants.py" \
    "$EXPORT" \
    --merchant-rules "$ROOT/finance/merchant_normalization_rules.json" \
    --markdown-output "$OUT_DIR/banksalad_merchant_clusters_2025-05-14_2026-05-14.md"
else
  printf '%s\n' "Skipped merchant clustering: local Ollama is not reachable at 127.0.0.1:11434."
fi

printf '%s\n' "Aggregate-only reports refreshed under $OUT_DIR"
