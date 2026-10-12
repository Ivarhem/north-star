import fcntl
import json
import os
import re
import signal
import subprocess
from datetime import datetime
from zoneinfo import ZoneInfo

TZ = ZoneInfo('Asia/Seoul')


def now():
    return datetime.now(TZ)


def stamp(value):
    result = datetime.fromisoformat(value.replace('Z', '+00:00'))
    if result.tzinfo is None:
        raise ValueError('timezone_required')
    return result.astimezone(TZ)


def read(path, default=None):
    return json.loads(path.read_text()) if path.exists() and path.stat().st_size else default


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(path.name + '.tmp')
    temp.write_text(json.dumps(value, ensure_ascii=False, separators=(',', ':')) + '\n')
    temp.replace(path)


def append(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('a') as stream:
        fcntl.flock(stream, fcntl.LOCK_EX)
        stream.write(json.dumps(value, ensure_ascii=False, separators=(',', ':')) + '\n')
        stream.flush()
        os.fsync(stream.fileno())


def process(argv, cwd, timeout, prompt=None):
    with subprocess.Popen(argv, cwd=cwd, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE, text=True, start_new_session=True) as child:
        try:
            out, _ = child.communicate(prompt, timeout=timeout)
            return child.returncode, out
        except BaseException:
            os.killpg(child.pid, signal.SIGKILL)
            child.communicate()
            raise


def redact(text):
    for key, value in os.environ.items():
        if len(value) >= 12 and re.search(r'KEY|TOKEN|SECRET|PASSWORD|CREDENTIAL', key, re.I):
            text = text.replace(value, '[REDACTED]')
    return re.sub(r'(?i)(bearer\s+|(?:api[_-]?key|token|password)\s*[:=]\s*)[^\s,\"}]+',
                  r'\1[REDACTED]', text)


class OutboxTooLarge(ValueError):
    """The complete notification exceeds the delivery size limit."""


def escalate(root, loop, run_id, level, code, summary, detail=None, report=None):
    item = dict(run_id=run_id, loop=loop, level=level, code=code,
                created=now().isoformat(), summary=' '.join(summary.splitlines()), detail=detail)
    if loop == 'L0-weekly-review' and report is not None:
        item['report'] = report
    payload = json.dumps(item, ensure_ascii=False) + '\n'
    if len(payload.encode('utf-8')) > 64 * 1024:
        raise OutboxTooLarge('outbox_too_large')
    box = root / 'loops/outbox'
    box.mkdir(parents=True, exist_ok=True)
    with (box / f'{run_id}.json').open('x', encoding='utf-8') as stream:
        stream.write(payload)
