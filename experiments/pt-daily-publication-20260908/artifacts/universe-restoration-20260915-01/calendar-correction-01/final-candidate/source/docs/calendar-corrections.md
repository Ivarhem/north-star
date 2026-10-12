# CR013 닫힌 세션 보완 — 2026-09-15

PT-002/003/008/010의 현재100봉 경로에 한정한다. `exchange_calendars 4.13.2`의 XKRX에 2026-06-03·07-17이 열려 있다는 operator 관측과 공식 휴장 근거를 연결한다. 패키지 업그레이드, 누락 봉 무시 또는 가격 보정은 하지 않는다. 기존146파일 QA는 과거 근거이며 이번 검증은 달력/저장 증거/캐시에 한정한다.

## 근거와 선택

[선거일 공지](https://www.samsungpop.com/ux/kor/customer/notice/notice/noticeViewContent.do?MenuSeqNo=23996)는 2026-05-28 발표, 06-03 주식시장 휴장이다. [제헌절 공지](https://www.samsungpop.com/ux/kor/customer/notice/notice/noticeViewContent.do?MenuSeqNo=24145)는 2026-07-14 발표, 07-17 휴장이다. 삼성증권 시장운영 공지가 인용한 근거는 유가증권·코스닥시장 업무규정 제5조다. [KRX 05-20 공지](https://kind.krx.co.kr/common/disclsviewer.do?acptNo=20260520000110&docno=&method=searchInitInfo)는 **KONEX 범위**의 보조 근거이며 이것만으로 KOSPI/KOSDAQ 전체를 주장하지 않는다. 공급자의 가격 정확성 보증으로 해석하지 않는다.

`configs/xkrx-closed-sessions.example.json`은 **선택 조각**이다. 자동 로드나 기본 정책 변경이 아니다. Operator가 새 최상위 policy.version과 새 calendar_rules.XKRX.version을 선택하고 조각의 `closed_session_exceptions`를 **XKRX에만** 병합한다. 기존 시장별200/200 요청, 1초 간격, retry0, 뉴스/시세/자격/모의 정책과 나머지 달력은 유지한다. 운영 정책 원본을 제품 기본값으로 복사하지 않는다.

## 닫힌 계약

각 거래소 rule의 optional `closed_session_exceptions`는 최대32개다. 항목은 정확히 `date`(ISO YYYY-MM-DD), `state`(closed만), `source_ref`(검토한 비어있지 않은 근거), `reason`(비어있지 않은 이유), `reviewed_at`(시간대가 있고 생성시각 이하인 검토시각)다. 같은 날짜 중복·다른 필드·잘못된 자료형/날짜/개방 선언을 거절한다. reference/reason 각각2000자 이하. 근거의 진실성은 operator 검토 책임이며 문자열이 있다고 외부 검증 완료로 간주하지 않는다.

생성은 패키지 범위/시각/시장 검사를 통과한 원래 세션에 명시된 날짜만 제외한 후 KIS 요청기간을 선택한다. 생성 증거의 `closed_session_corrections`는 원래 package_sessions/hash, 적용 removed_sessions, 전체 선언과 rule_version에 묶인 correction identity를 보존한다. sessions/hash는 실제 사용한 보정 결과다. 이미 패키지에서 휴장이거나 회차 범위 밖인 날짜는 제거0건이어도 선언을 보존한다. 선언 없는/빈 목록은 기존 세션과 증거 형태를 보존한다. 범위가 이동해도 규칙 hash는 변하지 않는다.

전체 선언은 rules_hash 및 기존 policy_hash에 포함된다. evidence_hash/content_hash 검증 외에도 선언과 정책의 정확한 일치, 원래 세션에서의 재적용 결과를 검증한다. 생성 후 분석DB에 저장된 영수증과 동일한 내용만 현재 증거로 인정한다. 캐시 및 stored universe context도 저장된 영수증 hash·규칙·보정 검증 후 이전/현재 세션 일치를 확인한다. 자기 재해시만으로 새 원본을 등록할 수 없다. 이전 정책의 캐시를 새 규칙에 맞춰 사후 수정하거나 이전 요청 시각·시세·게시 영수증을 다시 쓰지 않는다.

변경된 정책 hash를 같은 policy.version으로 `set-policy`하면 기존 명령이 거절한다. Operator는 새 버전 정책을 분석 CLI와 조회DB active policy에 함께 반영해야 한다. 과거 조회 이력을 삭제하지 않으며 새 정책 때문에 이전 게시가 부적격이면 재계산한 성공으로 포장하지 않는다. 새로운 테이블/DDL은 없다.

## 격리 검사와 한계

제품 root에서 기존 Python으로:

```sh
PYTHONDONTWRITEBYTECODE=1 python -B -m unittest tests_terminal.test_calendar_corrections -v
```

합성 패키지는 관측된 두 잘못된 열린 날짜를 포함하고 가격 입력은 이를 제외한다. 나머지 날짜 생성 규칙은 검사 fixture일 뿐 실제 휴일 정본이 아니다. 같은 엄격한100봉 parser가 수정 전 누락 오류/수정 후 통과, 다른 중간 누락·19봉·미래봉·휴장일봉·변조요청 거절을 검증한다. 빈 예외/범위 밖/이미 휴장, 잘못된 선언·증거 제거/치환/재해시, 불변 저장과 정책 변경도 검사한다. 실제100봉 provider 응답·Ubuntu 패키지·배포 후 추천 성공은 operator 별도 검증이다. 보존된 실패 로그에는 원래 실패 응답 날짜가 없어 모든 KR 실패를 이 두 날짜 탓이라고 확정하지 않는다.

최종 고정 후보와 좁은 추가 회귀 명령은 `../../artifacts/universe-restoration-20260915-01/calendar-correction-01/final-candidate/OPERATOR.md`에 있다. UI·실계좌·주문·서비스·예약·실제 시세 호출은 이번 Native 범위가 아니다.
