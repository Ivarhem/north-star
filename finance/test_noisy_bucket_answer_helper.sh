#!/usr/bin/env bash
set -euo pipefail

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$repo_root"

full_output="$(python3 finance/noisy_bucket_answer_helper.py "intentional, subscription, investigate, habit")"
case "$full_output" in
  *"쿠팡(쿠페이) | one-off-intentional"* ) ;;
  * ) echo "missing Coupang intentional decision" >&2; exit 1 ;;
esac
case "$full_output" in
  *"Google Play | subscription | move into recurring-charge review"* ) ;;
  * ) echo "missing Google Play subscription decision" >&2; exit 1 ;;
esac
case "$full_output" in
  *"인터넷상거래 | investigate"* ) ;;
  * ) echo "missing internet commerce investigation decision" >&2; exit 1 ;;
esac
case "$full_output" in
  *"GS25 | recurring habit"* ) ;;
  * ) echo "missing GS25 habit decision" >&2; exit 1 ;;
esac

prompt_output="$(python3 finance/noisy_bucket_answer_helper.py --show-pending '쿠팡, 구글플레이, 인터넷상거래, GS25 = intentional / subscription / investigate / habit')"
case "$prompt_output" in
  *"쿠팡(쿠페이) | one-off-intentional"* ) ;;
  * ) echo "missing prompt-format Coupang intentional decision" >&2; exit 1 ;;
esac
case "$prompt_output" in
  *"Google Play | subscription"* ) ;;
  * ) echo "missing prompt-format Google Play subscription decision" >&2; exit 1 ;;
esac
case "$prompt_output" in
  *"인터넷상거래 | investigate"* ) ;;
  * ) echo "missing prompt-format internet commerce investigation decision" >&2; exit 1 ;;
esac
case "$prompt_output" in
  *"GS25 | recurring habit"* ) ;;
  * ) echo "missing prompt-format GS25 habit decision" >&2; exit 1 ;;
esac

pending_output="$(python3 finance/noisy_bucket_answer_helper.py --show-pending "GS25: 습관")"
case "$pending_output" in
  *"쿠팡(쿠페이) | pending | awaiting bucket classification"* ) ;;
  * ) echo "missing pending Coupang row" >&2; exit 1 ;;
esac
case "$pending_output" in
  *"GS25 | recurring habit | candidate for habit cap/test, not subscription savings"* ) ;;
  * ) echo "missing labelled Korean GS25 habit decision" >&2; exit 1 ;;
esac

korean_shorthand_output="$(python3 finance/noisy_bucket_answer_helper.py --show-pending "쿠페이: 구매, 구글 플레이: 구독, 인터넷상거래: 모름, gs: 반복")"
case "$korean_shorthand_output" in
  *"쿠팡(쿠페이) | one-off-intentional"* ) ;;
  * ) echo "missing Korean Coupay purchase shorthand" >&2; exit 1 ;;
esac
case "$korean_shorthand_output" in
  *"Google Play | subscription"* ) ;;
  * ) echo "missing spaced Korean Google Play label" >&2; exit 1 ;;
esac
case "$korean_shorthand_output" in
  *"인터넷상거래 | investigate"* ) ;;
  * ) echo "missing Korean unknown investigation shorthand" >&2; exit 1 ;;
esac
case "$korean_shorthand_output" in
  *"GS25 | recurring habit"* ) ;;
  * ) echo "missing short GS recurring shorthand" >&2; exit 1 ;;
esac

korean_variant_output="$(python3 finance/noisy_bucket_answer_helper.py --show-pending "쿠팡은 의도적, GS25는 습관성")"
case "$korean_variant_output" in
  *"쿠팡(쿠페이) | one-off-intentional"* ) ;;
  * ) echo "missing Korean intentional variant" >&2; exit 1 ;;
esac
case "$korean_variant_output" in
  *"GS25 | recurring habit"* ) ;;
  * ) echo "missing Korean habitual variant" >&2; exit 1 ;;
esac

casual_variant_output="$(python3 finance/noisy_bucket_answer_helper.py --show-pending "쿠팡은 의도한, 인터넷상거래는 일회 구매, GS25는 간식")"
case "$casual_variant_output" in
  *"쿠팡(쿠페이) | one-off-intentional"* ) ;;
  * ) echo "missing Korean intended variant" >&2; exit 1 ;;
esac
case "$casual_variant_output" in
  *"인터넷상거래 | one-off-intentional"* ) ;;
  * ) echo "missing Korean one-time purchase variant" >&2; exit 1 ;;
esac
case "$casual_variant_output" in
  *"GS25 | recurring habit"* ) ;;
  * ) echo "missing Korean snack habit variant" >&2; exit 1 ;;
esac

spaced_casual_output="$(python3 finance/noisy_bucket_answer_helper.py --show-pending "쿠팡은 산 거, 인터넷상거래는 필요한 거")"
case "$spaced_casual_output" in
  *"쿠팡(쿠페이) | one-off-intentional"* ) ;;
  * ) echo "missing spaced Korean bought-it variant" >&2; exit 1 ;;
esac
case "$spaced_casual_output" in
  *"인터넷상거래 | one-off-intentional"* ) ;;
  * ) echo "missing spaced Korean needed-it variant" >&2; exit 1 ;;
esac

keep_variant_output="$(python3 finance/noisy_bucket_answer_helper.py --show-pending "쿠팡은 괜찮아, 구글플레이는 오케이, 인터넷상거래는 킵, GS25는 okay")"
case "$keep_variant_output" in
  *"쿠팡(쿠페이) | one-off-intentional"* ) ;;
  * ) echo "missing Korean okay variant for Coupang" >&2; exit 1 ;;
esac
case "$keep_variant_output" in
  *"Google Play | one-off-intentional"* ) ;;
  * ) echo "missing Korean ok variant for Google Play" >&2; exit 1 ;;
esac
case "$keep_variant_output" in
  *"인터넷상거래 | one-off-intentional"* ) ;;
  * ) echo "missing Korean keep variant for internet commerce" >&2; exit 1 ;;
esac
case "$keep_variant_output" in
  *"GS25 | one-off-intentional"* ) ;;
  * ) echo "missing English okay variant for GS25" >&2; exit 1 ;;
esac

casual_sentence_output="$(python3 finance/noisy_bucket_answer_helper.py --show-pending "쿠팡은 구매임, 구글은 구독이고, 인터넷상거래는 모름이에요, GS25는 간식입니다")"
case "$casual_sentence_output" in
  *"쿠팡(쿠페이) | one-off-intentional"* ) ;;
  * ) echo "missing casual sentence ending for Coupang" >&2; exit 1 ;;
esac
case "$casual_sentence_output" in
  *"Google Play | subscription"* ) ;;
  * ) echo "missing casual sentence ending for Google Play" >&2; exit 1 ;;
esac
case "$casual_sentence_output" in
  *"인터넷상거래 | investigate"* ) ;;
  * ) echo "missing casual sentence ending for internet commerce" >&2; exit 1 ;;
esac
case "$casual_sentence_output" in
  *"GS25 | recurring habit"* ) ;;
  * ) echo "missing casual sentence ending for GS25" >&2; exit 1 ;;
esac

colloquial_sentence_output="$(python3 finance/noisy_bucket_answer_helper.py --show-pending "쿠팡은 산거야, 구글플레이는 구독이네요, 인터넷상거래는 확인 필요야, GS25는 커피야")"
case "$colloquial_sentence_output" in
  *"쿠팡(쿠페이) | one-off-intentional"* ) ;;
  * ) echo "missing colloquial ending for Coupang" >&2; exit 1 ;;
esac
case "$colloquial_sentence_output" in
  *"Google Play | subscription"* ) ;;
  * ) echo "missing colloquial ending for Google Play" >&2; exit 1 ;;
esac
case "$colloquial_sentence_output" in
  *"인터넷상거래 | investigate"* ) ;;
  * ) echo "missing colloquial ending for internet commerce" >&2; exit 1 ;;
esac
case "$colloquial_sentence_output" in
  *"GS25 | recurring habit"* ) ;;
  * ) echo "missing colloquial ending for GS25" >&2; exit 1 ;;
esac

defer_variant_output="$(python3 finance/noisy_bucket_answer_helper.py --show-pending "구글플레이: 보류, 인터넷상거래: 나중에")"
case "$defer_variant_output" in
  *"Google Play | investigate"* ) ;;
  * ) echo "missing Korean defer variant for Google Play" >&2; exit 1 ;;
esac
case "$defer_variant_output" in
  *"인터넷상거래 | investigate"* ) ;;
  * ) echo "missing Korean later variant for internet commerce" >&2; exit 1 ;;
esac

needs_check_output="$(python3 finance/noisy_bucket_answer_helper.py --show-pending "인터넷상거래 확인필요, GS25 간식입니다")"
case "$needs_check_output" in
  *"인터넷상거래 | investigate"* ) ;;
  * ) echo "missing Korean needs-check variant for internet commerce" >&2; exit 1 ;;
esac
case "$needs_check_output" in
  *"GS25 | recurring habit"* ) ;;
  * ) echo "missing casual sentence ending with needs-check variant" >&2; exit 1 ;;
esac

fresh_casual_output="$(python3 finance/noisy_bucket_answer_helper.py --show-pending "쿠팡은 필요했던 거, 구글플레이는 정기결제, 인터넷상거래는 패스, GS25는 커피")"
case "$fresh_casual_output" in
  *"쿠팡(쿠페이) | one-off-intentional"* ) ;;
  * ) echo "missing Korean needed-it variant for Coupang" >&2; exit 1 ;;
esac
case "$fresh_casual_output" in
  *"Google Play | subscription"* ) ;;
  * ) echo "missing Korean recurring-payment variant for Google Play" >&2; exit 1 ;;
esac
case "$fresh_casual_output" in
  *"인터넷상거래 | investigate"* ) ;;
  * ) echo "missing Korean pass variant for internet commerce" >&2; exit 1 ;;
esac
case "$fresh_casual_output" in
  *"GS25 | recurring habit"* ) ;;
  * ) echo "missing Korean coffee habit variant for GS25" >&2; exit 1 ;;
esac

bucket_specific_output="$(python3 finance/noisy_bucket_answer_helper.py --show-pending "쿠팡은 쿠팡 주문, 구글플레이는 게임결제, 인터넷상거래는 생활용")"
case "$bucket_specific_output" in
  *"쿠팡(쿠페이) | one-off-intentional"* ) ;;
  * ) echo "missing Korean Coupang order variant" >&2; exit 1 ;;
esac
case "$bucket_specific_output" in
  *"Google Play | subscription"* ) ;;
  * ) echo "missing Korean game payment subscription variant" >&2; exit 1 ;;
esac
case "$bucket_specific_output" in
  *"인터넷상거래 | one-off-intentional"* ) ;;
  * ) echo "missing Korean household-use variant" >&2; exit 1 ;;
esac

filler_word_output="$(python3 finance/noisy_bucket_answer_helper.py --show-pending "쿠팡은 그냥 산거, 구글플레이는 mostly subscription, GS25는 대부분 간식")"
case "$filler_word_output" in
  *"쿠팡(쿠페이) | one-off-intentional"* ) ;;
  * ) echo "missing filler-word Korean purchase variant for Coupang" >&2; exit 1 ;;
esac
case "$filler_word_output" in
  *"Google Play | subscription"* ) ;;
  * ) echo "missing filler-word English subscription variant for Google Play" >&2; exit 1 ;;
esac
case "$filler_word_output" in
  *"GS25 | recurring habit"* ) ;;
  * ) echo "missing filler-word Korean snack variant for GS25" >&2; exit 1 ;;
esac

english_casual_output="$(python3 finance/noisy_bucket_answer_helper.py --show-pending "coupang: keep, google play: review, internet commerce: unknown, gs25: routine")"
case "$english_casual_output" in
  *"쿠팡(쿠페이) | one-off-intentional"* ) ;;
  * ) echo "missing English keep shorthand for Coupang" >&2; exit 1 ;;
esac
case "$english_casual_output" in
  *"Google Play | investigate"* ) ;;
  * ) echo "missing English review shorthand for Google Play" >&2; exit 1 ;;
esac
case "$english_casual_output" in
  *"인터넷상거래 | investigate"* ) ;;
  * ) echo "missing English unknown shorthand for internet commerce" >&2; exit 1 ;;
esac
case "$english_casual_output" in
  *"GS25 | recurring habit"* ) ;;
  * ) echo "missing English routine shorthand for GS25" >&2; exit 1 ;;
esac

korean_punctuation_output="$(python3 finance/noisy_bucket_answer_helper.py --show-pending "쿠팡: 구매、구글플레이: 구독；인터넷상거래: 모름，GS25: 간식")"
case "$korean_punctuation_output" in
  *"쿠팡(쿠페이) | one-off-intentional"* ) ;;
  * ) echo "missing ideographic comma Coupang shorthand" >&2; exit 1 ;;
esac
case "$korean_punctuation_output" in
  *"Google Play | subscription"* ) ;;
  * ) echo "missing Korean semicolon Google Play shorthand" >&2; exit 1 ;;
esac
case "$korean_punctuation_output" in
  *"인터넷상거래 | investigate"* ) ;;
  * ) echo "missing fullwidth comma internet commerce shorthand" >&2; exit 1 ;;
esac
case "$korean_punctuation_output" in
  *"GS25 | recurring habit"* ) ;;
  * ) echo "missing Korean punctuation GS25 shorthand" >&2; exit 1 ;;
esac

equals_labeled_output="$(python3 finance/noisy_bucket_answer_helper.py --show-pending "쿠팡=구매, 구글플레이=구독, 인터넷상거래=모름, GS25=간식")"
case "$equals_labeled_output" in
  *"쿠팡(쿠페이) | one-off-intentional"* ) ;;
  * ) echo "missing equals-labelled Coupang shorthand" >&2; exit 1 ;;
esac
case "$equals_labeled_output" in
  *"Google Play | subscription"* ) ;;
  * ) echo "missing equals-labelled Google Play shorthand" >&2; exit 1 ;;
esac
case "$equals_labeled_output" in
  *"인터넷상거래 | investigate"* ) ;;
  * ) echo "missing equals-labelled internet commerce shorthand" >&2; exit 1 ;;
esac
case "$equals_labeled_output" in
  *"GS25 | recurring habit"* ) ;;
  * ) echo "missing equals-labelled GS25 shorthand" >&2; exit 1 ;;
esac

stdin_output="$(printf '%s\n' '구글플레이: 구독' '인터넷상거래: 확인' | python3 finance/noisy_bucket_answer_helper.py)"
case "$stdin_output" in
  *"Google Play | subscription"* ) ;;
  * ) echo "missing stdin Google Play subscription decision" >&2; exit 1 ;;
esac
case "$stdin_output" in
  *"인터넷상거래 | investigate"* ) ;;
  * ) echo "missing stdin internet commerce investigate decision" >&2; exit 1 ;;
esac

readme_example_output="$(python3 finance/noisy_bucket_answer_helper.py --show-pending "쿠팡은 의도한, 구글플레이는 구독, 인터넷상거래는 확인, GS25는 간식")"
case "$readme_example_output" in
  *"쿠팡(쿠페이) | one-off-intentional"* ) ;;
  * ) echo "missing README example Coupang decision" >&2; exit 1 ;;
esac
case "$readme_example_output" in
  *"Google Play | subscription"* ) ;;
  * ) echo "missing README example Google Play decision" >&2; exit 1 ;;
esac
case "$readme_example_output" in
  *"인터넷상거래 | investigate"* ) ;;
  * ) echo "missing README example internet commerce decision" >&2; exit 1 ;;
esac
case "$readme_example_output" in
  *"GS25 | recurring habit"* ) ;;
  * ) echo "missing README example GS25 decision" >&2; exit 1 ;;
esac

natural_bucket_output="$(python3 finance/noisy_bucket_answer_helper.py --show-pending "쿠팡은 장본 거, google play: planned purchase, 인터넷상거래는 생활용품, GS25는 군것질")"
case "$natural_bucket_output" in
  *"쿠팡(쿠페이) | one-off-intentional"* ) ;;
  * ) echo "missing natural Korean grocery shorthand for Coupang" >&2; exit 1 ;;
esac
case "$natural_bucket_output" in
  *"Google Play | one-off-intentional"* ) ;;
  * ) echo "missing natural English planned purchase shorthand for Google Play" >&2; exit 1 ;;
esac
case "$natural_bucket_output" in
  *"인터넷상거래 | one-off-intentional"* ) ;;
  * ) echo "missing Korean household goods shorthand for internet commerce" >&2; exit 1 ;;
esac
case "$natural_bucket_output" in
  *"GS25 | recurring habit"* ) ;;
  * ) echo "missing Korean snack shorthand for GS25" >&2; exit 1 ;;
esac

subscription_variant_output="$(python3 finance/noisy_bucket_answer_helper.py --show-pending "쿠팡은 멤버십, 구글플레이는 자동결제, 인터넷상거래는 recurring payment")"
case "$subscription_variant_output" in
  *"쿠팡(쿠페이) | subscription"* ) ;;
  * ) echo "missing Korean membership subscription variant for Coupang" >&2; exit 1 ;;
esac
case "$subscription_variant_output" in
  *"Google Play | subscription"* ) ;;
  * ) echo "missing Korean autopay subscription variant for Google Play" >&2; exit 1 ;;
esac
case "$subscription_variant_output" in
  *"인터넷상거래 | subscription"* ) ;;
  * ) echo "missing English recurring payment variant for internet commerce" >&2; exit 1 ;;
esac

monthly_subscription_output="$(python3 finance/noisy_bucket_answer_helper.py --show-pending "쿠팡은 월정액, 구글플레이는 정기구독, 인터넷상거래는 monthly, GS25는 매달")"
case "$monthly_subscription_output" in
  *"쿠팡(쿠페이) | subscription"* ) ;;
  * ) echo "missing Korean monthly-fee subscription variant for Coupang" >&2; exit 1 ;;
esac
case "$monthly_subscription_output" in
  *"Google Play | subscription"* ) ;;
  * ) echo "missing Korean recurring-subscription variant for Google Play" >&2; exit 1 ;;
esac
case "$monthly_subscription_output" in
  *"인터넷상거래 | subscription"* ) ;;
  * ) echo "missing English monthly subscription variant for internet commerce" >&2; exit 1 ;;
esac
case "$monthly_subscription_output" in
  *"GS25 | subscription"* ) ;;
  * ) echo "missing Korean monthly subscription variant for GS25" >&2; exit 1 ;;
esac

spaced_subscription_output="$(python3 finance/noisy_bucket_answer_helper.py --show-pending "쿠팡은 자동 결제, 구글플레이는 인앱 구매, 인터넷상거래는 앱 구매")"
case "$spaced_subscription_output" in
  *"쿠팡(쿠페이) | subscription"* ) ;;
  * ) echo "missing spaced Korean automatic payment variant for Coupang" >&2; exit 1 ;;
esac
case "$spaced_subscription_output" in
  *"Google Play | subscription"* ) ;;
  * ) echo "missing spaced Korean in-app purchase variant for Google Play" >&2; exit 1 ;;
esac
case "$spaced_subscription_output" in
  *"인터넷상거래 | subscription"* ) ;;
  * ) echo "missing spaced Korean app purchase variant for internet commerce" >&2; exit 1 ;;
esac

uncertain_reply_output="$(python3 finance/noisy_bucket_answer_helper.py --show-pending "구글플레이는 모르겠음, 인터넷상거래는 잘 모름")"
case "$uncertain_reply_output" in
  *"Google Play | investigate"* ) ;;
  * ) echo "missing Korean uncertain variant for Google Play" >&2; exit 1 ;;
esac
case "$uncertain_reply_output" in
  *"인터넷상거래 | investigate"* ) ;;
  * ) echo "missing spaced Korean unknown variant for internet commerce" >&2; exit 1 ;;
esac

extra_natural_output="$(python3 finance/noisy_bucket_answer_helper.py --show-pending "쿠팡은 생필품, 구글플레이는 인앱결제, 인터넷상거래는 먹을 거")"
case "$extra_natural_output" in
  *"쿠팡(쿠페이) | one-off-intentional"* ) ;;
  * ) echo "missing Korean daily-necessities shorthand for Coupang" >&2; exit 1 ;;
esac
case "$extra_natural_output" in
  *"Google Play | subscription"* ) ;;
  * ) echo "missing Korean in-app payment shorthand for Google Play" >&2; exit 1 ;;
esac
case "$extra_natural_output" in
  *"인터넷상거래 | one-off-intentional"* ) ;;
  * ) echo "missing spaced Korean food shorthand for internet commerce" >&2; exit 1 ;;
esac

softened_reply_output="$(python3 finance/noisy_bucket_answer_helper.py --show-pending "쿠팡은 일단 소모품, 구글플레이는 probably subscription, 인터넷상거래는 애매함, GS25는 아마 간식")"
case "$softened_reply_output" in
  *"쿠팡(쿠페이) | one-off-intentional"* ) ;;
  * ) echo "missing softened Korean supplies shorthand for Coupang" >&2; exit 1 ;;
esac
case "$softened_reply_output" in
  *"Google Play | subscription"* ) ;;
  * ) echo "missing probably filler before English subscription" >&2; exit 1 ;;
esac
case "$softened_reply_output" in
  *"인터넷상거래 | investigate"* ) ;;
  * ) echo "missing Korean ambiguous shorthand for internet commerce" >&2; exit 1 ;;
esac
case "$softened_reply_output" in
  *"GS25 | recurring habit"* ) ;;
  * ) echo "missing Korean maybe filler before snack habit" >&2; exit 1 ;;
esac

shopping_reply_output="$(python3 finance/noisy_bucket_answer_helper.py --show-pending "쿠팡은 온라인 쇼핑, 인터넷상거래는 주문한 거")"
case "$shopping_reply_output" in
  *"쿠팡(쿠페이) | one-off-intentional"* ) ;;
  * ) echo "missing Korean online-shopping shorthand for Coupang" >&2; exit 1 ;;
esac
case "$shopping_reply_output" in
  *"인터넷상거래 | one-off-intentional"* ) ;;
  * ) echo "missing Korean ordered-it shorthand for internet commerce" >&2; exit 1 ;;
esac

terse_korean_output="$(python3 finance/noisy_bucket_answer_helper.py --show-pending "쿠팡은 장, 구글플레이는 구독결제, 인터넷상거래는 집안용품, GS25는 야식")"
case "$terse_korean_output" in
  *"쿠팡(쿠페이) | one-off-intentional"* ) ;;
  * ) echo "missing terse Korean groceries shorthand for Coupang" >&2; exit 1 ;;
esac
case "$terse_korean_output" in
  *"Google Play | subscription"* ) ;;
  * ) echo "missing Korean subscription-payment shorthand for Google Play" >&2; exit 1 ;;
esac
case "$terse_korean_output" in
  *"인터넷상거래 | one-off-intentional"* ) ;;
  * ) echo "missing Korean household-goods shorthand for internet commerce" >&2; exit 1 ;;
esac
case "$terse_korean_output" in
  *"GS25 | recurring habit"* ) ;;
  * ) echo "missing Korean late-night-snack shorthand for GS25" >&2; exit 1 ;;
esac

fresh_terse_output="$(python3 finance/noisy_bucket_answer_helper.py --show-pending "쿠팡은 로켓배송, 구글플레이는 불확실, 인터넷상거래는 택배, GS25는 맥주")"
case "$fresh_terse_output" in
  *"쿠팡(쿠페이) | one-off-intentional"* ) ;;
  * ) echo "missing Korean rocket-delivery shorthand for Coupang" >&2; exit 1 ;;
esac
case "$fresh_terse_output" in
  *"Google Play | investigate"* ) ;;
  * ) echo "missing Korean uncertain shorthand for Google Play" >&2; exit 1 ;;
esac
case "$fresh_terse_output" in
  *"인터넷상거래 | one-off-intentional"* ) ;;
  * ) echo "missing Korean parcel-delivery shorthand for internet commerce" >&2; exit 1 ;;
esac
case "$fresh_terse_output" in
  *"GS25 | recurring habit"* ) ;;
  * ) echo "missing Korean beer habit shorthand for GS25" >&2; exit 1 ;;
esac

echo "noisy_bucket_answer_helper smoke test passed"
