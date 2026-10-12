import sys
from datetime import timedelta
from decimal import Decimal as D
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import yaml
from lib.common import read, stamp, write


def number(value):
    result = D(str(value))
    if not result.is_finite():
        raise ValueError('nonfinite_number')
    return result


def check(folder, run, asof):
    k = yaml.safe_load((folder / 'spec.yaml').read_text())['knobs']
    state = read(folder / 'state.json', {})
    data, rows = read(run / 'input.json'), read(run / 'sessions.json')
    result = dict(anomalies=[], new_session=False, metrics=None, state_update={})
    def anomaly(code, detail, level='D1'):
        if not any(a['code'] == code and a['detail'] == detail for a in result['anomalies']):
            result['anomalies'].append(dict(code=code, level=level, detail=detail))
    if not rows:
        anomaly('input_missing', 'lookback 기간에 요약 없음')
    else:
        latest = rows[-1]
        if state.get('last_journal'):
            for field in ('valid_sessions', 'session_count'):
                if number(latest[field]) < number(state[field]):
                    anomaly('session_regression', field + ' 감소')
            if latest['config_hash'] != state['config_hash']:
                anomaly('session_regression', 'config_hash 변경')
        if stamp(asof) - stamp(latest['run']) > timedelta(hours=k['max_input_age_hours']):
            anomaly('input_stale', '최근 저널 회차가 허용 나이 초과')
        if data['last_failure'] is not None:
            anomaly('league_failure', 'last_failure 존재')
        if data['mode'] != 'paper_only' or data['real_trading'] is not False:
            anomaly('mode_violation', '모의운용 경계 위반')
        for arm in data['league']['arms']:
            equity = number(arm['metrics']['equity'])
            funds = [f for f in data['league']['funds'] if f['arm'] == arm['id']]
            total = sum((number(f['metrics']['equity']) for f in funds), D(0))
            capital, rate = number(arm['initial_capital']), number(arm['metrics']['net_return_pct'])
            if not funds or abs(equity - total) > number(k['equity_tolerance']):
                anomaly('ledger_mismatch', arm['id'] + ': fund equity 합 불일치')
            if capital <= 0 or abs((equity / capital - 1) * 100 - rate) > number(k['return_tolerance_pct']):
                anomaly('ledger_mismatch', arm['id'] + ': 수익률 percentage-point 불일치')
        previous = None
        for row in rows:
            if previous:
                for field in ('valid_sessions', 'session_count'):
                    if number(row[field]) < number(previous[field]):
                        anomaly('session_regression', field + ' 감소')
                if row['config_hash'] != previous['config_hash']:
                    anomaly('session_regression', 'config_hash 변경')
            previous = row
        pending = [r for r in rows if not state.get('last_journal') or stamp(r['run']) > stamp(state['last_journal'])]
        previous = state if state.get('last_journal') else None
        day, fills, streak = state.get('last_trading_day'), state.get('last_fills'), state.get('zero_fill_streak', 0)
        for row in pending:
            if previous:
                for field in ('valid_sessions', 'session_count'):
                    if number(row[field]) < number(previous[field]):
                        anomaly('session_regression', field + ' 감소')
                if row['config_hash'] != previous['config_hash']:
                    anomaly('session_regression', 'config_hash 변경')
            total = sum(number(a['fills']) for a in row['arms'].values())
            if row['trading_day'] != day:
                streak = streak + 1 if fills is not None and total <= number(fills) else 0
                day = row['trading_day']
            fills, previous = str(total), row
        if streak >= k['zero_fill_sessions']:
            anomaly('zero_fills_streak', '새 세션 체결 수 정체 한도 도달')
        if number(data['trial']['valid_sessions']) >= number(data['trial']['config']['minimum_sessions']):
            anomaly('review_due', 'L0 유지·수정·종료 검토 필요', 'D2')
        result['new_session'] = latest['trading_day'] != state.get('last_trading_day')
        result['metrics'] = dict(trading_day=latest['trading_day'], valid_sessions=latest['valid_sessions'],
                                arms={key: {f: a[f] for f in ('net_return_pct', 'max_drawdown_pct', 'fills')}
                                      for key, a in latest['arms'].items()})
        if pending:
            result['state_update'] = dict(last_trading_day=latest['trading_day'], valid_sessions=latest['valid_sessions'],
                                         session_count=latest['session_count'], config_hash=latest['config_hash'],
                                         last_journal=latest['run'], last_fills=fills, zero_fill_streak=streak)
    write(run / 'check.json', result)


if __name__ == '__main__':
    check(Path(__file__).parent, Path(sys.argv[1]), sys.argv[2])
