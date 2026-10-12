"""Run only synthetic tests, including plain-function tests without pytest."""
import importlib
import inspect
import os
from pathlib import Path
import sys
import unittest

workspace = Path(__file__).resolve().parents[1]
root = workspace / ('artifacts/tmp/baseline' if '--baseline' in sys.argv else 'paper-trader')
os.environ['TMPDIR'] = str(workspace / 'artifacts/tmp')
os.chdir(root)
sys.path[:0] = [str(root), str(root / 'tests')]
modules = [
    'test_status_lifecycle', 'test_investment_evidence', 'test_investment_evidence_review',
    'test_investment_evidence_routes', 'test_agent_status_truthfulness',
    'test_recommendation_summary_contract', 'test_watch_validating_visibility',
    'test_paper_fund_execution_clock', 'test_committee_risk_rank_shadow',
    'test_org_recommendation_application', 'test_profit_improvement_shadow_gates',
]
suite = unittest.TestSuite()
for name in modules:
    if '--baseline' in sys.argv and name == 'test_status_lifecycle':
        continue
    module = importlib.import_module(name)
    suite.addTests(unittest.defaultTestLoader.loadTestsFromModule(module))
    for key, value in vars(module).items():
        if key.startswith('test_') and inspect.isfunction(value):
            if inspect.signature(value).parameters:
                raise RuntimeError(f'Cannot emulate pytest fixture: {name}.{key}')
            suite.addTest(unittest.FunctionTestCase(value, description=f'{name}.{key}'))
result = unittest.TextTestRunner(verbosity=2).run(suite)
raise SystemExit(0 if result.wasSuccessful() else 1)
