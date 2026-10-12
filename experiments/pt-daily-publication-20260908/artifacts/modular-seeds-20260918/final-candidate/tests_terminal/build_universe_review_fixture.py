"""Fresh actual-product review fixture; synthetic KIS/RSS only."""
import json,sys
from pathlib import Path
from terminal import query
from tests_terminal.build_universe_fixture import build as base
from tests_terminal.test_universe_review import Review
from tests_terminal.universe_fixture import zip_rows,kr_line,NOW
def build(folder):
    base(folder)
    path=Path(folder)/'fixture.json';packet=json.loads(path.read_text())
    t=Review();t.setUp()
    try:
        t.news_setup()
        t.docs['KOSPI']=zip_rows('KOSPI',[kr_line('KOSPI','0120G0').replace('합성 기업 0120G0','공식신규기업'),kr_line('KOSPI','008290',관리종목='Y',정리매매='Y')])
        bundle=t.collect_news();t.publish(bundle)
        packet['review_current']=query.overview(t.r,NOW)
        packet['review_details']=[query.evidence(t.r,r['record_id'],NOW) for g in packet['review_current']['scopes'].values() for r in g['records']]
        packet['review_mapping']=bundle['news_entities']
        # Existing browser helper can inspect this real query packet. The original
        # zero/partial/failed-last-good scenarios remain separately accessible.
        packet['prior_current']=packet['current'];packet['current']=packet['review_current']
        packet['details']=list({d['record_id']:d for d in packet['details']+packet['review_details']}.values())
        path.write_text(json.dumps(packet,ensure_ascii=False,indent=2)+'\n')
    finally:t.doCleanups()
if __name__=='__main__':build(sys.argv[1])
