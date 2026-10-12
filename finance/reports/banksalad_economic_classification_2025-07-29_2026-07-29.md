# BankSalad Economic Cash-flow Classification

Aggregate-only deterministic classification. Raw rows remain local.

- Source: `banksalad_2025-07-29_2026-07-29.xlsx`
- Rows analyzed locally: 2193
- Analyzer-classified spending: 72,493,701 KRW
- Economic buckets: 72,493,701 KRW
- Reconciliation difference: 0 KRW (PASS)

## Economic buckets

| Bucket | Rows | Amount (KRW) | Share |
|---|---:|---:|---:|
| Possible card settlement (review, never auto-remove) | 20 | 2,251,811 | 3.1% |
| Debt interest | 18 | 655,823 | 0.9% |
| Debt principal or mixed principal/interest | 40 | 14,543,602 | 20.1% |
| Recurring essential / statutory | 81 | 3,408,361 | 4.7% |
| Medical | 13 | 3,438,190 | 4.7% |
| Digital / app / subscription | 232 | 10,824,673 | 14.9% |
| Cash withdrawal (use unresolved) | 2 | 350,000 | 0.5% |
| Everyday or discretionary consumption | 1283 | 36,928,061 | 50.9% |
| Other financial outflow | 27 | 93,180 | 0.1% |
| Other spending | 0 | 0 | 0.0% |

## Monthly decision view

| Month | Income | Spending | Net cash flow | Card-settlement review | Debt principal/mixed | Debt interest | Medical | Digital |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 2025-07 | 0 | 532,210 | -532,210 | 306,700 | 0 | 0 | 0 | 36,500 |
| 2025-08 | 4,071,187 | 4,976,404 | -905,217 | 0 | 1,209,802 | 0 | 45,500 | 1,244,990 |
| 2025-09 | 7,461,277 | 4,432,299 | 3,028,978 | 115,420 | 1,208,495 | 0 | 35,700 | 1,113,690 |
| 2025-10 | 3,969,680 | 5,968,448 | -1,998,768 | 51,155 | 1,198,513 | 0 | 0 | 603,590 |
| 2025-11 | 5,054,016 | 5,226,339 | -172,323 | 23,377 | 1,172,017 | 34,410 | 71,000 | 550,190 |
| 2025-12 | 4,071,191 | 7,138,330 | -3,067,139 | 132,058 | 1,193,804 | 2,982 | 49,500 | 967,190 |
| 2026-01 | 4,071,234 | 4,131,006 | -59,772 | 338,901 | 1,114,941 | 92,117 | 0 | 447,156 |
| 2026-02 | 6,282,307 | 7,437,710 | -1,155,403 | 131,990 | 1,038,612 | 215,981 | 134,200 | 1,590,719 |
| 2026-03 | 5,735,228 | 4,824,595 | 910,633 | 131,990 | 1,166,193 | 54,687 | 0 | 874,133 |
| 2026-04 | 4,275,604 | 5,387,889 | -1,112,285 | 270,912 | 1,182,460 | 59,200 | 15,000 | 1,218,436 |
| 2026-05 | 6,039,449 | 10,196,260 | -4,156,811 | 444,258 | 1,147,548 | 82,847 | 0 | 1,157,013 |
| 2026-06 | 4,475,616 | 5,055,985 | -580,369 | 167,560 | 1,174,555 | 59,719 | 0 | 664,380 |
| 2026-07 | 7,401,874 | 7,186,226 | 215,648 | 137,490 | 1,736,662 | 53,880 | 3,087,290 | 356,686 |

## Interior-month scenarios (11 months)

- Observed net cash flow: -9,268,476 KRW.
- If every review-bucket card settlement duplicates underlying card transactions: -7,460,855 KRW.
- If the debt principal/mixed bucket were entirely principal as well: 5,346,085 KRW.
- The latter two are reconciliation bounds, not realized savings or verified accounting profit.
- Loan statements are required to split principal from interest; card statements are required to prove settlement duplication.

### Monthly averages across the interior months

- Income: 5,046,071 KRW.
- Observed spending: 5,888,660 KRW.
- Observed net cash flow: -842,588 KRW.
- Debt principal/mixed: 1,164,267 KRW.
- Everyday/discretionary plus digital: 4,151,498 KRW.
- Recurring essential/statutory: 282,997 KRW.

## Largest components by bucket

### Possible card settlement (review, never auto-remove)

- 카드: 1,155,682 KRW
- 백화점: 1,096,129 KRW

### Debt interest

- 이자/대출: 655,823 KRW

### Debt principal or mixed principal/interest

- 이자/대출: 14,543,602 KRW

### Recurring essential / statutory

- 보험: 1,414,465 KRW
- 가스비: 624,830 KRW
- 휴대폰: 476,280 KRW
- 전기세: 460,740 KRW
- 차량보험: 339,936 KRW

### Medical

- 종합병원: 3,087,290 KRW
- 기타병원: 178,200 KRW
- 내과/가정의학: 131,800 KRW
- 약국: 40,900 KRW

### Digital / app / subscription

- 앱스토어: 6,681,126 KRW
- 서비스구독: 4,143,547 KRW

### Cash withdrawal (use unresolved)

- 카드: 350,000 KRW

### Everyday or discretionary consumption

- 인터넷쇼핑: 20,434,965 KRW
- 편의점: 2,927,560 KRW
- 한식: 2,488,200 KRW
- 배달: 2,171,216 KRW
- 일식: 1,622,000 KRW

### Other financial outflow

- 카드: 81,180 KRW
- 은행: 12,000 KRW

## Interpretation guardrails

- Cash-flow deficit and economic expense are different questions.
- Possible card settlements remain included in observed cash flow until duplication is proven.
- Debt principal/mixed remains included in cash flow and is never called savings.
- Everyday or discretionary consumption is not automatically avoidable leakage.
- This report supports one bounded reconciliation decision; it does not authorize banking access or financial action.
