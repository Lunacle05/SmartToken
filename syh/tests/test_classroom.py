import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from syh.classroom_evidence import generate
from syh.src.showcase import build_artifact, SCENARIOS


class ClassroomTests(unittest.TestCase):
    def test_five_substantive_deliverables_and_frontend_prompts(self):
        frontend=(Path(__file__).parents[2]/'llc/frontend/js/pages/chat-page.js').read_text(encoding='utf-8')
        for case in SCENARIOS:
            delivery=build_artifact(case['prompt'])
            self.assertGreater(len(delivery['body']),100)
            self.assertEqual(len(delivery['stages']),2)
            self.assertIn(case['prompt'],frontend)

    def test_compound_code_matches_independently_calculated_amount(self):
        result=build_artifact(SCENARIOS[0]['prompt'])
        output=io.StringIO()
        with contextlib.redirect_stdout(output):exec(result['stages'][0]['output'],{})
        self.assertEqual(output.getvalue().strip(),'2315.25')
        self.assertIn('315.25',result['body'])
        varied=build_artifact('请用Python计算本金100、利率10%、2期后的复利。')
        self.assertIn('121.00',varied['body'])

    def test_sorting_program_and_statistics(self):
        result=build_artifact(SCENARIOS[2]['prompt']); namespace={}
        with contextlib.redirect_stdout(io.StringIO()):exec(result['stages'][0]['output'],namespace)
        self.assertEqual(namespace['clean'],[1,3,5,8])
        self.assertIn('总和：17',result['body']);self.assertIn('4.2500',result['body'])

    def test_sales_and_zero_denominator(self):
        result=build_artifact(SCENARIOS[1]['prompt'])
        for expected in ['660','165.00','75.00%']:self.assertIn(expected,result['body'])
        self.assertIn('无定义',build_artifact('分析销售[0,10]')['body'])

    def test_breakeven_rounds_up_and_checks_both_sides(self):
        result=build_artifact(SCENARIOS[3]['prompt'])
        for expected in ['240 件','239 件利润：-50','利润 3000']:self.assertIn(expected,result['body'])
        self.assertIn('4 件',build_artifact('计算固定成本10、单价5、单位变动成本2的盈亏平衡销量')['body'])
        self.assertIsNone(build_artifact('计算固定成本10、单价2、单位变动成本5的盈亏平衡销量'))

    def test_unsupported_input_does_not_get_unrelated_sample(self):
        for prompt in ['请设计火星旅行计划','请分析销售[a,b]','请优化客服回答','复利本金未知']:
            self.assertIsNone(build_artifact(prompt))

    def test_all_rankings_boundaries_and_alternative_traces(self):
        with tempfile.TemporaryDirectory() as temp:
            summary=generate(Path(temp))
            self.assertEqual(summary['oracle_comparisons'],30)
            self.assertEqual(summary['path_selections'],45)
            results=json.loads((Path(temp)/'compound/results.json').read_text(encoding='utf-8'))
            split=next(r for r in results.values() if len(r['trace'])>1)
            self.assertIn('def compound',split['trace'][0]['simulated_output'])
            self.assertIn('2315.25',split['trace'][1]['simulated_output'])
            self.assertEqual(split['trace'][1]['simulated_context']['T1'],split['trace'][0]['simulated_output'])
