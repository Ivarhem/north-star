# Food / Convenience Leakage Review

Aggregate-only review from the BankSalad merchant cluster report. Raw transaction rows stay local.

Source:

- `finance/reports/banksalad_merchant_clusters_2025-05-14_2026-05-14.md`

## Why this exists

The main recurring-charge queue is mostly digital subscriptions and payment gateways. Food, delivery, marts, and convenience stores are a separate leakage pattern: they may be intentional, but the aggregate volume is high enough to review as habits rather than subscriptions.

## First-pass queue

| Pattern | Count | Total | First-pass read | Review action |
|---|---:|---:|---|---|
| Coupang Eats / Baemin / delivery-like food | 66 | 2,064,239 | delivery and prepared-food convenience | decide if a weekly cap would help |
| 멘야시노기 | 44 | 1,482,000 | repeated restaurant pattern | keep if intentional; otherwise set frequency cap |
| GS The Fresh | 79 | 1,104,110 | grocery/local mart pattern | likely normal groceries; check overlap with convenience snacks |
| Local marts + GS25 around 논현/영동시장 | 121 | 733,650 | small frequent purchases | leakage candidate if mostly snacks/drinks |
| CU convenience stores | 122 | 631,400 | small frequent purchases | leakage candidate if mostly snacks/drinks |
| GS25 stores | 94 | 551,200 | small frequent purchases | leakage candidate if mostly snacks/drinks |
| Starbucks / coffee / bakery cluster | 41 | 291,170 | cafe/snack pattern | optional cap, lower priority |
| Seven Eleven cluster | 50 | 254,200 | small frequent purchases | leakage candidate if mostly snacks/drinks |
| Twosome Place | 40 | 145,970 | cafe/snack pattern | optional cap, lower priority |

## Practical read

The useful question is not "is this bad?" It is whether these purchases are invisible defaults. A low-friction experiment would be:

- keep groceries and intentional meals untouched
- set one weekly ceiling for delivery + convenience snacks
- review only the aggregate total after 2 weeks

## Two-Week Cap Options

Use this only after the current four noisy-bucket pass is captured, so Bayman is
not asked to make several money decisions at once.

| Option | Weekly cap | Best when |
|---|---:|---|
| Light | 150,000 KRW | preserve current routines, only add visibility |
| Moderate | 100,000 KRW | test whether defaults are driving spend |
| Tight | 70,000 KRW | short reset week, only if it feels easy |

Minimum prompt:

```text
2주만 배달+편의점 간식 합산 주간 한도를 테스트한다면: 안 함 / 15만 / 10만 / 7만?
```

Capture rule:

| Reply | Record as |
|---|---|
| `안 함`, `skip`, `no` | no cap test |
| `15만`, `150k` | Light, 150,000 KRW/week |
| `10만`, `100k` | Moderate, 100,000 KRW/week |
| `7만`, `70k` | Tight, 70,000 KRW/week |

## Next output

If Bayman wants to act on this, add one line to `finance/2026-05_monthly_review.md`:

- weekly delivery/convenience cap chosen: pending

No raw-row inspection is needed unless Bayman wants to distinguish groceries from snacks precisely.
