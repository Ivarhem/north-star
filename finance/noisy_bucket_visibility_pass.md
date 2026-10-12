# Noisy Bucket Visibility Pass

Purpose: keep the post-subscription review narrow and aggregate-only before
widening into raw BankSalad rows.

## Current Four Buckets

Use the May one-month aggregate cross-check from
`finance/recent_month_visibility_note.md`.

| Bucket | May aggregate amount | Default classification | First check |
|---|---:|---|---|
| 쿠팡(쿠페이) | 3,231,864 KRW | investigate | Coupang order history totals and whether large orders are intentional |
| Google Play | 462,800 KRW | investigate | Google Play subscriptions, then order history |
| 인터넷상거래 | 419,213 KRW | investigate | email receipts or largest known merchant accounts |
| GS25 | 165,500 KRW | recurring habit candidate | decide if mostly snacks/drinks vs intentional convenience purchases |

## Capture Prompt

```text
쿠팡(쿠페이): subscription / one-off-intentional / investigate
Google Play: subscription / one-off-intentional / investigate
인터넷상거래: subscription / one-off-intentional / investigate
GS25: recurring habit / one-off-intentional / investigate
```

One-line shorthand is okay in this order:

```text
쿠팡, 구글플레이, 인터넷상거래, GS25 = intentional / subscription / investigate / habit
```

Fastest answer path:

1. If an account page already makes the bucket obvious, answer from that page.
2. If it is still unclear after about two minutes, mark that bucket
   `investigate`.
3. Partial answers are useful; leave unknown buckets blank or `investigate`.

## Two-Minute Account Checks

Use totals or category labels from the account/app page; do not copy raw
transaction rows into chat.

| Bucket | Fast check | Answer shortcut |
|---|---|---|
| 쿠팡(쿠페이) | Order history: mostly planned household/equipment purchases vs membership/recurring payments | `intentional`, `subscription`, or `investigate` |
| Google Play | Payments/subscriptions page first, then purchase history if needed | `subscription`, `intentional`, or `investigate` |
| 인터넷상거래 | Email receipt search or known merchant account totals; stop if merchant is not obvious | `intentional`, `subscription`, or `investigate` |
| GS25 | Decide whether May was mostly routine snacks/drinks vs intentional convenience purchases | `habit`, `intentional`, or `investigate` |

## Decision Rules

- `subscription`: recurring service or membership that should join the recurring-charge review.
- `one-off-intentional`: intentional purchases; do not count as leakage without a separate habit review.
- `recurring habit`: repeated small purchases worth a separate cap/test, not a subscription.
- `investigate`: unclear from aggregate/account pages; keep out of savings math.

Accepted shorthand:

| Shorthand | Record as |
|---|---|
| `intentional`, `intentional purchase`, `planned purchase`, `intended`, `planned`, `needed`, `household`, `household goods`, `groceries`, `supplies`, `shopping`, `online shopping`, `keep`, `ok`, `okay`, `one off`, `one-off`, `one-off-intentional`, `의도`, `의도한`, `의도적`, `괜찮아`, `괜찮음`, `오케이`, `유지`, `킵`, `일회성`, `일회성 구매`, `일회 구매`, `일회`, `단발`, `구매`, `산거`, `산 거`, `필요한거`, `필요한 것`, `필요한 거`, `필요`, `필요함`, `필요한`, `필요했던거`, `필요했던 거`, `장보기`, `장`, `장본거`, `장본 거`, `생활용품`, `생활용`, `집안용품`, `소모품`, `생필품`, `생활비`, `식비`, `식재료`, `먹을거`, `먹을 것`, `먹을 거`, `마트`, `쇼핑`, `온라인쇼핑`, `온라인 쇼핑`, `배송`, `택배`, `로켓배송`, `로켓 배송`, `쿠팡주문`, `쿠팡 주문`, `주문`, `주문건`, `주문한거`, `주문한 거` | `one-off-intentional` |
| `subscription`, `sub`, `membership`, `recurring payment`, `monthly`, `app purchase`, `in-app purchase`, `구독`, `구독결제`, `구독 결제`, `정기구독`, `월정액`, `매달`, `멤버십`, `회원권`, `정기`, `정기결제`, `정기 결제`, `자동결제`, `자동 결제`, `앱결제`, `앱 결제`, `앱구매`, `앱 구매`, `게임결제`, `게임 결제`, `인앱결제`, `인앱 결제`, `인앱구매`, `인앱 구매` | `subscription` |
| `habit`, `recurring habit`, `routine`, `snack`, `snacks`, `convenience`, `습관`, `습관성`, `반복습관`, `반복`, `간식`, `간식비`, `편의점`, `편의점습관`, `야식`, `자주`, `커피`, `군것질`, `음료`, `음료수`, `맥주`, `담배` | `recurring habit` |
| `investigate`, `check`, `review`, `unsure`, `not sure`, `unknown`, `skip`, `pass`, `later`, `확인`, `확인 필요`, `검토`, `조사`, `모름`, `몰라`, `모르겠음`, `모르겠어`, `애매`, `애매함`, `헷갈림`, `불확실`, `불명`, `기억안남`, `기억 안 남`, `보류`, `패스`, `나중에`, `확인필요`, `확인해볼게`, `봐야함`, `잘모름`, `잘 모름`, `잘 모르겠음` | `investigate` |

## Capture Table

| Bucket | Decision | Note |
|---|---|---|
| 쿠팡(쿠페이) | pending |  |
| Google Play | pending |  |
| 인터넷상거래 | pending |  |
| GS25 | pending |  |

After Bayman answers, update only the rows he addressed. Leave unanswered rows
as `pending`; do not re-ask the whole set in the same turn.

Only treat a new Bayman message as an answer. Do not infer decisions from older
chat history, heartbeat summaries, or historical nudge logs.

Local helper:

```sh
python3 finance/noisy_bucket_answer_helper.py --show-pending "<reply>"
```

Also accepts casual labels such as `쿠페이`, `구글 플레이`, `gs`, and `지에스`.
Commas, slashes, Korean/full-width punctuation, and newline-separated answers
are accepted.

## Guardrails

- Do not request or paste raw transaction rows in chat.
- Prefer account pages, order histories, and receipt summaries first.
- Keep Apple and NHN KCP out of this pass unless one of the four buckets clearly points there.
- After capture, update `finance/2026-05_monthly_review.md` and then decide whether the debt/fixed-obligation pass or the delivery/convenience cap is next.
