import hashlib,json
from pathlib import Path
W=Path(__file__).resolve().parents[2];R=W/'paper-trader';O=Path(__file__).parent/'baseline'
base=json.loads((W/'references/REFACTOR_DEPLOYED_BASELINE_20260909.json').read_text())['files']
for p in ['README.md','tools/diagnostics/paper_trader_contract_check.py','tests/test_writer_receipts.py']:
    data=(R/p).read_text()
    if p=='tests/test_writer_receipts.py':
        start=data.index('        shim=(ROOT/');end=data.index('\n',data.index("        self.assertIn('research_execution --verify-worker',worker)",start))
        data=data[:start]+"        self.assertIn('--skip-data-refresh',(ROOT/'scripts/run_research_org_cron.sh').read_text())"+data[end:]
    assert hashlib.sha256(data.encode()).hexdigest()==base[p],p
    target=O/p;target.parent.mkdir(parents=True,exist_ok=True);target.write_text(data)
