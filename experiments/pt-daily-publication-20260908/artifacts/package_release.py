"""Cumulative release entrypoint, including approved UI priority follow-up."""
import runpy
from pathlib import Path
runpy.run_path(str(Path(__file__).with_name("package_ui_release.py")), run_name="__main__")
