"""Actual default-policy producer/core/CLI test -> operator renderer fixture."""
import hashlib
import json
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path
WORK=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(WORK/'paper-trader'),str(WORK/'paper-trader/tests')]
from test_article_publication import ArticlePublicationTests, article, AT
out=Path(__file__).parent
case=ArticlePublicationTests('test_default_config_actual_producer_mirrors_core_cli_and_query')
try:
    case.setUp()
    case.inputs['news']['issues'] += [article('expired','2026-09-01T10:00:00Z'),article('unknown',None)]
    case.test_default_config_actual_producer_mirrors_core_cli_and_query()
    view=case.view();late=case.view(at='2026-09-09T10:00:01Z')
    history=case.view(snapshot_id=view['status']['snapshot_id'])
    with sqlite3.connect(case.db) as db:
        attempts=[json.loads(r[0]) for r in db.execute('SELECT payload FROM attempts')]
        counts={table:db.execute('SELECT count(*) FROM '+table).fetchone()[0] for table in ('snapshots','revisions','attempts','scope_publications')}
    for name,payload in [('view.json',view),('expired-view.json',late),('history-view.json',history),('receipts.json',attempts)]:
        (out/name).write_text(json.dumps(payload,ensure_ascii=False,indent=2)+'\n')
    (out/'resource-results.json').write_text(json.dumps({'measured_at':datetime.now(timezone.utc).isoformat(),'synthetic_as_of':AT,'python':sys.version,
        'config_sha256':hashlib.sha256((WORK/'paper-trader/configs/research_pipeline.yaml').read_bytes()).hexdigest(),
        'synthetic_only':True,'stored_rows':counts,'database_bytes':case.db.stat().st_size,
        'first_model_calls':attempts[0]['metrics']['model_calls'],'retry_model_calls':attempts[-1]['metrics']['model_calls'],
        'retry_processing_state':attempts[-1]['processing_state'],'retry_reused_analyses':attempts[-1]['metrics']['reused_analyses'],
        'production_storage_growth':None,'reason':'No production pipeline or DB accessed; local synthetic file/core/CLI interval only.'},indent=2)+'\n')
finally: case.doCleanups()
print('PASS: default config -> producer files -> reread/core -> CLI reuse -> current/expired/history fixtures')
