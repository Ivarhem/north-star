"""Keep raw suite failures visible while checking for new regressions."""
import json
from pathlib import Path
import re

root = Path(__file__).resolve().parent
def parse(name):
    text = (root / name).read_text()
    return {'tests': int(re.search(r'Ran (\d+) tests?', text).group(1)),
            'failures': re.findall(r'^FAIL: (.+)$', text, re.M),
            'errors': re.findall(r'^ERROR: (.+)$', text, re.M),
            'skipped': re.findall(r'^.*\.\.\. skipped .+$', text, re.M)}
baseline, current, phase = parse('baseline-tests.log'), parse('python-tests.log'), parse('lifecycle-tests.log')
assert baseline['failures'] == ['unittest.case.FunctionTestCase (test_trade_gate_never_promotes_committee_support)']
assert current['failures'] == baseline['failures']
assert not baseline['errors'] and not current['errors'] and not phase['errors'] and not phase['failures']
assert not baseline['skipped'] and not current['skipped'] and not phase['skipped']
node = (root / 'node-tests.log').read_text()
assert 'ℹ fail 0' in node and 'ℹ skipped 0' in node
cache = parse('review-monitor-tests.log')
assert not cache['failures'] and not cache['errors'] and not cache['skipped']
assert (root / 'review-monitor-after.log').read_text().strip() == 'OK: monitor UI contract'
operator = json.loads((root / 'review-evidence.json').read_text())
result = {'phase_tests': phase, 'python_baseline': baseline, 'python_implemented': current,
          'monitor_loading_tests': cache, 'existing_monitor_contract': 'passed',
          'node_tests': int(re.search(r'ℹ tests (\d+)', node).group(1)),
          'new_regressions': [], 'differential_regression_check': 'passed',
          'all_python_tests_passed': False, 'worker_browser_render_verified': False,
          'operator_reported_browser_dom_and_390x844': operator['operator_reported_browser_dom_and_390x844'],
          'python312_runtime_verified': False, 'deployment_performed': False}
(root / 'validation-summary.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n')
print(json.dumps(result, ensure_ascii=False))
