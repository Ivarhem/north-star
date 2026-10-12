"""Actual producer-tail/file/publication integration -> synthetic renderer fixture.

Uses the same asserted recovery test, collecting only synthetic view/receipt data.
No production DB or recommendation algorithm, subprocess or network is executed.
"""
import copy
import json
import sys
from pathlib import Path
from unittest.mock import patch
WORK=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(WORK/'paper-trader'),str(WORK/'paper-trader/tests')]
from test_publication_recovery import RecoveryTests, core, evidence
published=[]; views=[]
original_publish=core.publish; original_read=evidence.read_view
def publish(*args,**kwargs):
    result=original_publish(*args,**kwargs);published.append(copy.deepcopy(result));return result
def read(*args,**kwargs):
    result=original_read(*args,**kwargs);views.append(copy.deepcopy(result));return result
case=RecoveryTests('test_actual_producer_file_reread_pipeline_and_independent_publication')
try:
    case.setUp()
    with patch.object(core,'publish',side_effect=publish),patch.object(evidence,'read_view',side_effect=read):
        case.test_actual_producer_file_reread_pipeline_and_independent_publication()
finally:
    case.doCleanups()
out=Path(__file__).parent
(out/'producer-publication-view.json').write_text(json.dumps(views[0],ensure_ascii=False,indent=2)+'\n')
(out/'producer-publication-receipts.json').write_text(json.dumps({'synthetic_only':True,'receipts':published,
    'checks':['new generation identity persisted in actual tmp/static files and save adapter',
              'reread file -> real isolated SQLite -> three scope pointers',
              'identical input retry deduplicated','old file/new cycle rejected, original pointer retained'],
    'limitations':['Recommendation calculation and recommendation DB adapter intercepted; evidence SQLite real.',
                   'Synthetic calendar is not a production calendar.']},ensure_ascii=False,indent=2)+'\n')
print('PASS: producer -> file -> reread -> publication -> renderer fixture')
