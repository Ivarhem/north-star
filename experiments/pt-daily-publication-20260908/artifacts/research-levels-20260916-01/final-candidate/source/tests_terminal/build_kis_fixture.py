"""Offline operator fixture: real KIS-shaped input -> analysis -> stored read model."""
import json
import sys
from pathlib import Path
from terminal import service,query
from tests_terminal.test_kis_prices import KISPrices,NOW,response


def main():
    out=Path(sys.argv[1]).resolve()
    workspace=Path(__file__).resolve().parents[2]
    if not out.is_relative_to(workspace/'artifacts'):raise ValueError('fixture_output_must_be_workspace_artifact')
    out.mkdir(parents=True,exist_ok=False)
    test=KISPrices();test.setUp()
    try:
        test.publish(test.collect());current=query.overview(test.r,NOW)
        details=[query.evidence(test.r,r['record_id'],NOW) for r in current['scopes']['recommendations']['records']]
        test.publish(test.collect(run='failed',sender=lambda *_:{'status':401}))
        failed=query.overview(test.r,NOW)
        test.publish(test.collect({s:response(s,True) for s in ('005930.KS','NVDA')},run='zero'))
        zero=query.overview(test.r,NOW)
        payload={'synthetic':True,'as_of':NOW,'current':current,'details':details,'failed_last_good':failed,'zero':zero}
        (out/'fixture.json').write_text(json.dumps(payload,ensure_ascii=False,indent=2)+'\n')
    finally:test.doCleanups()


if __name__=='__main__':main()
