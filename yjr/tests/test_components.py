import unittest
from syh.src.mocks import load
from syh.src.contracts import ContractError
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
