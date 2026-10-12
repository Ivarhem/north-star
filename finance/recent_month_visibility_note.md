# Recent Month Visibility Note

Generated 2026-06-03 from aggregate-only BankSalad reports. Raw transaction rows
stay local.

## Sources

- `finance/reports/banksalad_baseline_2025-05-14_2026-05-14.md`
- `finance/reports/banksalad_baseline_2026-04-15_2026-05-14.md`

## Why This Exists

The annual baseline is useful for recurring patterns, but the newer one-month
CSV export makes the latest May detail easier to scan. This note keeps the
active review focused on visible money-flow changes without opening a new June
review thread.

## Recent May Read

For the 2026-05 slice in the newer export:

| Metric | Amount |
|---|---:|
| Income | 6,039,447 KRW |
| Spending | 5,799,764 KRW |
| Transfers | 15,089,449 KRW |
| Net before transfers | 239,683 KRW |

Top recent spending categories:

| Category | Amount |
|---|---:|
| 온라인쇼핑 | 4,915,169 KRW |
| 금융 | 1,388,354 KRW |
| 식비 | 829,200 KRW |
| 생활 | 391,890 KRW |
| 카페/간식 | 201,210 KRW |

Top recent merchants/descriptions:

| Merchant / description | Amount |
|---|---:|
| 쿠팡(쿠페이) | 3,231,864 KRW |
| Loan principal/interest | 1,254,596 KRW |
| Google Play | 462,800 KRW |
| 인터넷상거래 | 419,213 KRW |
| Claude / Anthropic | 365,023 KRW |
| GS25 | 165,500 KRW |
| Apple | 144,000 KRW |

## Practical Implications

- The fast subscription pass is captured. The latest one-month view suggests
  the next non-subscription visibility pass should prioritize `쿠팡(쿠페이)`,
  `Google Play`, `인터넷상거래`, and `GS25`.
- Debt/fixed-obligation review remains separate: `Loan principal/interest`
  appears as a high recent line and should not be mixed into lifestyle spend
  until confirmed.
- Do not start a fresh June review from this note. Use it only as a May detail
  cross-check until a new BankSalad export exists.

## Next Low-Friction Step

Review only the above four recent noisy buckets before widening the analysis:

```text
쿠팡(쿠페이) / Google Play / 인터넷상거래 / GS25:
obvious subscription, one-off/intentional, or investigate?
```

One-line shorthand is okay in this order:

```text
쿠팡, 구글플레이, 인터넷상거래, GS25 = intentional / subscription / investigate / habit
```

Use `finance/noisy_bucket_answer_helper.py --show-pending "<reply>"` for terse
or partial replies, then capture decisions in
`finance/noisy_bucket_visibility_pass.md`.
