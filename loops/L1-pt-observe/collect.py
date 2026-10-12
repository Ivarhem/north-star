import json
import sys
from datetime import datetime, timedelta
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import yaml
from lib.common import process, stamp, write


def parse_journal_line(line, tzinfo):
    entry = json.loads(line)
    message = entry.get('MESSAGE')
    if message is None and entry.get('SYSLOG_IDENTIFIER') == 'python':
        raise RuntimeError('journal_message_truncated')
    if isinstance(message, list):
        message = bytes(message).decode('utf-8')
    if not isinstance(message, str) or not message.startswith('{'):
        return None
    try:
        msg = json.loads(message)
    except json.JSONDecodeError:
        return None
    moment = datetime.fromtimestamp(int(entry['__REALTIME_TIMESTAMP']) / 1_000_000, tzinfo)
    return moment, msg


def collect(folder, run, asof, input_file=None):
    knobs = yaml.safe_load((folder / 'spec.yaml').read_text())['knobs']
    end = stamp(asof)
    cutoff = end - timedelta(days=knobs['lookback_days'])
    if input_file:
        lines = Path(input_file).read_text().splitlines()
    else:
        code, output = process(['journalctl', '-u', 'paper-trader-paper-league.service',
                                '-o', 'json', '--all', '--since', cutoff.isoformat(), '--no-pager'],
                               folder, knobs['journal_timeout_s'])
        if code:
            raise RuntimeError('journal_failed')
        lines = output.splitlines()
    rows = []
    for line in lines:
        if not line.strip():
            continue
        if input_file:
            entry = json.loads(line)
            moment, msg = stamp(entry['run']), entry['msg']
        else:
            parsed = parse_journal_line(line, end.tzinfo)
            if parsed is None:
                continue
            moment, msg = parsed
        if cutoff <= moment <= end and msg.get('schema') == 'pt.fund_loop_status.v1':
            rows.append(dict(run=moment.isoformat(), msg=msg))
    rows.sort(key=lambda row: stamp(row['run']))
    sessions = []
    for row in rows:
        msg, moment = row['msg'], row['run']
        league, trial = msg['league'], msg['trial']
        sessions.append(dict(run=moment, trading_day=league['trading_day'],
                             session_count=league['session_count'], valid_sessions=trial['valid_sessions'],
                             config_hash=msg['config_hash'], last_failure=msg['last_failure'] is not None,
                             arms={a['id']: dict(fills=a['fills'], **{k: a['metrics'][k] for k in
                                   ('net_return_pct', 'max_drawdown_pct', 'equity')}) for a in league['arms']}))
    write(run / 'input.json', rows[-1]['msg'] if rows else None)
    write(run / 'sessions.json', sessions)


if __name__ == '__main__':
    collect(Path(__file__).parent, Path(sys.argv[1]), sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else None)
