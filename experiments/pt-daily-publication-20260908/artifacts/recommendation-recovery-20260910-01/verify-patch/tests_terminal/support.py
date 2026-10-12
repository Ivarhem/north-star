"""All synthetic test writes stay alongside this checkout's artifacts."""
import tempfile
from pathlib import Path

def temporary():
    root=Path(__file__).resolve().parents[2]/"artifacts/whole-refactor/tmp"
    root.mkdir(parents=True,exist_ok=True)
    return tempfile.TemporaryDirectory(dir=root)
