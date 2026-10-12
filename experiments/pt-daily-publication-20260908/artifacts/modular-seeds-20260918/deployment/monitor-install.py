from pathlib import Path
import subprocess
import shutil
import json

BASE = Path('/home/clawd/pt-rollout-20260918')
ROOT = Path('/service/services/paper_trader_releases/terminal-20260918-modular-seeds-01')
STATE = '/service/state/paper_trader_terminal'
OUTPUT = STATE + '/monitoring'
PY = '/service/services/paper_trader_releases/runtime-20260909-m5/bin/python'


def run(*args):
    return subprocess.run(args, check=True, text=True, capture_output=True).stdout


assert run('systemctl', 'show', 'paper-trader-terminal.service', '-p', 'WorkingDirectory', '--value').strip() == str(ROOT)
for suffix in ('service', 'timer'):
    assert not Path('/etc/systemd/system/paper-trader-evidence-monitor.' + suffix).exists(), 'existing_monitor_unit'
shutil.copy2(BASE / 'monitor.py', ROOT / 'operator/monitor.py')
Path(OUTPUT).mkdir(mode=0o700, exist_ok=True)
service = f'''[Unit]
Description=Read-only Paper Trader operating and cost evidence
After=paper-trader-terminal.service
[Service]
Type=oneshot
User=clawd
Group=clawd
WorkingDirectory={ROOT}
ExecStart={PY} -B {ROOT}/operator/monitor.py --root {ROOT} --state {STATE} --output {OUTPUT}
TimeoutStartSec=20
NoNewPrivileges=true
PrivateTmp=true
ProtectSystem=strict
ProtectHome=true
ReadWritePaths={OUTPUT} {STATE}/terminal
ReadOnlyPaths={STATE}/terminal/read.sqlite3 {STATE}/terminal/analysis.sqlite3
UMask=0077
MemoryMax=128M
CPUQuota=20%
CPUAccounting=true
MemoryAccounting=true
'''
timer = '''[Unit]
Description=Collect bounded paper-trader evidence every 15 minutes
[Timer]
OnCalendar=*:0/15
AccuracySec=30s
Persistent=false
Unit=paper-trader-evidence-monitor.service
[Install]
WantedBy=timers.target
'''
for suffix, text in [('service', service), ('timer', timer)]:
    name = 'paper-trader-evidence-monitor.' + suffix
    path = BASE / name
    path.write_text(text)
    run('sudo', '-n', 'install', '-m', '0644', str(path), '/etc/systemd/system/' + name)
run('sudo', '-n', 'systemctl', 'daemon-reload')
run('sudo', '-n', 'systemctl', 'start', 'paper-trader-evidence-monitor.service')
run('sudo', '-n', 'systemctl', 'enable', '--now', 'paper-trader-evidence-monitor.timer')
print(json.dumps({'monitor': 'active', 'output': OUTPUT, 'period_minutes': 15,
                  'retention_days': 35, 'provider_calls': 0, 'model_calls': 0}))
