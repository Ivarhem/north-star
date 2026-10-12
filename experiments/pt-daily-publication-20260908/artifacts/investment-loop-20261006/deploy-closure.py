"""Apply the reviewed paper-only closure fix, retaining the current ledger."""
from pathlib import Path
import hashlib
import json
import shutil
import sqlite3
import subprocess
import tarfile
from datetime import datetime, timezone

BASE=Path('/service/services/paper_trader_releases')
OLD=BASE/'terminal-20261006-investment-loop-01'
NEW=BASE/'terminal-20261006-investment-loop-02'
BACKUP=Path('/home/clawd/paper-trader-cr018-backup-20261006/closure')
LEDGER=Path('/service/state/paper_trader_terminal/terminal/fund-loop.sqlite3')
PYTHON=BASE/'runtime-20260909-m5/bin/python'
UNITS=('paper-trader-paper-league.service',
       'paper-trader-terminal-cycle.service.d/99-investment-loop.conf',
       'paper-trader-terminal.service.d/99-investment-loop.conf')


def call(*args):
    return subprocess.run(args,check=True,capture_output=True,text=True).stdout.strip()


def ledger_state():
    with sqlite3.connect(LEDGER.as_uri()+'?mode=ro',uri=True) as db:
        return db.execute('SELECT * FROM league_state ORDER BY key').fetchall()


def main():
    assert call('id','-un')=='clawd' and call('hostname')=='ivarhem-XPS-8900'
    assert not NEW.exists() and not BACKUP.exists(), 'already_started_inspect_existing_receipts'
    for u in ('paper-trader-terminal-cycle.service','paper-trader-paper-league.service'):
        assert call('systemctl','show',u,'-p','ActiveState','--value')=='inactive'
    before=ledger_state()
    assert not json.loads(dict(before)['model']).get('comparison_closure')
    original=json.loads((OLD/'overlay-manifest.json').read_text())
    assert all(hashlib.sha256((OLD/p).read_bytes()).hexdigest()==h for p,h in original.items())
    BACKUP.mkdir(mode=0o700)
    with sqlite3.connect(LEDGER.as_uri()+'?mode=ro',uri=True) as source:
        with sqlite3.connect(BACKUP/'fund-loop.sqlite3') as dest:source.backup(dest)
    shutil.copytree(OLD,NEW,symlinks=True)
    with tarfile.open('/home/clawd/pt-loop-closure.tar.gz') as archive:
        assert all(m.isfile() and not Path(m.name).is_absolute() and '..' not in Path(m.name).parts
                   and (m.name in original or m.name=='overlay-manifest.json') for m in archive.getmembers())
        archive.extractall(NEW,filter='data')
    manifest=json.loads((NEW/'overlay-manifest.json').read_text())
    assert all(hashlib.sha256((NEW/p).read_bytes()).hexdigest()==h for p,h in manifest.items())
    assert (NEW/'configs/fund-loop.json').read_bytes()==(OLD/'configs/fund-loop.json').read_bytes()
    replacements=[]
    for relative in UNITS:
        target=Path('/etc/systemd/system')/relative
        content=target.read_text();assert str(OLD) in content and str(NEW) not in content
        backup=BACKUP/'units'/relative;backup.parent.mkdir(parents=True,exist_ok=True);backup.write_text(content)
        replacement=BACKUP/'new-units'/relative;replacement.parent.mkdir(parents=True,exist_ok=True)
        replacement.write_text(content.replace(str(OLD),str(NEW)))
        replacements.append((target,backup,replacement))
    try:
        for target,_,replacement in replacements:
            call('sudo','-n','install','-m','0644',str(replacement),str(target))
        call('sudo','-n','systemctl','daemon-reload')
        call('sudo','-n','systemctl','restart','paper-trader-terminal.service')
        call('sudo','-n','systemctl','start','paper-trader-paper-league.service')
        assert ledger_state()==before, 'existing_first_day_ledger_changed'
    except Exception as error:
        recovery=[]
        for target,backup,_ in replacements:
            p=subprocess.run(['sudo','-n','install','-m','0644',str(backup),str(target)],capture_output=True)
            recovery.append(p.returncode)
        for args in [('sudo','-n','systemctl','daemon-reload'),('sudo','-n','systemctl','restart','paper-trader-terminal.service')]:
            recovery.append(subprocess.run(args,capture_output=True).returncode)
        (BACKUP/'failure.json').write_text(json.dumps({'error':type(error).__name__,'restore_exit_codes':recovery}))
        raise
    status=json.loads(subprocess.check_output([str(PYTHON),'-B','-m','terminal.cli','--root',str(NEW),'paper-league','status'],cwd=NEW,text=True))
    result={'at':datetime.now(timezone.utc).isoformat(),'release':str(NEW),'backup':str(BACKUP),
            'ledger_preserved':True,'session_count':status['league']['session_count'],
            'operating_arm':status['operating_arm'],'real_trading':status['real_trading'],
            'web':call('systemctl','show','paper-trader-terminal.service','-p','ActiveState','--value'),
            'league_exit':call('systemctl','show','paper-trader-paper-league.service','-p','ExecMainStatus','--value'),
            'hook':call('systemctl','show','paper-trader-terminal-cycle.service','-p','OnSuccess','--value'),
            'manifest':manifest}
    (BACKUP/'deployment.json').write_text(json.dumps(result,indent=2))
    print(json.dumps({k:v for k,v in result.items() if k!='manifest'},indent=2))


if __name__=='__main__':main()
