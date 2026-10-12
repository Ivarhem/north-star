"""Freeze this candidate only; never touch operator receipts or old checkpoints."""
import argparse
import hashlib
import json
import shutil
from pathlib import Path
from datetime import datetime, timezone

W = Path(__file__).resolve().parents[2]
R = W / "paper-trader"
parser = argparse.ArgumentParser()
parser.add_argument("slice")
parser.add_argument("--next", required=True)
parser.add_argument("--tests", required=True)
args = parser.parse_args()
target = W / "artifacts/whole-refactor/checkpoints" / args.slice
target.mkdir(parents=True, exist_ok=False)
paths = sorted([*R.glob("terminal/**/*.py"), *R.glob("terminal/assets/*"), *R.glob("tests_terminal/*"),
                *R.glob("configs/terminal-*.json"), *R.glob("docs/terminal*.md")])
manifest = {}
for path in paths:
    if not path.is_file() or "__pycache__" in path.parts: continue
    relative = path.relative_to(R)
    dest = target / "source" / relative
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(path, dest)
    manifest[str(relative)] = hashlib.sha256(path.read_bytes()).hexdigest()
(target / "manifest.json").write_text(json.dumps(manifest, indent=2)+"\n")
now = datetime.now(timezone.utc).isoformat()
(target / "result.json").write_text(json.dumps({"slice":args.slice,"at":now,"tests":args.tests},ensure_ascii=False,indent=2)+"\n")
p = W / "WHOLE_REFACTOR_PROGRESS.json"
progress = json.loads(p.read_text())
progress.update(updated_at=now, last_code_change_at=now, phase="implementation", current_milestone=args.slice.split("-")[0],
                current_one=args.slice+" 체크포인트 검증 완료", next_one=args.next, checkpoint_path=str(target.relative_to(W)), production_deployed=False, schedules_enabled=False)
progress["completed_slices"].append(args.slice)
progress["test_results"].append({"slice":args.slice,"result":args.tests})
p.write_text(json.dumps(progress,ensure_ascii=False,indent=2)+"\n")
print(target.relative_to(W))
