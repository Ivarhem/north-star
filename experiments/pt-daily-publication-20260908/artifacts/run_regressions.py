"""Run only inspected offline suites, including standalone function tests."""
import importlib
import os
from pathlib import Path
import sys
import unittest

root = Path(sys.argv[1]).resolve()
sys.path[:0] = [str(root), str(root / 'tests')]
os.chdir(root)
names = ['investment_evidence', 'investment_evidence_review', 'investment_evidence_routes',
         'status_lifecycle', 'safety_contracts', 'paper_fund_execution_clock',
         'org_recommendation_application', 'committee_risk_rank_shadow', 'portfolio_decision',
         'krx_pit_universe_ingestion', 'profit_improvement_shadow_gates']
suite = unittest.TestSuite()
for name in names:
    mod = importlib.import_module('test_' + name)
    suite.addTests(unittest.defaultTestLoader.loadTestsFromModule(mod))
    for key, value in vars(mod).items():
        if key.startswith('test_') and callable(value):
            suite.addTest(unittest.FunctionTestCase(value))
result = unittest.TextTestRunner(verbosity=2).run(suite)
sys.exit(not result.wasSuccessful())
