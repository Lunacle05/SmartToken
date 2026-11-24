"""Verify references cannot turn price into a fabricated quality winner."""
import unittest
from pathlib import Path
from syh.src.reference_model_pool import load_reference_model_pool
from syh.src.reference_quotes import build_reference_quotes

ROOT=Path(__file__).resolve().parents[2]

class CapabilityBeforePriceTests(unittest.TestCase):
    def setUp(self):
        self.pool=load_reference_model_pool(ROOT/'yjr/configs/models.json')
        self.view={'routes':[dict(plan_type='split',steps=[
            dict(subtask_id='T1',model_id='qwen3-8b',dimensions=['coding'],
                 input_tokens_est=1800,output_tokens_est=1500),
            dict(subtask_id='T2',model_id='qwen3-8b',dimensions=['reasoning'],
                 input_tokens_est=2200,output_tokens_est=1600)])]}

    def test_yjr_crlf_snapshot_restoration_verifies_provenance_but_not_missing_dimensions(self):
        self.assertEqual(len(self.pool),7)
        self.assertTrue(all(m['quality_evidence_verified'] for m in self.pool))
        result=build_reference_quotes(self.view,self.pool,budget_usd=1,generation_cap=100)[0]
        self.assertEqual(result['quality_source_integrity'],'verified')
        self.assertEqual(result['capability_first_cost_allocation']['status'],'unavailable')
        self.assertEqual(result['capability_first_cost_allocation']['steps'],[])
        # DeepSeek may be the price floor, but cannot be a quality-qualified pick.
        self.assertEqual(result['cheapest_unverified_allocation']['steps'][0]['model_id'],'deepseek-flash')
        self.assertEqual([t['qualified_count'] for t in result['task_quality_assessments']], [0, 2])
        # An unverified historical score below 50 is not promoted as a match.
        self.assertEqual(result['task_quality_assessments'][0]['provisional_shortlist'], [])
        self.assertEqual(next(a for a in result['task_quality_assessments'][0]['candidates'] if a['model_id']=='deepseek-v4-pro')['recorded_below_threshold'], ['coding'])

    def test_with_a_verified_quality_policy_filter_then_minimize_cost(self):
        pool=[dict(model_id='cheap-unknown',input_usd_per_1m=.01,output_usd_per_1m=.01,
                   input_modalities=['text'],context_window_tokens=10000,supports_tools=True,
                   callable=False,quality_scores={},minimum_quality={'reasoning':50},quality_evidence_verified=True),
              dict(model_id='moderately-priced-qualified',input_usd_per_1m=2,output_usd_per_1m=5,
                   input_modalities=['text'],context_window_tokens=10000,supports_tools=True,
                   callable=False,quality_scores={'reasoning':60},minimum_quality={'reasoning':50},quality_evidence_verified=True),
              dict(model_id='cheapest-under-threshold',input_usd_per_1m=.02,output_usd_per_1m=.01,
                   input_modalities=['text'],context_window_tokens=10000,supports_tools=True,
                   callable=False,quality_scores={'reasoning':35},minimum_quality={'reasoning':50},quality_evidence_verified=True)]
        step={**self.view['routes'][0]['steps'][1],'subtask_id':'T1'}
        view={'routes':[dict(plan_type='direct',steps=[step])]}
        result=build_reference_quotes(view,pool,budget_usd=1,generation_cap=100)[0]
        self.assertEqual(result['task_quality_assessments'][0]['qualified_count'],1)
        self.assertEqual(result['capability_first_cost_allocation']['steps'][0]['model_id'],'moderately-priced-qualified')
        self.assertGreaterEqual(result['task_quality_assessments'][0]['pending_count'],1)
        self.assertEqual(result['task_quality_assessments'][0]['provisional_shortlist'],[])
        self.assertNotEqual(result['cheapest_unverified_allocation']['steps'][0]['model_id'],
                            result['capability_first_cost_allocation']['steps'][0]['model_id'])
        self.assertFalse(result['capability_first_cost_allocation']['runnable'])

    def test_if_is_nonblocking_and_tools_are_hard_requirements(self):
        pool=[dict(model_id='basic',input_usd_per_1m=1,output_usd_per_1m=1,
                   input_modalities=['text'],context_window_tokens=10000,supports_tools=False,
                   callable=False,quality_scores={'reasoning':60},minimum_quality={'reasoning':50},
                   quality_evidence_verified=True)]
        step={**self.view['routes'][0]['steps'][1],'subtask_id':'T1',
              'dimensions':['reasoning','instruction_following']}
        result=build_reference_quotes({'routes':[dict(plan_type='direct',steps=[step])]},pool,
                                      budget_usd=1,generation_cap=100)[0]
        self.assertEqual(result['task_quality_assessments'][0]['qualified_count'],1)
        agent={**step,'dimensions':['agents','reasoning']}
        result=build_reference_quotes({'routes':[dict(plan_type='direct',steps=[agent])]},pool,
                                      budget_usd=1,generation_cap=100)[0]
        assessment=result['task_quality_assessments'][0]['candidates'][0]
        self.assertEqual(assessment['status'],'excluded')
        self.assertEqual(assessment['reason'],'TOOLS_UNSUPPORTED')

if __name__=='__main__':unittest.main()

class QualitySourceAuthenticityTests(unittest.TestCase):
    def test_matching_snapshot_and_model_score_required_for_qualification(self):
        import json,hashlib,tempfile
        from pathlib import Path
        from syh.src.reference_model_pool import load_reference_model_pool
        from syh.src.reference_quotes import build_reference_quotes
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)/'yjr';config=root/'configs';catalog=root/'data/catalog'
            config.mkdir(parents=True);catalog.mkdir(parents=True)
            observation={'score':61.0,'uncertainty_80':9.0,'rating':'正式评级'}
            snapshot=[{'dimension':'reasoning','records':{'example-version':observation}}]
            snapshot_path=catalog/'lmspeed.snapshot.json'
            snapshot_path.write_text(json.dumps(snapshot),encoding='utf-8')
            signature=hashlib.sha256(snapshot_path.read_bytes()).hexdigest()
            (config/'quality_policy.json').write_text(json.dumps({'minimum_quality':{'reasoning':50},
                'source_id':'benchmark:verified','evidence_snapshot_sha256':signature}),encoding='utf-8')
            (config/'model_sources.json').write_text(json.dumps({'example':{'benchmark_slug':'example-version',
                'dimensions':{'reasoning':{'decision_score':52.0,'observation':observation}}}}),encoding='utf-8')
            model={'model_id':'example','provider':'bench','callable':False,'input_modalities':['text'],
                'context_window_tokens':10000,'supports_tools':False,'pricing':{
                'input_usd_per_1m':1,'output_usd_per_1m':2},
                'quality_scores':{'reasoning':52.0},'quality_source':'benchmark:verified'}
            path=config/'models.json';path.write_text(json.dumps([model]),encoding='utf-8')
            candidates=load_reference_model_pool(path)
            self.assertTrue(candidates[0]['quality_evidence_verified'])
            step={'subtask_id':'T1','model_id':'qwen3-8b','dimensions':['reasoning'],
                  'input_tokens_est':100,'output_tokens_est':200}
            view={'routes':[{'plan_type':'direct','steps':[step]}]}
            result=build_reference_quotes(view,candidates,budget_usd=1,generation_cap=128)[0]
            self.assertEqual(result['capability_first_cost_allocation']['steps'][0]['model_id'],'example')
            self.assertFalse(result['capability_first_cost_allocation']['runnable'])
            model['quality_scores']['reasoning']=60.0
            path.write_text(json.dumps([model]),encoding='utf-8')
            self.assertFalse(load_reference_model_pool(path)[0]['quality_evidence_verified'])
