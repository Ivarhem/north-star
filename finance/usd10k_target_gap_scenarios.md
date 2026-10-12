# USD 10k Target Gap Scenarios

Scenario table for the economic-freedom monthly spending-power target. This is not investment advice; it is a planning baseline.

## Target by FX rate

Current base target: USD 10,000/mo. Per `ECONOMIC_FREEDOM.md`, raise the USD target by 5% each year for planning.

| USD/KRW | KRW target / month |
|---:|---:|
| 1,300 | 13,000,000 |
| 1,350 | 13,500,000 |
| 1,400 | 14,000,000 |
| 1,450 | 14,500,000 |
| 1,504.89 | 15,048,900 |

Reference check: 2026-07-13 15:47 KST (2026-07-13 06:47 UTC), Investing.com
search result showed current USD/KRW at 1,504.89 with previous close 1,498.85.
Treat this as a fresh planning snapshot, not an accounting rate.

## 5% annual target ladder

| Planning year | USD target / month | KRW target at 1,400 | KRW target at 1,504.89 |
|---:|---:|---:|---:|
| 2026 | 10,000 | 14,000,000 | 15,048,900 |
| 2027 | 10,500 | 14,700,000 | 15,801,345 |
| 2028 | 11,025 | 15,435,000 | 16,591,412 |
| 2029 | 11,576 | 16,206,750 | 17,420,983 |

## Gap scenarios at 1,400 KRW/USD

| Current recurring/passive income / month | Gap to USD 10k target |
|---:|---:|
| 0 | 14,000,000 |
| 1,000,000 | 13,000,000 |
| 2,500,000 | 11,500,000 |
| 5,000,000 | 9,000,000 |
| 7,500,000 | 6,500,000 |
| 10,000,000 | 4,000,000 |

## Fresh-rate snapshot at 1,504.89 KRW/USD

| Current recurring/passive income / month | Gap to USD 10k target | Coverage |
|---:|---:|---:|
| 0 | 15,048,900 | 0.0% |
| 2,500,000 | 12,548,900 | 16.6% |
| 5,000,000 | 10,048,900 | 33.2% |

### 2027 target after 5% annual raise

| Current recurring/passive income / month | Gap to USD 10.5k target | Coverage |
|---:|---:|---:|
| 0 | 15,801,345 | 0.0% |
| 2,500,000 | 13,301,345 | 15.8% |
| 5,000,000 | 10,801,345 | 31.6% |

## How to use this

Use 1,400 KRW/USD as a rough planning placeholder until Bayman chooses a current FX rate. Once recurring/passive income is known, run:

```bash
python3 finance/target_gap_calculator.py --fx 1400 --current <monthly-krw>
```

To compare several possible recurring/passive income levels without manually editing this table:

```bash
python3 finance/target_gap_calculator.py --fx 1400 --current 0 --scenario-current 2500000 --scenario-current 5000000 --scenario-current 7500000
```

For the next year's 5% higher target, run:

```bash
python3 finance/target_gap_calculator.py --fx 1400 --current <monthly-krw> --usd-target 10500
```

Equivalent annual-raise form:

```bash
python3 finance/target_gap_calculator.py --fx 1400 --current <monthly-krw> --annual-raise-pct 5 --raise-years 1
```

Next useful refinement: distinguish active salary/cashflow from recurring/passive income so the target gap does not accidentally count labor income as financial independence coverage.

## Passive-income input stub

Use this small table before running the calculator. Leave active labor income out of the target-gap `--current` value.

| Source | Monthly KRW | Include in FI gap? | Notes |
|---|---:|---|---|
| Salary / active consulting |  | no | Tracks cashflow, but not financial-independence coverage |
| Stable recurring product/service revenue |  | yes / partial / no | Include only the maintainable portion |
| Dividends / interest / distributions |  | yes | Use conservative monthly average |
| Rent / royalties / licensing |  | yes / partial / no | Net of operating costs and taxes where known |
| Other recurring income |  | yes / partial / no | Explain why it should count |

Calculator input:

```text
target-gap current monthly KRW = sum of rows marked yes, plus partial rows at the conservative monthly amount
```

Verification:

- 2026-05-24: `python3 -m py_compile finance/target_gap_calculator.py` passed; calculator output for 0 and 2,500,000 KRW recurring/passive income matched the 1,400 KRW/USD table.
- 2026-05-26: calculator output for 0, 2,500,000, and 5,000,000 KRW recurring/passive income matched the then-current fresh-rate snapshot and the 2027 USD 10.5k target rows.
- 2026-05-27: `bash finance/test_target_gap_calculator.sh` covers the base target, one 5% annual raise, and invalid negative raise-years handling.
- 2026-07-13: calculator output for 0, 2,500,000, and 5,000,000 KRW recurring/passive income matched the refreshed 1,504.89 KRW/USD snapshot and the 2027 USD 10.5k target rows.
