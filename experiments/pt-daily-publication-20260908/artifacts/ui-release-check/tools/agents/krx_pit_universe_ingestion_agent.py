#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import os
import sqlite3
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from app.config import get_settings
from tools.agents.lib.agent_contract import attach_contract
from tools.agents.lib.fund_universe_provenance import DEFAULT_DB_PATH, coverage_for_dates, record_snapshot
from tools.agents.lib.krx_openapi_universe import (
    KOSDAQ_DAILY_URL,
    KOSPI_DAILY_URL,
    KrxProviderError,
    KrxUniverseError,
    fetch_market_day,
    parse_api_payload,
    parse_manual_export,
    store_manifest,
    store_raw,
)
from tools.agents.lib.runtime import read_json, write_json


DEFAULT_EVIDENCE_ROOT = ROOT / "state" / "evidence" / "krx-pit-universe"


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def replay_dates(price_artifact: str, database_path: str) -> tuple[list[str], dict]:
    packet = read_json(price_artifact)
    start = str(packet.get("start_date") or "")[:10]
    end = str(packet.get("end_date") or packet.get("latest_replay_date") or "")[:10]
    if not start or not end:
        raise KrxUniverseError("canonical_price_replay_date_range_missing")
    conn = sqlite3.connect(database_path, timeout=30)
    try:
        rows = conn.execute(
            """SELECT DISTINCT date FROM price_bars
               WHERE timeframe='1d' AND date BETWEEN ? AND ?
                 AND (symbol LIKE '%.KS' OR symbol LIKE '%.KQ')
               ORDER BY date""",
            (start, end),
        ).fetchall()
    finally:
        conn.close()
    dates = [str(row[0])[:10] for row in rows if row and row[0]]
    if not dates:
        raise KrxUniverseError("canonical_replay_price_calendar_empty")
    return dates, {"start_date": start, "end_date": end, "price_artifact_run_at": packet.get("run_at")}


def fetch_with_retry(url: str, *, auth_key: str, day: str, timeout: float, retries: int) -> tuple[bytes, dict[str, str]]:
    last: Exception | None = None
    for attempt in range(retries + 1):
        try:
            return fetch_market_day(url, auth_key=auth_key, day=day, timeout=timeout)
        except KrxProviderError as exc:
            last = exc
            if exc.status_code in {401, 403, 429} or attempt >= retries:
                raise
            time.sleep(min(4.0, 0.5 * (2 ** attempt)))
    raise last or KrxProviderError("krx_retry_exhausted")


def ingest_api_day(day: str, *, auth_key: str, evidence_root: Path, timeout: float, retries: int, min_members_per_market: int, db_path: str) -> dict:
    sources = []
    members: set[str] = set()
    for market, url, parser in (
        ("KOSPI", KOSPI_DAILY_URL, "krx_openapi_kospi_daily_json"),
        ("KOSDAQ", KOSDAQ_DAILY_URL, "krx_openapi_kosdaq_daily_json"),
    ):
        raw, headers = fetch_with_retry(url, auth_key=auth_key, day=day, timeout=timeout, retries=retries)
        parsed = parse_api_payload(raw, market=market, expected_date=day, min_members=min_members_per_market)
        overlap = members.intersection(parsed)
        if overlap:
            raise KrxUniverseError(f"cross_market_symbol_conflict:{sorted(overlap)[0]}")
        members.update(parsed)
        sources.append(store_raw(evidence_root, day=day, label=market.lower(), raw=raw, source_url=url, headers=headers, parser=parser, validation_floor=min_members_per_market))
    manifest = store_manifest(evidence_root, day=day, members=sorted(members), sources=sources)
    snapshot = record_snapshot(
        effective_date=day,
        market="KR",
        members=sorted(members),
        source_type="krx_openapi_daily_trade",
        source_url=KOSPI_DAILY_URL,
        retrieved_at=utc_now(),
        raw_ref=str(manifest),
        db_path=db_path,
    )
    return {"date": day, "member_count": len(members), "snapshot_id": snapshot.get("snapshot_id"), "inserted": snapshot.get("inserted")}


def ingest_manual(path: Path, *, day: str, source_url: str, attested_by: str, evidence_root: Path, min_members: int, db_path: str) -> dict:
    if not attested_by.strip():
        raise KrxUniverseError("manual_import_requires_attested_by")
    raw = path.read_bytes()
    members = parse_manual_export(raw, expected_date=day, min_members=min_members)
    source = store_raw(
        evidence_root,
        day=day,
        label="manual-official-export",
        raw=raw,
        source_url=source_url,
        parser="krx_official_export",
        validation_floor=min_members,
    )
    manifest = store_manifest(
        evidence_root,
        day=day,
        members=members,
        sources=[source],
        attestation={"mode": "user_supplied_official_export", "attested_by": attested_by.strip(), "original_filename": path.name},
    )
    snapshot = record_snapshot(
        effective_date=day,
        market="KR",
        members=members,
        source_type="krx_official_listing_history_export",
        source_url=source_url,
        retrieved_at=utc_now(),
        raw_ref=str(manifest),
        db_path=db_path,
    )
    return {"date": day, "member_count": len(members), "snapshot_id": snapshot.get("snapshot_id"), "inserted": snapshot.get("inserted")}


def main() -> None:
    ap = argparse.ArgumentParser(description="Bounded official KRX PIT universe ingestion; no scraping and no order authority.")
    ap.add_argument("--output", default="/tmp/krx_pit_universe_ingestion_latest.json")
    ap.add_argument("--price-artifact", default="/tmp/paper_fund_price_replay_latest.json")
    ap.add_argument("--provenance-db", default=str(DEFAULT_DB_PATH))
    ap.add_argument("--evidence-root", default=str(DEFAULT_EVIDENCE_ROOT))
    ap.add_argument("--max-dates", type=int, default=int(os.getenv("KRX_PIT_MAX_DATES_PER_RUN", "2")))
    ap.add_argument("--timeout", type=float, default=15.0)
    ap.add_argument("--retries", type=int, default=2)
    ap.add_argument("--sleep-seconds", type=float, default=1.0)
    ap.add_argument("--min-members-per-market", type=int, default=100)
    ap.add_argument("--manual-export", default="")
    ap.add_argument("--effective-date", default="")
    ap.add_argument("--official-source-url", default="https://data.krx.co.kr/")
    ap.add_argument("--attested-by", default="")
    args = ap.parse_args()

    run_at = utc_now()
    warnings: list[str] = []
    errors: list[dict[str, str | int | None]] = []
    imported: list[dict] = []
    try:
        dates, calendar = replay_dates(args.price_artifact, get_settings().database_path)
    except Exception as exc:
        dates, calendar = [], {}
        errors.append({"type": type(exc).__name__, "message": str(exc)[:180], "status_code": None})

    before = coverage_for_dates(dates, market="KR", db_path=args.provenance_db) if dates else {"passed": False, "missing_dates": [], "covered_date_count": 0, "required_date_count": 0, "conflicting_date_count": 0}
    missing = list(before.get("missing_dates") or [])
    status = "blocked_input" if errors else "idle"
    auth_key = os.getenv("KRX_OPENAPI_AUTH_KEY", "").strip()

    if not errors and args.manual_export:
        try:
            if not args.effective_date:
                raise KrxUniverseError("manual_import_requires_effective_date")
            imported.append(ingest_manual(Path(args.manual_export), day=args.effective_date, source_url=args.official_source_url, attested_by=args.attested_by, evidence_root=Path(args.evidence_root), min_members=args.min_members_per_market * 2, db_path=args.provenance_db))
            status = "partial_progress"
        except Exception as exc:
            errors.append({"type": type(exc).__name__, "message": str(exc)[:180], "status_code": getattr(exc, "status_code", None)})
            status = "manual_import_failed"
    elif not errors and missing and not auth_key:
        status = "blocked_configuration"
        warnings.append("krx_openapi_auth_key_missing_or_service_not_approved")
    elif not errors and missing:
        for index, day in enumerate(missing[: max(0, args.max_dates)]):
            try:
                imported.append(ingest_api_day(day, auth_key=auth_key, evidence_root=Path(args.evidence_root), timeout=args.timeout, retries=max(0, args.retries), min_members_per_market=args.min_members_per_market, db_path=args.provenance_db))
            except Exception as exc:
                code = getattr(exc, "status_code", None)
                errors.append({"date": day, "type": type(exc).__name__, "message": str(exc)[:180], "status_code": code})
                status = "blocked_configuration" if code in {401, 403} else ("provider_rate_limited" if code == 429 else "provider_error")
                break
            if index + 1 < min(len(missing), args.max_dates):
                time.sleep(max(0.0, args.sleep_seconds))
        if imported and not errors:
            status = "partial_progress"

    after = coverage_for_dates(dates, market="KR", db_path=args.provenance_db) if dates else before
    if after.get("passed") and not after.get("conflicting_date_count"):
        status = "coverage_complete"
    remaining = int(after.get("required_date_count") or 0) - int(after.get("covered_date_count") or 0)
    max_dates = max(1, int(args.max_dates or 1))
    estimated_runs = (max(0, remaining) + max_dates - 1) // max_dates
    summary = {
        "status": status,
        "required_date_count": int(after.get("required_date_count") or 0),
        "covered_date_count": int(after.get("covered_date_count") or 0),
        "remaining_date_count": max(0, remaining),
        "conflicting_date_count": int(after.get("conflicting_date_count") or 0),
        "coverage_passed": bool(after.get("passed")),
        "imported_this_run": len(imported),
        "max_dates_per_run": int(args.max_dates),
        "estimated_runs_remaining": estimated_runs,
        "credential_configured": bool(auth_key),
    }
    next_actions = []
    if status == "blocked_configuration":
        next_actions.append("Apply for the official KRX OPEN API key and KOSPI/KOSDAQ daily-data services, then register KRX_OPENAPI_AUTH_KEY as a secret.")
    elif status == "coverage_complete":
        next_actions.append("Run one canonical D-3Y price replay and admission replay; coverage alone grants no admission authority.")
    elif remaining:
        next_actions.append("Continue bounded official PIT ingestion; keep Fund admission locked until exact coverage is complete.")
    packet = {
        "run_at": run_at,
        "status": status,
        "mode": "official_krx_pit_universe_incremental_ingestion",
        "real_trading": False,
        "authority": "official_data_ingestion_only_no_recommendation_no_orders",
        "source_policy": {
            "provider": "KRX_OPEN_API",
            "scraping_allowed": False,
            "official_api_hosts": ["data-dbg.krx.co.kr"],
            "secret_output_allowed": False,
            "append_only_evidence": True,
        },
        "calendar": calendar,
        "summary": summary,
        "imported": imported,
        "errors": errors,
        "warnings": warnings,
        "next_actions": next_actions,
    }
    contract_status = "ok" if status in {"idle", "partial_progress", "coverage_complete"} else "degraded"
    attach_contract(packet, "krx_pit_universe_ingestion_agent", status=contract_status, outputs={"imported_count": len(imported)}, metrics=summary, warnings=warnings + [str(error.get("message")) for error in errors], next_actions=next_actions)
    write_json(args.output, packet)
    print(json.dumps(packet, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
