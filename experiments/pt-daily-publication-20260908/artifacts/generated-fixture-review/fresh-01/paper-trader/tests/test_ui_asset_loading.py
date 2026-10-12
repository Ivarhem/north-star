"""New UI assets use real parsed tags and exact in-process HTTP bytes; no lifespan."""
import contextlib
from dataclasses import replace
import io
import re
import unittest
from unittest.mock import patch
from scripts import check_monitor_ui_contract as check


class UIAssetTests(unittest.TestCase):
    def test_stale_inert_missing_and_duplicate_assets_rejected(self):
        html = check.MONITOR_HTML.read_text()
        check.check_readability_assets(html, 'current')
        for asset in ('monitor-navigation.js', 'monitor-readability.css', 'investment-evidence.css', 'style.css'):
            tag = re.search(r'<(?:script|link)\b[^>]*' + re.escape(asset) + r'\?v=[^>]+>(?:</script>)?', html)[0]
            for changed in ('', '<!--' + tag + '-->', '<template>' + tag + '</template>', tag + tag,
                            re.sub(r'sha256-[a-f0-9]+', 'sha256-0000000000000000', tag)):
                with self.subTest(asset=asset, mutation=changed), contextlib.redirect_stdout(io.StringIO()), self.assertRaises(SystemExit):
                    check.check_readability_assets(html.replace(tag, changed), 'synthetic negative')

    def test_new_assets_serve_exact_bytes_under_both_monitor_urls(self):
        from fastapi.testclient import TestClient
        from app import main
        from urllib.parse import urljoin
        with patch.object(main, 'settings', replace(main.settings, app_root_path='/paper-trader')), patch.object(main, 'load_auth_users', side_effect=AssertionError('private auth forbidden')):
            client = TestClient(main.app, root_path='/paper-trader')
            try:
                for page in ('monitor', 'monitor-mobile-live'):
                    for name in ('monitor-navigation.js','monitor-readability.css','investment-evidence.js','investment-evidence.css','style.css'):
                        raw = (check.ROOT / 'static' / name).read_bytes()
                        url = urljoin('/paper-trader/' + page, './static/' + name + '?v=' + check.monitor_cache_token(raw))
                        response = client.get(url)
                        self.assertEqual(response.status_code, 200)
                        self.assertEqual(response.content, raw)
            finally:
                client.close()
