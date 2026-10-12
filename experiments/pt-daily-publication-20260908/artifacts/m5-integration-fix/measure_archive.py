"""Offline synthetic comparison; never accepts an operational database path."""
import hashlib
import importlib.util
import json
import platform
import sqlite3
import sys
import time
import tracemalloc
from contextlib import closing
from datetime import datetime,timezone
from pathlib import Path

W=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(W/'paper-trader'))
from terminal import service,archive
from terminal.migration import register

out=W/'artifacts/m5-integration-fix/resource-fixture'
out.mkdir(exist_ok=False)
source=out/'synthetic-backup.sqlite3'
with closing(sqlite3.connect(source)) as db,db:
    db.execute('CREATE TABLE paper_trades(id INTEGER PRIMARY KEY,symbol TEXT,side TEXT,quantity REAL,price REAL,opaque BLOB)')
    db.executemany('INSERT INTO paper_trades VALUES(?,?,?,?,?,zeroblob(2048))',((i,'합성'*400,'buy',1,10.25) for i in range(12000)))
    db.execute('CREATE TABLE opaque_correction(id INTEGER,original_id INTEGER,value BLOB)')
    db.execute("INSERT INTO opaque_correction VALUES(2,1,x'00ff')")
source.chmod(0o444)
source_hash=hashlib.sha256(source.read_bytes()).hexdigest()
a,r=out/'analysis.db',out/'read.db';service.initialize(a,r)
old_a,old_r=out/'old-analysis.db',out/'old-read.db';service.initialize(old_a,old_r)
spec=importlib.util.spec_from_file_location('terminal._baseline_migration',W/'artifacts/m5-integration-fix/baseline/source/terminal/migration.py')
baseline=importlib.util.module_from_spec(spec);spec.loader.exec_module(baseline)

def measured(fn):
    tracemalloc.start();start=time.perf_counter();result=fn()
    seconds=time.perf_counter()-start;peak=tracemalloc.get_traced_memory()[1];tracemalloc.stop()
    return result,{'seconds':seconds,'python_peak_bytes':peak}

old_receipt,old_register=measured(lambda:baseline.migrate(source,old_a))
old_history,old_query=measured(lambda:baseline.history_projection(old_a,old_receipt))
receipt,new_register=measured(lambda:register(source,r,kind='main',snapshot_at='2026-09-09T04:00:00Z',expected_sha256=source_hash))
new_history,new_query=measured(lambda:archive.page(r,receipt['id'],'paper_trades',limit=100))
with closing(sqlite3.connect(old_a)) as db:old_rows=db.execute('SELECT count(*) FROM migration_rows').fetchone()[0]
with closing(sqlite3.connect(a)) as db:new_rows=db.execute('SELECT count(*) FROM migration_rows').fetchone()[0]
report={'measured_at':datetime.now(timezone.utc).isoformat(),'environment':{'python':sys.version,'platform':platform.platform()},
        'synthetic_only':True,'input_sha256':source_hash,'input_bytes':source.stat().st_size,'input_public_rows':12000,
        'before':{'implementation':'frozen43 migration.py','registration':old_register,'history_request':old_query,'returned_rows':len(old_history[0]['rows']),'analysis_bytes':old_a.stat().st_size,'copied_source_rows':old_rows},
        'after':{'implementation':'M5 archive registration/page','registration':new_register,'history_request':new_query,'returned_rows':len(new_history['rows']),'analysis_bytes':a.stat().st_size,'read_db_bytes':r.stat().st_size,'copied_source_rows':new_rows},
        'source_unchanged':source_hash==hashlib.sha256(source.read_bytes()).hexdigest(),
        'interpretation':'Same synthetic backup/environment; new history request intentionally returns one bounded page rather than all rows. Registration hashes bytes once, creates metadata only. Not a 32GiB runtime forecast.',
        'production_db_accessed':False,'rss_peak_bytes':None,'rss_reason':'tracemalloc measures Python allocations only, not process/native SQLite RSS',
        'disk_io_bytes':None,'disk_io_reason':'no portable per-operation IO counter in this harness','external_requests':0,'model_calls':0}
(W/'artifacts/m5-integration-fix/resource-comparison.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(report,ensure_ascii=False,indent=2))
