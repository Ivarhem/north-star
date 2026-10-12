"""Package and validate the exact isolated-baseline delta. No deployment."""
import hashlib
import io
import json
from pathlib import Path
import subprocess
import tarfile
import tempfile

workspace = Path(__file__).resolve().parents[1]
root = workspace / 'paper-trader'
baseline = json.loads((workspace / 'SOURCE_BASELINE.json').read_text())['files']
def git(*args):
    return subprocess.check_output(['git', '-C', str(root), *args])
def digest(data):
    return hashlib.sha256(data).hexdigest()
modified = git('diff', '--name-only', 'HEAD').decode().splitlines()
added = git('ls-files', '--others', '--exclude-standard').decode().splitlines()
paths = sorted(set(modified + added))
rows = []
for path in paths:
    target = root / path
    if path in baseline:
        assert digest(git('show', f'HEAD:{path}')) == baseline[path], path
    data = target.read_bytes() if target.exists() else None
    rows.append({'path': path, 'operation': 'add' if path not in baseline else 'modify' if data is not None else 'delete',
                 'baseline_sha256': baseline.get(path), 'implemented_sha256': digest(data) if data is not None else None,
                 'bytes': len(data) if data is not None else 0})
unchanged = [path for path in baseline if path not in paths]
assert all(digest((root / path).read_bytes()) == baseline[path] for path in unchanged)
patch = git('diff', '--binary', 'HEAD')
for path in added:
    result = subprocess.run(['git', 'diff', '--no-index', '--binary', '--', '/dev/null', path], cwd=root, capture_output=True)
    assert result.returncode == 1, result.stderr
    patch += result.stdout
for line in patch.decode().splitlines():
    if line.startswith(('--- ', '+++ ')):
        name = line[4:]
        assert name == '/dev/null' or name.startswith(('a/', 'b/')) and not any(part == '..' for part in Path(name).parts), line
        assert 'paper-trader/' not in name, line
patch_path = workspace / 'artifacts/implementation.patch'
patch_path.write_bytes(patch)
with tempfile.TemporaryDirectory(dir=workspace / 'artifacts/tmp') as directory:
    checkout = Path(directory)
    tarfile.open(fileobj=io.BytesIO(git('archive', 'HEAD'))).extractall(checkout, filter='data')
    subprocess.run(['git', 'apply', '--check', str(patch_path)], cwd=checkout, check=True)
    subprocess.run(['git', 'apply', str(patch_path)], cwd=checkout, check=True)
    for row in rows:
        assert digest((checkout / row['path']).read_bytes()) == row['implemented_sha256']
    assert all(digest((checkout / path).read_bytes()) == baseline[path] for path in unchanged)
    subprocess.run(['git', 'apply', '--reverse', '--check', str(patch_path)], cwd=checkout, check=True)
    subprocess.run(['git', 'apply', '--reverse', str(patch_path)], cwd=checkout, check=True)
    assert all(digest((checkout / path).read_bytes()) == sha for path, sha in baseline.items())
    assert all(not (checkout / path).exists() for path in added)
manifest = {'source_baseline': 'SOURCE_BASELINE.json', 'application_root': 'paper-trader', 'application_files': rows}
(workspace / 'CHANGED_FILES.json').write_text(json.dumps(manifest, indent=2) + '\n')
validation = {'baseline_file_count': len(baseline), 'application_files': len(rows), 'unchanged_baseline_files': len(unchanged),
              'unchanged_hashes_verified': True, 'patch_root_relative': True, 'patch_apply_hashes_match': True,
              'reverse_patch_restores_baseline': True, 'patch_sha256': digest(patch)}
(workspace / 'artifacts/package-validation.json').write_text(json.dumps(validation, indent=2) + '\n')
print(json.dumps(validation))
