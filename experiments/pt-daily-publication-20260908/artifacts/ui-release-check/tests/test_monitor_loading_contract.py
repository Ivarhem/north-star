"""Release cache contract: source-only negatives plus in-process static HTTP."""
import contextlib
from dataclasses import replace
import io
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from urllib.parse import urljoin

from scripts import check_monitor_ui_contract as check


class MonitorLoadingTests(unittest.TestCase):
    def setUp(self):
        self.js = check.MONITOR_JS.read_bytes()
        self.token = check.monitor_cache_token(self.js)
        self.html = check.MONITOR_HTML.read_text()
        self.src = f'./static/monitor.js?v={self.token}'
        self.tag = f'<script src="{self.src}"></script>'

    def rejected(self, html, js=None):
        with contextlib.redirect_stdout(io.StringIO()), self.assertRaises(SystemExit) as error:
            check.check_monitor_script_loading(html, self.js if js is None else js, 'synthetic')
        self.assertEqual(error.exception.code, 1)

    def test_current_release_passes_all_existing_html_contracts(self):
        check.check_monitor_html_contract()

    def test_missing_or_unversioned_loader_fails(self):
        self.rejected(self.html.replace(self.tag, ''))
        self.rejected(self.html.replace(self.src, './static/monitor.js'))

    def test_old_literal_and_same_stale_token_on_both_urls_fail(self):
        for stale in ['20260908evidence1', '20260908-lifecycle1', 'sha256-0000000000000000']:
            self.rejected(self.html.replace(self.token, stale))
        with tempfile.TemporaryDirectory() as tmp:
            paths = [Path(tmp) / 'monitor.html', Path(tmp) / 'monitor-mobile-live.html']
            for path in paths:
                path.write_text(self.html.replace(self.token, '20260908evidence1'))
            with patch.object(check, 'MONITOR_HTML', paths[0]), patch.object(check, 'MONITOR_MOBILE_HTML', paths[1]), contextlib.redirect_stdout(io.StringIO()), self.assertRaises(SystemExit):
                check.check_monitor_html_contract()

    def test_mobile_token_mismatch_fails_existing_contract(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'monitor-mobile-live.html'
            path.write_text(self.html.replace(self.token, 'sha256-0000000000000000'))
            with patch.object(check, 'MONITOR_MOBILE_HTML', path), contextlib.redirect_stdout(io.StringIO()), self.assertRaises(SystemExit):
                check.check_monitor_html_contract()

    def test_changed_javascript_requires_new_cache_key(self):
        changed = self.js + b'\n// synthetic future release\n'
        self.rejected(self.html, changed)
        new_html = self.html.replace(self.token, check.monitor_cache_token(changed))
        check.check_monitor_script_loading(new_html, changed, 'synthetic future release')

    def test_comments_templates_and_data_scripts_cannot_fake_loading(self):
        for replacement in [f'<!-- {self.tag} -->', f'<template>{self.tag}</template>',
                            f'<noscript>{self.tag}</noscript>', self.tag.replace('<script ', '<script type="application/json" ')]:
            self.rejected(self.html.replace(self.tag, replacement))

    def test_wrong_path_duplicate_async_or_nomodule_loader_fails(self):
        for replacement in [self.tag.replace('./static/', 'https://example.invalid/static/'),
                            self.tag.replace('monitor.js', 'monitor-old.js'), self.tag * 2,
                            self.tag.replace('<script ', '<script async '), self.tag.replace('<script ', '<script defer '), self.tag.replace('<script ', '<script nomodule ')]:
            self.rejected(self.html.replace(self.tag, replacement))

    def test_exact_versioned_url_serves_current_js_bytes_with_proxy_root(self):
        from fastapi.testclient import TestClient
        from app import main
        # Static responses precede auth checks; lifespan/private providers must not run.
        with patch.object(main, 'settings', replace(main.settings, app_root_path='/paper-trader')), patch.object(main, 'load_auth_users', side_effect=AssertionError('private auth data must not be read')):
            client = TestClient(main.app, root_path='/paper-trader')
            try:
                for page in ['monitor', 'monitor-mobile-live']:
                    url = urljoin('/paper-trader/' + page, self.src)
                    self.assertEqual(url, '/paper-trader/static/monitor.js?v=' + self.token)
                    response = client.get(url)
                    self.assertEqual(response.status_code, 200)
                    self.assertEqual(response.content, self.js)
                    self.assertEqual(check.monitor_cache_token(response.content), self.token)
            finally:
                client.close()


if __name__ == '__main__':
    unittest.main()
