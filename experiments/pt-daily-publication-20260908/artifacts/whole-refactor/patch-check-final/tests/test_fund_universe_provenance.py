from __future__ import annotations

import json
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

from tools.agents.lib.fund_universe_provenance import (
    ProvenanceValidationError,
    canonical_content,
    coverage_for_dates,
    record_snapshot,
    store_summary,
)
from tools.agents.lib.krx_openapi_universe import KOSDAQ_DAILY_URL, KOSPI_DAILY_URL, store_manifest, store_raw


OFFICIAL_URL = KOSPI_DAILY_URL


class FundUniverseProvenanceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = Path(self.tmp.name) / "provenance.sqlite3"
        self.evidence = Path(self.tmp.name) / "evidence"

    def tearDown(self):
        self.tmp.cleanup()

    def add_official(self, day, members):
        kospi = sorted({symbol for symbol in members if symbol.endswith(".KS")})
        kosdaq = sorted({symbol for symbol in members if symbol.endswith(".KQ")})
        sources = []
        if kospi:
            raw = json.dumps({"OutBlock_1": [{"BAS_DD": day.replace("-", ""), "ISU_SRT_CD": symbol[:6]} for symbol in kospi]}).encode()
            sources.append(store_raw(self.evidence, day=day, label="kospi", raw=raw, source_url=KOSPI_DAILY_URL, parser="krx_openapi_kospi_daily_json", validation_floor=1))
        if kosdaq:
            raw = json.dumps({"OutBlock_1": [{"BAS_DD": day.replace("-", ""), "ISU_SRT_CD": symbol[:6]} for symbol in kosdaq]}).encode()
            sources.append(store_raw(self.evidence, day=day, label="kosdaq", raw=raw, source_url=KOSDAQ_DAILY_URL, parser="krx_openapi_kosdaq_daily_json", validation_floor=1))
        manifest = store_manifest(self.evidence, day=day, members=members, sources=sources)
        return record_snapshot(
            effective_date=day,
            market="KR",
            members=members,
            source_type="krx_market_ticker_list",
            source_url=OFFICIAL_URL,
            retrieved_at=f"{day}T23:00:00+00:00",
            raw_ref=str(manifest),
            db_path=self.db,
        )

    def test_canonical_hash_and_insert_are_idempotent(self):
        first = self.add_official("2026-07-30", ["000660.KS", "005930.KS", "000660.KS"])
        second = self.add_official("2026-07-30", ["005930.KS", "000660.KS"])
        self.assertTrue(first["inserted"])
        self.assertFalse(second["inserted"])
        self.assertEqual(first["snapshot_id"], second["snapshot_id"])
        self.assertEqual(store_summary(self.db)["snapshot_count"], 1)

    def test_rejects_tampered_hash_future_date_and_bad_kr_symbol(self):
        with self.assertRaisesRegex(ProvenanceValidationError, "declared_content_sha256_mismatch"):
            record_snapshot(
                effective_date="2026-07-30", market="KR", members=["005930.KS"],
                source_type="krx_market_ticker_list", source_url=OFFICIAL_URL,
                retrieved_at="2026-07-30T23:00:00+00:00", declared_content_sha256="0" * 64,
                raw_ref="not-reached-because-content-hash-fails-first",
                db_path=self.db,
            )
        tomorrow = (date.today() + timedelta(days=1)).isoformat()
        with self.assertRaisesRegex(ProvenanceValidationError, "future_effective_date"):
            self.add_official(tomorrow, ["005930.KS"])
        with self.assertRaisesRegex(ProvenanceValidationError, "kr_symbol_requires_exchange_suffix"):
            self.add_official("2026-07-30", ["005930"])

    def test_non_authoritative_current_observation_never_covers_history(self):
        record_snapshot(
            effective_date="2026-07-30", market="KR", members=["005930.KS"],
            source_type="paper_trader_current_observation", source_url="internal://common-universe",
            retrieved_at="2026-07-30T23:00:00+00:00", db_path=self.db,
        )
        coverage = coverage_for_dates(["2026-07-30"], db_path=self.db)
        self.assertFalse(coverage["passed"])
        self.assertEqual(coverage["covered_date_count"], 0)
        self.assertEqual(store_summary(self.db)["authoritative_validated_snapshot_count"], 0)

    def test_authoritative_snapshot_requires_verified_raw_evidence(self):
        with self.assertRaisesRegex(ProvenanceValidationError, "requires_raw_evidence"):
            record_snapshot(
                effective_date="2026-07-30", market="KR", members=["005930.KS"],
                source_type="krx_openapi_daily_trade", source_url=OFFICIAL_URL,
                retrieved_at="2026-07-30T23:00:00+00:00", db_path=self.db,
            )

    def test_exact_date_coverage_fails_closed_on_gap(self):
        self.add_official("2026-07-29", ["005930.KS"])
        self.add_official("2026-07-31", ["000660.KS"])
        coverage = coverage_for_dates(["2026-07-29", "2026-07-30", "2026-07-31"], db_path=self.db)
        self.assertFalse(coverage["passed"])
        self.assertEqual(coverage["missing_dates"], ["2026-07-30"])

    def test_complete_daily_coverage_preserves_dynamic_membership(self):
        self.add_official("2026-07-29", ["005930.KS"])
        self.add_official("2026-07-30", ["000660.KS", "005930.KS"])
        coverage = coverage_for_dates(["2026-07-29", "2026-07-30"], db_path=self.db)
        self.assertTrue(coverage["passed"])
        self.assertEqual(coverage["membership_by_date"]["2026-07-29"], {"005930.KS"})
        self.assertEqual(coverage["membership_by_date"]["2026-07-30"], {"000660.KS", "005930.KS"})

    def test_conflicting_official_snapshots_for_same_date_fail_closed(self):
        self.add_official("2026-07-30", ["005930.KS"])
        self.add_official("2026-07-30", ["000660.KS", "005930.KS"])
        coverage = coverage_for_dates(["2026-07-30"], db_path=self.db)
        self.assertFalse(coverage["passed"])
        self.assertEqual(coverage["conflicting_dates"], ["2026-07-30"])
        self.assertIn("historical_universe_membership_snapshot_conflict", coverage["blockers"])

    def test_canonical_content_is_order_independent(self):
        _, one = canonical_content("2026-07-30", "KR", ["005930.KS", "000660.KS"])
        _, two = canonical_content("2026-07-30", "KR", ["000660.KS", "005930.KS"])
        self.assertEqual(one, two)


if __name__ == "__main__":
    unittest.main()
