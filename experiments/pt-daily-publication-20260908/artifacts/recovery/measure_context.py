"""Same synthetic SQLite input / actual main interval, before versus candidate."""
import contextlib
import hashlib
import importlib.util
import io
import json
import sqlite3
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

WORK=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(WORK/'paper-trader'))
from tools.agents import recommendation_market_context_agent as candidate

def measure(root, name):
    spec=importlib.util.spec_from_file_location(name,root/'tools/agents/recommendation_market_context_agent.py')
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    conn=sqlite3.connect(':memory:');conn.row_factory=sqlite3.Row
    conn.executescript('CREATE TABLE price_bars(symbol,date,timeframe,open,high,low,close,volume); CREATE TABLE disclosure_events(symbol,rcept_dt,report_nm,category,risk_level);')
    common={'items':[{'symbol':f'SYNTH{i:03d}','market':'US'} for i in range(80)]}
    bars=[(s['symbol'],f'2026-08-{i:02d}','1d',i,i,i,i,100) for s in common['items']+[{'symbol':'SPY'}] for i in range(1,26)]
    conn.executemany('INSERT INTO price_bars VALUES(?,?,?,?,?,?,?,?)',bars)
    statements=[];conn.set_trace_callback(statements.append)
    captured=[]
    with patch.object(module,'get_connection',return_value=conn), patch.object(module,'read_json',side_effect=lambda p:common if 'common_universe' in p else {'items':[]}), patch.object(module,'write_json_and_static',side_effect=lambda p,v:captured.append(v)),contextlib.redirect_stdout(io.StringIO()):
        start=time.perf_counter();module.main();seconds=time.perf_counter()-start
    conn.close()
    packet=captured[0]
    return {'seconds':seconds,'select_queries':sum(s.lstrip().upper().startswith('SELECT') for s in statements),
            'items':len(packet['items']),'items_sha256':hashlib.sha256(json.dumps(packet['items'],sort_keys=True).encode()).hexdigest(),
            'serialized_bytes':len(json.dumps(packet).encode()),'model_calls':0,'external_calls':0,
            'source_sha256':hashlib.sha256((root/'tools/agents/recommendation_market_context_agent.py').read_bytes()).hexdigest()}

measured_at=datetime.now(timezone.utc).isoformat()
before=measure(WORK/'artifacts/recovery-baseline/paper-trader','recovery_before_context')
after=measure(WORK/'paper-trader','recovery_after_context')
assert before['items_sha256']==after['items_sha256']
assert after['select_queries']<before['select_queries']
print(json.dumps({'environment':sys.version,'measured_at':measured_at,'fixture_generator_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),'synthetic_only':True,'interval':'actual context main with in-memory SQL and intercepted output, includes serialization',
                  'fixture':'80 explicit US symbols, 25 synthetic bars each plus SPY; empty disclosures',
                  'before':before,'after':after,'overall_pipeline_seconds':None,'model_tokens':0,'production_storage_growth':None,
                  'unmeasured_reason':'No production pipeline/model/network/DB run; timing does not prove production timeout resolution'},indent=2))
