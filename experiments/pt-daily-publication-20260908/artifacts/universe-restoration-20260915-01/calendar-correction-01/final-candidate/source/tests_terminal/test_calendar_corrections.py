"""Closed-session policy regression. Synthetic prices/schedule; no provider calls.

The fake package intentionally includes the two dates observed by operator in
4.13.2. Remaining weekdays are fixture construction, NOT exchange calendar proof.
"""
import copy
import json
import unittest
from datetime import date, timedelta
from pathlib import Path
from terminal import session_calendar as sc, kis_prices as kp, analysis_store, publication
from terminal.domain import identity
from tests_terminal.test_kis_prices import fixture
from tests_terminal.support import temporary

NOW = '2026-09-15T10:00:00+00:00'
CLOSED = {'2026-06-03', '2026-07-17'}


def loader(name, start, end):
    sessions = []
    day = date.fromisoformat(start)
    while day <= date.fromisoformat(end):
        text = day.isoformat()
        if day.weekday() < 5 and text not in {'2026-05-01','2026-05-05','2026-05-25','2026-08-17'}:
            sessions.append(dict(trading_day=text, open=text+'T00:00:00+00:00', close=text+'T06:30:00+00:00'))
        day += timedelta(days=1)
    return dict(package_version=sc.VERSION, resolved_id='XKRX', timezone='Asia/Seoul', sessions=sessions)


def setup(corrected=True):
    policy, _ = fixture()
    policy['version'] = 'synthetic-closed-v2' if corrected else 'synthetic-original-v1'
    policy['universe'] = {'version':'synthetic'}
    rule = policy['calendar_rules']['XKRX']
    rule.update(version=policy['version'], lookback_days=180)
    policy['calendar_rules'] = {'XKRX':rule}
    if corrected:
        rule.update(json.loads((Path(__file__).parents[1]/'configs/xkrx-closed-sessions.example.json').read_text()))
    spec = dict(kp.instrument('005930.KS'), adapter='kis_daily', registry_id='synthetic-registry')
    policy['_registry_bindings'] = {'synthetic-registry:KR:005930.KS':spec}
    packet = sc.generate(policy, 'test-run', NOW, loader)
    effective = sc.evaluation_policy(policy, packet, 'test-run', NOW, True)
    return policy, packet, effective, spec


def body(days):
    return json.dumps(dict(rt_cd='0',output1={'stck_shrn_iscd':'005930'},output2=[
        dict(stck_bsop_date=d.replace('-',''),stck_clpr=str(1000+i),acml_vol='100000')
        for i,d in enumerate(days)])).encode()


def rehash(packet):
    packet['content_hash']=identity({k:packet[k] for k in ('rules_hash','calendars','errors')})
    packet['evidence_hash']=identity({k:v for k,v in packet.items() if k!='evidence_hash'})


class CalendarCorrections(unittest.TestCase):
    def test_hundred_bar_missing_closure_reproduced_and_same_strict_parser_passes(self):
        _, original, old, spec = setup(False)
        policy, packet, effective, _ = setup()
        req = kp.request(spec,effective,NOW)
        days = [s['trading_day'] for s in effective['calendars']['XKRX']['sessions'] if req['start_day']<=s['trading_day']<=req['end_day']]
        self.assertEqual(len(days),100)
        oldreq=kp.request(spec,old,NOW)
        # Provider honors the old request range, omitting only the closed days.
        olddays=[d for d in days if d>=oldreq['start_day']]
        with self.assertRaisesRegex(ValueError,'kis_expected_session_missing'):
            kp.parse(body(olddays),spec,old,NOW,actual_request=oldreq)
        parsed=kp.parse(body(days),spec,effective,NOW,actual_request=req)
        self.assertEqual(len(parsed['raw']['history_observations']),100)
        self.assertEqual(parsed['raw']['request'],req)
        self.assertEqual(parsed['provider_at'],None)
        correction=packet['calendars']['XKRX']['closed_session_corrections']
        self.assertEqual({s['trading_day'] for s in correction['removed_sessions']},CLOSED)
        self.assertEqual(correction['package_sessions'],original['calendars']['XKRX']['sessions'])
        self.assertTrue(sc.valid(packet,policy,'test-run',NOW))
        # Interior gaps remain forbidden, including other real missing inputs.
        with self.assertRaisesRegex(ValueError,'kis_expected_session_missing'):
            kp.parse(body(days[:50]+days[51:]),spec,effective,NOW)
        with self.assertRaisesRegex(ValueError,'kis_bar_shape_invalid'):
            kp.parse(body(days[-19:]),spec,effective,NOW)

    def test_closed_price_not_reintroduced_and_future_identity_checks_remain(self):
        _,_,p,spec=setup();req=kp.request(spec,p,NOW)
        days=[s['trading_day'] for s in p['calendars']['XKRX']['sessions'] if req['start_day']<=s['trading_day']<=req['end_day']]
        forged=sorted(days[1:]+['2026-07-17'])
        with self.assertRaisesRegex(ValueError,'kis_session_unverified_or_incomplete'):
            kp.parse(body(forged),spec,p,NOW)
        with self.assertRaisesRegex(ValueError,'kis_future_or_unrequested_bar'):
            kp.parse(body(days[1:]+['2026-09-16']),spec,p,NOW)
        altered=dict(req, start_day='2026-01-01')
        with self.assertRaisesRegex(ValueError,'kis_request_provenance_mismatch'):
            kp.parse(body(days),spec,p,NOW,actual_request=altered)

    def test_malformed_closed_declarations_fail_price_calendar_only(self):
        p,_,_,_=setup();entry=p['calendar_rules']['XKRX']['closed_session_exceptions'][0]
        malformed=[None,{},[entry]*33,[entry,entry], [dict(entry,date='2026-02-30')],
            [dict(entry,date='20260603')],[dict(entry,state='open')],[dict(entry,reason=' ')],
            [dict(entry,source_ref='')],[dict(entry,reviewed_at='unknown')],
            [dict(entry,reviewed_at='2026-09-16T10:00:00Z')],[dict(entry,unsupported=True)]]
        for value in malformed:
            with self.subTest(value=value):
                test=copy.deepcopy(p);test['calendar_rules']['XKRX']['closed_session_exceptions']=value
                result=sc.generate(test,'bad',NOW,loader)
                self.assertNotIn('XKRX',result['calendars'])
                self.assertIn('XKRX',result['errors'])

    def test_omitted_replaced_or_rehashed_correction_evidence_is_rejected(self):
        p,packet,_,_=setup()
        for kind in ('omit','reference','removed','sessions','identity'):
            altered=copy.deepcopy(packet);cal=altered['calendars']['XKRX'];c=cal['closed_session_corrections']
            if kind=='omit':del cal['closed_session_corrections']
            if kind=='reference':c['exceptions'][0]['source_ref']='synthetic:forged'
            if kind=='removed':c['removed_sessions']=[]
            if kind=='sessions':cal['sessions']=c['package_sessions'];cal['sessions_hash']=identity(cal['sessions'])
            if kind=='identity':c['identity']='forged'
            rehash(altered)
            self.assertFalse(sc.valid(altered,p,'test-run',NOW),kind)

    def test_registered_context_immutable_and_rehashed_package_forgery_rejected(self):
        p,packet,_,_=setup()
        with temporary() as root:
            db=Path(root)/'analysis.db';analysis_store.initialize(db);analysis_store.save_calendar(db,packet)
            before=db.read_bytes()
            self.assertTrue(analysis_store.verified_calendar(db,packet,p,'test-run',NOW))
            altered=copy.deepcopy(packet);cal=altered['calendars']['XKRX'];raw=cal['closed_session_corrections']['package_sessions']
            raw[0]['open']=raw[0]['trading_day']+'T01:00:00+00:00'
            entries=p['calendar_rules']['XKRX']['closed_session_exceptions']
            cal['closed_session_corrections']=sc.correction_evidence(p['calendar_rules']['XKRX'],entries,raw)
            cal['sessions']=[s for s in raw if s['trading_day'] not in CLOSED];cal['sessions_hash']=identity(cal['sessions']);rehash(altered)
            self.assertFalse(analysis_store.verified_calendar(db,altered,p,'test-run',NOW))
            self.assertEqual(db.read_bytes(),before)

    def test_absent_empty_outside_range_and_already_closed_are_noop(self):
        p,packet,_,_=setup(False)
        empty=copy.deepcopy(p);empty['calendar_rules']['XKRX']['closed_session_exceptions']=[]
        self.assertEqual(sc.generate(empty,'test-run',NOW,loader)['calendars'],packet['calendars'])
        self.assertTrue(sc.valid(packet,p,'test-run',NOW))
        corrected,first,_,_=setup()
        later=sc.generate(corrected,'later','2027-01-15T10:00:00Z',loader)
        self.assertEqual(first['rules_hash'],later['rules_hash'])
        self.assertEqual(later['calendars']['XKRX']['closed_session_corrections']['removed_sessions'],[])
        def closed_loader(*args):
            d=loader(*args);d['sessions']=[s for s in d['sessions'] if s['trading_day'] not in CLOSED];return d
        already=sc.generate(corrected,'test-run',NOW,closed_loader)
        self.assertEqual(first['calendars']['XKRX']['sessions'],already['calendars']['XKRX']['sessions'])
        self.assertTrue(sc.valid(already,corrected,'test-run',NOW))

    def test_policy_change_rejects_old_evidence_and_requires_new_version(self):
        old,packet,_,_=setup(False);new,corrected,_,_=setup()
        self.assertFalse(sc.valid(packet,new,'test-run',NOW))
        self.assertFalse(sc.valid(corrected,old,'test-run',NOW))
        with temporary() as root:
            db=Path(root)/'read.db';publication.initialize(db,old['version'],identity(old))
            with self.assertRaisesRegex(ValueError,'changed_policy_requires_new_version'):
                publication.set_policy(db,old['version'],identity(new))
            publication.set_policy(db,new['version'],identity(new))


if __name__=='__main__':unittest.main()
