"""One bounded operator cutover; preserves old release, policy and state backups."""
from pathlib import Path
import hashlib
import json
import os
import shutil
import sqlite3
import subprocess

BASE = Path('/home/clawd/pt-rollout-20260918')
OLD = Path('/service/services/paper_trader_releases/terminal-20260916-research-levels-01')
NEW = Path('/service/services/paper_trader_releases/terminal-20260918-modular-seeds-01')
STATE = Path('/service/state/paper_trader_terminal')
PY = '/service/services/paper_trader_releases/runtime-20260909-m5/bin/python'
BACKUP = BASE / 'pre-cutover'
WEB = 'paper-trader-terminal.service'
CYCLE = 'paper-trader-terminal-cycle.service'
TIMER = 'paper-trader-terminal-cycle.timer'


def run(*args, **kwargs):
    return subprocess.run(args, check=True, text=True, capture_output=True, **kwargs).stdout


def install(text, target):
    local = BASE / (Path(target).parent.name + '-' + Path(target).name)
    local.write_text(text)
    run('sudo', '-n', 'install', '-D', '-m', '0644', str(local), target)


def main():
    assert not NEW.exists(), 'release_already_exists'
    assert not BACKUP.exists(), 'backup_already_exists'
    assert run('systemctl', 'show', CYCLE, '-p', 'ActiveState', '--value').strip() == 'inactive'
    assert run('systemctl', 'show', WEB, '-p', 'WorkingDirectory', '--value').strip() == str(OLD)
    assert json.loads((OLD / 'configs/terminal-policy.json').read_text()) == json.loads((BASE / 'operator-policy-before.json').read_text()), 'policy_drift'
    qa = (BASE / 'qa.log').read_text()
    assert 'Ran 266 tests' in qa and 'FAILED (failures=1, errors=3)' in qa
    repaired = (BASE / 'qa-repair.log').read_text()
    assert 'Ran 36 tests' in repaired and 'FAILED (errors=1)' in repaired
    assert '\nOK\n' in (BASE / 'qa-oracle-final.log').read_text(), 'final_oracle_check_not_passed'
    BACKUP.mkdir(mode=0o700)
    for unit in (WEB, CYCLE, TIMER):
        (BACKUP / (unit + '.txt')).write_text(run('systemctl', 'cat', unit))
    shutil.copy2(OLD / 'configs/terminal-policy.json', BACKUP / 'policy.json')
    run('sudo', '-n', 'install', '-d', '-o', 'clawd', '-g', 'clawd', str(NEW))
    shutil.copytree(OLD, NEW, symlinks=True, dirs_exist_ok=True)
    for name in ('terminal', 'tests_terminal', 'docs'):
        shutil.copytree(BASE / 'qa' / name, NEW / name, dirs_exist_ok=True)
    shutil.copy2(BASE / 'qa/AGENTS.md', NEW / 'AGENTS.md')
    shutil.copy2(BASE / 'qa/start.sh', NEW / 'start.sh')
    shutil.copy2(BASE / 'operator-policy-after.json', NEW / 'configs/terminal-policy.json')
    (NEW / 'operator').mkdir(exist_ok=True)
    shutil.copy2(BASE / 'monitor.py', NEW / 'operator/monitor.py')
    assert (NEW / 'state').is_symlink() and (NEW / 'state').resolve() == STATE
    targets = {WEB: f'/etc/systemd/system/{WEB}.d/90-modular-seeds.conf',
               CYCLE: f'/etc/systemd/system/{CYCLE}.d/90-modular-seeds.conf'}
    assert all(not Path(p).exists() for p in targets.values()), 'dropin_collision'
    switched = False
    try:
        run('sudo', '-n', 'systemctl', 'stop', TIMER)
        assert run('systemctl', 'show', CYCLE, '-p', 'ActiveState', '--value').strip() == 'inactive'
        run('sudo', '-n', 'systemctl', 'stop', WEB)
        for name in ('analysis.sqlite3', 'read.sqlite3'):
            src = sqlite3.connect((STATE / 'terminal' / name).as_uri() + '?mode=ro', uri=True)
            dst = sqlite3.connect(BACKUP / name)
            src.backup(dst); dst.close(); src.close()
        run(PY, '-B', '-c', 'from terminal import service,publication;from terminal.domain import identity;'
            'p=service.load_policy();service.initialize("state/terminal/analysis.sqlite3","state/terminal/read.sqlite3",p);'
            'publication.set_policy("state/terminal/read.sqlite3",p["version"],identity(p))', cwd=NEW)
        install(f'[Service]\nWorkingDirectory={NEW}\nExecStart=\nExecStart={PY} -B -m uvicorn terminal.web:create_app --factory --root-path /paper-trader --host 127.0.0.1 --port 8001 --app-dir {NEW} --proxy-headers --forwarded-allow-ips=127.0.0.1\n', targets[WEB])
        install(f'[Unit]\nConditionPathExists=\nConditionPathExists={NEW}/configs/terminal-jobs.json\nConditionPathExists={STATE}/inputs/acquisition-universe-20260915.json\nConditionPathExists={STATE}/terminal/analysis.sqlite3\nConditionPathExists={STATE}/terminal/read.sqlite3\n[Service]\nWorkingDirectory={NEW}\nExecStart=\nExecStart={PY} -B -m terminal.cli --root {NEW} run cycle --input {STATE}/inputs/acquisition-universe-20260915.json\n', targets[CYCLE])
        run('sudo', '-n', 'systemctl', 'daemon-reload')
        run('sudo', '-n', 'systemctl', 'start', WEB)
        switched = True
        run('sudo', '-n', 'systemctl', 'start', TIMER)
    except BaseException:
        run('sudo', '-n', 'systemctl', 'stop', WEB)
        for target in targets.values():
            if Path(target).exists(): run('sudo', '-n', 'rm', target)
        # No cycle was launched here: keep additive schema and restore policy only.
        run(PY, '-B', '-c', 'from terminal import service,publication;from terminal.domain import identity;'
            'p=service.load_policy();publication.set_policy("state/terminal/read.sqlite3",p["version"],identity(p))', cwd=OLD)
        run('sudo', '-n', 'systemctl', 'daemon-reload')
        run('sudo', '-n', 'systemctl', 'start', WEB, TIMER)
        raise
    hashes = {str(p.relative_to(NEW)): hashlib.sha256(p.read_bytes()).hexdigest()
              for p in (NEW / 'terminal').rglob('*') if p.is_file() and '__pycache__' not in p.parts}
    (BASE / 'cutover.json').write_text(json.dumps({'new_release': str(NEW), 'old_release': str(OLD),
        'backup': str(BACKUP), 'switched': switched, 'source_hashes': hashes}, indent=2))
    print(json.dumps({'release': str(NEW), 'switched': switched, 'backup': str(BACKUP)}))


if __name__ == '__main__':
    main()
