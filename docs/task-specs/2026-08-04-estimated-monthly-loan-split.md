# Task Spec: Estimated monthly loan split

Date: 2026-08-04
Status: Complete

## Goal

은행 명세에서 원금/이자 분리가 곤란한 상황에서 사용자가 승인한 추정 방식으로 최근 월 대출 납입액을 원금과 이자로 나누고, 불확실성을 보존한 채 폴스타의 단일 확인 행동을 종료한다.

## Context

- Current behavior: 현금흐름 분류는 월 대출 원금/이자 구분을 기다리며 owner action이 4회 알림 후 open 상태다.
- Desired behavior: 실제 납입액 범위의 추정 분리와 추가 이자 민감도를 별도로 기록하고 자동 재촉을 중단한다.
- Relevant systems: `finance/north_star_status.json`, `finance/NEXT_ACTION.md`, North Star validator.

## Constraints

- Preserve: aggregate-only, 계좌번호 미기록, 은행 검증값과 추정값 구분, 과거 BankSalad 금액과의 정확 대사 주장 금지.
- Avoid: 변동금리·일할계산·마이너스통장 원금상환액을 임의 확정.
- Assumptions: 현재 잔액×표시 연이율÷12를 월 이자로 반올림하고, 알려진 월 납입액에서 차감한 값을 원금으로 본다. 케이뱅크 만기일시는 원금 0원으로 본다.

## Acceptance Criteria

- [x] 알려진 납입액 1,787,000원이 추정 원금 1,313,031원과 추정 이자 473,969원으로 정확히 합산된다.
- [x] 마이너스통장 2건의 추정 이자 23,730원은 납입 의무가 아닌 sensitivity로 분리된다.
- [x] 모든 파생 수치에 bank-unverified/estimated와 기준일이 기록되고 계좌번호는 남지 않는다.
- [x] owner action은 authorized estimate로 종료되고 cashflow track은 새 aggregate evidence 전까지 비자동 상태가 된다.
- [x] 3회 내 종료 실험은 4번째 알림에서 종료된 실패 관측으로 평가한다.
- [x] North Star validator와 JSON 구문 검사가 통과한다.

## Plan

- 추정 산식과 범위를 aggregate note로 기록한다.
- operating status의 metric/evidence/action/track/improvement evaluation을 갱신한다.
- NEXT_ACTION에서 반복 질문을 제거하고 다음 증거 trigger만 남긴다.

## Verification

- `python3 finance/validate_north_star_status.py`
- JSON readback과 합계 invariant 검사
- 계좌번호 패턴 및 open owner action 부재 검사

## Rollback

세 파일을 변경 전 내용으로 되돌린다. 추정치는 외부 계정이나 결제 상태를 변경하지 않는다.

## Evaluation

- Changed: aggregate estimate note, operating status metric/evidence/track/action, improvement-trial rejection, and next-action routing.
- Verified: arithmetic invariants, JSON parse, North Star validator, no stored account-number pattern, and no open cashflow prompt.
- Acceptance: all criteria pass.
- Remaining risk: actual bank daily accrual and revolving principal payments are unknown; the estimate does not exactly reconcile the historical export bucket.
