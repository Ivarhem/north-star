from tests_terminal.support import temporary
from contextlib import closing
import copy
import hashlib
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from fastapi.testclient import TestClient
from terminal import service, query, publication, cli
from terminal.producer import produce, technical
from terminal.performance import evaluate
from terminal.migration import register
from terminal import archive
from terminal.auth import Auth
from terminal.auth import pjtmgr_login
from terminal.web import create_app
from terminal.domain import identity
from tests_terminal.fixtures import envelope, NOW


class Product(unittest.TestCase):
    def setUp(self):
        self.tmp=temporary();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name);self.a=self.root/"a.sqlite";self.r=self.root/"r.sqlite"
        service.initialize(self.a,self.r);service.cycle(self.a,self.r,envelope(),as_of=NOW,isolated=True)

    def test_article_raw_producer_with_default_policy_to_query(self):
        raw=envelope("bundle")
        bundle=dict(raw,schema="pt.source_bundle.v1",sources=raw["sources"][:1])
        produced=produce(bundle)
        self.assertEqual(len(produced["records"]),1)
        service.cycle(self.a,self.r,produced,as_of=NOW,isolated=True)
        self.assertIn("원문 발췌",query.scope(self.r,"issues",NOW)["records"][0]["facts"][0]["text"])

    def test_technical_signal_and_no_future_observations(self):
        self.assertEqual(technical([1,2,3,4,5,6])["score"],2)
        self.assertEqual(technical([1,2])["state"],"unknown")
        raw=envelope();raw["schema"]="pt.source_bundle.v1";raw["sources"]=raw["sources"][1:]
        raw["sources"][0]["raw"]={"observations":[{"at":"2026-09-10T00:00:00Z","close":1}]}
        self.assertEqual(produce(raw)["records"][0]["technical"]["reason"],"future_or_undated_technical_observation")
        raw["sources"][0]["raw"]={"observations":[{"at":f"2026-09-0{i+1}T00:00:00Z","close":v} for i,v in enumerate([100,101,102,103,104,111])]}
        self.assertEqual({r["scope"] for r in produce(raw)["records"]},{"recommendations","gainers"})

    def test_http_auth_assets_root_path_and_pure_get(self):
        salt="synthetic-salt";pw={"salt":salt,"hash":hashlib.pbkdf2_hmac("sha256",b"test",salt.encode(),1000).hex(),"iterations":1000}
        users={"reader":{"password":pw,"active":True,"roles":["viewer"]}}
        auth=Auth("synthetic-secret-long-enough-123456789",users=users,external_login=lambda *_:self.fail("GET must not external-login"))
        app=create_app(self.r,auth=auth,root_path="/paper-trader",secure_cookie=False)
        with TestClient(app,base_url="http://testserver/paper-trader") as client:
            self.assertEqual(client.get("/api/overview").status_code,401)
            # Use proxy-stripped paths with root_path set; browser cookie path stays external prefix.
            client.cookies.set("pt_session",auth.token({"username":"reader","roles":["viewer"],"source":"local"}))
            before=self.r.read_bytes()
            with patch("subprocess.Popen",side_effect=AssertionError("GET process")),patch("urllib.request.urlopen",side_effect=AssertionError("GET network")):
                for path in ("/api/overview","/api/scopes/issues","/api/evidence/issue-1","/api/performance","/api/operations","/api/auth/me"):
                    response=client.get(path);self.assertEqual(response.status_code,200,(path,response.text))
                    self.assertEqual(response.headers["cache-control"],"no-store")
                for path in ("/","/assets/tokens.css","/assets/app.js","/assets/views.js","/assets/components.js","/assets/paper-simulation.js","/assets/paper-repeat.js"):
                    self.assertEqual(client.get(path).status_code,200,path)
            self.assertEqual(before,self.r.read_bytes())
            self.assertEqual(client.post("/api/auth/login",json={"username":"reader","password":"wrong"}).status_code,401)
            response=client.post("/api/auth/login",json={"username":"reader","password":"test"})
            self.assertEqual(response.status_code,200);self.assertIn("HttpOnly",response.headers["set-cookie"])
            users["reader"]["active"]=False
            self.assertEqual(client.get("/api/overview").status_code,401)
        with self.assertRaises(ValueError):Auth(None)

    def test_paused_manual_cron_preview_and_private_entry(self):
        (self.root/"configs").mkdir()
        config={"schema":"pt.terminal.jobs.v1","state":"paused","reason":"synthetic maintenance","jobs":{"cycle":{"timeout_seconds":1}}}
        (self.root/"configs/terminal-jobs.json").write_text(json.dumps(config))
        before=sorted(str(p) for p in self.root.rglob("*"))
        with patch("subprocess.Popen",side_effect=AssertionError("preview spawn")):
            plan=cli.preview(self.root,"cycle",self.root/"not-read.json")
            self.assertFalse(plan["will_execute"])
            self.assertEqual(before,sorted(str(p) for p in self.root.rglob("*")))
            self.assertEqual(cli.main(["--root",str(self.root),"run","cycle","--input","not-read.json"]),75)
            self.assertEqual(cli.main(["--root",str(self.root),"_worker","cycle","--input","not-read.json"]),78)

    def test_paper_performance_no_lookahead_and_unknown_cost(self):
        decision={"decision_id":"d1","record_id":"r1","symbol":"TEST","market":"KR","decided_at":NOW,"entry_known_at":NOW,"publication_id":"p1","qualification":"eligible","entry_price":100,"round_trip_cost_bps":20}
        obs=[{"symbol":"TEST","market":"KR","observed_at":"2026-09-08T00:00:00Z","price":999,"verified":True,"source_ref":"synthetic:early"},
             {"symbol":"TEST","market":"KR","observed_at":"2026-09-10T00:00:00Z","price":110,"verified":True,"source_ref":"synthetic:after"}]
        self.assertAlmostEqual(evaluate([decision],obs)["rows"][0]["net_return_pct"],9.8)
        decision["round_trip_cost_bps"]=None
        self.assertIsNone(evaluate([decision],obs)["rows"][0]["net_return_pct"])
        decision["entry_known_at"]="2026-09-10T00:00:00Z"
        self.assertIn("판단 시점",evaluate([decision],obs)["rows"][0]["reason"])

    def test_external_login_preserves_existing_me_contract_and_roles(self):
        import io
        from unittest.mock import Mock
        opener=Mock()
        opener.open.side_effect=[io.BytesIO(b'{}'),io.BytesIO(json.dumps({"id":7,"name":"synthetic","permissions":{"admin":True}}).encode())]
        with patch("urllib.request.build_opener",return_value=opener):
            user=pjtmgr_login("https://auth.invalid")("synthetic-admin","synthetic-password")
        self.assertEqual(user["username"],"synthetic-admin")
        self.assertEqual(user["roles"],["admin"])
        self.assertEqual(opener.open.call_count,2)

    def test_archive_preserves_types_without_copying_rows(self):
        source=self.root/"legacy.sqlite"
        with closing(sqlite3.connect(source)) as db,db:
            db.execute("CREATE TABLE paper_trades(id INTEGER, symbol TEXT, price REAL, opaque BLOB, missing TEXT)")
            db.execute("INSERT INTO paper_trades VALUES(?,?,?,?,?)",(7,"합성",1.25,b"\x00\xff",None))
            db.execute("CREATE TABLE future_unknown(x TEXT)")
            db.execute("INSERT INTO future_unknown VALUES('preserve')")
        before=hashlib.sha256(source.read_bytes()).hexdigest()
        source.chmod(0o444)
        receipt=register(source,self.r,kind="main",snapshot_at=NOW)
        row=archive.page(self.r,receipt["id"],"paper_trades")["rows"][0]
        self.assertEqual((row["id"],row["price"]),(7,1.25))
        self.assertNotIn("opaque",row)
        self.assertTrue(register(source,self.r,kind="main",snapshot_at=NOW)["reused"])
        self.assertEqual(before,hashlib.sha256(source.read_bytes()).hexdigest())
        with closing(sqlite3.connect(source.as_uri()+"?mode=ro&immutable=1",uri=True)) as db:
            self.assertEqual(db.execute("SELECT opaque,missing FROM paper_trades").fetchone(),(b"\x00\xff",None))
            self.assertEqual(db.execute("SELECT x FROM future_unknown").fetchone()[0],"preserve")
        with closing(sqlite3.connect(self.a)) as db:
            self.assertEqual(db.execute("SELECT count(*) FROM migration_rows").fetchone()[0],0)
        source.chmod(0o644)
        with self.assertRaisesRegex(ValueError,"readonly"):archive.page(self.r,receipt["id"],"paper_trades")

    def test_paper_observe_rejects_unpublished_decision_even_if_claimed_eligible(self):
        decision={"decision_id":"d1","record_id":"forged","symbol":"TEST","market":"KR","decided_at":NOW,"entry_known_at":NOW,"publication_id":"fake","qualification":"eligible","entry_price":100,"round_trip_cost_bps":20}
        raw={"schema":"pt.paper_observation.v1","synthetic":True,"decisions":[decision],"observations":[]}
        result=service.observe(self.a,self.r,raw,isolated=True)
        self.assertIsNone(result["rows"][0]["net_return_pct"])
        self.assertIn("판단 시점",result["rows"][0]["reason"])

if __name__=="__main__":unittest.main()
