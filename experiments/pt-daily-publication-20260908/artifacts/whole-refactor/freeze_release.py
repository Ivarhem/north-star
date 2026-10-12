"""Source-only release, forward/reverse patches, and fixed review hashes."""
import difflib
import hashlib
import json
import tarfile
from datetime import datetime,timezone
from pathlib import Path

W=Path(__file__).resolve().parents[2];R=W/"paper-trader";A=W/"artifacts/whole-refactor"
baseline=json.loads((A/"baseline-manifest.json").read_text())
paths=[R/p for p in ("AGENTS.md",".gitignore","README.md","requirements.txt","start.sh")]
paths += list(R.glob("terminal/**/*.py"))+list(R.glob("terminal/assets/*"))+list(R.glob("tests_terminal/*.py"))+list(R.glob("tests_terminal/*.mjs"))+list(R.glob("configs/terminal-*.json"))+list(R.glob("docs/terminal*.md"))
current={str(p.relative_to(R)):hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(set(paths)) if p.is_file()}
assert all(hashlib.sha256((A/"baseline"/p).read_bytes()).hexdigest()==h for p,h in baseline.items())
changes=[];forward=[];reverse=[]
for name in sorted(set(baseline)|set(current)):
    if baseline.get(name)==current.get(name):continue
    old=(A/"baseline"/name).read_text().splitlines(True) if name in baseline else []
    new=(R/name).read_text().splitlines(True) if name in current else []
    before="a/"+name if name in baseline else "/dev/null"
    after="b/"+name if name in current else "/dev/null"
    forward.extend(difflib.unified_diff(old,new,fromfile=before,tofile=after))
    reverse.extend(difflib.unified_diff(new,old,fromfile="a/"+name if name in current else "/dev/null",tofile="b/"+name if name in baseline else "/dev/null"))
    changes.append({"path":name,"operation":"modify" if name in baseline and name in current else "delete" if name in baseline else "add",
                    "baseline_sha256":baseline.get(name),"implemented_sha256":current.get(name),"bytes":(R/name).stat().st_size if name in current else 0})
(A/"patch.diff").write_text("".join(forward));(A/"rollback.diff").write_text("".join(reverse))
(A/"source-manifest.json").write_text(json.dumps(current,indent=2)+"\n")
manifest={"schema":"pt.whole_refactor_manifest.v1","created_at":datetime.now(timezone.utc).isoformat(),
          "baseline_ref":"artifacts/whole-refactor/baseline-manifest.json","baseline_files":len(baseline),"source_files":len(current),
          "production_baseline_ref":"references/REFACTOR_DEPLOYED_BASELINE_20260909.json","application_files":changes,"source_manifest":current,
          "patch":"artifacts/whole-refactor/patch.diff","patch_sha256":hashlib.sha256((A/"patch.diff").read_bytes()).hexdigest(),
          "baseline_archive_hashes_unchanged":True,"non_source_data":"Untracked paper_trader.db contents not read, exported, modified, or deleted",
          "deployment":"side-by-side candidate only; never apply deletions to active protective-monitor release"}
(W/"WHOLE_REFACTOR_CHANGED_FILES.json").write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+"\n")
with tarfile.open(A/"source.tar.gz","w:gz") as archive:
    for name in current:archive.add(R/name,arcname=name,recursive=False)
print(json.dumps({"source_files":len(current),"changes":len(changes),"source_manifest_sha256":hashlib.sha256((A/"source-manifest.json").read_bytes()).hexdigest()}))
