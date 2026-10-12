"""Fresh isolated UI/API fixtures from the actual producer, stores and query."""
import argparse
import json
import sqlite3
from contextlib import closing
from pathlib import Path
from terminal import service,query,publication
from terminal.producer import produce
from terminal.performance import evaluate
from terminal.migration import migrate,history_projection
from terminal.acquisition import collect
from tests_terminal.fixtures import envelope,verified_policy,gates,NOW


def build(folder):
    folder=Path(folder);folder.mkdir(parents=True,exist_ok=False)
    a,r=folder/"analysis.sqlite3",folder/"read.sqlite3"
    raw=envelope();bundle=dict(raw,schema="pt.source_bundle.v1")
    bundle["sources"][1]["symbol"]="합성기업A 아주 긴 한국어 종목 이름"
    bundle["sources"][0]["symbol"]=bundle["sources"][1]["symbol"]
    bundle["sources"][1]["raw"]={"observations":[{"at":f"2026-09-0{i+1}T00:00:00Z","close":v} for i,v in enumerate([100,101,102,103,104,111])]}
    bundle["scopes"]={s:"complete" for s in ("recommendations","issues","gainers")}
    raw=gates(produce(bundle));p=verified_policy(service.load_policy())
    service.initialize(a,r,p);service.cycle(a,r,raw,policy=p,as_of=NOW,isolated=True)
    data=query.overview(r,NOW)
    # Keep a production-default case: article publication with price protection unchanged.
    default=folder/"default-read.sqlite3";da=folder/"default-analysis.sqlite3"
    service.initialize(da,default);service.cycle(da,default,produce(bundle),as_of=NOW,isolated=True)
    decision={"decision_id":"synthetic-decision","record_id":data["scopes"]["recommendations"]["records"][0]["record_id"],"publication_id":data["scopes"]["recommendations"]["current"]["candidate_id"],"qualification":"eligible","symbol":"합성기업A","market":"KR","decided_at":NOW,"entry_known_at":NOW,"entry_price":100,"round_trip_cost_bps":20}
    decision["symbol"]=data["scopes"]["recommendations"]["records"][0]["symbol"]
    perf=service.observe(a,r,{"schema":"pt.paper_observation.v1","synthetic":True,"decisions":[decision],"observations":[{"symbol":decision["symbol"],"market":"KR","price":110,"observed_at":"2026-09-10T00:00:00Z","verified":True,"source_ref":"synthetic:next-observation"}]},isolated=True)
    ops={"state":"paused","label":"연구 실행 정책","summary":"유지보수로 신규 연구 실행을 중지했어.","started_at":None,"completed_at":None,"process_returncode":None,"semantic_status":"unknown"}
    publication.publish_document(r,"performance",perf["id"],perf);publication.publish_document(r,"operations","policy",ops)
    legacy=folder/"synthetic-legacy.sqlite3"
    with closing(sqlite3.connect(legacy)) as db,db:
        db.execute("CREATE TABLE paper_trades(id INTEGER,symbol TEXT,side TEXT,quantity REAL,price REAL,fees REAL,executed_at TEXT)")
        db.execute("INSERT INTO paper_trades VALUES(?,?,?,?,?,?,?)",(7,"합성기업A","buy",2,1234567,12.5,"2026-09-01T01:00:00Z"))
    for doc in history_projection(a,migrate(legacy,a)):publication.publish_document(r,"history",doc["id"],doc)
    def details(at):
        return {row["record_id"]:query.evidence(r,row["record_id"],at) for group in data["scopes"].values() for row in group["records"]}
    packet={"overview":data,"default":query.overview(default,NOW),"expired":query.overview(r,"2026-09-11T00:00:00Z"),
            "evidence":details(NOW),"expired_evidence":details("2026-09-11T00:00:00Z"),
            "performance":{"items":query.documents(r,"performance"),"history":query.documents(r,"history")},"operations":{"items":query.documents(r,"operations")}}
    fa,fr=folder/"feed-analysis.sqlite3",folder/"feed-read.sqlite3"
    service.initialize(fa,fr)
    feed=b'<rss version="2.0"><channel><item><title>Synthetic RSS</title><description>Synthetic source statement.</description><link>https://example.invalid/article</link><pubDate>Wed, 09 Sep 2026 03:00:00 GMT</pubDate></item></channel></rss>'
    acquired=collect(fa,{"schema":"pt.acquisition.v1","synthetic":True,"feeds":["https://example.invalid/feed"]},"synthetic-feed",fetcher=lambda *_:{"status":200,"body":feed},clock=lambda:NOW)
    service.cycle(fa,fr,produce(acquired),as_of=NOW,isolated=True)
    packet["collected"]=query.overview(fr,NOW)
    (folder/"fixture.json").write_text(json.dumps(packet,ensure_ascii=False,indent=2)+"\n")
    (folder/"bundle.json").write_text(json.dumps(bundle,ensure_ascii=False,indent=2)+"\n")
    return packet

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("folder");args=p.parse_args();build(args.folder)
