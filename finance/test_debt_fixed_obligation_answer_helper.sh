#!/usr/bin/env bash
set -euo pipefail

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$repo_root"

full_output="$(python3 finance/debt_fixed_obligation_answer_helper.py "ongoing, one-off, investigate, cancel, settlement")"
case "$full_output" in
  *"원리금887926 / 이자887926 | ongoing | fixed-obligation candidate"* ) ;;
  * ) echo "missing principal/interest ongoing decision" >&2; exit 1 ;;
esac
case "$full_output" in
  *"롯데캐피탈2506 | one-off | one-off; keep out"* ) ;;
  * ) echo "missing Lotte one-off decision" >&2; exit 1 ;;
esac
case "$full_output" in
  *"신용플러스 / 정보보호서비스 | cancel | service fee decision"* ) ;;
  * ) echo "missing small-service cancel decision" >&2; exit 1 ;;
esac
case "$full_output" in
  *"삼성카드 rows | settlement | exclude from fixed obligations"* ) ;;
  * ) echo "missing Samsung Card settlement decision" >&2; exit 1 ;;
esac

partial_output="$(python3 finance/debt_fixed_obligation_answer_helper.py --show-pending "신용플러스: 취소, 삼성카드: 정산")"
case "$partial_output" in
  *"신용플러스 / 정보보호서비스 | cancel | service fee decision"* ) ;;
  * ) echo "missing labelled Korean small-service cancellation" >&2; exit 1 ;;
esac
case "$partial_output" in
  *"삼성카드 rows | settlement | exclude from fixed obligations"* ) ;;
  * ) echo "missing labelled Korean Samsung settlement" >&2; exit 1 ;;
esac
case "$partial_output" in
  *"원리금887926 / 이자887926 | pending | awaiting Bayman's fixed-obligation decision"* ) ;;
  * ) echo "missing pending principal/interest row" >&2; exit 1 ;;
esac

stdin_output="$(printf '%s\n' '원리금: 진행중' '롯데캐피탈: 일회성' | python3 finance/debt_fixed_obligation_answer_helper.py)"
case "$stdin_output" in
  *"원리금887926 / 이자887926 | ongoing | fixed-obligation candidate"* ) ;;
  * ) echo "missing stdin Korean ongoing decision" >&2; exit 1 ;;
esac
case "$stdin_output" in
  *"롯데캐피탈2506 | one-off | one-off; keep out"* ) ;;
  * ) echo "missing stdin Korean one-off decision" >&2; exit 1 ;;
esac

if python3 finance/debt_fixed_obligation_answer_helper.py "maybe" >/tmp/debt_fixed_obligation_answer_helper.err 2>&1; then
  echo "unsupported debt answer unexpectedly passed" >&2
  exit 1
fi
if ! grep -q "unsupported debt/fixed-obligation answer" /tmp/debt_fixed_obligation_answer_helper.err; then
  echo "unsupported-answer error was not specific" >&2
  cat /tmp/debt_fixed_obligation_answer_helper.err >&2
  exit 1
fi
if grep -q "Traceback" /tmp/debt_fixed_obligation_answer_helper.err; then
  echo "unsupported-answer error leaked a Python traceback" >&2
  cat /tmp/debt_fixed_obligation_answer_helper.err >&2
  exit 1
fi

summary_only_output="$(python3 finance/debt_fixed_obligation_answer_helper.py --summary-only "원리금: 진행중")"
case "$summary_only_output" in
  "Confirmed monthly fixed obligations: ___ KRW, excluding card settlements and duplicate merchant spend" ) ;;
  * ) echo "summary-only output was unexpected" >&2; echo "$summary_only_output" >&2; exit 1 ;;
esac

korean_natural_output="$(python3 finance/debt_fixed_obligation_answer_helper.py --show-pending "원리금: 상환중, 롯데캐피탈: 완납, 신용플러스: 해지")"
case "$korean_natural_output" in
  *"원리금887926 / 이자887926 | ongoing | fixed-obligation candidate"* ) ;;
  * ) echo "missing Korean natural ongoing debt decision" >&2; exit 1 ;;
esac
case "$korean_natural_output" in
  *"롯데캐피탈2506 | closed | closed; keep out"* ) ;;
  * ) echo "missing Korean natural closed debt decision" >&2; exit 1 ;;
esac
case "$korean_natural_output" in
  *"신용플러스 / 정보보호서비스 | cancel | service fee decision"* ) ;;
  * ) echo "missing Korean natural service cancellation" >&2; exit 1 ;;
esac

defer_output="$(python3 finance/debt_fixed_obligation_answer_helper.py --show-pending "대출: 보류, 신용플러스: 나중에, 삼성카드: 보류")"
case "$defer_output" in
  *"대출 buckets | investigate | investigate; keep out"* ) ;;
  * ) echo "missing Korean defer loan-bucket investigation" >&2; exit 1 ;;
esac
case "$defer_output" in
  *"신용플러스 / 정보보호서비스 | investigate | service fee decision"* ) ;;
  * ) echo "missing Korean later service investigation" >&2; exit 1 ;;
esac
case "$defer_output" in
  *"삼성카드 rows | investigate | exclude from fixed obligations"* ) ;;
  * ) echo "missing Korean defer Samsung investigation" >&2; exit 1 ;;
esac

korean_punctuation_output="$(python3 finance/debt_fixed_obligation_answer_helper.py --show-pending "원리금: 상환중、롯데캐피탈: 완납；신용플러스: 해지，삼성카드: 정산")"
case "$korean_punctuation_output" in
  *"원리금887926 / 이자887926 | ongoing | fixed-obligation candidate"* ) ;;
  * ) echo "missing ideographic comma principal/interest decision" >&2; exit 1 ;;
esac
case "$korean_punctuation_output" in
  *"롯데캐피탈2506 | closed | closed; keep out"* ) ;;
  * ) echo "missing Korean semicolon Lotte closed decision" >&2; exit 1 ;;
esac
case "$korean_punctuation_output" in
  *"신용플러스 / 정보보호서비스 | cancel | service fee decision"* ) ;;
  * ) echo "missing fullwidth comma service cancellation" >&2; exit 1 ;;
esac
case "$korean_punctuation_output" in
  *"삼성카드 rows | settlement | exclude from fixed obligations"* ) ;;
  * ) echo "missing Korean punctuation Samsung settlement" >&2; exit 1 ;;
esac

if python3 finance/debt_fixed_obligation_answer_helper.py "삼성카드: 정산, 삼성카드: 수수료" >/tmp/debt_fixed_obligation_answer_helper.err 2>&1; then
  echo "duplicate labelled answer unexpectedly passed" >&2
  exit 1
fi
if ! grep -q "duplicate answer for samsung_card" /tmp/debt_fixed_obligation_answer_helper.err; then
  echo "duplicate-answer error was not specific" >&2
  cat /tmp/debt_fixed_obligation_answer_helper.err >&2
  exit 1
fi

echo "debt_fixed_obligation_answer_helper smoke test passed"
