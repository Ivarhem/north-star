from pathlib import Path
import importlib.util,sys,unittest
# Run from the original workspace root; no runtime/operating inputs are read.
w=Path.cwd()
sys.path.insert(0,str(w/'artifacts/recommendation-alignment-20260910-01/final-candidate/source'))
test=w/'artifacts/recommendation-alignment-20260910-01/review/binding-01/final-candidate/source/tests_terminal/test_research_price_plan.py'
spec=importlib.util.spec_from_file_location('binding_probe',test)
module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
result=unittest.TextTestRunner(verbosity=2).run(unittest.TestSuite([module.ResearchPlan('test_delayed_first_binding_strict_future_boundary_and_retry')]))
sys.exit(not result.wasSuccessful())
