"""Fresh synthetic acquisition→stored publication fixture; no market calls."""
import json,sys
from pathlib import Path
from terminal import query
from tests_terminal.test_kis_prices import KISPrices,NOW
from tests_terminal.test_kis_research_levels import adjusted

def main():
    out=Path(sys.argv[1]).resolve();workspace=Path(__file__).resolve().parents[2]
    if not out.is_relative_to(workspace/'artifacts'):raise ValueError('fixture_output_must_be_workspace_artifact')
    out.mkdir(parents=True,exist_ok=False)
    t=KISPrices();t.setUp()
    try:
        t.publish(t.collect());original=query.overview(t.r,NOW)
        adjusted(t);t.publish(t.collect(run='adjusted'))
        current=query.overview(t.r,NOW)
        details=[query.evidence(t.r,r['record_id'],NOW) for r in current['scopes']['recommendations']['records']]
        (out/'fixture.json').write_text(json.dumps(dict(synthetic=True,as_of=NOW,original=original,current=current,details=details),ensure_ascii=False,indent=2)+'\n')
    finally:t.doCleanups()
if __name__=='__main__':main()
