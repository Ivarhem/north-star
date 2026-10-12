# Finance workspace

Small local tools for Bayman's economic-freedom operating loop. Keep raw financial exports local unless Bayman explicitly approves sharing details.

## BankSalad baseline flow

1. Export BankSalad transactions as CSV or XLSX.
2. Put the file in `finance/exports/` or another local-only path. `finance/exports/` is gitignored because raw finance rows are sensitive.
3. Run:

```bash
python3 finance/analyze_banksalad_export.py /path/to/banksalad-export.csv
```

XLSX files work without extra packages for simple flat exports. For richer
spreadsheet formatting, install optional XLSX support:

```bash
python3 -m pip install -r finance/requirements.txt
```

The analyzer prints only aggregates:

- monthly income / spending / transfers
- top spending categories
- top merchants/descriptions
- recurring-charge candidates

To group noisy merchant aliases before ranking recurring candidates:

```bash
python3 finance/analyze_banksalad_export.py /path/to/banksalad-export.csv \
  --merchant-rules finance/merchant_normalization_rules.json
```

To run local Ollama merchant clustering with the same normalization rules:

```bash
python3 finance/cluster_banksalad_merchants.py /path/to/banksalad-export.csv \
  --merchant-rules finance/merchant_normalization_rules.json \
  --markdown-output finance/reports/banksalad_merchant_clusters.md
```

To refresh the current aggregate-only real-export reports:

```bash
sh finance/regenerate_real_banksalad_reports.sh
```

To separate cash outflows into economic review buckets without silently
removing debt principal or possible card settlements:

```bash
python3 finance/classify_banksalad_economics.py /path/to/banksalad-export.xlsx \
  --markdown-output finance/reports/banksalad_economic_classification.md
```

The economic classifier treats card settlements as review candidates, not
automatic duplicates, and keeps debt principal/mixed payments in observed cash
flow. Its scenario lines are reconciliation bounds rather than savings claims.

The refresh script applies `finance/merchant_normalization_rules.json` to both
the baseline and local Ollama merchant-cluster reports.

To also write an aggregate-only Markdown draft:

```bash
python3 finance/analyze_banksalad_export.py /path/to/banksalad-export.csv --markdown-output finance/2026-05_monthly_review.md
```

Use `banksalad_baseline_template.md` to turn the output into a monthly baseline and leakage review.

## Sample / kit prototype

The reusable local-first analyzer kit has a fake sample export, so the flow can be tested without exposing raw finance data:

```bash
bash finance/run_sample_finance_kit.sh
```

This writes sample aggregate reports under `finance/reports/sample/`. If local Ollama is reachable at `127.0.0.1:11434`, the sample command also runs merchant clustering; otherwise it skips clustering and still produces the baseline report.

## Target-gap calculation

After a monthly recurring/passive income estimate exists, calculate the USD 10k target gap:

```bash
python3 finance/target_gap_calculator.py --fx 1400 --current 0
```

Replace `--fx` with the USD/KRW rate you want to use and `--current` with current monthly recurring/passive income in KRW.
For the North Star's annual 5% target raise, use:

```bash
python3 finance/target_gap_calculator.py --fx 1400 --current 0 --annual-raise-pct 5 --raise-years 1
```

To compare several recurring/passive income scenarios in one output:

```bash
python3 finance/target_gap_calculator.py --fx 1400 --current 0 \
  --scenario-current 2500000 --scenario-current 5000000 --scenario-current 7500000
```

## Review helpers

For the current four noisy-bucket visibility pass:

```bash
python3 finance/noisy_bucket_answer_helper.py --show-pending "쿠팡은 의도한, 구글플레이는 구독, 인터넷상거래는 확인, GS25는 간식"
```

Use only fresh Bayman replies for this helper. Do not infer decisions from old
chat history or heartbeat summaries. Casual replies such as `keep`, `ok`,
`unknown`, `later`, `online shopping`, `monthly`, `유지`, `보류`,
`나중에`, `온라인 쇼핑`, `주문한 거`, `자동 결제`, `인앱 구매`, and
`잘 모름` are accepted. Commas, slashes, Korean/full-width punctuation, and
newline-separated answers are fine.

For terse subscription replies:

```bash
python3 finance/subscription_fast_answer_helper.py --show-pending "유튜브는 취소, 넷플은요 확인"
python3 finance/subscription_fast_answer_helper.py --savings-only "유튜브는 취소"
```

For debt/fixed-obligation verification replies:

```bash
python3 finance/debt_fixed_obligation_answer_helper.py --show-pending "원리금: 진행중, 롯데캐피탈: 일회성"
python3 finance/debt_fixed_obligation_answer_helper.py --summary-only "원리금: 진행중"
```

These helpers render aggregate decision rows only. They do not read raw
transaction exports. The one-line modes are for pasting the planned savings
or fixed-obligation subtotal capture line into the monthly review.

## openbankingd revival notes

Start with `openbankingd_next_step_decision.md` to choose the next revival step
explicitly. Use `openbankingd_revival_notes.md` for the safe local-only state of
the bridge. Before any browser OAuth attempt, token exchange, banking API call,
service restart, or Caddy change, fill `openbankingd_auth_url_worksheet.md` and
compare the callback/authorization parameters offline.

## Troubleshooting export headers

If the analyzer cannot detect columns, copy only the header row (not transaction rows) and compare it with `banksalad_column_mapping_notes.md`. Add missing header names to the relevant key list in `analyze_banksalad_export.py`, then run:

```bash
python3 -m py_compile finance/analyze_banksalad_export.py
bash finance/test_banksalad_analyzer.sh
```

For a one-off export with unusual headers, pass explicit column names instead of editing the script:

```bash
python3 finance/analyze_banksalad_export.py /path/to/export.csv \
  --date-column 거래일자 \
  --amount-column 결제금액 \
  --desc-column 사용처 \
  --category-column 분류 \
  --type-column 입출금구분
```

## Limitations

- BankSalad export formats may vary by version/account type.
- Merchant names are noisy and payment gateways can hide the real service.
- Finance, loan, card settlement, and transfer rows need human review to avoid double-counting lifestyle spending.
- The tools are for visibility and planning, not financial or investment advice.
