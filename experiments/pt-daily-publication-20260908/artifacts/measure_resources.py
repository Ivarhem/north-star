"""Same serialized synthetic input, same runtime, isolated original/changed engines.

The optional delay is a fixture clock, not a measured production improvement.
The original pipeline has no evidence commit; its aftermarket evidence entrypoint
is invoked after the simulated research boundary. The changed core entrypoint is
invoked before that boundary. Real engine wall time is reported separately.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import sqlite3
import subprocess
import sys
import time
from datetime import datetime, timezone

BASE=Path(__file__).resolve().parent.parent

def worker(root, output, mode):
    sys.path[:0]=[str(root),str(root/'tests')]
    from tools.agents.lib import investment_evidence as e
    inputs=json.loads((BASE/'artifacts/resource-input.json').read_text())
    from test_status_lifecycle import report_fixture
    report=report_fixture()
    from tools.agents.lib.stage_manifest import load_pipeline_config
    db=output/'measurement.sqlite3'
    output.mkdir(parents=True,exist_ok=True)
    if db.exists():
        db.unlink()  # This exact generated synthetic measurement file only.
    started=time.perf_counter()
    receipts=[]
    stages=[]
    virtual_delay=120000
    if mode=='before':
        stages.append({'id':'synthetic_nonessential_research','duration_ms':virtual_delay,'clock':'fixture'})
    for index in range(9):
        at='2026-09-08T12:00:00+00:00'
        tick=time.perf_counter()
        if mode=='before':
            receipt=e.run(db,lambda:inputs,at)
        else:
            from tools.agents.lib.core_publication import publish
            receipt=publish(db,lambda:inputs,report['steps'],load_pipeline_config(),report['pipeline_run_id'],report['integrity_summary'],at=at)['receipt']
        receipts.append(receipt)
        stages.append({'id':'analysis' if index==0 else 'reuse_check_'+str(index),'duration_ms':(time.perf_counter()-tick)*1000,'clock':'monotonic'})
        if index==0:
            core_wall=(time.perf_counter()-started)*1000
    if mode=='after':
        stages.append({'id':'synthetic_nonessential_research','duration_ms':virtual_delay,'clock':'fixture'})
    wall=(time.perf_counter()-started)*1000
    with sqlite3.connect(db) as c:
        tables=[r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'")]
        rows={table:c.execute('SELECT count(*) FROM '+table).fetchone()[0] for table in tables}
        payload_bytes={table:sum(len((r[0] or '').encode()) for r in c.execute('SELECT payload FROM '+table)) for table in tables if 'payload' in [r[1] for r in c.execute('PRAGMA table_info('+table+')')]}
    result={'input_hash':hashlib.sha256((BASE/'artifacts/resource-input.json').read_bytes()).hexdigest(),
            'start_to_core_publish_ms':core_wall+(virtual_delay if mode=='before' else 0),
            'total_run_ms':wall+virtual_delay,'engine_wall_ms':wall,'core_engine_wall_ms':core_wall,
            'stage_durations':stages,'reused_detail_count':sum(r['metrics']['reused_analyses'] for r in receipts),
            'additional_model_calls':sum(r['metrics']['model_calls'] for r in receipts),
            'additional_model_tokens':sum(r['metrics']['model_tokens'] for r in receipts),
            'inserted_rows':rows,'stored_byte_delta':db.stat().st_size,'stored_payload_bytes':payload_bytes,
            'states':[r['state'] for r in receipts]}
    (output/'result.json').write_text(json.dumps(result,indent=2))

if __name__=='__main__':
    if len(sys.argv)>1:
        worker(Path(sys.argv[1]).resolve(),Path(sys.argv[2]).resolve(),sys.argv[3])
    else:
        sys.path[:0]=[str(BASE/'paper-trader'),str(BASE/'paper-trader/tests')]
        from test_investment_evidence import sample_inputs
        from test_status_lifecycle import report_fixture
        inputs=sample_inputs()
        inputs['recommendations']['pipeline_run_id']=report_fixture()['pipeline_run_id']
        (BASE/'artifacts/resource-input.json').write_text(json.dumps(inputs,sort_keys=True))
        for mode,root in [('before',BASE/'artifacts/baseline'),('after',BASE/'paper-trader')]:
            subprocess.run([sys.executable,__file__,str(root),str(BASE/('artifacts/resource-'+mode)),mode],check=True,env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1'))
        result={'measurement_kind':'synthetic fixture-clock order plus measured engine execution and storage',
                'at':datetime.now(timezone.utc).isoformat(),'python':sys.version,'platform':platform.platform(),
                'baseline':'SOURCE_BASELINE.json / 67832ddc724dfe532831f95f118e152ab42953ec',
                'production_observed':False,'production_metrics':None,
                'production_metrics_reason':'No deployment, ingestion schedule activation or natural pipeline run in this workspace.',
                'limit':'120000 ms is supplied synthetic delay, not measured historical replay cost. Actual historical replay and context remain before the boundary. No production speedup inferred.',
                'before':json.loads((BASE/'artifacts/resource-before/result.json').read_text()),
                'after':json.loads((BASE/'artifacts/resource-after/result.json').read_text())}
        (BASE/'artifacts/resource-comparison.json').write_text(json.dumps(result,indent=2))
