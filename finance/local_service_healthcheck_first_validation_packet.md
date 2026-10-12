# Local Service Healthcheck: First Validation Packet

Status: frozen; no-send until owner approval

## Qualified Target

One person the owner already knows who runs at least one VPS, homelab, local
service, backup job, or client automation and has mentioned a relevant concern
within the last 90 days. If they do not meet both conditions, stop without
scoring; an unqualified person is not evidence for or against the hypothesis.

## Exact First Message

```text
내가 로컬 PC나 소규모 VPS용 읽기 전용 헬스체크 아이디어를 검증 중이야.
최근 90일 안에 서비스 장애, 오래된 백업, 방치된 오류 로그, 포트 노출 같은
문제를 뒤늦게 발견한 적 있어? 제품 판매나 실제 점검 요청은 아니고,
서버 정보·로그·화면·접근 권한은 받지 않아. 해당 경험이 있으면 10~15분만
다섯 가지를 물어봐도 될까?
```

No response or refusal is recorded only as `no_observation`; do not follow up
unless the person invites it.

## Questions After Consent

1. 최근 가장 늦게 발견한 서비스·백업·로그·포트 문제는 뭐였어?
2. 지금은 그 문제를 어떻게 확인하고 있고, 가장 귀찮거나 불안한 점은 뭐야?
3. 실제 접속 없이 로컬에서 읽기 전용 보고서가 나오면 도움이 될까, 아니면
   지금 쓰는 무료 도구로 충분해?
4. 필요하다면 일회성 설정·감사, 재사용 스크립트, 반복 점검 중 뭐가 나아?
5. 무료가 아니라면 어떤 형태나 가격이어야 검토할 수 있어? 유료라면 아예
   필요 없다는 답도 괜찮아.

Show only `finance/reports/local_service_healthcheck_demo.md` if requested.
Do not improvise consulting or ask for diagnostic material.

## Anonymous Evidence Record

```text
observation_id: HCV-001
date:
persona_class:
qualified: yes/no
recent_problem_paraphrase:
current_workaround_paraphrase:
preferred_format:
follow_up_allowed: yes/no
scores:
  recent_problem: 0-2
  workaround_dissatisfaction: 0-2
  read_only_fit: 0-2
  urgency: 0-2
  price_or_paid_pilot_signal: 0-2
total: 0-10
label: adopt_hypothesis_for_more_validation / modify_target_or_message / discard_candidate
label_reason:
```

Retain no name, handle, employer, exact quotation, hostname, IP, internal URL,
path, log, screenshot, credential, or customer detail. A raw chat transcript is
not evidence and should not be copied into the workspace.

## Stop and Label

- 7–10 with an explicit paid setup/audit signal: adopt the hypothesis only for
  another approved validation; do not claim a product or recurring revenue.
- 4–6, or 7–10 without payment signal: modify target or message.
- 0–3 with no concrete pain and a sufficient free solution: discard candidate.
- 0–3 with a different concrete pain: modify, not discard.

Stop after HCV-001. A second contact, public post, real host check, or paid
pilot requires new owner approval.
