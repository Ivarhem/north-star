# 2026-07 Fresh Cash-flow Review

Aggregate-only review from the BankSalad export through 2026-07-29.

## Evidence refresh

- Source period: 2025-07-29 through 2026-07-29
- Rows analyzed locally: 2,193
- Integrity: the source and local export copy have matching SHA-256 hashes
- Reports:
  - `finance/reports/banksalad_baseline_2025-07-29_2026-07-29.md`
  - `finance/reports/banksalad_merchant_clusters_2025-07-29_2026-07-29.md`

## What the aggregate supports

- Eleven complete months produced 55,506,789 KRW income, 64,775,265 KRW spending, and -9,268,476 KRW net before transfers.
- The median complete-month net was -905,217 KRW; two of eleven complete months were positive.
- May through July produced -4,521,532 KRW aggregate net before transfers. July alone was positive by 215,648 KRW through July 29.

## What it does not yet support

The gross spending figure is not a safe leakage estimate. Large aggregates mix:

- debt principal and interest,
- possible card settlement or financial-account outflows,
- one-off medical costs,
- app/API/subscription charges,
- ordinary online shopping.

Do not prescribe a blanket spending penalty from these totals. First separate
obligations, one-offs, and possible duplicate settlement flows from controllable
consumption.

## Decision

Fresh evidence reopens the cash-flow visibility track. The next step is an
internal classification pass, not another repeat of the parked four-bucket
owner prompt. Ask the owner one bounded question only if the local fields and
classification rules cannot resolve the highest-value ambiguity.

## Economic classification result

The deterministic economic classifier reconciles exactly to 72,493,701 KRW
analyzer-classified spending. Across the eleven interior months:

- average income: 5,046,071 KRW/month,
- average observed spending: 5,888,660 KRW/month,
- average observed net cash flow: -842,588 KRW/month,
- average debt principal/mixed payment: 1,164,267 KRW/month.

Debt service therefore appears to be the primary cash-flow pressure, but the
export cannot prove the principal/interest split. The only open owner action is
one recent-month aggregate loan split; do not request account or loan numbers.
