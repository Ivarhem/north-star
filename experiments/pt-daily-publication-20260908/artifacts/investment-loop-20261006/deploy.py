"""One-time CR018 deployment; run as clawd after source verification.

Retains the previous release and snapshots both existing databases. No secret
files or local operational configuration are included in the overlay archive.
"""
import hashlib
import json
from pathlib import Path
import shutil
import socket
import sqlite3
import subprocess
import tarfile
from datetime import datetime, timezone

HOME = Path('/home/clawd')
BASE = Path('/service/services/paper_trader_releases')
OLD = BASE/'terminal-20260918-modular-seeds-01'
NEW = BASE/'terminal-20261006-investment-loop-01'
PYTHON = BASE/'runtime-20260909-m5/bin/python'
STATE = Path('/service/state/paper_trader_terminal')
BACKUP = HOME/'paper-trader-cr018-backup-20261006'
UNIT_PATHS = ('paper-trader-paper-league.service',
              'paper-trader-terminal-cycle.service.d/99-investment-loop.conf',
              'paper-trader-terminal.service.d/99-investment-loop.conf')


def call(*argv):
    return subprocess.run(argv, check=True, text=True, capture_output=True).stdout.strip()


def main():
    assert socket.gethostname() == 'ivarhem-XPS-8900'
    assert call('id','-un') == 'clawd'
    assert call('systemctl','show','paper-trader-terminal-cycle.service','-p','ActiveState','--value') == 'inactive'
    assert not BACKUP.exists() and not NEW.exists(), 'deployment_already_started_inspect_receipts'
    assert not (STATE/'terminal/fund-loop.sqlite3').exists(), 'existing_fund_ledger_requires_review'
    assert all(not (Path('/etc/systemd/system')/p).exists() for p in UNIT_PATHS), 'existing_unit_requires_review'
    BACKUP.mkdir(mode=0o700)
    before = {'at':datetime.now(timezone.utc).isoformat(),'old_release':str(OLD),
              'new_release':str(NEW),'host':socket.gethostname(),'account':'clawd'}
    for name in ('paper-trader-terminal','paper-trader-terminal-cycle'):
        (BACKUP/(name+'.service.txt')).write_text(call('systemctl','cat',name+'.service'))
    for name in ('analysis','read'):
        with sqlite3.connect((STATE/f'terminal/{name}.sqlite3').as_uri()+'?mode=ro',uri=True) as source:
            with sqlite3.connect(BACKUP/f'{name}.sqlite3') as dest:
                source.backup(dest)
    (BACKUP/'before.json').write_text(json.dumps(before,indent=2))
    shutil.copytree(OLD,NEW,symlinks=True)
    assert (NEW/'state').resolve() == STATE
    with tarfile.open(HOME/'pt-loop-deploy.tar.gz') as archive:
        for member in archive.getmembers():
            parts = Path(member.name).parts
            assert parts and parts[0] in ('terminal','tests_terminal','configs','docs','AGENTS.md','README.md','overlay-manifest.json')
            assert '..' not in parts and not member.name.startswith('/') and member.isfile()
            assert parts[0] != 'configs' or member.name == 'configs/fund-loop.json'
        archive.extractall(NEW,filter='data')
    manifest = json.loads((NEW/'overlay-manifest.json').read_text())
    assert all(hashlib.sha256((NEW/name).read_bytes()).hexdigest()==sha for name,sha in manifest.items())
    assert (OLD/'configs/terminal-jobs.json').read_bytes() == (NEW/'configs/terminal-jobs.json').read_bytes()
    assert (OLD/'configs/terminal-policy.json').read_bytes() == (NEW/'configs/terminal-policy.json').read_bytes()
    units = BACKUP/'units';units.mkdir()
    league = f'''[Unit]
Description=Paper Trader independent prospective paper league
After=paper-trader-terminal-cycle.service
ConditionPathExists={NEW}/configs/fund-loop.json
ConditionPathExists={STATE}/terminal/analysis.sqlite3
[Service]
Type=oneshot
User=clawd
Group=clawd
WorkingDirectory={NEW}
Environment=PYTHONDONTWRITEBYTECODE=1
ExecStart={PYTHON} -B -m terminal.cli --root {NEW} paper-league run
TimeoutStartSec=120
Restart=no
NoNewPrivileges=true
PrivateTmp=true
UMask=0077
'''
    cycle = f'''[Unit]
OnSuccess=paper-trader-paper-league.service
ConditionPathExists=
ConditionPathExists={NEW}/configs/terminal-jobs.json
ConditionPathExists={STATE}/inputs/acquisition-universe-20260915.json
ConditionPathExists={STATE}/terminal/analysis.sqlite3
ConditionPathExists={STATE}/terminal/read.sqlite3
[Service]
WorkingDirectory={NEW}
ExecStart=
ExecStart={PYTHON} -B -m terminal.cli --root {NEW} run cycle --input {STATE}/inputs/acquisition-universe-20260915.json
'''
    web = f'''[Service]
WorkingDirectory={NEW}
ExecStart=
ExecStart={PYTHON} -B -m uvicorn terminal.web:create_app --factory --root-path /paper-trader --host 127.0.0.1 --port 8001 --app-dir {NEW} --proxy-headers --forwarded-allow-ips=127.0.0.1
'''
    paths = {'paper-trader-paper-league.service':league,
             'paper-trader-terminal-cycle.service.d/99-investment-loop.conf':cycle,
             'paper-trader-terminal.service.d/99-investment-loop.conf':web}
    before['next_cycle'] = call('systemctl','show','paper-trader-terminal-cycle.timer','-p','NextElapseUSecRealtime','--value')
    assert call('systemctl','show','paper-trader-terminal-cycle.service','-p','ActiveState','--value') == 'inactive'
    installed=[]
    try:
        for relative, content in paths.items():
            source=units/relative;source.parent.mkdir(parents=True,exist_ok=True)
            source.write_text(content)
            target=Path('/etc/systemd/system')/relative
            assert not target.exists(), 'concurrent_unit_change'
            call('sudo','-n','mkdir','-p',str(target.parent))
            call('sudo','-n','install','-m','0644',str(source),str(target))
            installed.append(target)
        call('sudo','-n','systemctl','daemon-reload')
        call('sudo','-n','systemctl','restart','paper-trader-terminal.service')
        call('sudo','-n','systemctl','start','paper-trader-paper-league.service')
    except Exception as error:
        recovery=[]
        for argv in [('sudo','-n','systemctl','stop','paper-trader-paper-league.service'),
                     *(('sudo','-n','rm','--',str(p)) for p in installed),
                     ('sudo','-n','systemctl','daemon-reload'),
                     ('sudo','-n','systemctl','restart','paper-trader-terminal.service')]:
            p=subprocess.run(argv,text=True,capture_output=True)
            recovery.append({'argv':list(argv),'returncode':p.returncode})
        (BACKUP/'activation-failure.json').write_text(json.dumps({'error':type(error).__name__,
            'recovery':recovery,'new_release_and_paper_ledger':'retained'},indent=2))
        raise
    result=dict(before,completed_at=datetime.now(timezone.utc).isoformat(),manifest=manifest,
                web=call('systemctl','show','paper-trader-terminal.service','-p','ActiveState','--value'),
                league=call('systemctl','show','paper-trader-paper-league.service','-p','ExecMainStatus','--value'),
                hook=call('systemctl','show','paper-trader-terminal-cycle.service','-p','OnSuccess','--value'),
                backup=str(BACKUP))
    (BACKUP/'deployment.json').write_text(json.dumps(result,indent=2))
    print(json.dumps({k:v for k,v in result.items() if k!='manifest'},indent=2))


if __name__ == '__main__':
    main()
