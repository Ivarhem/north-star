# Market-Cap Bucket Observation Note (2026-06-01)

Scope: observation only. Do not change recommendation filters, scoring, strategy lifecycle, scheduled pipeline behavior, or real broker/order paths from this note.

## Observation

Recent recommendation outcomes appear skewed by market-cap bucket: large-cap recommendations are producing excess return, while small/micro/speculative names are underperforming sharply. The current market regime may be favoring large, quality, AI, and cash-flow names.

## Checklist

- Track recommendation results by market-cap bucket: large, mid, small, and micro.
- Compare hit rate, excess return versus benchmark, max drawdown, and repeated underperformance reasons by bucket.
- For small-cap picks, watch liquidity, profitability/cash-flow quality, event/news quality, and market breadth regime.
- Separate persistent bucket effects from sample noise by reviewing several days of evidence before proposing implementation changes.

## Decision Gate

Only consider filtering, scoring, or validation changes after several days show that the market-cap bucket effect is persistent, material, and not explained by sample noise or one-off events.
