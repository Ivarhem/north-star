import ast
import copy
import json
import unittest
from pathlib import Path
from terminal import query,service,publication,analysis_store
from terminal.domain import identity
from terminal.analysis import analyze
from terminal.ingestion import normalize
from tests_terminal.fixtures import envelope,NOW,verified_policy,gates,produced
from tests_terminal.support import temporary

ROOT=Path(__file__).resolve().parents[1]


class Boundaries(unittest.TestCase):
    def test_dependency_direction_and_query_select_boundary(self):
        forbidden={"domain":{"sqlite3","subprocess","urllib","fastapi","os"},
                   "analysis":{"sqlite3","subprocess","urllib","fastapi","web","query","publication","analysis_store"},
                   "price_reference":{"sqlite3","subprocess","urllib","fastapi","web","query","service","publication","analysis_store"},
                   "policy":{"sqlite3","subprocess","urllib","fastapi","web","query"},
                   "query":{"subprocess","urllib","fastapi","analysis","service","publication","analysis_store","producer","session_calendar","exchange_calendars","auto_performance","paper_store"},
                   "archive":{"subprocess","urllib","fastapi","analysis","service","publication","analysis_store","producer","migration"},
                   "qualification":{"sqlite3","subprocess","urllib","fastapi","web","query","publication","analysis_store"},
                   "events":{"sqlite3","subprocess","urllib","fastapi","web","query","publication","analysis_store"},
                   "web":{"subprocess","service","publication","analysis_store","producer","execution","session_calendar","exchange_calendars","auto_performance","paper_store"}}
        for module,banned in forbidden.items():
            tree=ast.parse((ROOT/"terminal"/(module+".py")).read_text())
            for node in ast.walk(tree):
                if isinstance(node,ast.Import):names=[x.name.split('.')[0] for x in node.names]
                elif isinstance(node,ast.ImportFrom):names=[(node.module or '').split('.')[0]]+[x.name for x in node.names]
                else:continue
                self.assertFalse(set(names)&banned,(module,names))
        tree=ast.parse((ROOT/"terminal/query.py").read_text())
        for node in ast.walk(tree):
            if isinstance(node,ast.Call) and isinstance(node.func,ast.Attribute) and node.func.attr in ("execute","executemany","executescript"):
                value=node.args[0]
                sql=value.value if isinstance(value,ast.Constant) else value.values[0].value
                self.assertTrue(sql.startswith(("SELECT ","PRAGMA query_only=ON","BEGIN")),sql)

    def test_policy_hash_change_requires_version_change_and_republish(self):
        with temporary() as tmp:
            a,r=Path(tmp)/"a.db",Path(tmp)/"r.db"
            service.initialize(a,r);service.cycle(a,r,envelope(),as_of=NOW,isolated=True)
            p=service.load_policy();p["article_max_age_seconds"]=3600
            with self.assertRaisesRegex(ValueError,"new_version"):publication.set_policy(r,p["version"],identity(p))
            p["version"]="changed"
            publication.set_policy(r,p["version"],identity(p))
            self.assertEqual(query.scope(r,"issues",NOW)["state"],"expired")
            service.cycle(a,r,envelope(),policy=p,as_of=NOW,isolated=True)
            self.assertEqual(query.scope(r,"issues",NOW)["state"],"expired")  # 03:00 article expires at 04:00
            self.assertEqual(query.scope(r,"issues",NOW)["last_attempt"]["outcome"],"excluded")

    def test_new_session_rechecks_daily_data_and_no_fabricated_source_time(self):
        p=verified_policy(service.load_policy());raw=produced()
        before=analyze(normalize(raw),p,NOW)[2]
        after=analyze(normalize(raw),p,"2026-09-09T07:00:00Z")[2]
        self.assertEqual(before["state"],"published");self.assertEqual(after["state"],"excluded")
        self.assertEqual(before["records"][0]["sources"][0]["provider_at"],None)
        self.assertEqual(before["analysis_id"],after["analysis_id"])

    def test_no_fresh_article_launders_stale_article_or_price(self):
        raw=envelope();old=copy.deepcopy(raw["sources"][0]);old.update(source_id="old",source_ref="synthetic:old",published_at="2026-09-01T00:00:00Z")
        raw["sources"].append(old);raw["records"][0]["source_ids"].append("old")
        raw["records"][0]["facts"].append({"text":"stale claim","source_ids":["old"]})
        self.assertEqual(analyze(normalize(raw),service.load_policy(),NOW)[1]["state"],"excluded")

    def test_future_modified_and_unproven_first_collection(self):
        raw=envelope();raw["sources"][0]["modified_at"]="2026-09-10T00:00:00Z"
        self.assertEqual(analyze(normalize(raw),service.load_policy(),NOW)[1]["state"],"excluded")
        raw=envelope();raw["sources"][0]["first_collected_at"]="2026-09-01T00:00:00Z"
        source=normalize(raw)["sources"][0]
        self.assertIsNone(source["first_collected_at"])
        self.assertEqual(source["reported_first_collected_at"],"2026-09-01T00:00:00Z")

    def test_normal_recommendation_zero_requires_gates_and_expires(self):
        raw=envelope();raw["records"]=[];raw["scopes"]["recommendations"]="complete"
        self.assertEqual(analyze(normalize(raw),service.load_policy(),NOW)[0]["state"],"unavailable")
        gates(raw)
        candidate=analyze(normalize(raw),service.load_policy(),NOW)[0]
        self.assertEqual(candidate["state"],"unavailable")  # forged receipts cannot establish an evaluated empty universe
        p=verified_policy(service.load_policy())
        candidate=analyze(normalize(produced(values=[110,109,108,107,106,105])),p,NOW)[0]
        self.assertEqual(candidate["state"],"zero");self.assertIsNotNone(candidate["valid_until"])

    def test_only_new_registry_and_entrypoint_in_release(self):
        config=json.loads((ROOT/"configs/terminal-jobs.json").read_text())
        self.assertEqual(config["state"],"paused")
        self.assertEqual(set(config["jobs"]),{"cycle","observe","recover"})
        self.assertTrue(config["jobs"]["recover"]["manual_only"])
        self.assertNotIn("app.main",(ROOT/"start.sh").read_text())

    def test_reuse_keeps_original_analysis_identity_and_times(self):
        with temporary() as tmp:
            a,r=Path(tmp)/"a.db",Path(tmp)/"r.db"
            service.initialize(a,r);service.cycle(a,r,envelope(),as_of=NOW,isolated=True)
            original=query.scope(r,"issues",NOW)["records"][0]
            raw=envelope("second-run");raw["started_at"]="2026-09-09T04:01:00Z";raw["completed_at"]="2026-09-09T04:02:00Z"
            raw["records"][0]["stage_execution_id"]="second-stage"
            service.cycle(a,r,raw,as_of="2026-09-09T04:03:00Z",isolated=True)
            record=query.scope(r,"issues","2026-09-09T04:03:00Z")["records"][0]
            self.assertEqual(record["analysis_id"],original["analysis_id"])
            self.assertEqual(record["analysis_completed_at"],original["analysis_completed_at"])
            self.assertEqual(record["run_id"],original["run_id"])
            self.assertEqual(record["publication_run_id"],"second-run")

    def test_corrupt_candidate_rejected_before_pointer(self):
        with temporary() as tmp:
            a,r=Path(tmp)/"a.db",Path(tmp)/"r.db"
            service.initialize(a,r)
            normalized=normalize(envelope());ids=analysis_store.stage(a,normalized,analyze(normalized,service.load_policy(),NOW))
            c=analysis_store.candidate(a,ids[1]);c["records"][0]["title"]="tampered"
            with self.assertRaisesRegex(ValueError,"content_hash"):publication.publish(r,c,as_of=NOW,allow_synthetic=True)
            self.assertEqual(query.scope(r,"issues",NOW)["state"],"unavailable")

if __name__=="__main__":unittest.main()
