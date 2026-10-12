"""Synthetic architecture comparison, NOT old production speed or investment return."""
import argparse
import json
import platform
import sqlite3
import statistics
import time
from contextlib import closing
from pathlib import Path
from unittest.mock import patch
from terminal import service,query,publication
from terminal.domain import identity,utcnow
from tests_terminal.fixtures import envelope,NOW


def measure(folder):
    folder=Path(folder);folder.mkdir(parents=True,exist_ok=False)
    a,r=folder/"analysis.sqlite3",folder/"read.sqlite3"
    raw=envelope();service.initialize(a,r)
    started=time.perf_counter();cpu=time.process_time();first_core=[];stages={}
    original_publish=publication.publish
    def timed_publish(*args,**kwargs):
        t=time.perf_counter();receipt=original_publish(*args,**kwargs)
        stages.setdefault("publication_ms",[]).append((time.perf_counter()-t)*1000)
        if receipt["outcome"] in ("published","partial","zero") and not first_core:first_core.append((time.perf_counter()-started)*1000)
        return receipt
    with patch.object(publication,"publish",side_effect=timed_publish):
        service.cycle(a,r,raw,as_of=NOW,isolated=True)
    total_ms=(time.perf_counter()-started)*1000;core_ms=first_core[0];cpu_ms=(time.process_time()-cpu)*1000
    def sizes():return {p.name:p.stat().st_size for p in folder.glob("*.sqlite3*")}
    def counts():
        with closing(sqlite3.connect(a)) as db:return {t:db.execute("SELECT count(*) FROM "+t).fetchone()[0] for t in ("raw_sources","analyses","runs","candidates")}
    before_sizes,before_counts=sizes(),counts()
    started=time.perf_counter();result=service.cycle(a,r,raw,as_of=NOW,isolated=True);reuse_ms=(time.perf_counter()-started)*1000
    after_sizes,after_counts=sizes(),counts()
    # Counterfactual lock demonstration only: minimal single-file SELECT vs actual
    # split query. Different schemas/queries; NOT a comparative speed benchmark.
    timings=[]
    with closing(sqlite3.connect(a)) as writer:
        writer.execute("BEGIN EXCLUSIVE")
        for _ in range(100):
            t=time.perf_counter();assert query.scope(r,"issues",NOW)["state"]=="published";timings.append((time.perf_counter()-t)*1000)
        writer.rollback()
    single=folder/"single-reference.sqlite3"
    with closing(sqlite3.connect(single)) as db,db:db.execute("CREATE TABLE item(id INTEGER)");db.execute("INSERT INTO item VALUES(1)")
    with closing(sqlite3.connect(single)) as writer,closing(sqlite3.connect(single,timeout=.05)) as reader:
        writer.execute("BEGIN EXCLUSIVE");t=time.perf_counter()
        try:reader.execute("SELECT * FROM item").fetchall();single_result="unexpected_read"
        except sqlite3.OperationalError:single_result="locked"
        single_ms=(time.perf_counter()-t)*1000;writer.rollback()
    report={"measured_at":utcnow(),"environment":{"python":platform.python_version(),"os":platform.platform(),"sqlite":sqlite3.sqlite_version},
            "input_hash":identity(raw),"synthetic_only":True,"source_to_core_ms":core_ms,"cycle_total_ms":total_ms,"stages":stages,"cpu_ms":cpu_ms,
            "reused_cycle_ms":reuse_ms,"reused_receipts":sum(x["reused"] for x in result["receipts"]),
            "rows_before":before_counts,"rows_after":after_counts,"bytes_before":before_sizes,"bytes_after":after_sizes,
            "split_db_read_under_analysis_lock":{"samples":100,"median_ms":statistics.median(timings),"max_ms":max(timings)},
            "single_file_rollback_journal_reference":{"result":single_result,"timeout_seconds":.05,"elapsed_ms":single_ms},
            "additional_model_calls":0,"additional_model_tokens":0,"production_comparison":None,
            "unmeasured":{"production_comparison":"운영 pipeline/데이터 미접근; 단일 파일 비교는 합성 경합 참조만","browser_layout":"worker sandbox 제한; operator harness 필요","peak_memory":"독립 프로세스 RSS 표본 미수집","resource_isolation":"DB lock 분리는 CPU·디스크 격리를 뜻하지 않음"}}
    (folder/"resource-comparison.json").write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n")
    return report

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("folder");measure(p.parse_args().folder)
