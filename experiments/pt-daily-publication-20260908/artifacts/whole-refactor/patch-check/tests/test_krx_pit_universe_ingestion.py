from __future__ import annotations

import gzip
import json
import os
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tools.agents.lib.fund_universe_provenance import ProvenanceValidationError, record_snapshot
from tools.agents.lib.krx_openapi_universe import (
    KOSDAQ_DAILY_URL,
    KOSPI_DAILY_URL,
    KrxUniverseError,
    parse_api_payload,
    parse_manual_export,
    store_manifest,
    store_raw,
)
from tools.agents.research_pipeline_agent import official_pit_replay_refresh_needed
from tools.agents.krx_pit_universe_ingestion_agent import ingest_api_day
from unittest.mock import patch


DAY = "2026-07-30"


def payload(code: str, day: str = DAY) -> bytes:
    return json.dumps({"OutBlock_1": [{"BAS_DD": day.replace("-", ""), "ISU_SRT_CD": code}]}).encode()


class KrxPitUniverseTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name) / "evidence"
        self.db = Path(self.tmp.name) / "p.sqlite3"

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def manifest(self) -> tuple[Path, list[str]]:
        kospi_rows = [{"BAS_DD": DAY.replace("-", ""), "ISU_SRT_CD": f"{index:06d}"} for index in range(100)]
        kosdaq_rows = [{"BAS_DD": DAY.replace("-", ""), "ISU_SRT_CD": f"{index:06d}"} for index in range(100, 200)]
        sources = [
            store_raw(self.root, day=DAY, label="kospi", raw=json.dumps({"OutBlock_1": kospi_rows}).encode(), source_url=KOSPI_DAILY_URL, parser="krx_openapi_kospi_daily_json", validation_floor=100),
            store_raw(self.root, day=DAY, label="kosdaq", raw=json.dumps({"OutBlock_1": kosdaq_rows}).encode(), source_url=KOSDAQ_DAILY_URL, parser="krx_openapi_kosdaq_daily_json", validation_floor=100),
        ]
        members = [f"{index:06d}.KS" for index in range(100)] + [f"{index:06d}.KQ" for index in range(100, 200)]
        return store_manifest(self.root, day=DAY, members=members, sources=sources), members

    def test_parser_normalizes_market_suffix_and_rejects_date_mismatch(self) -> None:
        self.assertEqual(parse_api_payload(payload("005930"), market="KOSPI", expected_date=DAY, min_members=1), ["005930.KS"])
        self.assertEqual(parse_api_payload(payload("00104K"), market="KOSPI", expected_date=DAY, min_members=1), ["00104K.KS"])
        with self.assertRaisesRegex(KrxUniverseError, "invalid_krx_symbol_code"):
            parse_api_payload(payload("00104-"), market="KOSPI", expected_date=DAY, min_members=1)
        with self.assertRaisesRegex(KrxUniverseError, "response_date_mismatch"):
            parse_api_payload(payload("005930", "2026-07-29"), market="KOSPI", expected_date=DAY, min_members=1)
        with self.assertRaisesRegex(KrxUniverseError, "duplicate_symbol"):
            parse_api_payload(json.dumps({"OutBlock_1": [{"BAS_DD": "20260730", "ISU_SRT_CD": "005930"}, {"BAS_DD": "20260730", "ISU_SRT_CD": "005930"}]}).encode(), market="KOSPI", expected_date=DAY, min_members=1)

    def test_manual_export_requires_market_and_exact_date(self) -> None:
        raw = "기준일,종목코드,시장구분\n20260730,005930,KOSPI\n20260730,035420,KOSDAQ\n".encode()
        self.assertEqual(parse_manual_export(raw, expected_date=DAY, min_members=2), ["005930.KS", "035420.KQ"])
        with self.assertRaisesRegex(KrxUniverseError, "market_missing"):
            parse_manual_export("기준일,종목코드\n20260730,005930\n".encode(), expected_date=DAY, min_members=1)
        with self.assertRaisesRegex(KrxUniverseError, "duplicate_symbol"):
            parse_manual_export("기준일,종목코드,시장구분\n20260730,005930,KOSPI\n20260730,005930,KOSPI\n".encode(), expected_date=DAY, min_members=1)

    def test_tampered_raw_evidence_cannot_be_authoritative(self) -> None:
        manifest, members = self.manifest()
        packet = json.loads(manifest.read_text())
        raw_path = Path(packet["sources"][0]["raw_path"])
        raw_path.chmod(0o640)
        raw_path.write_bytes(gzip.compress(payload("000660"), mtime=0))
        with self.assertRaisesRegex(ProvenanceValidationError, "raw_evidence_sha256_mismatch"):
            record_snapshot(
                effective_date=DAY, market="KR", members=members,
                source_type="krx_openapi_daily_trade", source_url=KOSPI_DAILY_URL,
                retrieved_at=f"{DAY}T23:00:00+00:00", raw_ref=str(manifest), db_path=self.db,
            )

    def test_verified_manifest_is_append_only_authoritative(self) -> None:
        manifest, members = self.manifest()
        first = record_snapshot(
            effective_date=DAY, market="KR", members=members,
            source_type="krx_openapi_daily_trade", source_url=KOSPI_DAILY_URL,
            retrieved_at=f"{DAY}T23:00:00+00:00", raw_ref=str(manifest), db_path=self.db,
        )
        second = record_snapshot(
            effective_date=DAY, market="KR", members=list(reversed(members)),
            source_type="krx_openapi_daily_trade", source_url=KOSPI_DAILY_URL,
            retrieved_at=f"{DAY}T23:00:00+00:00", raw_ref=str(manifest), db_path=self.db,
        )
        self.assertTrue(first["inserted"])
        self.assertFalse(second["inserted"])

    def test_mocked_official_day_advances_coverage(self) -> None:
        def fake_fetch(url, **_kwargs):
            start = 0 if url == KOSPI_DAILY_URL else 100
            rows = [{"BAS_DD": DAY.replace("-", ""), "ISU_SRT_CD": f"{index:06d}"} for index in range(start, start + 100)]
            return json.dumps({"OutBlock_1": rows}).encode(), {"content-type": "application/json"}

        with patch("tools.agents.krx_pit_universe_ingestion_agent.fetch_with_retry", side_effect=fake_fetch):
            result = ingest_api_day(DAY, auth_key="test-secret", evidence_root=self.root, timeout=1, retries=0, min_members_per_market=100, db_path=str(self.db))
        self.assertEqual(result["member_count"], 200)
        self.assertTrue(result["inserted"])
        manifest_text = next(self.root.rglob("manifest-*.json")).read_text()
        self.assertNotIn("test-secret", manifest_text)

    def test_heavy_replay_unlock_requires_complete_conflict_free_coverage(self) -> None:
        published = {"point_in_time_integrity": {"passed": False}}
        self.assertFalse(official_pit_replay_refresh_needed({"summary": {"coverage_passed": False}}, published))
        self.assertFalse(official_pit_replay_refresh_needed({"summary": {"coverage_passed": True, "conflicting_date_count": 1}}, published))
        self.assertTrue(official_pit_replay_refresh_needed({"summary": {"coverage_passed": True, "conflicting_date_count": 0}}, published))
        self.assertFalse(official_pit_replay_refresh_needed({"summary": {"coverage_passed": True, "conflicting_date_count": 0}}, {"point_in_time_integrity": {"passed": True}}))

    def test_missing_key_is_a_nonfatal_configuration_blocker(self) -> None:
        price_db = Path(self.tmp.name) / "prices.sqlite3"
        conn = sqlite3.connect(price_db)
        conn.execute("CREATE TABLE price_bars(symbol TEXT,date TEXT,timeframe TEXT)")
        conn.executemany("INSERT INTO price_bars VALUES (?,?,?)", [("005930.KS", "2026-07-29", "1d"), ("005930.KS", DAY, "1d")])
        conn.commit(); conn.close()
        price_artifact = Path(self.tmp.name) / "price.json"
        price_artifact.write_text(json.dumps({"start_date": "2026-07-29", "end_date": DAY, "run_at": f"{DAY}T00:00:00+00:00"}))
        output = Path(self.tmp.name) / "ingestion.json"
        env = dict(os.environ)
        env["DATABASE_PATH"] = str(price_db)
        # An explicit empty value prevents app.config from loading a production
        # secret from the repository .env during this isolation test.
        env["KRX_OPENAPI_AUTH_KEY"] = ""
        result = subprocess.run([
            sys.executable, str(Path(__file__).parents[1] / "tools/agents/krx_pit_universe_ingestion_agent.py"),
            "--price-artifact", str(price_artifact), "--provenance-db", str(self.db),
            "--evidence-root", str(self.root), "--output", str(output), "--max-dates", "2",
        ], env=env, text=True, capture_output=True, timeout=20)
        self.assertEqual(result.returncode, 0, result.stderr)
        packet = json.loads(output.read_text())
        self.assertEqual(packet["status"], "blocked_configuration")
        self.assertEqual(packet["summary"]["required_date_count"], 2)
        self.assertFalse(packet["summary"]["credential_configured"])
        def keys(value):
            if isinstance(value, dict):
                return {str(key).lower() for key in value} | set().union(*(keys(item) for item in value.values()))
            if isinstance(value, list):
                return set().union(*(keys(item) for item in value)) if value else set()
            return set()
        self.assertNotIn("auth_key", keys(packet))
        self.assertNotIn("authorization", keys(packet))


if __name__ == "__main__":
    unittest.main()
