import unittest
from syh.src.mocks import load
from syh.src.contracts import ContractError
from syh.src.optimizer.costs import CostPolicy
from syh.src.optimizer.plan_selector import choose_execution_plan
from syh.src.optimizer.solver import assign_models
from yjr.app.components.request_input import build_request, analyze_request
from yjr.app.components.model_comparison import comparison_rows


class ComponentsTests(unittest.TestCase):
    def test_injected_ly_plan_and_request_validation(self):
        request = build_request('demo-001', '计算增长率', .05, 'balanced', 4, True)
        self.assertEqual(analyze_request(request, lambda r: load('02_'))['request_id'], request['request_id'])
        with self.assertRaises(ContractError):
            build_request('demo-001', '', .05, 'balanced', 4, True)
        request['request_id'] = 'different'
        with self.assertRaises(ContractError):
            analyze_request(request, lambda r: load('02_'))

    def test_comparison_cost_and_missing_prediction(self):
        rows = comparison_rows(load('02_'), load('04_'), load('03_'), load('05_'))
        direct = next(r for r in rows if r['subtask_id'] == 'DIRECT')
        self.assertAlmostEqual(direct['estimated_task_cost_usd'], .0041)
        self.assertFalse(direct['selected'])
        self.assertIsNone(comparison_rows(load('02_'), load('04_'), load('03_'))[0]['estimated_task_cost_usd'])
        pred = load('05_')
        pred['request_id'] = 'wrong'
        with self.assertRaises(ContractError):
            comparison_rows(load('02_'), load('04_'), load('03_'), pred)
        pred = load('05_')
        pred['predictions'].pop()
        with self.assertRaises(ContractError):
            comparison_rows(load('02_'), load('04_'), load('03_'), pred)

    def test_comparison_uses_solver_choice_and_checks_all_selected_assignments(self):
        request, plan, models, candidates, predictions = [load(prefix) for prefix in ('01_', '02_', '03_', '04_', '05_')]
        allocations = assign_models(plan, candidates, predictions, request['constraints'], models,
                                    request=request, policy=CostPolicy(allow_unknown_quality=True))
        decision = choose_execution_plan(request, allocations)
        rows = comparison_rows(plan, candidates, models, predictions, decision)
        chosen = [r for r in rows if r['selected']]
        self.assertEqual({r['subtask_id'] for r in chosen}, {'T1', 'T2'})
        self.assertTrue(all(r['selection_reason'] for r in chosen))
        decision['assignments'].pop()
        with self.assertRaisesRegex(ContractError, 'assignment coverage'):
            comparison_rows(plan, candidates, models, predictions, decision)

    def test_request_form_interaction(self):
        try:
            from streamlit.testing.v1 import AppTest
        except ImportError:
            self.skipTest('Streamlit dependency is required')
        app = AppTest.from_file('yjr/app/demo.py').run(timeout=30)
        app.text_input[0].set_value('form-002')
        app.text_area[1].set_value('测试任务')
        app.checkbox[0].uncheck()
        app.button[0].click().run()
        self.assertEqual(len(app.exception), 0)
        self.assertTrue(any('form-002' in item.value for item in app.json))
        app.text_area[1].set_value('')
        app.button[0].click().run()
        self.assertTrue(any('请求无效' in item.value for item in app.error))
