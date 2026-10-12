import unittest

from tools.agents.lib.pipeline_context_contracts import (
    compact_kis_market_context,
    compact_recommendation_item,
    compact_recommendation_presentation,
    recommendation_summary_fields,
    recommendation_decision_brief,
)


class RecommendationSummaryContractTest(unittest.TestCase):
    def test_decision_brief_does_not_present_zero_weight_fund_vote_as_positive(self):
        brief = recommendation_decision_brief({
            'action': 'watch',
            'recommendation_bucket': 'research_watch',
            'trade_eligible': False,
            'recommendation_reason': '고수익 paper fund 매수 합의 1표와 가중점수 0.0',
            'validation_basis': {
                'fund_recommendation_consensus': {'buy_fund_count': 1, 'weighted_score': 0},
                'avg_active_excess_return_pct': -4.46,
                'promotion_blockers': [{'code': 'fund_admission_incomplete', 'label': 'D-3Y admission 미완료', 'severity': 'block'}],
            },
        })
        self.assertEqual(brief['authority']['state'], 'none')
        self.assertNotIn('매수 합의', brief['why_now'])
        tones = {row['code']: row['tone'] for row in brief['key_facts']}
        self.assertEqual(tones['fund_support'], 'neutral')
        self.assertEqual(tones['active_excess'], 'bad')
    def test_newbie_reason_is_preferred_and_kept_compact(self):
        item={
            'symbol': '001540.KQ',
            'name': '안국약품',
            'newbie_reason': {
                'why_watched_or_recommended': '상위 paper fund 8곳이 매수 후보로 보고 있어서 우선 관찰합니다.',
                'key_evidence': ['펀드 합의 점수 8.39', '손절 기준 -5.8%'],
                'main_risk': '종목별 paper 검증 표본이 더 필요합니다',
            },
            'human_summary': {'why_now': '더 긴 내부 설명', 'main_risk': '긴 위험 설명'},
        }
        summary=recommendation_summary_fields(item)
        self.assertIn('상위 paper fund 8곳', summary['reason_summary'])
        self.assertIn('펀드 합의 점수 8.39', summary['reason_summary'])
        self.assertEqual(summary['risk_summary'], '종목별 paper 검증 표본이 더 필요합니다')

    def test_compact_card_carries_reason_and_risk_without_verbose_payload(self):
        item={
            'symbol': '001520.KS',
            'name': '동양',
            'action': 'watch',
            'score': 20,
            'presentation': {'newbie_reason': {
                'why_watched_or_recommended': '상위 paper fund 6곳의 합의로 관찰합니다.',
                'main_risk': '종목별 양수 edge가 아직 없습니다',
            }},
        }
        compact=compact_recommendation_item(item)
        self.assertEqual(compact['reason_summary'], '상위 paper fund 6곳의 합의로 관찰합니다.')
        self.assertEqual(compact['risk_summary'], '종목별 양수 edge가 아직 없습니다')
        self.assertNotIn('human_summary', compact)

    def test_full_recommendation_reason_precedes_fund_only_newbie_copy(self):
        summary=recommendation_summary_fields({
            'recommendation_reason': '시장 대비 상대강도와 거래량 회복이 확인됐습니다. 핵심 근거: 국면 적합 · 외국인 수급 개선.',
            'presentation': {'newbie_reason': {
                'why_watched_or_recommended': '상위 paper fund 6곳의 합의로 관찰합니다.',
                'key_evidence': ['펀드 합의 점수 7.2'],
            }},
        })
        self.assertIn('상대강도와 거래량 회복', summary['reason_summary'])
        self.assertNotIn('paper fund 6곳', summary['reason_summary'])

    def test_falls_back_to_existing_evidence(self):
        summary=recommendation_summary_fields({'reasons': ['펀드 합의가 1차 선정 근거입니다.']})
        self.assertEqual(summary['reason_summary'], '펀드 합의가 1차 선정 근거입니다.')

    def test_kis_compaction_allowlists_market_context_only(self):
        compact=compact_kis_market_context({
            'account_no': 'must-not-leak',
            'quote_reference': {'reference_close': 100, 'account_id': 'no', 'quote_context': {'foreign_net_buy_qty': 3, 'secret': 'no'}},
            'flow_context': {'contexts': [{'kind': 'flow', 'foreign_net_buy_qty': 3, 'raw': 'no'}]},
        })
        text=str(compact)
        self.assertNotIn('account', text)
        self.assertNotIn('secret', text)
        self.assertNotIn('raw', text)
        self.assertEqual(compact['quote_reference']['reference_close'], 100)

    def test_presentation_arrays_remain_arrays_for_monitor_renderer(self):
        presentation = {
            'positive_factors': ['상대강도'],
            'primary_blockers': ['표본 부족'],
            'next_checks': ['수급 확인'],
            'audit_summary': {
                'min_quality_score': 62,
                'penalty_total': 60.0,
                'flags': ['period_instability'],
            },
            'newbie_reason': {
                'why_watched_or_recommended': '관찰 이유',
                'key_evidence': ['근거 1', '근거 2'],
                'main_risk': '주요 위험',
                'what_would_change_decision': ['조건 1'],
            },
        }
        compact = compact_recommendation_presentation(presentation)
        self.assertEqual(compact['audit_summary']['flags'], ['period_instability'])
        self.assertEqual(compact['newbie_reason']['key_evidence'], ['근거 1', '근거 2'])
        self.assertEqual(compact['newbie_reason']['what_would_change_decision'], ['조건 1'])
        for path in (
            compact['positive_factors'], compact['primary_blockers'], compact['next_checks'],
            compact['audit_summary']['flags'], compact['newbie_reason']['key_evidence'],
            compact['newbie_reason']['what_would_change_decision'],
        ):
            self.assertIsInstance(path, list)

    def test_presentation_wrong_types_degrade_to_empty_arrays(self):
        compact = compact_recommendation_presentation({
            'audit_summary': {'flags': {'_type': 'list', '_count': 1}},
            'newbie_reason': {'key_evidence': None, 'what_would_change_decision': '조건'},
        })
        self.assertEqual(compact['audit_summary']['flags'], [])
        self.assertEqual(compact['newbie_reason']['key_evidence'], [])
        self.assertEqual(compact['newbie_reason']['what_would_change_decision'], [])


if __name__ == '__main__':
    unittest.main()
