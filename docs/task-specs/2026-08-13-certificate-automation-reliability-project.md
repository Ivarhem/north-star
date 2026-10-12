# Certificate automation reliability project proposal

Status: First Action Approved — Draft Awaiting One Boundary Answer

## Objective

Define a project inside the owner's actual customer authority: reliable application of certificate changes to IPS and WAF after handoff from other teams.

## Evidence and decision

- Owner evidence: most customers already use professional monitoring/operations automation; the owner owns only IPS/WAF application. Issuance, domain validation, and server/service deployment belong to other teams.
- External evidence: CA/Browser Forum SC-081v3 schedules public TLS maximum validity reduction to 47 days by 2029. Let’s Encrypt recommends validating renewal automation, dynamic timing, deployment, and alerting under shorter lifetimes.
- Decision: approve, change, or reject the project only.
- Primary qualitative proxy: the project is distinct from “another monitoring tool” and directly matches observed customer pain.
- Countermetrics: duplicating incumbent monitoring, building before failure-mode evidence, requiring production credentials, or treating project approval as execution approval.

## Proposed project

- Project: IPS/WAF 인증서 반영 신뢰성 점검킷
- Purpose: verify that a handed-off certificate change is applied to the correct IPS/WAF objects, policies, and nodes, with clear completion evidence and failure/recovery ownership.
- Out of scope: issuance, domain validation, server/service deployment, and ownership of their automation.
- Scope boundary: proposal only. No build, customer contact, device access, certificate/key handling, policy change, or production test.
- Next-stage candidate after approval: separately propose a 10-minute anonymized map of one representative IPS/WAF handoff and its acceptance/completion conditions.

## Prediction and observation

- Prediction: the revised project fits the owner’s customer evidence better than the generic healthcheck and can be judged without discussing an action.
- Falsifier: the owner says it still duplicates incumbent tooling, lacks a concrete buyer/problem boundary, or mixes project and action approval.
- Rollback: close this proposal and return to project selection with no action authority.
- Implementation check: validate ledger and bridge dry rendering.
- Later observation: the owner approved the narrowed IPS/WAF project and then the separate local mapping action, while flagging unclear terms. A plain-language draft was created without systems or customer data; one workflow boundary remains unknown.

## Acceptance

- [x] Previous project is retained only as changed/replaced history.
- [x] One IPS/WAF-only project decision is open with no action authority.
- [x] Project purpose distinguishes assurance from incumbent monitoring/automation.
- [x] No external or production action occurred.

## Project decision history

- Broad project: approved on 2026-08-13, then narrowed before action because it exceeded the owner's customer authority.
- Withdrawn action: self-operated-service lifecycle map; never approved or executed.
- Current verdict: IPS/WAF-only project approved on 2026-08-13.
- Action verdict: approved on 2026-08-14.
- Implementation: local anonymized draft created; confirmed authority boundaries are filled and unknown workflow details remain explicit.
- Observation: direct certificate and private-key registration/replacement on IPS and WAF is confirmed. Historically it was scheduled once during the project; shorter lifetimes make the same path recurring.
- Remaining observation: identify whether completion was proven through management state, real TLS traffic, both, or only a success message.
- Authority: local note only; no access, contact, command, certificate/key handling, or customer-data authority.
