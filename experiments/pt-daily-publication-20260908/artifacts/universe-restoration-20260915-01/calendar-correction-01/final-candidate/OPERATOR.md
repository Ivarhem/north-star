# CR013 calendar correction 인계

이번 기준은 **실제 배포146파일** manifest `f8d5c26d13853f64f94a9f23d8fb5da2a507197dac15b8a92fa3776b8438c901`이다. 새 후보 hash는 `release.json`, 정확 변경은 `changed-files.json`, 나머지141파일의 동일 hash는 `unchanged-source.json`에 있다. 앞선 review-01 후보/Ubuntu39·Node7·config37 결과를 덮지 않았다. 이 QA에는 실제100봉 KR 응답이 없었다.

## 집중 재현

새 소스와 공개 근거만 가져간다. 운영 DB/credentials/cache/state를 검증 환경에 복사하지 않는다. 기존 Python3.12와 이미 설치된 의존성을 사용한다. 새 설치/시장호출/Chrome은 필요 없다. 후보를 격리 디렉터리에 안전하게 풀고 아래를 실행한다.

```sh
cd "$QA/paper-trader"
export PYTHONDONTWRITEBYTECODE=1
"$PYTHON" -B -m unittest tests_terminal.test_calendar_corrections -v
"$PYTHON" -B -m unittest \
 tests_terminal.test_autonomy.Autonomy.test_calendar_rolls_next_day_without_changing_stable_policy_or_prior_issue_validity \
 tests_terminal.test_autonomy.Autonomy.test_calendar_missing_tampered_future_and_identity_only_block_prices \
 tests_terminal.test_autonomy.Autonomy.test_calendar_self_rehashed_forgery_is_not_a_registered_receipt \
 tests_terminal.test_autonomy.Autonomy.test_calendar_supported_nontrading_end_date_is_not_last_session_expiry \
 tests_terminal.test_autonomy.Autonomy.test_alias_version_and_timezone_identity_fail_closed \
 tests_terminal.test_universe.UniverseCycle.test_wide_actual_path_atomic_coverage_readonly_and_names \
 tests_terminal.test_universe.UniverseCycle.test_success_cache_keeps_times_next_session_requires_new_input \
 tests_terminal.test_universe.UniverseCycle.test_additive_metadata_migration_and_explicit_read_policy_activation -v
```

Native 결과는 Python3.14.7에서 신규7+영향8=15통과다. 경고는 기존 FastAPI/Starlette deprecated API이며 실패0. 새로운 패키지 실제날짜 검증이나 실제 공급자 성공으로 세지 않는다. 합성100봉 테스트는 두 공식 날짜가 열린 패키지형 입력에서 원래 오류를 재현하고 같은 파서의 통과/다른 누락 거절을 대조한다. `official-closure-evidence.json`은 operator가 제공한 공식 근거이며 Native가 다시 접속한 자료가 아니다. 실패 응답 원본 날짜가 보존되지 않아 모든 운영 실패의 원인을 확정한 것은 아니다.

## 정책 선택과 전환 — operator만 실행

1. 실행 중인 guarded 회차를 이 패치 때문에 강제중지하거나 변경하지 않는다. 운영자가 적절한 전환 시점을 결정한다. 기존 코드146, 운영 policy/input, readDB active-policy metadata와 일관된 데이터 백업을 유지한다.
2. `configs/xkrx-closed-sessions.example.json`은 **비자동 선택 조각**이다. 현재 `operator-terminal-universe-20260915-v1`을 제품 기본값으로 복사하지 않는다. Operator가 새 최상위 version과 새 XKRX rule.version을 정하고, XKRX rule에만 조각을 병합한다. Nasdaq/XNYS/XASE와 기타 계약은 바꾸지 않는다. KR200+US200, 간격1초, retry0,1800초 supervisor 및 시세전용 credential/cache 경로를 보존한다.
3. 승인된 로컬 source-only 교체 전에 배포 source146 hash를 대조한다. `patch.diff`는146→후보, `rollback.diff`는후보→146이다. 격리 복사본에서 `patch -E -p1 --batch -i <절대patch경로>`와 rollback의 모든hash 복원이 검증됐다. 원본 데이터·정책은 패치에 없다.
4. 새 선택정책을 `<selected-root>/configs/terminal-policy.json`에서 분석과 조회가 동일하게 참조하게 하고 `python -B -m terminal.cli --root <selected-root> set-policy`를 실행한다. 같은version/다른hash 거절을 우회하지 않는다. readDB policy_hash가 선택한 `terminal.domain.identity(service.load_policy(...))`와 같은지 확인한다. **추가 DDL/테이블/초기화 명령은 없다.** 기존6개 universe metadata와 과거 달력·시도·시세·게시를 보존한다.
5. 설치된4.13.2와 선택정책으로 새 회차 달력을 생성한 결과에서 두 날짜는 package_sessions/removed_sessions에는 있고 effective sessions에는 없는지, 선언/ref/reviewed_at/correction identity/rules_hash가 정확한지 확인한다. 보정 선언이 이미 범위 밖인 미래 회차는 removed0이 정상이며 rules_hash는 불변이다. Native fixture는 이 설치본 검증을 대신하지 않는다.
6. 다음 bounded 운영 회차는 operator가 판단한다. 기존 정상적인 제한/쿨다운을 유지한다. 실제 요청기간·응답 거래일·정확소속·100봉/부족이력·정책 hash·가격입력/자격/추천 게시/coverage를 각각 확인한다. 정상0·진짜짧은이력·설명되지 않은 누락·수집실패를 이 보정 하나로 성공 처리하지 않는다. 반복 재시도나 새 예약을 만들지 않는다.

롤백은 source146과 **원래 선택정책·그 버전의 set-policy**를 같이 되돌린다. 새 달력·후보 이력은 삭제하지 않는다. 옛 코드가 보정필드를 모르더라도 옛규칙과 다른 hash의 보정캐시는 사용할 수 없다. 기존 metadata는 그대로 두고 원장/DB 전체 복원이나 과거 게시 재생성으로 롤백하지 않는다. 그146 달력에는 알려진 두 휴장 누락이 있으므로 롤백 자체가 KR 가격 복구가 아니다.

실제 Ubuntu QA·운영 배포·시세/추천 회복·전체시장 커버리지·투자성과는 모두 이번 Native 완료와 별개다. UI 파일/시각 harness는 불변이며 사용자 유예인 Chrome을 재실행하지 않았다.
