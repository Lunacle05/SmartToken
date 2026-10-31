import json
import unittest
from pathlib import Path


class StreamlitTests(unittest.TestCase):
    def test_select_task_and_invalid_dependencies(self):
        # Optional UI dependency is explicit; core tests do not require installation.
        try:
            from streamlit.testing.v1 import AppTest
        except ImportError:
            self.skipTest('install yjr/requirements-ui.txt to validate Streamlit interactions')
        app = AppTest.from_file('yjr/app/demo.py').run(timeout=30)
        self.assertEqual(len(app.exception), 0)
        self.assertEqual(app.selectbox[0].value, 'DIRECT')
        app.selectbox[0].select('T2').run()
        self.assertIn('输入引用：original_prompt, T1.output', [x.value for x in app.markdown])
        plan = json.loads(Path('yjr/fixtures/TaskPlan.mock.json').read_text(encoding='utf-8'))
        plan['subtasks'][0]['depends_on'] = ['T2']
        app.text_area[0].set_value(json.dumps(plan)).run()
        self.assertEqual(len(app.exception), 0)
        self.assertIn('TaskPlan 无效', app.error[0].value)
        app.text_area[0].set_value('{bad json').run()
        self.assertIn('JSON 解析失败', app.error[0].value)

    def test_mock_frozen_fields(self):
        from syh.src.mocks import load
        models = json.loads(Path('yjr/fixtures/models.mock.json').read_text(encoding='utf-8'))
        matrix = json.loads(Path('yjr/fixtures/CandidateMatrix.mock.json').read_text(encoding='utf-8'))
        self.assertEqual(models, load('03_'))
        self.assertEqual(set(matrix), set(load('04_')))
        self.assertEqual(set(matrix['eligible_models']), set(load('04_')['eligible_models']))
