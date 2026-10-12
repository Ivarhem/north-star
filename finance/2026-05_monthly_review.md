# 2026-05 Monthly Economic Freedom Review

Status: aggregate review ready; fast subscription pass captured; current
blocker is the four noisy-bucket visibility pass. Raw export stays local.

## Data intake

- [x] BankSalad export collected: `finance/exports/banksalad_2025-05-14_2026-05-14.xlsx`
- [x] `finance/analyze_banksalad_export.py` run locally
- [x] Aggregate reports generated under `finance/reports/`
- [ ] Recurring charges reviewed with Bayman
- [ ] Debt/finance rows separated into fixed-obligation schedule

## Aggregate output

Reports:

- `finance/2026-05-20_review_packet.md`
- `finance/one_screen_subscription_review.md`
- `finance/reports/banksalad_initial_review_2025-05-14_2026-05-14.md`
- `finance/reports/banksalad_baseline_2025-05-14_2026-05-14.md`
- `finance/reports/banksalad_merchant_clusters_2025-05-14_2026-05-14.md`
- `finance/debt_fixed_obligation_review.md`
- `finance/food_convenience_leakage_review.md`
- `finance/usd10k_target_gap_scenarios.md`

## Baseline summary

| Metric | Amount | Notes |
|---|---:|---|
| Income | ~4,833,111/mo | Average, full months 2025-06 through 2026-04 |
| Real spending | ~4,460,127/mo | Lifestyle spending excluding 금융/카드대금 |
| Transfers | separate | Transfers/debt settlement rows need separate schedule |
| Net before transfers | ~372,983/mo | Before debt/finance and transfers |
| Recurring charges reviewed | pending | Top candidates identified below |
| Leakage candidates | pending | Online/digital, delivery/food, convenience-store patterns |

## Current confirmed decisions

Confirmed from aggregate review and prior notes:

| Item | Treatment | Follow-up |
|---|---|---|
| ChatGPT USD 200/mo | fixed intentional AI-tool subscription | keep unless usage changes |
| Claude USD 200/mo | intentional AI-tool subscription | downgrade target is USD 19/mo; planned savings about USD 181/mo before FX/card fees |
| Claude API/test charges | variable/tooling spend | keep separate from the fixed Claude plan |
| YouTube Premium | fixed intentional subscription | keep |
| Netflix | fixed intentional subscription | keep |

Planned monthly savings: 0 KRW + 181 USD before FX/card fees.
Realized monthly savings: 0 KRW + 0 USD; the billing change has not been verified.

Do not count the AI-tool subtotal as leakage until usage/value is reviewed. Treat the Claude downgrade as the clearest planned savings candidate.

## Review queue

High-priority recurring/subscription candidates from aggregate reports:

| Candidate | Count | Amount | Review note |
|---|---:|---:|---|
| Apple | 221 | 13,037,900 | Split subscriptions vs one-off/app-store purchases |
| 인터넷상거래 | 161 | 10,072,200 | Identify gateway-backed subscriptions/large one-offs |
| 엔에이치엔케이씨피(주) | 89 | 4,947,800 | Payment gateway; needs merchant/source clarification |
| 구글플레이 | 115 | 4,464,642 | Split subscriptions vs app purchases |
| ANTHROPIC / Claude | 13 | 1,742,983 | Confirmed: fixed Claude plan is intentional, target downgrade USD 200 -> USD 19; separate API/tests |
| 유튜브프리미엄 | 12 | 178,800 | Confirmed keep |
| Netflix.com | 9 | 153,000 | Confirmed keep |

Fastest remaining visibility pass:

1. Fast four captured: YouTube Premium keep, Netflix keep, Claude downgrade now, ChatGPT keep.
2. Classify only `쿠팡(쿠페이)`, `Google Play`, `인터넷상거래`, and `GS25` from account pages or aggregate context where obvious.
3. Mark unclear rows as `investigate`; do not widen to Apple/NHN KCP until this smaller pass is done.
4. Use raw transaction inspection only locally, and only for buckets that cannot be identified from account pages, receipts, or aggregate context.

Smallest useful ask for Bayman:

```text
쿠팡(쿠페이): subscription / one-off-intentional / investigate
Google Play: subscription / one-off-intentional / investigate
인터넷상거래: subscription / one-off-intentional / investigate
GS25: recurring habit / one-off-intentional / investigate
```

One-line shorthand is okay:

```text
쿠팡, 구글플레이, 인터넷상거래, GS25 = intentional / subscription / investigate / habit
```

Casual equivalents such as `keep`, `ok`, `unknown`, `later`, `유지`, `보류`,
and `나중에` are accepted by the local helper and should be normalized in the
capture worksheet rather than re-asked.

Capture worksheet:

- `finance/noisy_bucket_visibility_pass.md`

Decision rules:

- `subscription`: recurring service or membership; move into recurring-charge review.
- `one-off-intentional`: intentional purchases; do not count as leakage without a separate habit review.
- `recurring habit`: repeated small purchases worth a separate cap/test, not a subscription.
- `investigate`: unclear from aggregate/account pages; keep out of savings math.

Food/convenience leakage candidates are separated in `finance/food_convenience_leakage_review.md` so subscriptions, debt, groceries, delivery, and snack habits do not get mixed together.

Weekly delivery/convenience cap chosen: pending. If tested, keep groceries and intentional meals out of the cap and review only the aggregate total after 2 weeks.

Debt/finance rows to separate before judging lifestyle spend:

- 롯데캐피탈2506: 32,196,849 across 2 charges
- 원리금887926 / 이자887926: 9,206,333 across 18 charges
- 대출 / 대출이자상환 / 대출이자3422: 3,556,858 across 28 charges

Detailed queue: `finance/debt_fixed_obligation_review.md`, including an
aggregate-only average-per-charge sizing table. Do not treat those averages as
confirmed monthly obligations until the rows are verified as still ongoing.

Debt/fixed-obligation shortcut:

1. Confirm recurring loan/debt candidates first: `원리금887926`, `이자887926`, `대출이자3422`, `대출이자상환`.
2. Verify `롯데캐피탈2506` separately because it is high impact but only appears twice in the aggregate period.
3. Review `신용플러스` and `정보보호서비스 이용수수료` as small recurring service-fee candidates.
4. Keep Samsung Card rows out of fixed obligations until they are identified as settlements, fees, or duplicate merchant spend.

Subtotal line to fill only after verification:

```text
Confirmed monthly fixed obligations: ___ KRW, excluding card settlements and duplicate merchant spend
```

Optional fixed-obligation reply helper:

```sh
python3 finance/debt_fixed_obligation_answer_helper.py --show-pending "<reply>"
python3 finance/debt_fixed_obligation_answer_helper.py --summary-only "<reply>"
```

Use it only to format Bayman's aggregate verification replies; it does not
inspect raw rows or calculate the confirmed obligation subtotal. The
`--summary-only` form prints only the subtotal capture line for this review.

## USD 10k target gap

- USD/KRW rate used: planning placeholder 1,400; refreshed planning snapshot 1,504.89 from 2026-07-13 15:47 KST is recorded in `finance/usd10k_target_gap_scenarios.md`
- KRW target: 14.0M/mo at 1,400; 15.0489M/mo at the 1,504.89 planning snapshot
- Current recurring/passive income: pending
- Gap before recurring/passive income: 14.0M/mo at 1,400, or 15.0489M/mo at 1,504.89; do not count active salary as financial-independence coverage

## May actions

Pick no more than 3 after data review:

1. Visibility: confirm the remaining recurring/subscription review queue above; AI subscriptions are partially classified.
2. Leakage: decide which Apple / Google Play / NHN KCP / 인터넷상거래 items are intentional.
3. Leakage: choose whether to set one weekly cap for delivery + convenience snacks, using `finance/food_convenience_leakage_review.md`.
