"""Synthetic data only. No market/API/account reads."""
from copy import deepcopy
from terminal.domain import SCHEMA, GATES, identity
from terminal.ingestion import normalize

NOW = "2026-09-09T04:00:00+00:00"


def envelope(run="synthetic-run-1"):
    return {"schema": SCHEMA, "synthetic": True, "run_id": run,
            "started_at": "2026-09-09T03:55:00+00:00", "completed_at": "2026-09-09T03:59:00+00:00",
            "strategy_version": "evidence-projection-v1", "scopes": {"issues": "complete", "recommendations": "unknown", "gainers": "unknown"},
            "sources": [{"source_id": "news", "kind": "article", "source_ref": "https://example.invalid/news/1", "raw": "합성 기업의 공급 확대 발표", "title": "합성 공급 확대 발표", "published_at": "2026-09-09T03:00:00+00:00", "collected_at": "2026-09-09T03:10:00+00:00", "precision": "timestamp", "market": "KR"},
                        {"source_id": "price", "kind": "daily_bar", "source_ref": "synthetic:price/1", "raw": price_raw(), "symbol":"합성기업A", "provider":"synthetic", "currency":"KRW", "unit":"price_per_share", "provider_delay_seconds":0, "collected_at":NOW, "trading_day": "2026-09-08", "precision": "date", "market": "KR", "exchange": "XKRX", "timezone": "Asia/Seoul"}],
            "records": [{"record_id": "issue-1", "scope": "issues", "stage_execution_id": "synthetic-issue-stage", "title": "공급 확대 발표와 수요 검증", "symbol": "합성기업A", "market": "KR", "source_ids": ["news", "price"],
                         "facts": [{"text": "회사가 공급 확대 계획을 발표했어.", "source_ids": ["news"]}, {"text": "가격 71,000원", "source_ids": ["price"]}],
                         "counterevidence": [{"text": "계획 발표만으로 실제 수요 증가를 확인할 수 없어.", "source_ids": ["news"]}],
                         "hypotheses": [{"text": "실제 주문 증가가 뒤따르면 매출에 영향을 줄 수 있어.", "source_ids": ["news"]}],
                         "events": [{"text": "공급 확대 발표 → 고객 주문 확인 → 실적 관측", "source_ids": ["news"]}]}]}


def gates(raw):
    normalized = normalize(raw)
    digest = identity({"sources": normalized["sources"], "records": normalized["records"]})
    raw["gate_assessments"] = {g: {"state": "pass", "run_id": raw["run_id"], "input_hash": digest, "stage_execution_id": "synthetic-"+g} for g in GATES}
    return raw


def verified_policy(default):
    p = deepcopy(default)
    p["version"] = "synthetic-calendar-test-only"
    p["calendars"] = {"XKRX": {"version": "synthetic-v1", "source_ref": "synthetic:test-calendar", "market": "KR", "timezone": "Asia/Seoul", "valid_until": "2026-09-10T06:00:00+00:00", "sessions": [{"trading_day": f"2026-09-{i:02d}", "close": f"2026-09-{i:02d}T06:30:00+00:00"} for i in range(1,10)]}}
    instrument={"market":"KR","exchange":"XKRX","timezone":"Asia/Seoul","currency":"KRW"}
    p["price_contracts"]={"synthetic":{"version":"synthetic-price-v1","source_ref":"synthetic:provider-contract","unit":"price_per_share","max_age_seconds":345600,"max_provider_delay_seconds":900,"allowed_source_prefixes":["synthetic:price/"],"instruments":{name:instrument for name in ("합성기업A","합성기업A 아주 긴 한국어 종목 이름")}}}
    return p


def price_raw(values=None):
    values=values or [100,101,102,103,104,111]
    return {"observations":[{"at":f"2026-09-{i+3:02d}T00:00:00Z","trading_day":f"2026-09-{i+3:02d}","close":v,"volume":100000} for i,v in enumerate(values)]}


def produced(run="synthetic-produced",values=None):
    from terminal.producer import produce
    raw=envelope(run)
    raw["sources"][1]["raw"]=price_raw(values)
    raw["scopes"]={s:"complete" for s in ("recommendations","issues","gainers")}
    return produce(dict(raw,schema="pt.source_bundle.v1"))
