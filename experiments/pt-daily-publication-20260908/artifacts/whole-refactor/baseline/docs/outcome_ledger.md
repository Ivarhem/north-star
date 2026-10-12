# outcome_ledger — 깨끗한 성과 측정층 (2026-07-21)

`tools/agents/outcome_ledger_agent.py`가 만드는 파생 테이블 `outcome_ledger`.
2026-07-21 전체 검토에서 확인된 레거시 성과 집계의 편향(LIMIT 2000 최신-우선 재계산으로
인한 76% 영구 pending, complete/stopped_out 분리 편향, 시간별 재추천 ~50× 중복 가중,
진입가 소스 불일치, 분할 미보정, gross 중심 요약)을 우회하기 위해 원자료
(recommendation_history + price_bars)에서 독립적으로 재계산한다. **레거시 테이블·리포트는
건드리지 않는다.**

## 측정 규약

| 항목 | 규약 |
|---|---|
| 계정 단위 | (symbol, KST 기준 추천일) — 그날 첫 추천 1건만. `n_recs`에 당일 중복 횟수 기록 |
| 진입 | `trade_date` 이후 첫 bar의 공식 종가 (`entry_gap_days`로 갭 기록) |
| 호라이즌 | 고정 1 / 5 / 20 거래 bar. 스탑/타깃 시뮬레이션 없음 (측정과 전략 분리) |
| 벤치마크 | `.KQ`→`^KQ11`, 그 외 KR→`^KS11`, US→`SPY`. 종목과 같은 날짜쌍으로 계산 |
| net | gross − `cost_model.round_trip_cost_bps` (KR 31bp / US 16bp) |
| 완결성 | 청산 bar가 존재할 때만 행 삽입. "pending" = 행 없음 (동결 상태 없음) |
| 재계산 | bar가 야간에 재작성되므로 롤링 `--days 40` 재계산 (INSERT OR REPLACE, 멱등) |
| 데이터 가드 | `suspect_flag`: KR h=1 \|수익\|>31%(가격제한폭 초과) = `limit_break`, 윈도우 내 인접 bar 점프(KR>45%/US>80%) = `window_jump`. 집계에서 제외하되 행은 보존. `ca_flag` = corporate_action_flags 교차 |

## 실행

```bash
# 최초 1회 전수 백필 + 리포트
.venv/bin/python tools/agents/outcome_ledger_agent.py --backfill --report

# 일일 증분 (cron용)
.venv/bin/python tools/agents/outcome_ledger_agent.py --days 40 --report

# 쓰기 없이 확인
.venv/bin/python tools/agents/outcome_ledger_agent.py --backfill --dry-run
```

리포트는 stdout(→cron 로그) + `state/outcome_ledger/summary.json`(원자적 교체)에 기록.
내용: 시장×호라이즌 gross/net 초과수익, KR 일별 코호트 OLS(알파/베타/누적 vs 벤치마크),
주간 테이블, score→초과수익 rank-IC, 액션별 분해, 커버리지/의심행 카운트.

## 제안 crontab (설치는 수동 결정)

```
# outcome_ledger: dedup fixed-horizon net outcomes (KR close 이후 / US close 이후)
50 16 * * 1-5 cd /service/services/paper_trader && .venv/bin/python tools/agents/outcome_ledger_agent.py --days 40 --report >> logs/outcome_ledger_cron.log 2>&1
20 7 * * 2-6 cd /service/services/paper_trader && .venv/bin/python tools/agents/outcome_ledger_agent.py --days 40 --report >> logs/outcome_ledger_cron.log 2>&1
```

## 레거시 수치와 다르게 나오는 이유

- 레거시 "complete-only" 슬라이스는 생존 편향(+), "stopped_out" 슬라이스는 패자 편향(−).
  이 테이블은 전수·고정 호라이즌이므로 둘 사이 어딘가의 정직한 값이 나온다.
- hit% 대신 `exc_win_rate`(벤치마크 대비 승률) 사용 — 레거시 hit은 액션별 정의 3종 혼합
  (watch는 "±3% 이내"라 예측력과 무관).
- KOSDAQ 종목은 ^KS11이 아닌 ^KQ11 대비로 초과수익 계산.

## 알려진 한계

- 종가 체결 가정(슬리피지는 cost_model의 5bp/side 상수) — 소형주 유동성 미반영.
- 최초 백필 dry-run 검증치(2026-07-21): 대상 1,691 종목-일, bar 커버리지 100%,
  완결 4,440행(h1 1,683 / h5 1,584 / h20 1,173), 의심행 11.
