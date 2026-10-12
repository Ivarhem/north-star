# BankSalad Initial Review — 2025-05-14 to 2026-05-14

Source file kept local: `finance/exports/banksalad_2025-05-14_2026-05-14.xlsx`

## Scope / caveats

- Rows analyzed: 2,354 from the `가계부 내역` sheet.
- This is an aggregate local review; raw rows should stay local.
- 2025-05 and 2026-05 are partial months. Full-month baseline below uses 2025-06 through 2026-04.
- BankSalad exports include transfers and card/debt settlement-like rows. For practical lifestyle baseline, use `생활소비 = 지출 excluding 카드대금/금융` as a first-pass view, then refine merchant normalization.

## Full-month baseline, first pass

2025-06 to 2026-04 averages:

- Average monthly income: ~4,833,111 KRW
- Average monthly lifestyle spending excluding 금융/카드대금: ~4,460,127 KRW
- Average monthly margin before debt/finance and transfers: ~372,983 KRW
- Median lifestyle spending: ~3,863,910 KRW

## Monthly lifestyle spending excluding 금융/카드대금

| Month | Income | Lifestyle spending | Margin before finance/transfers |
|---|---:|---:|---:|
| 2025-06 | 4,101,316 | 6,423,263 | -2,321,947 |
| 2025-07 | 4,071,182 | 6,308,073 | -2,236,891 |
| 2025-08 | 4,071,187 | 3,641,572 | 429,615 |
| 2025-09 | 7,461,277 | 3,092,226 | 4,369,051 |
| 2025-10 | 3,969,680 | 4,582,200 | -612,520 |
| 2025-11 | 5,054,016 | 3,863,910 | 1,190,106 |
| 2025-12 | 4,071,191 | 5,677,121 | -1,605,930 |
| 2026-01 | 4,071,234 | 2,751,472 | 1,319,762 |
| 2026-02 | 6,282,307 | 5,566,438 | 715,869 |
| 2026-03 | 5,735,228 | 3,397,963 | 2,337,265 |
| 2026-04 | 4,275,604 | 3,757,169 | 518,435 |

## Biggest practical leakage/review areas

1. Online shopping / digital payments dominate the review queue.
   - Top aggregate category: 온라인쇼핑 ~46.1M KRW across the export period.
   - High-frequency/high-value descriptions include Apple, 인터넷상거래, 쿠팡/쿠페이, NHN KCP, Google Play.

2. Food/convenience patterns are visible and likely actionable.
   - 식비 total: ~7.45M KRW.
   - High-frequency items include Coupang Eats, 멘야시노기, convenience stores, coffee.

3. Finance/debt rows need separate treatment, not mixed into lifestyle spending.
   - 금융 total in raw analyzer: ~47.7M KRW.
   - This likely includes loan/debt/service flows and should become a separate debt/finance schedule before drawing conclusions.

## Next low-friction actions

1. Normalize the top online/digital merchants into groups: Apple, Google Play, Coupang, payment gateways, Claude/AI subscriptions.
2. Review the Apple / Google Play / NHN KCP / 인터넷상거래 rows for subscriptions vs one-off purchases.
3. Create a separate debt/finance schedule for 롯데캐피탈/원리금/대출 rows so monthly fixed obligations are visible without double-counting lifestyle spend.
