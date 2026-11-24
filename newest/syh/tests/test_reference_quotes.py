"""Historical prices are display-only; synthetic execution uses the real policy."""
import json
import tempfile
import unittest
from pathlib import Path
from syh.src.reference_model_pool import load_reference_model_pool
from syh.src.reference_quotes import build_reference_quotes

ROOT=Path(__file__).resolve().parents[2]


class ReferenceQuoteTests(unittest.TestCase):
    def setUp(self):
        self.pool=load_reference_model_pool(ROOT/'yjr/configs/models.json')
        self.assertEqual(len(self.pool),7)
        self.assertTrue(all(m['callable'] is False for m in self.pool))
        self.route=dict(plan_type='split',steps=[
            dict(subtask_id='T1',model_id='qwen3-8b',dimensions=['knowledge'],input_tokens_est=1000,output_tokens_est=2000),
            dict(subtask_id='T2',model_id='qwen3-8b',dimensions=['math'],input_tokens_est=3000,output_tokens_est=4000)])

    def test_real_yjr_prices_used_without_making_models_callable(self):
        view=dict(routes=[self.route])
        comparisons=build_reference_quotes(view,self.pool,budget_usd=.05,generation_cap=128)
        self.assertEqual(len(comparisons),1)
        quotes={item['model_id']:item for item in comparisons[0]['single_model_quotes']}
        self.assertEqual(len(quotes),7)
        flash=quotes['deepseek-flash']
        # YJR: 0.3 USD / 1M input tokens, 1.2 USD / 1M output tokens
        self.assertAlmostEqual(flash['total_est_usd'],(4000*.3+6000*1.2)/1e6)
        self.assertEqual([s['subtask_id'] for s in flash['steps']],['T1','T2'])
        self.assertFalse(flash['callable'])
        self.assertFalse(comparisons[0]['runnable'])
        self.assertEqual(comparisons[0]['token_basis'],'existing_executable_route_llc_token_proxy')
        self.assertEqual(comparisons[0]['cheapest_unverified_allocation']['steps'][0]['model_id'],'deepseek-flash')

    def test_unknown_tokens_must_not_be_quoted(self):
        invalid={**self.route,'steps':[{**self.route['steps'][0],'input_tokens_est':None}]}
        self.assertEqual(build_reference_quotes(dict(routes=[invalid]),self.pool,budget_usd=.05,generation_cap=128),[])

    def test_noncallable_is_hard_gate(self):
        bad=[{**self.pool[0],'callable':True}]
        with self.assertRaisesRegex(ValueError,'non-executable'):
            build_reference_quotes(dict(routes=[self.route]),bad,budget_usd=.05,generation_cap=128)

    def test_budget_and_capability_are_disclosed(self):
        quotes=build_reference_quotes(dict(routes=[self.route]),self.pool,budget_usd=.000001,generation_cap=128)
        self.assertTrue(quotes)
        self.assertTrue(all(not x['fits_budget'] for x in quotes[0]['single_model_quotes']))
        needs_tools={**self.route,'steps':[{**self.route['steps'][0],'dimensions':['agents']}]}
        fake=[{**self.pool[0],'supports_tools':False}]
        self.assertEqual(build_reference_quotes(dict(routes=[needs_tools]),fake,budget_usd=1,generation_cap=128)[0]['single_model_quotes'],[])

    def test_default_catalog_parsing_rejects_bad_price(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'bad.json'
            p.write_text(json.dumps([{'model_id':'x','pricing':{'input_usd_per_1m':-1,'output_usd_per_1m':2}}]))
            with self.assertRaisesRegex(ValueError,'Invalid USD'):
                load_reference_model_pool(p)


if __name__=='__main__':
    unittest.main()
