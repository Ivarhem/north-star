from tests_terminal.support import temporary
from contextlib import closing
import copy
import json
import sqlite3
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path
from terminal import service, query, publication, analysis_store
from terminal.analysis import analyze
from terminal.ingestion import normalize
from tests_terminal.fixtures import envelope, NOW, gates, verified_policy, produced
from terminal.domain import identity


class Publication(unittest.TestCase):
    def setUp(self):
        self.tmp = temporary()
        self.addCleanup(self.tmp.cleanup)
        self.a, self.r = [Path(self.tmp.name)/p for p in ("analysis.sqlite", "read.sqlite")]
        service.initialize(self.a, self.r)

    def run_cycle(self, raw=None, **kw):
        return service.cycle(self.a, self.r, raw or envelope(), as_of=NOW, isolated=True, **kw)

    def test_real_default_producer_reread_subset_and_no_price_laundering(self):
        self.run_cycle()
        group = query.scope(self.r, "issues", NOW)
        self.assertEqual(group["state"], "published")
        record = group["records"][0]
        self.assertEqual(record["run_id"], "synthetic-run-1")
        self.assertEqual(record["price_state"], "confirmation_needed")
        self.assertEqual(len(record["facts"]), 1)
        self.assertEqual(len(record["unverified"]), 1)
        self.assertEqual(record["sources"][1]["provider_at"], None)
        self.assertEqual(record["sources"][1]["trading_day"], "2026-09-08")
        self.assertEqual(analysis_store.pending(self.a), [])

    def test_invalid_articles_and_price_only_excluded(self):
        for value in (None, "2026-09-09T03:00:00", "2026-09-10T00:00:00Z", "2026-09-07T00:00:00Z"):
            raw = envelope(str(value));raw["sources"][0]["published_at"] = value
            result = self.run_cycle(raw)
            self.assertEqual(result["receipts"][1]["outcome"], "excluded")
        raw = envelope("price-only");raw["records"][0].update(source_ids=["price"], facts=[], counterevidence=[], hypotheses=[], events=[])
        self.assertEqual(self.run_cycle(raw)["receipts"][1]["outcome"], "excluded")

    def test_mixed_subset_all_excluded_and_normal_zero(self):
        raw = envelope();bad = copy.deepcopy(raw["records"][0]);bad["record_id"] = "bad";bad["source_ids"] = ["price"]
        bad.update(facts=[],counterevidence=[],hypotheses=[],events=[]);raw["records"].append(bad)
        self.run_cycle(raw)
        group = query.scope(self.r,"issues",NOW)
        self.assertEqual((group["state"],len(group["records"]),group["current"]["excluded_count"]),("partial",1,1))
        zero = envelope("zero");zero["records"] = []
        self.run_cycle(zero)
        self.assertEqual(query.scope(self.r,"issues",NOW)["state"],"zero")
        self.assertEqual(query.scope(self.r,"issues",NOW)["records"],[])
        self.assertEqual(query.scope(self.r,"recommendations",NOW)["state"],"unavailable")

    def test_transaction_failure_last_good_and_outbox_recovery(self):
        self.run_cycle()
        before = query.scope(self.r,"issues",NOW)["current"]
        raw = envelope("new");raw["records"][0]["title"] = "수정된 합성 발표"
        def fault(): raise RuntimeError("before_pointer")
        with self.assertRaises(RuntimeError):self.run_cycle(raw,fault=fault)
        self.assertEqual(query.scope(self.r,"issues",NOW)["current"],before)
        self.assertTrue(analysis_store.pending(self.a))
        service.recover(self.a,self.r,isolated=True,as_of=NOW)
        self.assertEqual(query.scope(self.r,"issues",NOW)["records"][0]["title"],"수정된 합성 발표")

    def test_idempotence_recheck_no_rows_and_conflicting_run_id(self):
        self.run_cycle()
        def counts():
            with closing(sqlite3.connect(self.a)) as db, db:return [db.execute("SELECT count(*) FROM "+t).fetchone()[0] for t in ("raw_sources","analyses","runs","candidates")]
        before=counts()
        service.cycle(self.a,self.r,envelope(),as_of="2026-09-09T04:01:00Z",isolated=True)
        self.assertEqual(before,counts())
        changed=envelope();changed["records"][0]["title"]="different"
        with self.assertRaisesRegex(ValueError,"run_identity"):self.run_cycle(changed)

    def test_expiry_and_policy_invalidation_do_not_write(self):
        self.run_cycle()
        before=self.r.read_bytes()
        group=query.scope(self.r,"issues","2026-09-10T03:01:00Z")
        self.assertEqual(group["state"],"expired")
        self.assertEqual(group["records"][0]["current_validity"],"expired")
        self.assertEqual(before,self.r.read_bytes())
        publication.set_policy(self.r,"changed-policy")
        self.assertEqual(query.scope(self.r,"issues",NOW)["state"],"expired")

    def test_delayed_old_run_does_not_replace_new(self):
        self.run_cycle()
        raw=envelope("late-old");raw["started_at"]="2026-09-08T03:00:00Z"
        self.assertEqual(self.run_cycle(raw)["receipts"][1]["outcome"],"superseded")
        self.assertEqual(query.scope(self.r,"issues",NOW)["current"]["run_id"],"synthetic-run-1")

    def test_query_while_analysis_write_locked_and_readonly_enforced(self):
        self.run_cycle()
        with closing(sqlite3.connect(self.a)) as writer, writer:
            writer.execute("BEGIN EXCLUSIVE")
            self.assertEqual(len(query.scope(self.r,"issues",NOW)["records"]),1)
        with query.connection(self.r) as reader:
            with self.assertRaises(sqlite3.OperationalError):reader.execute("DELETE FROM records")

    def test_failure_keeps_last_good_not_zero(self):
        self.run_cycle()
        raw=envelope("failed");raw["scopes"]["issues"]="failed"
        self.run_cycle(raw)
        group=query.scope(self.r,"issues",NOW)
        self.assertEqual(group["state"],"last_good")
        self.assertEqual(group["last_attempt"]["outcome"],"failed")
        self.assertEqual(len(group["records"]),1)

    def test_independent_checks_ignore_forged_gates_and_keep_scopes_separate(self):
        raw=produced()
        self.run_cycle(gates(raw))
        self.assertEqual(query.scope(self.r,"recommendations",NOW)["state"],"unavailable")
        self.assertEqual(query.scope(self.r,"issues",NOW)["state"],"published")
        p=verified_policy(service.load_policy());publication.set_policy(self.r,p["version"],identity(p))
        self.run_cycle(produced("valid"),policy=p)
        record=query.scope(self.r,"recommendations",NOW)["records"][0]
        self.assertEqual(record["assessment"]["state"],"eligible")
        self.assertEqual(record["assessment"]["stage_execution_id"],"valid:qualification")
        mutations=[
            lambda r:r["sources"][1].update(raw_hash="forged"),
            lambda r:r["sources"][1].update(provider_delay_seconds=None),
            lambda r:r["sources"][1].update(symbol="different"),
            lambda r:r["records"][1].update(counterevidence=[]),
            lambda r:r["records"][1].update(stage_execution_id="old-run:technical")]
        for change in mutations:
            broken=produced();change(broken);gates(broken)
            self.assertEqual(analyze(normalize(broken),p,NOW)[0]["state"],"excluded")
            self.assertEqual(analyze(normalize(broken),p,NOW)[1]["state"],"published")

    def test_valid_hold_clears_previous_recommendation_as_confirmed_zero(self):
        p=verified_policy(service.load_policy());publication.set_policy(self.r,p["version"],identity(p))
        self.run_cycle(produced("recommend"),policy=p)
        self.assertEqual(query.scope(self.r,"recommendations",NOW)["state"],"published")
        self.run_cycle(produced("held",[110,109,108,107,106,105]),policy=p)
        group=query.scope(self.r,"recommendations",NOW)
        self.assertEqual(group["state"],"zero");self.assertEqual(group["records"],[])
        self.assertEqual(query.scope(self.r,"recommendations","2026-09-09T07:00:00Z")["state"],"expired")

    def test_no_implicit_database_creation(self):
        missing=Path(self.tmp.name)/"missing.sqlite"
        self.assertEqual(query.overview(missing)["state"],"unavailable")
        self.assertFalse(missing.exists())
        with self.assertRaises(ValueError):service.initialize(self.a,self.a)

    def test_synthetic_cannot_publish_as_production(self):
        with self.assertRaisesRegex(ValueError,"synthetic_publication"):
            service.cycle(self.a,self.r,envelope(),as_of=NOW)

    def test_query_commit_before_outbox_ack_recovers_without_duplicate(self):
        original=analysis_store.acknowledge
        def fail_issue(path,cid,receipt):
            if receipt["scope"]=="issues":raise RuntimeError("after_read_commit")
            original(path,cid,receipt)
        with patch.object(analysis_store,"acknowledge",side_effect=fail_issue):
            with self.assertRaises(RuntimeError):self.run_cycle()
        before=query.scope(self.r,"issues",NOW)["current"]
        receipts=service.recover(self.a,self.r,isolated=True,as_of=NOW)
        self.assertTrue(next(r for r in receipts if r["scope"]=="issues")["reused"])
        self.assertEqual(before,query.scope(self.r,"issues",NOW)["current"])
        self.assertEqual(analysis_store.pending(self.a),[])

if __name__ == "__main__": unittest.main()
