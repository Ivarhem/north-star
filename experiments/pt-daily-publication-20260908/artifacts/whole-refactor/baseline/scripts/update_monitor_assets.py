"""Bind both monitor documents to actual local JS/CSS bytes (no build dependencies)."""
import hashlib
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1] / 'static'
for name in ('monitor.html', 'monitor-mobile-live.html'):
    path = ROOT / name
    content = path.read_text()
    for asset in ('monitor.js', 'investment-evidence.js', 'monitor-navigation.js',
                  'style.css', 'investment-evidence.css', 'monitor-readability.css'):
        digest = hashlib.sha256((ROOT / asset).read_bytes()).hexdigest()[:16]
        content, count = re.subn(re.escape(asset) + r'\?v=[A-Za-z0-9_-]+',
                                 asset + '?v=sha256-' + digest, content)
        assert count == 1, (name, asset, count)
    path.write_text(content)
