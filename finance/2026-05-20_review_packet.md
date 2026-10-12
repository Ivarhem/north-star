# 2026-05-20 Finance Review Packet

Purpose: make the BankSalad aggregate review answerable in a short pass without exposing raw transaction rows.

## Fast subscription decisions

The initial four-subscription pass is closed. Do not ask this set again unless
Bayman changes a decision.

```text
YouTube Premium: keep
Netflix: keep
Claude: downgrade now
ChatGPT: keep
```

| Item | Current read | Decision |
|---|---|---|
| ChatGPT USD 200/mo | confirmed fixed AI tool; keep unless usage changes | keep |
| Claude USD 200/mo | intentional tool; downgrade target is USD 19 | downgrade now |
| YouTube Premium | likely fixed subscription | keep |
| Netflix | likely fixed subscription | keep |

Planned monthly savings: 0 KRW + 181 USD before FX/card fees.

Next, hold broader mixed buckets as `investigate` until the current four noisy
buckets are captured in `finance/noisy_bucket_visibility_pass.md`:

- Apple: large mixed bucket; split iCloud/subscriptions from App Store one-offs.
- Google Play: large mixed bucket; split subscriptions from app purchases.
- NHN KCP / 인터넷상거래: gateway buckets; likely need merchant/source clarification.

## Debt/fixed obligation pass

Confirm which are ongoing monthly obligations, not lifestyle spend:

- 롯데캐피탈2506
- 원리금887926 / 이자887926
- 대출 / 대출이자상환 / 대출이자3422
- 신용플러스 / 정보보호서비스 이용수수료
- 삼성카드 rows: keep separate from merchant spending to avoid double count

## Output target

Update `finance/2026-05_monthly_review.md` with:

- confirmed monthly subscription subtotal
- confirmed cancellation/downgrade savings
- remaining investigate-only buckets
- confirmed debt/fixed-obligation subtotal, after separate review
- leakage or cancellation candidates
- any raw-row checks Bayman chooses to do locally

Then run `finance/target_gap_calculator.py` with the confirmed recurring/passive income figure and update `finance/usd10k_target_gap_scenarios.md`.
