"""Paper-only decision/observation matching. No execution or broker interface."""
import math
from .domain import identity, instant


def evaluate(decisions, observations):
    rows = []
    for decision in decisions:
        row = {"decision_id": decision["decision_id"], "record_id": decision["record_id"],
               "symbol": decision["symbol"], "decided_at": decision["decided_at"], "observed_at": None,
               "net_return_pct": None, "reason": "후속 관측 없음"}
        if (not decision.get("publication_id") or decision.get("qualification") != "eligible"
                or instant(decision["entry_known_at"]) > instant(decision["decided_at"])):
            row["reason"] = "판단 시점의 유효 근거 미확인"
            rows.append(row);continue
        entry, fee = decision.get("entry_price"), decision.get("round_trip_cost_bps")
        if (type(entry) not in (int,float) or not math.isfinite(entry) or entry <= 0
                or type(fee) not in (int,float) or not math.isfinite(fee) or fee < 0):
            row["reason"] = "가격·비용 가정 미확인"
            rows.append(row);continue
        possible = [o for o in observations if o.get("symbol") == decision["symbol"]
                    and o.get("market") == decision.get("market") and o.get("source_ref") and o.get("verified") is True
                    and instant(o["observed_at"]) > instant(decision["decided_at"])]
        if possible:
            observation = min(possible,key=lambda o:instant(o["observed_at"]))
            price = observation.get("price")
            if type(price) in (int,float) and math.isfinite(price) and price > 0:
                row.update(observed_at=observation["observed_at"], net_return_pct=(price/entry-1)*100-fee/100,
                           reason="후속 관측 완료", source_ref=observation["source_ref"])
        rows.append(row)
    return {"id": identity({"decisions":decisions,"observations":observations}), "label": "모의 판단 이후 관측",
            "rows": rows, "summary": f"판단 {len(rows)}건 · 관측 완료 {sum(r['net_return_pct'] is not None for r in rows)}건",
            "limitation": "가정한 진입 가격과 왕복 비용으로 계산했어. 미체결·시장 충격·생존 편향을 모두 반영한 실제 수익률은 아니야."}
