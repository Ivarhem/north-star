# 2026-W29 Economic Freedom Actions

Date: 2026-07-13

## Recommended focus

Do not start a June review yet. The active unlock remains the narrow May
aggregate visibility pass for four noisy buckets. The latest prompt was
surfaced through heartbeat notification on 2026-07-13 07:33 KST. Do not repeat
today unless Bayman responds or asks for it.

Use the same one-line capture:

```text
쿠팡, 구글플레이, 인터넷상거래, GS25 = intentional / subscription / investigate / habit
```

## Current blocker

The BankSalad baseline, newer one-month May cross-check, subscription decisions,
and local parser are ready. The remaining blocker is Bayman's classification of:

- `쿠팡(쿠페이)`
- `Google Play`
- `인터넷상거래`
- `GS25`

Capture worksheet:

- `finance/noisy_bucket_visibility_pass.md`

Optional parser:

```sh
python3 finance/noisy_bucket_answer_helper.py --show-pending "<reply>"
```

The parser accepts casual English/Korean shorthand such as `monthly`,
`자동 결제`, `인앱 구매`, `온라인 쇼핑`, and `잘 모름`.

## This week's rule

Keep heartbeats quiet unless there is a response to capture, a real blocker, or
a practical artifact to improve. After a response, update only answered rows,
then reflect confirmed classifications in `finance/2026-05_monthly_review.md`.

Only treat a new Bayman message as a classification reply. Do not infer answers
from prior chat history, old heartbeat summaries, or historical nudge logs.

## After unblock

Pick the next smallest pass:

- debt/fixed-obligation verification, or
- a two-week delivery + convenience snack cap decision.
- if Bayman explicitly wants `openbankingd`, use the console-only comparison
  packet in `finance/openbankingd_next_step_decision.md` and the supporting
  notes in `finance/openbankingd_revival_notes.md`; do not run live OAuth or
  banking calls during a heartbeat.
- if finance classification remains blocked and Bayman wants a revenue fallback,
  use `finance/local_service_healthcheck_next_validation.md`; validate one
  conversation before building anything real.

Target-gap guard, when updating the USD 10k baseline:

- Use `finance/usd10k_target_gap_scenarios.md`.
- Count only recurring/passive income rows marked `yes` or conservative
  `partial`; keep active salary and consulting out of financial-independence
  coverage.
