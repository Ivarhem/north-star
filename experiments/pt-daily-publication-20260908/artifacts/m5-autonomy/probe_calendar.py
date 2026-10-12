"""Operator only: installed SDK dates, no quotes/network/DB/service access.
Run from candidate paper-trader: PYTHONPATH=. python /path/to/probe_calendar.py
"""
import json
from terminal.session_calendar import installed_schedule,generate,valid,SOURCE


def main():
    observations=[]
    for requested,resolved,zone,holiday in [('XKRX','XKRX','Asia/Seoul','2026-08-17'),('NASDAQ','XNYS','America/New_York','2026-09-07')]:
        data=installed_schedule(requested,'2026-08-10','2026-09-11')
        assert data['resolved_id']==resolved and data['timezone']==zone,data
        days={r['trading_day']:r for r in data['sessions']}
        assert len(days)==24 and holiday not in days,(requested,len(days),holiday)
        if requested=='XKRX':assert days['2026-09-09']['close'].startswith('2026-09-09T06:30:00'),days['2026-09-09']
        observations.append({'requested_id':requested,'resolved_id':resolved,'timezone':zone,'session_count':len(days),'excluded_holiday':holiday,'september9':days['2026-09-09']})
    policy={'calendar_rules':{'XKRX':{'provider':'exchange_calendars','package_version':'4.13.2','calendar_id':'XKRX','resolved_id':'XKRX','market':'KR','timezone':'Asia/Seoul','source_ref':SOURCE,'version':'probe-only','lookback_days':40,'lookahead_days':7}}}
    evidence=generate(policy,'operator-sdk-probe','2026-09-09T08:10:00+00:00')
    assert not evidence['errors'],evidence['errors']
    assert valid(evidence,policy,'operator-sdk-probe','2026-09-09T08:10:00+00:00')
    print(json.dumps({'status':'passed','observations':observations,'generated_evidence_hash':evidence['evidence_hash'],'limitation':'SDK date verification only; no provider, production cycle or exchange guarantee'},ensure_ascii=False,indent=2))

if __name__=='__main__':main()
