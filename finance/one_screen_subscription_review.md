# One-Screen Subscription Review

Purpose: reduce the May BankSalad review to decisions Bayman can make without sharing raw transaction rows.

## Chat Prompt

Copy this shape into chat when asking Bayman for the smallest useful decision:

```text
이번 달 돈흐름 정리에서 원자료 없이 딱 4개만 확인하면 돼.

1. YouTube Premium: keep / cancel / investigate
2. Netflix: keep / cancel / investigate
3. Claude: downgrade now / later / keep current
4. ChatGPT: keep confirmed unless changed
```

If the current blocker is the noisy-bucket pass, use this tighter version:

```text
원자료 없이 aggregate 기준으로 딱 4개만 정리하면 돼.

쿠팡(쿠페이) / Google Play / 인터넷상거래 / GS25:
intentional / subscription / investigate / habit
```

## Confirm In 2 Minutes

One-line status: YouTube Premium=유지 / Netflix=유지 / Claude=다운그레이드 / ChatGPT=유지

Today marker (2026-06-09): Claude plan=다운그레이드
Today marker (2026-06-12): Claude plan=다운그레이드

Mark each item as `keep`, `cancel`, `downgrade`, or `unsure`.

| Item | Current read | Decision |
|---|---|---|
| YouTube Premium | likely recurring subscription, 12 charges / 178,800 KRW total | keep |
| Netflix | likely recurring subscription, 9 charges / 153,000 KRW total | keep |
| Claude plan | TODAY'S PICK: intentional AI subscription; target downgrade USD 200 -> USD 19 | downgrade |
| ChatGPT plan | intentional AI subscription, USD 200/mo | keep |

## Savings Math To Capture

Only count savings after Bayman confirms the action.

| Action | Monthly savings estimate | Status |
|---|---:|---|
| Claude downgrade USD 200 -> USD 19 | about USD 181 before FX/card fees | selected; billing change not verified |
| YouTube Premium cancel | about 14,900 KRW if current plan is unchanged | not selected; keep confirmed |
| Netflix cancel | about 17,000 KRW if current plan is unchanged | not selected; keep confirmed |

Decision mapping for the fast four:

| Answer | Count as planned savings? | Record as |
|---|---|---|
| YouTube Premium = keep | no | confirmed recurring subscription |
| YouTube Premium = cancel | yes, about 14,900 KRW/mo | planned savings after cancellation |
| YouTube Premium = investigate | no | account-page follow-up |
| Netflix = keep | no | confirmed recurring subscription |
| Netflix = cancel | yes, about 17,000 KRW/mo | planned savings after cancellation |
| Netflix = investigate | no | account-page follow-up |
| Claude = downgrade now | yes, about USD 181/mo | planned savings after downgrade |
| Claude = later | not yet | dated follow-up |
| Claude = keep current | no | confirmed recurring subscription |
| ChatGPT = keep | no | confirmed recurring subscription |

Quick confirmed-savings line:

```text
Planned monthly savings: 0 KRW + 181 USD before FX/card fees
Realized monthly savings: 0 KRW + 0 USD until billing evidence is recorded
```

Local shortcut after a reply:

```sh
python3 finance/subscription_fast_answer_helper.py --savings-only "<reply>"
```

## Investigate Without Raw Rows In Chat

These are too broad to judge from aggregate labels alone. Check account subscription pages first; inspect raw BankSalad rows only locally if account pages do not explain them.

| Bucket | Why unclear | First check |
|---|---|---|
| Apple | mixes iCloud, app subscriptions, app purchases, device/service charges | Apple ID subscriptions + purchase history |
| Google Play | mixes subscriptions and one-off app purchases | Google Play subscriptions + order history |
| NHN KCP | payment gateway; merchant hidden behind processor name | email receipts / app account billing pages |
| 인터넷상거래 | generic online-commerce label | email receipts / largest merchants |

## Account-Page First Pass

Use this before opening raw BankSalad rows. The goal is only to identify recurring subscriptions that are obviously active or obviously cancelled.

| Source | Open first | Capture only |
|---|---|---|
| Apple | Apple ID subscriptions, then purchase history | active subscription name, monthly/annual price, keep/cancel/investigate |
| Google Play | Play subscriptions, then order history | active subscription name, monthly/annual price, keep/cancel/investigate |
| YouTube | YouTube memberships and purchases | Premium plan status and monthly price |
| Netflix | Account membership details | plan status and monthly price |
| Claude | Anthropic billing/plan page | current plan and downgrade timing |
| ChatGPT | OpenAI/ChatGPT billing page | confirm active plan unchanged |

If a charge only appears in receipts, keep it as `investigate` until it can be matched to a service name without exposing raw rows in chat.

Low-friction reply shape for the bucket pass:

```text
Apple:
Google Play:
NHN KCP:
인터넷상거래:
```

## Minimum Useful Output

After Bayman answers only the first four rows, update:

- `finance/2026-05_monthly_review.md`
- `finance/recurring_charge_review_prompt.md`

Then compute:

- confirmed monthly subscriptions
- clear cancel/downgrade savings
- remaining investigate-only buckets

## Reply Capture Template

```text
YouTube Premium:
Netflix:
Claude:
ChatGPT:
Planned monthly savings:
```

Korean shorthand accepted by the local helper:

```text
유튜브 프리미엄 취소 / 유지 / 확인
유튜브프리미엄 취소 / 유지 / 확인
유튜브는 취소 / 유지 / 확인
넷플 취소 / 유지 / 확인
넷플은요 취소 / 유지 / 확인
클로드 다운그레이드 / 나중에 / 유지
챗지피티 유지 / 확인 / 변경
```
