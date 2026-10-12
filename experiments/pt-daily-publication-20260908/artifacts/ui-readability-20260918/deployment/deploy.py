"""Scoped static release: exact baseline, backup, atomic directory exchange, HTTP checks."""
import ctypes, hashlib, json, os, shutil, stat, subprocess, sys, urllib.request, urllib.error
from datetime import datetime, timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parent
M=json.loads((ROOT/'manifest.json').read_text())
TARGET=Path(M['remote_target_expected'])
assert str(TARGET)=='/service/services/paper_trader_releases/terminal-20260916-research-levels-01/terminal/assets'
def digest(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def hashes(p):
    assert p.is_dir() and not p.is_symlink()
    assert all(x.is_file() and not x.is_symlink() for x in p.iterdir())
    return {x.name:digest(x) for x in p.iterdir()}
def stamp(): return datetime.now(timezone.utc).isoformat()
def protected():
    paths=list(TARGET.parent.glob('*.py'))
    paths += [Path('/etc/systemd/system')/n for n in ['paper-trader-terminal.service','paper-trader-terminal-cycle.service','paper-trader-terminal-cycle.timer']]
    return {str(p):digest(p) for p in paths if p.is_file()}
def runtime():
    return subprocess.check_output(['systemctl','show','paper-trader-terminal.service','-p','MainPID','-p','ActiveState'],text=True).strip()
def exchange(a,b):
    libc=ctypes.CDLL(None,use_errno=True)
    fn=libc.renameat2
    fn.argtypes=[ctypes.c_int,ctypes.c_char_p,ctypes.c_int,ctypes.c_char_p,ctypes.c_uint]
    if fn(-100,os.fsencode(a),-100,os.fsencode(b),2): raise OSError(ctypes.get_errno(),'atomic directory exchange failed')
    fd=os.open(a.parent,os.O_DIRECTORY)
    try: os.fsync(fd)
    finally: os.close(fd)
def http_checks():
    rows=[]
    for base in ['http://127.0.0.1:8001','https://ivarhem.asuscomm.com/paper-trader']:
        for route in ['/health','/api/overview']+['/assets/'+n for n in M['changed']]:
            req=urllib.request.Request(base+route,headers={'Cache-Control':'no-cache'})
            try: response=urllib.request.urlopen(req,timeout=15)
            except urllib.error.HTTPError as e: response=e
            with response:
                status=response.status; body=response.read(); headers=response.headers
            row={'url':base+route,'status':status,'sha256':hashlib.sha256(body).hexdigest(),'content_type':headers.get('Content-Type'),'cache_control':headers.get('Cache-Control')}
            assert status==(401 if route=='/api/overview' else 200),row
            if route.startswith('/assets/'):
                assert row['sha256']==M['candidate'][route.rsplit('/',1)[1]],row
                assert headers.get('Cache-Control')=='no-cache',row
                assert ('text/css' if route.endswith('.css') else 'javascript') in headers.get('Content-Type',''),row
            rows.append(row)
    return rows
if __name__=='__main__':
    assert sys.argv[1:] == ['apply']
    assert hashes(TARGET)==M['baseline'],'production drift'
    assert hashes(ROOT/'assets')==M['candidate'],'candidate mismatch'
    before=protected(); pid=runtime(); started=stamp()
    assert 'ActiveState=active' in pid
    backup=ROOT/'pre-deploy-assets'; shutil.copytree(TARGET,backup,copy_function=shutil.copy2)
    assert hashes(backup)==M['baseline']
    meta={p.name:{'mode':stat.S_IMODE(p.stat().st_mode),'uid':p.stat().st_uid,'gid':p.stat().st_gid,'mtime_ns':p.stat().st_mtime_ns} for p in TARGET.iterdir()}
    (ROOT/'backup-metadata.json').write_text(json.dumps(meta,indent=2))
    stage=TARGET.with_name('assets-cr015-previous-20260918')
    shutil.copytree(ROOT/'assets',stage)
    for p in stage.iterdir(): os.chmod(p,meta[p.name]['mode'])
    os.chmod(stage,stat.S_IMODE(TARGET.stat().st_mode))
    assert hashes(TARGET)==M['baseline'] and hashes(stage)==M['candidate']
    assert protected()==before and runtime()==pid
    exchange(TARGET,stage)
    receipt={'started_at':started,'backup':str(backup),'previous_directory':str(stage),'target':str(TARGET),'changed':M['changed'],'restart_performed':False,'database_changed':False}
    try:
        assert hashes(TARGET)==M['candidate'] and hashes(stage)==M['baseline']
        receipt['http']=http_checks()
        assert protected()==before and runtime()==pid
        receipt.update(state='deployed_verified',finished_at=stamp(),runtime=pid,protected_hashes=before,candidate_hashes=hashes(TARGET))
    except BaseException as e:
        receipt['error']=str(e)
        if hashes(TARGET)==M['candidate'] and hashes(stage)==M['baseline']:
            exchange(TARGET,stage); receipt['state']='rolled_back'; assert hashes(TARGET)==M['baseline']
        else: receipt['state']='manual_review_required'
        (ROOT/'receipt.json').write_text(json.dumps(receipt,indent=2)); raise
    (ROOT/'receipt.json').write_text(json.dumps(receipt,indent=2))
    print(json.dumps({k:receipt[k] for k in ['state','backup','target','changed','restart_performed','runtime']},indent=2))
