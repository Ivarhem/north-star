"""Run the 24 unchanged acceptance IDs and retain actual assertion failures."""
import hashlib
import json
from pathlib import Path
import platform
import sys
import unittest
from datetime import datetime, timezone

BASE=Path(__file__).resolve().parent.parent
sys.path[:0]=[str(BASE/'paper-trader'),str(BASE/'paper-trader/tests')]
from test_daily_publication import DailyPublicationTests

cases=json.loads((BASE/'references/ACCEPTANCE_CASES.json').read_text())['cases']
results=[]
for case in cases:
    suite=unittest.TestSuite([DailyPublicationTests('test_'+case['id'])])
    result=unittest.TextTestRunner(verbosity=2).run(suite)
    results.append({'id':case['id'],'passed':result.wasSuccessful(),'tests_run':result.testsRun,
                    'failures':[s for _,s in result.failures],'errors':[s for _,s in result.errors]})
packet={'at':datetime.now(timezone.utc).isoformat(),'environment':{'python':sys.version,'platform':platform.platform()},
        'acceptance_input_sha256':hashlib.sha256((BASE/'references/ACCEPTANCE_CASES.json').read_bytes()).hexdigest(),
        'synthetic_calendars_only':True,'production_observed':False,'cases':results,
        'passed':sum(r['passed'] for r in results),'total':len(results)}
(BASE/'artifacts/acceptance-results.json').write_text(json.dumps(packet,indent=2,ensure_ascii=False))
sys.exit(packet['passed']!=packet['total'])
