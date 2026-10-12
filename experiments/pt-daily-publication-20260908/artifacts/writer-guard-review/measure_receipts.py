"""Bounded local metadata I/O comparison, no runtime artifact input."""
import hashlib
import json
import os
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
WORK=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(WORK/'paper-trader'))
from tools.agents.lib import writer_receipts as wr

with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as name:
    root=Path(name);os.environ['PT_WRITER_AUDIT_DIR']=str(root/'audit')
    data=json.dumps({'synthetic':True,'value':'x'*1000})
    paths=[root/f'synthetic_{i}_latest.json' for i in range(200)]
    started=time.perf_counter()
    for p in paths: p.write_text(data)
    before=time.perf_counter()-started
    started=time.perf_counter()
    for p in paths:
        with wr.recorded_write(p): p.write_text(data)
    after=time.perf_counter()-started
    started=time.perf_counter()
    for _ in range(20): wr.capture([root],str)
    capture=time.perf_counter()-started
    logs=list((root/'audit').glob('*.jsonl'))
    result={'at':datetime.now(timezone.utc).isoformat(),'python':sys.version,'synthetic_only':True,
            'fixture_sha256':hashlib.sha256(data.encode()).hexdigest(),'files':200,
            'interval':'200 identical JSON file writes; uninstrumented vs same writes with metadata receipt fsync',
            'plain_seconds':before,'receipted_seconds':after,'twenty_snapshots_seconds':capture,
            'receipt_rows':sum(len(p.read_text().splitlines()) for p in logs),
            'receipt_bytes':sum(p.stat().st_size for p in logs),
            'model_calls':0,'external_calls':0,'production_overhead':None,
            'limitation':'Single synthetic local sample; no production filesystem or pipeline timing claim.'}
(Path(__file__).parent/'resource-comparison.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result))
