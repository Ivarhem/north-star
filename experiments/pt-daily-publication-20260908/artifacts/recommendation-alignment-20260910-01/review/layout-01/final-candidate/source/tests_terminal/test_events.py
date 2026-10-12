import copy
import unittest
from pathlib import Path
from terminal import service,query
from terminal.producer import produce
from terminal.events import extract
from tests_terminal.fixtures import envelope,NOW,verified_policy
from tests_terminal.support import temporary


def event_mapping(symbol="합성기업A"):
    return {"version":"synthetic-event-names-v1","source_ref":"synthetic:operator-name-list","companies":[{"name":"합성기업A","aliases":[],"market":"KR","symbol":symbol}]}


def event_bundle():
    raw=envelope('events-run')
    article=raw['sources'][0]
    article.update(symbol='합성기업A',raw={'title':'합성기업A 생산 발표','summary':'합성기업A는 반도체 생산 확대를 발표했다. 확인되지 않은 전망은 별도다.'})
    second=copy.deepcopy(article)
    second.update(source_id='second',source_ref='https://example.invalid/news/2',published_at='2026-09-09T03:30:00Z',collected_at='2026-09-09T03:40:00Z',raw={'title':'새 공급 계약','summary':'합성기업A는 반도체 공급 계약을 체결했다. 실제 매출 발생 여부는 미확인이다.'})
    raw['sources'].append(second)
    raw['scopes']={s:'complete' for s in ('recommendations','issues','gainers')}
    for obs in raw['sources'][1]['raw']['observations']:obs['session_close_at']=obs['trading_day']+'T06:30:00+00:00'
    return dict(raw,schema='pt.source_bundle.v1',news_entities=event_mapping())


class Events(unittest.TestCase):
    def test_extract_real_subject_excerpt_and_report_time_without_fabricated_event_time(self):
        source=event_bundle()['sources'][0];event=extract(source)
        self.assertEqual(event['actor'],'합성기업A')
        self.assertEqual(event['topics'],['반도체','생산'])
        self.assertIsNone(event['event_at'])
        self.assertEqual(event['reported_at'],source['published_at'])
        self.assertEqual(event['text'],'합성기업A는 반도체 생산 확대를 발표했다.')
        self.assertNotIn('후속확인',event['text'])

    def test_distinct_related_reports_chronology_and_no_duplicate_or_unrelated_edges(self):
        raw=event_bundle();rows=[r for r in produce(raw)['records'] if r['scope']=='issues']
        self.assertEqual(rows[1]['events'][0]['relationship'],'price_background')
        related=[e for e in rows[1]['events'] if not e['relationship'].startswith('price_')]
        self.assertEqual([e['relationship'] for e in related[:2]],['related_report','reported_event'])
        self.assertEqual(related[0]['reported_at'],'2026-09-09T03:00:00+00:00')
        self.assertEqual(related[1]['reported_at'],'2026-09-09T03:30:00Z')
        raw['sources'][2]['raw']=copy.deepcopy(raw['sources'][0]['raw'])
        self.assertFalse(any(e['relationship']=='related_report' for e in produce(raw)['records'][1]['events']))
        raw['sources'][2].update(raw={'summary':'다른회사는 새 서비스를 출시했다.'},symbol=None)
        self.assertFalse(any(e['relationship']=='related_report' for e in produce(raw)['records'][1]['events']))

    def test_unknown_publication_time_cannot_create_chronology(self):
        raw=event_bundle();raw['sources'][2]['published_at']=None
        row=produce(raw)['records'][1]
        self.assertEqual(row['connection_state'],'insufficient_relationship_evidence')
        self.assertFalse(any(e['relationship']=='related_report' for e in row['events']))

    def test_producer_store_query_price_claims_and_stale_linked_article(self):
        with temporary() as folder:
            a,r=Path(folder)/'a.db',Path(folder)/'r.db';p=dict(service.load_policy(),news_entities=event_mapping());service.initialize(a,r,p)
            raw=event_bundle();produced=produce(raw)
            service.cycle(a,r,produced,policy=p,as_of=NOW,isolated=True)
            current=query.scope(r,'issues',NOW)['records'][1]
            self.assertEqual(current['price_state'],'confirmation_needed')
            self.assertFalse(any('가격 관측' in c['text'] for c in current['facts']))
            self.assertTrue(any('가격 관측' in c['text'] for c in current['unverified']))
            self.assertFalse(any(e['relationship']=='price_observation' for e in current['events']))
            raw['sources'][0]['published_at']='2026-09-01T03:00:00Z';raw['run_id']='stale-link'
            service.cycle(a,r,produce(raw),policy=p,as_of=NOW,isolated=True)
            self.assertEqual(query.scope(r,'issues',NOW)['last_attempt']['outcome'],'excluded')
            self.assertEqual(query.scope(r,'issues',NOW)['state'],'last_good')

    def test_verified_price_keeps_separate_observation_and_original_times(self):
        with temporary() as folder:
            a,r=Path(folder)/'a.db',Path(folder)/'r.db';p=dict(verified_policy(service.load_policy()),news_entities=event_mapping());service.initialize(a,r,p)
            service.cycle(a,r,produce(event_bundle()),policy=p,as_of=NOW,isolated=True)
            current=query.scope(r,'issues',NOW)['records'][1]
            price=next(e for e in current['events'] if e['relationship']=='price_background')
            self.assertEqual(price['article_published_at'],'2026-09-09T03:30:00Z')
            self.assertEqual(price['reported_at'],'2026-09-08T06:30:00+00:00')
            self.assertEqual(price['provider_at'],'2026-09-08T00:00:00Z')
            self.assertEqual([e['reported_at'] for e in current['events']],sorted(e['reported_at'] for e in current['events']))
            self.assertIn('기사에 대한 반응이 아니야',price['relation_note'])
            self.assertTrue(any('가격 관측' in c['text'] for c in current['facts']))
            self.assertIn('규칙',current['extraction_limitation'])
            detail=query.evidence(r,current['record_id'],NOW)
            self.assertTrue({'recommendations','gainers'} <= {x['scope'] for x in detail['related']})

if __name__=='__main__':unittest.main()
