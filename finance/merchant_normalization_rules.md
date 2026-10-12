# Merchant Normalization Rules

Use this to group noisy merchant/description strings before recurring-charge review. Do not include raw transaction rows here; keep examples minimal and non-sensitive.

## Rule format

| Canonical merchant | Match patterns | Category hint | Notes |
|---|---|---|---|
| Example Subscription | `EXAMPLE*`, `Example Co` | Subscriptions | Replace with real patterns after reviewing aggregate output |

## Candidate groups from local Ollama clustering

| Canonical merchant | Match patterns | Category hint | Notes |
|---|---|---|---|
| Apple | `Apple` | Online shopping / subscriptions | Includes App Store-style charges; split fixed subscriptions from one-off app/media purchases later. |
| Google Play | `구글플레이`, `Google Play` | Online shopping / subscriptions | Split fixed subscriptions from one-off purchases later. |
| Claude / Anthropic | `CLAUDE.AI SUBSCRIPTION`, `ANTHROPIC` | AI subscriptions | Claude plan should downgrade; other Anthropic/API-like charges are experimental unless reclassified. |
| Coupang | `쿠팡 쿠페이`, `쿠팡 업그레이드` | Online shopping | Keep separate from Coupang Eats food delivery. |
| Coupang Eats | `쿠팡이츠` | Food / delivery | Delivery food leakage candidate. |
| Baemin | `배민페이머니`, `우아한형제들` | Food / delivery | Delivery food leakage candidate. |
| GS The Fresh | `지에스더프레시강남영동점`, `지에스 더프레시 강남영동점` | Groceries / living | Obvious alias pair. |
| GS25 | `GS25*`, `지에스25*`, `gs25*` | Convenience / living | Convenience leakage candidate; keep location-level examples out of durable docs. |
| CU | `씨유 CU*` | Convenience / living | Convenience leakage candidate. |
| Seven Eleven | `세븐일레븐*` | Convenience / living | Convenience leakage candidate. |
| Starbucks | `스타벅스코리아*` | Cafe | Includes gift-card/top-up rows. |
| T-money | `티머니*`, `주식회사 티머니` | Transportation | Group taxi/bus/subway rows. |
| KT | `KT통신요금 자동납부` | Telecom | Fixed recurring utility. |
| Korea City Gas | `코원에너지서비스*` | Housing / utilities | Fixed recurring utility. |
| Lotte Capital | `롯데캐피탈*` | Debt / finance | Move to separate debt schedule, not lifestyle spending. |
| Loan principal/interest | `원리금*`, `대출*`, `이자*`, `대출이자*` | Debt / finance | Move to separate debt schedule, not lifestyle spending. |

## Candidate groups still to refine

- Card/payment processor prefixes that hide the real merchant: `인터넷상거래`, `엔에이치엔케이씨피`, `이니시스_빌링*`.
- Internal transfers or brokerage movements that should be excluded from spending.

## AI subscriptions

- ChatGPT: treat the USD 200 plan as a fixed recurring subscription to keep.
- Claude: currently around USD 200/month, but Bayman intends to downgrade to the USD 19 plan; classify the post-downgrade charge as fixed recurring.
- Other API/model-provider charges from recent months were experiments/tests; classify as one-off or experimental unless Bayman marks them as recurring.
- See `finance/ai_subscription_classification.md`.

## Analyzer follow-up

`finance/merchant_normalization_rules.json` now contains the machine-readable version used by `analyze_banksalad_export.py --merchant-rules`.
