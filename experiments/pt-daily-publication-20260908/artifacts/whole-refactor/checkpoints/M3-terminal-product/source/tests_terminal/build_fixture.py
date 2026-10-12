"""Fresh isolated UI/API fixtures from the actual producer, stores and query."""
import argparse
import json
from pathlib import Path
from terminal import service,query,publication
from terminal.producer import produce
from terminal.performance import evaluate
from tests_terminal.fixtures import envelope,verified_policy,gates,NOW


def build(folder):
    folder=Path(folder);folder.mkdir(parents=True,exist_ok=False)
    a,r=folder/"analysis.sqlite3",folder/"read.sqlite3"
    raw=envelope();bundle=dict(raw,schema="pt.source_bundle.v1")
    bundle["sources"][1]["symbol"]="합성기업A 아주 긴 한국어 종목 이름"
    bundle["sources"][1]["raw"]={"observations":[{"at":f"2026-09-0{i+1}T00:00:00Z","close":v} for i,v in enumerate([100,101,102,103,104,111])]}
    bundle["scopes"]={s:"complete" for s in ("recommendations","issues","gainers")}
    raw=gates(produce(bundle));p=verified_policy(service.load_policy())
    service.initialize(a,r,p);service.cycle(a,r,raw,policy=p,as_of=NOW,isolated=True)
    data=query.overview(r,NOW)
    # Keep a production-default case: article publication with price protection unchanged.
    default=folder/"default-read.sqlite3";da=folder/"default-analysis.sqlite3"
    service.initialize(da,default);service.cycle(da,default,produce(bundle),as_of=NOW,isolated=True)
    decision={"decision_id":"synthetic-decision","record_id":data["scopes"]["recommendations"]["records"][0]["record_id"],"publication_id":data["scopes"]["recommendations"]["current"]["candidate_id"],"qualification":"eligible","symbol":"합성기업A","market":"KR","decided_at":NOW,"entry_known_at":NOW,"entry_price":100,"round_trip_cost_bps":20}
    perf=evaluate([decision],[{"symbol":"합성기업A","market":"KR","price":110,"observed_at":"2026-09-10T00:00:00Z","verified":True,"source_ref":"synthetic:next-observation"}])
    ops={"state":"paused","label":"연구 실행 정책","summary":"유지보수로 신규 연구 실행을 중지했어.","started_at":None,"completed_at":None,"process_returncode":None,"semantic_status":"unknown"}
    publication.publish_document(r,"performance",perf["id"],perf);publication.publish_document(r,"operations","policy",ops)
    packet={"overview":data,"default":query.overview(default,NOW),"expired":query.overview(r,"2026-09-11T00:00:00Z"),
            "performance":{"items":query.documents(r,"performance")},"operations":{"items":query.documents(r,"operations")}}
    (folder/"fixture.json").write_text(json.dumps(packet,ensure_ascii=False,indent=2)+"\n")
    (folder/"bundle.json").write_text(json.dumps(bundle,ensure_ascii=False,indent=2)+"\n")
    return packet

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("folder");args=p.parse_args();build(args.folder)
