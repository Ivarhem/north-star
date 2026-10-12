import ast
import importlib.util
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]


class RouteWiringTests(unittest.TestCase):
    def test_router_is_integrated_into_existing_app_not_auth_exempt(self):
        source = (ROOT / 'app/main.py').read_text()
        tree = ast.parse(source)
        self.assertIn('app.include_router(investment_evidence_router)', source)
        exempt = next(node for node in tree.body if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == 'AUTH_EXEMPT_PATHS' for t in node.targets))
        self.assertFalse(any('investment-evidence' in v for v in ast.literal_eval(exempt.value)))


@unittest.skipUnless(importlib.util.find_spec('fastapi') and importlib.util.find_spec('httpx'), 'FastAPI/httpx unavailable locally; run on operator staging runtime')
class EvidenceHTTPTests(unittest.TestCase):
    def test_scopes_history_validation_and_root_path(self):
        from fastapi import FastAPI
        from fastapi.testclient import TestClient
        from app import evidence_routes
        from tools.agents.lib.investment_evidence import run
        from test_investment_evidence import sample_inputs, AT
        with tempfile.TemporaryDirectory() as temp:
            store = Path(temp) / 'evidence.sqlite3'
            run(store, sample_inputs, AT)
            app = FastAPI(root_path='/paper-trader')
            app.include_router(evidence_routes.router)
            with patch.object(evidence_routes, 'STORE', store), TestClient(app, root_path='/paper-trader') as client:
                self.assertEqual(client.get('/api/investment-evidence?scope=bad').status_code, 422)
                self.assertEqual(client.get('/api/investment-evidence?symbol=ABC/DEF').status_code, 400)
                self.assertEqual(client.get('/api/investment-evidence?snapshot_id=../bad').status_code, 422)
                response = client.get('/api/investment-evidence?scope=recommendations&symbol=005930.KS')
                self.assertEqual(response.status_code, 200)
                self.assertEqual(len(response.json()['snapshot']['records']), 1)
                self.assertEqual(len(client.get('/api/investment-evidence/history').json()['history']), 1)


if __name__ == '__main__':
    unittest.main()
