# Public Quickstart

Run the local-first finance analyzer kit with fake sample data. This quickstart does not require real financial transactions, and the core analyzer does not upload data.

## What this kit does

- reads a local CSV/XLSX finance export
- prints aggregate monthly cashflow summaries
- lists top categories and merchant descriptions
- flags possible recurring charges
- optionally groups similar merchant names

The core analyzer reads files from your machine and writes aggregate reports where you tell it to write them. It does not upload data, call external APIs, or give investment advice.

Optional merchant clustering can send aggregate merchant names to a local Ollama server at `127.0.0.1:11434` if you run the clustering flow. Keep clustering disabled if you do not want any merchant text sent to a local model service.

## Requirements

- Python 3
- Optional: `openpyxl` for richly formatted XLSX files
- Optional: local Ollama at `127.0.0.1:11434` for merchant clustering

## Try the fake sample

From the repository root:

```bash
bash finance/run_sample_finance_kit.sh
```

Expected outputs:

- `finance/reports/sample/banksalad_baseline_sample.md`
- `finance/reports/sample/banksalad_merchant_clusters_sample.md` when clustering is available

## Run on your own export

Keep raw exports local. Put them outside public/shared folders, and do not commit them to git. Then run:

```bash
python3 finance/analyze_banksalad_export.py /path/to/export.csv
```

Simple flat XLSX exports work without extra packages. For richer XLSX files,
install optional spreadsheet support first:

```bash
python3 -m pip install -r finance/requirements.txt
python3 finance/analyze_banksalad_export.py /path/to/export.xlsx
```

To write an aggregate-only Markdown report:

```bash
python3 finance/analyze_banksalad_export.py /path/to/export.csv \
  --markdown-output finance/reports/my_baseline.md
```

To apply merchant normalization rules:

```bash
python3 finance/analyze_banksalad_export.py /path/to/export.csv \
  --merchant-rules finance/merchant_normalization_rules.json
```

To run optional local merchant clustering with the same rules:

```bash
python3 finance/cluster_banksalad_merchants.py /path/to/export.csv \
  --merchant-rules finance/merchant_normalization_rules.json \
  --markdown-output finance/reports/my_merchant_clusters.md
```

## If columns are not detected

Pass explicit column names:

```bash
python3 finance/analyze_banksalad_export.py /path/to/export.csv \
  --date-column 거래일자 \
  --amount-column 결제금액 \
  --desc-column 사용처 \
  --category-column 분류 \
  --type-column 입출금구분
```

Or compare only the header row against `finance/banksalad_column_mapping_notes.md`. Do not share raw transaction rows unless you are comfortable exposing them.

## Privacy checklist

Before sharing, publishing, or asking someone else to debug your setup:

- share fake sample output first, not real reports
- share column headers instead of raw transaction rows when mapping fails
- exclude raw exports and generated personal reports
- review `finance/PUBLIC_MANIFEST.md` for the intended public file list

## Review prompts

After generating aggregates, use:

- `finance/banksalad_baseline_template.md`
- `finance/recurring_charge_review_prompt.md`
- `finance/debt_fixed_obligation_review.md`

The main goal is visibility: separate lifestyle spending, subscriptions, debt/fixed obligations, transfers, and obvious leakage candidates before making decisions.
