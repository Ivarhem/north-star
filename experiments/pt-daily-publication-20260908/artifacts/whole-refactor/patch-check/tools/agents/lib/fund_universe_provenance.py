from __future__ import annotations

import hashlib
import json
import sqlite3
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any, Iterable
from urllib.parse import urlparse


ROOT = Path(__file__).resolve().parents[3]
DEFAULT_DB_PATH = ROOT / "state" / "measurement" / "fund_universe_provenance.sqlite3"
SCHEMA_VERSION = 1
AUTHORITATIVE_SOURCE_TYPES = {
    "krx_market_ticker_list",
    "krx_openapi_daily_trade",
    "krx_official_listing_history_export",
}
OFFICIAL_HOSTS = {"data.krx.co.kr", "data-dbg.krx.co.kr", "openapi.krx.co.kr", "kind.krx.co.kr"}


class ProvenanceValidationError(ValueError):
    pass


def _iso_day(value: str) -> str:
    try:
        return date.fromisoformat(str(value)).isoformat()
    except Exception as exc:
        raise ProvenanceValidationError(f"invalid_effective_date:{value}") from exc


def _iso_time(value: str | None) -> str:
    if not value:
        return datetime.now(timezone.utc).isoformat()
    try:
        parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except Exception as exc:
        raise ProvenanceValidationError(f"invalid_retrieved_at:{value}") from exc
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc).isoformat()


def _canonical_members(members: Iterable[Any], market: str) -> list[str]:
    normalized: set[str] = set()
    for raw in members:
        symbol = str(raw.get("symbol") if isinstance(raw, dict) else raw or "").strip().upper()
        if not symbol:
            continue
        if market == "KR" and not symbol.endswith((".KS", ".KQ")):
            raise ProvenanceValidationError(f"kr_symbol_requires_exchange_suffix:{symbol}")
        normalized.add(symbol)
    if not normalized:
        raise ProvenanceValidationError("empty_membership_snapshot")
    return sorted(normalized)


def canonical_content(effective_date: str, market: str, members: Iterable[Any]) -> tuple[list[str], str]:
    day = _iso_day(effective_date)
    market = str(market or "").strip().upper()
    if market not in {"KR", "US"}:
        raise ProvenanceValidationError(f"unsupported_market:{market}")
    symbols = _canonical_members(members, market)
    raw = json.dumps(
        {"schema_version": SCHEMA_VERSION, "effective_date": day, "market": market, "members": symbols},
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    return symbols, hashlib.sha256(raw).hexdigest()


def source_is_authoritative(source_type: str, source_url: str) -> bool:
    host = (urlparse(str(source_url or "")).hostname or "").lower()
    return str(source_type or "") in AUTHORITATIVE_SOURCE_TYPES and host in OFFICIAL_HOSTS


def connect(db_path: str | Path = DEFAULT_DB_PATH) -> sqlite3.Connection:
    path = Path(db_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path, timeout=30)
    conn.row_factory = sqlite3.Row
    conn.executescript(
        """
        PRAGMA journal_mode=WAL;
        CREATE TABLE IF NOT EXISTS snapshots (
          snapshot_id TEXT PRIMARY KEY,
          schema_version INTEGER NOT NULL,
          effective_date TEXT NOT NULL,
          market TEXT NOT NULL,
          source_type TEXT NOT NULL,
          source_url TEXT NOT NULL,
          retrieved_at TEXT NOT NULL,
          content_sha256 TEXT NOT NULL,
          member_count INTEGER NOT NULL,
          authoritative INTEGER NOT NULL,
          validation_status TEXT NOT NULL,
          raw_ref TEXT,
          inserted_at TEXT NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_snapshots_coverage
          ON snapshots(market, effective_date, authoritative, validation_status);
        CREATE TABLE IF NOT EXISTS members (
          snapshot_id TEXT NOT NULL,
          symbol TEXT NOT NULL,
          PRIMARY KEY(snapshot_id, symbol),
          FOREIGN KEY(snapshot_id) REFERENCES snapshots(snapshot_id)
        );
        """
    )
    return conn


def record_snapshot(
    *,
    effective_date: str,
    market: str,
    members: Iterable[Any],
    source_type: str,
    source_url: str,
    retrieved_at: str | None = None,
    declared_content_sha256: str | None = None,
    raw_ref: str | None = None,
    db_path: str | Path = DEFAULT_DB_PATH,
) -> dict[str, Any]:
    day = _iso_day(effective_date)
    retrieved = _iso_time(retrieved_at)
    retrieved_day = datetime.fromisoformat(retrieved).date()
    if date.fromisoformat(day) > min(retrieved_day, datetime.now(timezone.utc).date()):
        raise ProvenanceValidationError(f"future_effective_date:{day}")
    market = str(market or "").strip().upper()
    symbols, content_sha256 = canonical_content(day, market, members)
    if declared_content_sha256 and str(declared_content_sha256).lower() != content_sha256:
        raise ProvenanceValidationError("declared_content_sha256_mismatch")
    authoritative = source_is_authoritative(source_type, source_url)
    if authoritative:
        if not raw_ref:
            raise ProvenanceValidationError("authoritative_snapshot_requires_raw_evidence")
        try:
            from tools.agents.lib.krx_openapi_universe import verify_manifest

            verify_manifest(raw_ref, effective_date=day, market=market, members=symbols, source_type=source_type)
        except ProvenanceValidationError:
            raise
        except Exception as exc:
            raise ProvenanceValidationError(f"authoritative_raw_evidence_invalid:{exc}") from exc
    snapshot_id = hashlib.sha256(
        f"{SCHEMA_VERSION}|{day}|{market}|{source_type}|{source_url}|{content_sha256}".encode("utf-8")
    ).hexdigest()
    inserted_at = datetime.now(timezone.utc).isoformat()
    conn = connect(db_path)
    try:
        existing = conn.execute("SELECT * FROM snapshots WHERE snapshot_id=?", (snapshot_id,)).fetchone()
        if existing:
            return {**dict(existing), "inserted": False, "members": symbols}
        with conn:
            conn.execute(
                """INSERT INTO snapshots
                (snapshot_id,schema_version,effective_date,market,source_type,source_url,retrieved_at,
                 content_sha256,member_count,authoritative,validation_status,raw_ref,inserted_at)
                VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (
                    snapshot_id, SCHEMA_VERSION, day, market, source_type, source_url, retrieved,
                    content_sha256, len(symbols), int(authoritative), "validated", raw_ref, inserted_at,
                ),
            )
            conn.executemany(
                "INSERT INTO members(snapshot_id,symbol) VALUES (?,?)",
                [(snapshot_id, symbol) for symbol in symbols],
            )
        return {
            "snapshot_id": snapshot_id,
            "schema_version": SCHEMA_VERSION,
            "effective_date": day,
            "market": market,
            "source_type": source_type,
            "source_url": source_url,
            "retrieved_at": retrieved,
            "content_sha256": content_sha256,
            "member_count": len(symbols),
            "authoritative": int(authoritative),
            "validation_status": "validated",
            "raw_ref": raw_ref,
            "inserted_at": inserted_at,
            "inserted": True,
            "members": symbols,
        }
    finally:
        conn.close()


def coverage_for_dates(
    replay_dates: Iterable[str], *, market: str = "KR", db_path: str | Path = DEFAULT_DB_PATH
) -> dict[str, Any]:
    required = sorted({_iso_day(day) for day in replay_dates})
    if not required:
        return {
            "passed": False,
            "market": market,
            "required_date_count": 0,
            "covered_date_count": 0,
            "missing_dates": [],
            "snapshot_ids": [],
            "membership_by_date": {},
            "blockers": ["no_replay_dates"],
        }
    conn = connect(db_path)
    try:
        placeholders = ",".join("?" for _ in required)
        rows = conn.execute(
            f"""SELECT * FROM snapshots
                WHERE market=? AND effective_date IN ({placeholders})
                  AND authoritative=1 AND validation_status='validated'
                ORDER BY effective_date, retrieved_at DESC, snapshot_id DESC""",
            [market, *required],
        ).fetchall()
        by_day: dict[str, list[sqlite3.Row]] = {}
        for row in rows:
            by_day.setdefault(row["effective_date"], []).append(row)
        conflicting = sorted(
            day for day, day_rows in by_day.items()
            if len({row["content_sha256"] for row in day_rows}) > 1
        )
        selected: dict[str, sqlite3.Row] = {
            day: day_rows[0] for day, day_rows in by_day.items() if day not in conflicting
        }
        membership_by_date: dict[str, set[str]] = {}
        for day, row in selected.items():
            membership_by_date[day] = {
                item["symbol"]
                for item in conn.execute("SELECT symbol FROM members WHERE snapshot_id=?", (row["snapshot_id"],))
            }
    finally:
        conn.close()
    missing = [day for day in required if day not in selected]
    passed = not missing and not conflicting and len(selected) == len(required)
    return {
        "passed": passed,
        "market": market,
        "policy": "exact_validated_authoritative_snapshot_required_for_every_replay_date",
        "required_date_count": len(required),
        "covered_date_count": len(selected),
        "missing_date_count": len(missing),
        "missing_dates": missing,
        "conflicting_date_count": len(conflicting),
        "conflicting_dates": conflicting,
        "snapshot_ids": [selected[day]["snapshot_id"] for day in required if day in selected],
        "membership_by_date": membership_by_date,
        "blockers": [] if passed else list(dict.fromkeys(
            (["historical_universe_membership_coverage_incomplete"] if missing else [])
            + (["historical_universe_membership_snapshot_conflict"] if conflicting else [])
        )),
    }


def store_summary(db_path: str | Path = DEFAULT_DB_PATH) -> dict[str, Any]:
    conn = connect(db_path)
    try:
        total = conn.execute("SELECT COUNT(*) FROM snapshots").fetchone()[0]
        authoritative = conn.execute("SELECT COUNT(*) FROM snapshots WHERE authoritative=1 AND validation_status='validated'").fetchone()[0]
        dated = conn.execute(
            "SELECT MIN(effective_date), MAX(effective_date) FROM snapshots WHERE authoritative=1 AND validation_status='validated'"
        ).fetchone()
        return {
            "snapshot_count": total,
            "authoritative_validated_snapshot_count": authoritative,
            "authoritative_min_date": dated[0],
            "authoritative_max_date": dated[1],
            "database_path": str(Path(db_path)),
        }
    finally:
        conn.close()
