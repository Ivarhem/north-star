# 2026-W24 Economic Freedom Actions

Date: 2026-06-09

## Recommended focus

June is underway, but the active unlock is still the May aggregate review. Do
not start a June review until either a fresh BankSalad export exists or the
current four noisy-bucket visibility pass is captured.

1. **Fast subscription pass captured**:

```text
YouTube Premium: keep
Netflix: keep
Claude: downgrade now
ChatGPT: keep
```

Confirmed monthly savings: 0 KRW + 181 USD before FX/card fees.

2. **Recorded in**:

- `finance/one_screen_subscription_review.md`
- `finance/recurring_charge_review_prompt.md`
- `finance/2026-05_monthly_review.md`

3. **Keep the next visibility pass narrow** - classify only the latest noisy
buckets already visible in aggregate:

```text
쿠팡(쿠페이) / Google Play / 인터넷상거래 / GS25:
obvious subscription, one-off/intentional, or investigate?
```

Use `finance/noisy_bucket_visibility_pass.md` as the capture worksheet.
It accepts a one-line shorthand in this order:

```text
쿠팡, 구글플레이, 인터넷상거래, GS25 = intentional / subscription / investigate / habit
```

Optional local parser:

```sh
python3 finance/noisy_bucket_answer_helper.py --show-pending "<reply>"
```

## Current blocker

The aggregate BankSalad baseline is ready, the newer one-month May cross-check
is ready, and no raw rows are needed for the next narrow visibility pass.

Nudge status:

- 2026-06-04 09:37 KST: last low-friction prompt sent.
- 2026-06-09 02:33 KST heartbeat: created the W24 focus note. Do not send an
  overnight prompt. The old four-subscription nudge is now closed.
- 2026-06-11 12:03 KST heartbeat: subscription decisions captured and monthly
  review artifacts updated. Do not ask the fast four again unless Bayman
  changes them.
- 2026-06-11 13:03 KST heartbeat: monthly review prompt updated to the narrow
  noisy-bucket pass; no user interruption.
- 2026-06-11 13:33 KST heartbeat: added the noisy-bucket visibility worksheet;
  no user interruption.
- 2026-06-11 15:03 KST heartbeat: cleaned stale subscription-nudge wording;
  keep any future prompt to the current four noisy buckets.
- 2026-06-11 16:03 KST heartbeat: weekly note now points to the worksheet's
  one-line shorthand for low-friction capture.
- 2026-06-11 18:03 KST heartbeat: weekly note now points to the local noisy
  bucket parser; smoke test passed.
- 2026-06-12 07:04 KST heartbeat: noisy-bucket parser smoke test and compile
  check passed; no prompt sent before the morning repeat window.
- 2026-06-12 07:33 KST heartbeat: sent the current four-bucket shorthand prompt;
  do not repeat today unless Bayman responds or asks for it.
- 2026-06-13 00:03 KST heartbeat: new day started, but do not send the
  noisy-bucket prompt overnight; earliest useful repeat window is after 07:30
  KST if Bayman has not already responded.
- 2026-06-13 03:33 KST heartbeat: aligned this weekly note with the current
  blocker: the four noisy-bucket visibility pass, not fixed-obligation
  decisions. No overnight prompt sent.
- 2026-06-13 07:33 KST heartbeat: daily low-friction noisy-bucket prompt due;
  do not repeat today unless Bayman responds or asks for it.
- 2026-06-14 07:33 KST heartbeat: daily low-friction noisy-bucket prompt due;
  do not repeat today unless Bayman responds or asks for it.
- 2026-06-15 07:33 KST heartbeat: daily low-friction noisy-bucket prompt due;
  do not repeat today unless Bayman responds or asks for it.
- 2026-06-15 09:03 KST heartbeat: daily low-friction noisy-bucket prompt sent;
  do not repeat today unless Bayman responds or asks for it.

## After unblock

Next low-friction pass:

- classify `쿠팡(쿠페이)`, `Google Play`, `인터넷상거래`, and `GS25` from
  account pages or aggregate context only where obvious
- confirm debt/fixed-obligation candidates separately before counting them as
  ongoing monthly obligations
- decide whether a two-week delivery + convenience snack cap is worth testing
