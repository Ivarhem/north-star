"""Regression cases for investment_evidence_review_20260908_01 (synthetic)."""
import copy
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from tools.agents.lib import investment_evidence as e
from test_investment_evidence import sample_inputs, AT


def fresh_inputs():
    data = sample_inputs()
    data['recommendations']['items'][0]['analysis_price_date'] = AT
    for member in data['issues']['issues'][0]['members']:
        member['latest_date'] = AT
    return data


class ReviewTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.store = Path(self.tmp.name) / 'evidence.sqlite3'
        self.data = fresh_inputs()

    def run_it(self, at=AT):
        return e.run(self.store, lambda: self.data, at)

    def view(self, at=AT):
        return e.read_view(self.store, at=at)

    def test_gain_criterion_survives_producer_best_rank_dedup(self):
        rows = self.data['gainers']['items']
        rows[0]['direction'] = 'active'  # active rank wins over gainer rank upstream
        for name, direction, change in [('NEG','gainer',-1), ('NULL','gainer',None), ('TINY','active',0.2), ('FLAT','active',0)]:
            rows.append(dict(rows[0], symbol=name, direction=direction, change_pct=change))
        self.run_it()
        rows = self.view()['snapshot']['records']
        gainers = {r['symbol'] for r in rows if r['scope'] == 'gainers'}
        self.assertIn('005930.KS', gainers)
        self.assertFalse(gainers & {'NEG', 'NULL', 'TINY', 'FLAT'})

    def test_source_metadata_conflicts_are_local_and_keep_variants(self):
        self.data['issues']['issues'][0]['sources'][0]['snippet'] = '짧은 검색 요약'
        self.data['news']['issues'][0]['sources'][0]['summary'] = '다른 생산자의 더 긴 요약'
        result = self.run_it()
        self.assertNotEqual(result['state'], 'failed')
        snapshot = e.read_view(self.store,snapshot_id=result['snapshot_id'],at=AT)['snapshot']
        self.assertNotIn('issues',{r['scope'] for r in self.view()['snapshot']['records']})
        self.assertEqual(len(snapshot['sources']), 1)
        self.assertEqual(len(snapshot['sources'][0]['metadata_variants']), 2)
        self.assertIn('snippet', snapshot['sources'][0]['conflicting_fields'])
        self.assertEqual(set(r['scope'] for r in snapshot['records']), set(e.SCOPES))

    def test_minute_ids_and_run_metadata_keep_semantic_issue(self):
        issue = self.data['issues']['issues'][0]
        issue['issue_id'] = 'kr_semiconductor_20260908_1200'
        self.run_it()
        original = next(r for r in self.view()['snapshot']['records'] if r['type'] == 'dynamic_market_issue_cluster')
        issue['issue_id'] = 'kr_semiconductor_20260908_1210'
        self.data['issues']['run_at'] = '2026-09-08T12:10:00Z'
        result = self.run_it(at='2026-09-08T12:10:00Z')
        current = next(r for r in self.view('2026-09-08T12:10:00Z')['snapshot']['records'] if r.get('type') == 'dynamic_market_issue_cluster')
        self.assertEqual(current['id'], original['id'])
        self.assertEqual(current['first_seen_at'], original['first_seen_at'])
        self.assertEqual(result['metrics']['new_analyses'], 0)
        provenance = self.view()['provenance']
        self.assertTrue(any(p['upstream_id'].endswith('_1210') for p in provenance))
        issue['issue_id'] = 'kr_semiconductor_20260909_1210'
        self.data['issues']['run_at'] = '2026-09-09T12:10:00Z'
        receipt = self.run_it(at='2026-09-09T12:10:00Z')
        self.assertNotIn('issues',{r['scope'] for r in self.view('2026-09-09T12:10:00Z')['snapshot']['records']})
        current = next(r for r in e.read_view(self.store,snapshot_id=receipt['snapshot_id'],at='2026-09-09T12:10:00Z')['snapshot']['records'] if r.get('type') == 'dynamic_market_issue_cluster')
        self.assertEqual(current['id'], original['id'])
        self.assertEqual(current['first_seen_at'], original['first_seen_at'])
        self.assertEqual(receipt['processing_state'], 'checked_no_change')
        self.assertEqual(receipt['state'], 'partial')

    def test_stale_no_change_cannot_refresh_genuine_success(self):
        self.assertEqual(self.run_it()['state'], 'updated')
        later = '2026-09-09T12:00:00Z'
        receipt = self.run_it(later)
        self.assertEqual(receipt['state'], 'partial')
        self.assertEqual(receipt['processing_state'], 'checked_no_change')
        self.assertFalse(receipt['current_usable'])
        self.assertEqual(self.view(later)['status']['last_successful_at'], AT)
        self.assertFalse(self.view(later)['snapshot']['current_usable'])

    def test_fresh_containers_do_not_hide_stale_individual_observations(self):
        self.data['recommendations']['items'][0]['analysis_price_date'] = '2026-09-07'
        self.data['gainers']['items'][0]['captured_at'] = '2026-09-07T12:00:00Z'
        receipt = self.run_it()
        self.assertEqual(receipt['state'], 'partial')
        self.assertFalse(receipt['coverage']['recommendations']['current_usable'])
        self.assertFalse(receipt['coverage']['gainers']['current_usable'])
        self.assertIsNone(self.view()['status']['last_successful_at'])

    def test_future_unknown_containers_never_success(self):
        for value in (None, '2026-09-09T12:00:00Z'):
            self.data['news']['run_at'] = value
            self.assertEqual(self.run_it()['state'], 'partial')
            self.assertIsNone(self.view()['status']['last_successful_at'])

    def test_research_only_preserves_authority_and_exclusion(self):
        packet = self.data['recommendations']
        item = packet['items'].pop()
        item.update(trade_eligible=True, recommendation_bucket='research_watch', surface_exclusion_reasons=['D-3Y admission 미통과'])
        packet['research_watch_items'] = [item]
        self.run_it()
        row = next(r for r in self.view()['snapshot']['records'] if r['scope'] == 'recommendations')
        self.assertEqual(row['record_kind'], 'research_watch')
        self.assertFalse(row['trade_eligible'])
        self.assertIsNone(row['recommended_at'])
        self.assertIn('D-3Y admission 미통과', row['gate_reasons'])
        self.assertNotIn('gated 추천', row['interpretation'])

    def test_original_reason_and_information_set_are_frozen(self):
        self.run_it()
        first = self.view()['snapshot']
        old = next(r for r in first['records'] if r['scope'] == 'recommendations')
        self.data['recommendations']['items'][0]['recommendation_reason'] = '나중에 변경된 이유'
        self.data['news']['issues'][0]['sources'].append({'url':'https://example.invalid/later', 'title':'추후 뉴스', 'published_at':'2026-09-08T12:10:00Z', 'validity_contract': self.data['news']['issues'][0]['sources'][0]['validity_contract'].copy()})
        self.run_it('2026-09-08T12:20:00Z')
        current = next(r for r in self.view('2026-09-08T12:20:00Z')['snapshot']['records'] if r['scope'] == 'recommendations')
        self.assertEqual(current['id'], old['id'])
        self.assertEqual(current['original_rationale'], old['original_rationale'])
        self.assertEqual(current['original_rationale']['reason'], '합성 기존 gated 관찰 사유')
        self.assertEqual(current['rationale_status'], 'retrospective_revision')
        self.assertNotEqual(current['source_ids'], current['original_rationale']['source_ids'])

    def test_publication_enrichment_does_not_reduce_valid_coverage(self):
        self.data['issues']['issues'][0]['sources'][0].pop('published_at')
        self.data['news']['issues'][0]['sources'][0]['snippet'] = '한쪽에만 있는 요약'
        self.assertEqual(self.run_it()['state'], 'updated')
        source = self.view()['snapshot']['sources'][0]
        self.assertEqual(source['conflicting_fields'], [])
        self.assertEqual(source['snippet'], '한쪽에만 있는 요약')

    def test_distinct_real_issues_remain_distinct(self):
        original = self.data['issues']['issues'][0]
        original['issue_id'] = 'kr_semiconductor_20260908_1200'
        self.data['issues']['issues'].append(dict(copy.deepcopy(original), issue_id='kr_energy_20260908_1200', theme_hint='energy', label='다른 에너지 이슈'))
        result=self.run_it(at='2026-09-09T12:11:00Z')
        rows = [r for r in e.read_view(self.store,snapshot_id=result['snapshot_id'],at='2026-09-09T12:11:00Z')['snapshot']['records'] if r.get('type') == 'dynamic_market_issue_cluster']
        self.assertEqual(len({r['id'] for r in rows}), 2)

    def test_new_container_with_stale_technical_time_is_partial(self):
        self.data['recommendations']['items'][0]['technical_risk_context']['as_of'] = '2026-09-07T10:00:00Z'
        self.assertEqual(self.run_it()['state'], 'partial')
        entry = self.view()['status']['coverage']['recommendations']['inputs']['recommendations']
        self.assertEqual(entry['state'], 'fresh')
        self.assertEqual(next(o for o in entry['observations'] if o['kind'] == 'technical')['state'], 'stale')

    def test_yesterday_last_complete_is_retained_but_not_current(self):
        self.run_it()
        original = self.view()['snapshot']['id']
        view = self.view('2026-09-09T12:00:01Z')  # Beyond the approved 24h article window as well as price expiry.
        self.assertEqual(view['snapshot']['id'], original)
        self.assertTrue(view['snapshot']['complete'])
        self.assertFalse(view['snapshot']['current_usable'])
        self.assertEqual(view['status']['state'], 'partial')
        self.assertEqual(view['status']['last_successful_at'], AT)

    def test_source_correction_is_retrospective_even_same_source_id(self):
        self.run_it()
        for scope in ('issues', 'news'):
            self.data[scope]['issues'][0]['sources'][0].update(title='정정된 기사 제목', revision=2)
        self.run_it('2026-09-08T12:20:00Z')
        row = next(r for r in self.view()['snapshot']['records'] if r['scope'] == 'recommendations')
        self.assertEqual(row['rationale_status'], 'retrospective_revision')
        self.assertEqual(list(row['original_rationale']['source_revisions'].values()), [1])

    def test_malformed_source_conflict_does_not_invalidate_unlinked_observations(self):
        self.data['issues']['issues'][0]['sources'][0]['published_at'] = '2026-09-06T10:00:00Z'
        receipt = self.run_it()
        self.assertEqual(receipt['state'], 'partial')
        self.assertEqual(receipt['coverage']['gainers']['unaffected_record_count'], 1)
        self.assertTrue(receipt['coverage']['gainers']['affected_record_ids'])


if __name__ == '__main__':
    unittest.main()
