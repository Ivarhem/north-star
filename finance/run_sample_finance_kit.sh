#!/usr/bin/env sh
set -eu

ROOT="$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)"
SAMPLE="$ROOT/finance/sample_banksalad_export.csv"
OUT_DIR="$ROOT/finance/reports/sample"

mkdir -p "$OUT_DIR"

python3 "$ROOT/finance/analyze_banksalad_export.py" \
  "$SAMPLE" \
  --merchant-rules "$ROOT/finance/merchant_normalization_rules.json" \
  --markdown-output "$OUT_DIR/banksalad_baseline_sample.md"

if command -v curl >/dev/null 2>&1 && curl -fsS http://127.0.0.1:11434/api/tags >/dev/null 2>&1; then
  python3 "$ROOT/finance/cluster_banksalad_merchants.py" \
    "$SAMPLE" \
    --merchant-rules "$ROOT/finance/merchant_normalization_rules.json" \
    --min-count 1 \
    --markdown-output "$OUT_DIR/banksalad_merchant_clusters_sample.md"
else
  printf '%s\n' "Skipped merchant clustering: local Ollama is not reachable at 127.0.0.1:11434."
fi

printf '%s\n' "Sample outputs written under $OUT_DIR"
