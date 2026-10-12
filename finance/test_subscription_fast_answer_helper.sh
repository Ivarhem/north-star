#!/usr/bin/env bash
set -euo pipefail

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$repo_root"

full_output="$(python3 finance/subscription_fast_answer_helper.py "keep, cancel, downgrade now, keep")"
case "$full_output" in
  *"YouTube Premium | keep"* ) ;;
  * ) echo "missing YouTube keep decision" >&2; exit 1 ;;
esac
case "$full_output" in
  *"Netflix | cancel | planned savings after cancellation"* ) ;;
  * ) echo "missing Netflix cancellation savings decision" >&2; exit 1 ;;
esac
case "$full_output" in
  *"Claude | downgrade now | planned savings after downgrade"* ) ;;
  * ) echo "missing Claude downgrade savings decision" >&2; exit 1 ;;
esac
case "$full_output" in
  *"Planned monthly savings: 17,000 KRW + 181 USD before FX/card fees"* ) ;;
  * ) echo "wrong full-answer savings total" >&2; exit 1 ;;
esac

savings_only_output="$(python3 finance/subscription_fast_answer_helper.py --savings-only "cancel, cancel, downgrade now, keep")"
case "$savings_only_output" in
  "Planned monthly savings: 31,900 KRW + 181 USD before FX/card fees" ) ;;
  * ) echo "wrong savings-only output" >&2; exit 1 ;;
esac
case "$savings_only_output" in
  *"|"* )
    echo "savings-only output unexpectedly included table markdown" >&2
    exit 1
    ;;
esac

partial_output="$(python3 finance/subscription_fast_answer_helper.py "investigate, keep")"
case "$partial_output" in
  *"YouTube Premium | investigate"* ) ;;
  * ) echo "missing partial YouTube investigation decision" >&2; exit 1 ;;
esac
case "$partial_output" in
  *"Netflix | keep"* ) ;;
  * ) echo "missing partial Netflix keep decision" >&2; exit 1 ;;
esac
case "$partial_output" in
  *"Planned monthly savings: 0 KRW + 0 USD before FX/card fees"* ) ;;
  * ) echo "wrong partial-answer savings total" >&2; exit 1 ;;
esac

pending_output="$(python3 finance/subscription_fast_answer_helper.py --show-pending "Netflix: cancel")"
case "$pending_output" in
  *"YouTube Premium | pending | awaiting Bayman's subscription decision"* ) ;;
  * ) echo "missing pending YouTube row" >&2; exit 1 ;;
esac
case "$pending_output" in
  *"Netflix | cancel | planned savings after cancellation"* ) ;;
  * ) echo "missing Netflix cancellation in pending output" >&2; exit 1 ;;
esac
case "$pending_output" in
  *"Claude | pending | awaiting Bayman's subscription decision"* ) ;;
  * ) echo "missing pending Claude row" >&2; exit 1 ;;
esac
case "$pending_output" in
  *"ChatGPT | pending | awaiting Bayman's subscription decision"* ) ;;
  * ) echo "missing pending ChatGPT row" >&2; exit 1 ;;
esac

stdin_output="$(printf '%s\n' 'Netflix: cancel' 'YouTube Premium: keep' | python3 finance/subscription_fast_answer_helper.py)"
case "$stdin_output" in
  *"YouTube Premium | keep"* ) ;;
  * ) echo "missing stdin YouTube keep decision" >&2; exit 1 ;;
esac
case "$stdin_output" in
  *"Netflix | cancel | planned savings after cancellation"* ) ;;
  * ) echo "missing stdin Netflix cancellation decision" >&2; exit 1 ;;
esac
case "$stdin_output" in
  *"Planned monthly savings: 17,000 KRW + 0 USD before FX/card fees"* ) ;;
  * ) echo "wrong stdin savings total" >&2; exit 1 ;;
esac

labeled_output="$(python3 finance/subscription_fast_answer_helper.py "$(cat <<'ANSWERS'
YouTube Premium: cancel
Netflix: investigate
Claude: later
ChatGPT: keep
ANSWERS
)")"
case "$labeled_output" in
  *"YouTube Premium | cancel | planned savings after cancellation"* ) ;;
  * ) echo "missing labelled YouTube cancellation decision" >&2; exit 1 ;;
esac
case "$labeled_output" in
  *"Netflix | investigate"* ) ;;
  * ) echo "missing labelled Netflix investigation decision" >&2; exit 1 ;;
esac
case "$labeled_output" in
  *"Claude | later"* ) ;;
  * ) echo "missing labelled Claude later decision" >&2; exit 1 ;;
esac
case "$labeled_output" in
  *"Planned monthly savings: 14,900 KRW + 0 USD before FX/card fees"* ) ;;
  * ) echo "wrong labelled-answer savings total" >&2; exit 1 ;;
esac

labelled_partial_output="$(python3 finance/subscription_fast_answer_helper.py "Netflix: cancel")"
case "$labelled_partial_output" in
  *"Netflix | cancel | planned savings after cancellation"* ) ;;
  * ) echo "missing labelled partial Netflix cancellation decision" >&2; exit 1 ;;
esac
case "$labelled_partial_output" in
  *"YouTube Premium"* )
    echo "labelled partial Netflix answer was incorrectly applied to YouTube" >&2
    exit 1
    ;;
esac
case "$labelled_partial_output" in
  *"Planned monthly savings: 17,000 KRW + 0 USD before FX/card fees"* ) ;;
  * ) echo "wrong labelled partial savings total" >&2; exit 1 ;;
esac

out_of_order_labeled_output="$(python3 finance/subscription_fast_answer_helper.py "Netflix: cancel, YouTube Premium: keep")"
case "$out_of_order_labeled_output" in
  *"YouTube Premium | keep"* ) ;;
  * ) echo "missing out-of-order labelled YouTube keep decision" >&2; exit 1 ;;
esac
case "$out_of_order_labeled_output" in
  *"Netflix | cancel | planned savings after cancellation"* ) ;;
  * ) echo "missing out-of-order labelled Netflix cancellation decision" >&2; exit 1 ;;
esac
case "$out_of_order_labeled_output" in
  *"Planned monthly savings: 17,000 KRW + 0 USD before FX/card fees"* ) ;;
  * ) echo "wrong out-of-order labelled savings total" >&2; exit 1 ;;
esac

chatgpt_confirmed_output="$(python3 finance/subscription_fast_answer_helper.py "ChatGPT: confirmed")"
case "$chatgpt_confirmed_output" in
  *"ChatGPT | keep | confirmed recurring subscription"* ) ;;
  * ) echo "missing ChatGPT confirmed keep decision" >&2; exit 1 ;;
esac

chatgpt_prompt_phrase_output="$(python3 finance/subscription_fast_answer_helper.py "ChatGPT: keep confirmed unless changed")"
case "$chatgpt_prompt_phrase_output" in
  *"ChatGPT | keep | confirmed recurring subscription"* ) ;;
  * ) echo "missing ChatGPT prompt phrase keep decision" >&2; exit 1 ;;
esac

chatgpt_unchanged_output="$(python3 finance/subscription_fast_answer_helper.py "ChatGPT: unchanged")"
case "$chatgpt_unchanged_output" in
  *"ChatGPT | keep | confirmed recurring subscription"* ) ;;
  * ) echo "missing ChatGPT unchanged keep decision" >&2; exit 1 ;;
esac

chatgpt_korean_confirmed_output="$(python3 finance/subscription_fast_answer_helper.py "챗지피티 확인")"
case "$chatgpt_korean_confirmed_output" in
  *"ChatGPT | keep | confirmed recurring subscription"* ) ;;
  * ) echo "missing Korean ChatGPT confirmed keep decision" >&2; exit 1 ;;
esac

korean_labeled_output="$(python3 finance/subscription_fast_answer_helper.py "$(cat <<'ANSWERS'
유튜브 프리미엄 취소
넷플 확인
클로드 나중에
챗지피티 유지
ANSWERS
)")"
case "$korean_labeled_output" in
  *"YouTube Premium | cancel | planned savings after cancellation"* ) ;;
  * ) echo "missing Korean-labelled YouTube cancellation decision" >&2; exit 1 ;;
esac
case "$korean_labeled_output" in
  *"Netflix | investigate"* ) ;;
  * ) echo "missing Korean-labelled Netflix investigation decision" >&2; exit 1 ;;
esac
case "$korean_labeled_output" in
  *"Claude | later"* ) ;;
  * ) echo "missing Korean-labelled Claude later decision" >&2; exit 1 ;;
esac
case "$korean_labeled_output" in
  *"Planned monthly savings: 14,900 KRW + 0 USD before FX/card fees"* ) ;;
  * ) echo "wrong Korean-labelled savings total" >&2; exit 1 ;;
esac

korean_compact_youtube_output="$(python3 finance/subscription_fast_answer_helper.py "유튜브프리미엄 취소")"
case "$korean_compact_youtube_output" in
  *"YouTube Premium | cancel | planned savings after cancellation"* ) ;;
  * ) echo "missing compact Korean YouTube Premium cancellation decision" >&2; exit 1 ;;
esac

korean_cancel_synonym_output="$(python3 finance/subscription_fast_answer_helper.py "넷플 해지")"
case "$korean_cancel_synonym_output" in
  *"Netflix | cancel | planned savings after cancellation"* ) ;;
  * ) echo "missing Korean Netflix 해지 cancellation decision" >&2; exit 1 ;;
esac

claude_short_downgrade_output="$(python3 finance/subscription_fast_answer_helper.py "클로드 다운")"
case "$claude_short_downgrade_output" in
  *"Claude | downgrade now | planned savings after downgrade"* ) ;;
  * ) echo "missing short Korean Claude downgrade decision" >&2; exit 1 ;;
esac

chatgpt_mixed_korean_output="$(python3 finance/subscription_fast_answer_helper.py "챗GPT 유지")"
case "$chatgpt_mixed_korean_output" in
  *"ChatGPT | keep | confirmed recurring subscription"* ) ;;
  * ) echo "missing mixed Korean ChatGPT keep decision" >&2; exit 1 ;;
esac

korean_topic_particle_output="$(python3 finance/subscription_fast_answer_helper.py "$(cat <<'ANSWERS'
유튜브는 취소
넷플은요 확인
클로드는 나중에
챗지피티는 유지
ANSWERS
)")"
case "$korean_topic_particle_output" in
  *"YouTube Premium | cancel | planned savings after cancellation"* ) ;;
  * ) echo "missing Korean topic-particle YouTube cancellation decision" >&2; exit 1 ;;
esac
case "$korean_topic_particle_output" in
  *"Netflix | investigate"* ) ;;
  * ) echo "missing Korean topic-particle Netflix investigation decision" >&2; exit 1 ;;
esac
case "$korean_topic_particle_output" in
  *"Claude | later"* ) ;;
  * ) echo "missing Korean topic-particle Claude later decision" >&2; exit 1 ;;
esac
case "$korean_topic_particle_output" in
  *"ChatGPT | keep | confirmed recurring subscription"* ) ;;
  * ) echo "missing Korean topic-particle ChatGPT keep decision" >&2; exit 1 ;;
esac

if python3 finance/subscription_fast_answer_helper.py "maybe" >/tmp/subscription_fast_answer_helper.err 2>&1; then
  echo "unsupported answer unexpectedly passed" >&2
  exit 1
fi
if ! grep -q "unsupported YouTube/Netflix answer" /tmp/subscription_fast_answer_helper.err; then
  echo "unsupported-answer error was not specific" >&2
  cat /tmp/subscription_fast_answer_helper.err >&2
  exit 1
fi
if grep -q "Traceback" /tmp/subscription_fast_answer_helper.err; then
  echo "unsupported-answer error leaked a Python traceback" >&2
  cat /tmp/subscription_fast_answer_helper.err >&2
  exit 1
fi

if python3 finance/subscription_fast_answer_helper.py "Netflix: keep, Netflix: cancel" >/tmp/subscription_fast_answer_helper.err 2>&1; then
  echo "duplicate labelled answer unexpectedly passed" >&2
  exit 1
fi
if ! grep -q "duplicate answer for netflix" /tmp/subscription_fast_answer_helper.err; then
  echo "duplicate-answer error was not specific" >&2
  cat /tmp/subscription_fast_answer_helper.err >&2
  exit 1
fi
if grep -q "Traceback" /tmp/subscription_fast_answer_helper.err; then
  echo "duplicate-answer error leaked a Python traceback" >&2
  cat /tmp/subscription_fast_answer_helper.err >&2
  exit 1
fi

echo "subscription_fast_answer_helper smoke test passed"
