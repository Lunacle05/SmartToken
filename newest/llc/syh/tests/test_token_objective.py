"""Independent, hand-checked cases for token ranking and complete accounting."""
from copy import deepcopy
from itertools import product
from decimal import Decimal
import random
import unittest

from syh.src.optimizer.costs import CostPolicy, ExtraCall
from syh.src.optimizer.solver import assign_models
from syh.src.optimizer.routes import rank_routes


def fixture():
    request = dict(schema_version='1.0', request_id='token-test', original_prompt='Calculate then explain',
        constraints=dict(budget_usd=1, quality_priority='cost_first', max_subtasks=4, allow_split=True),
        generation=dict(temperature=0, max_output_tokens=256))
    def task(sid, deps=None):
        deps = deps or []
        return dict(subtask_id=sid, instruction='Calculate a value', dimensions=['math'],
                    depends_on=deps, input_refs=['original_prompt']+[d+'.output' for d in deps], output_type='text')
    plan = dict(schema_version='1.0', request_id='token-test', direct_task=task('DIRECT'),
                subtasks=[task('T1'), task('T2',['T1'])])
    models = [dict(model_id=mid, provider='mock', callable=True, input_modalities=['text'],
                   context_window_tokens=10000, supports_tools=False,
                   pricing=dict(input_usd_per_1m=price, output_usd_per_1m=price),
                   quality_scores=dict(math=.9), quality_source='synthetic-unit-test', price_date='fixture')
              for mid,price in [('cheap-long',1),('costly-short',100)]]
    candidates = dict(schema_version='1.0',request_id='token-test',
                      eligible_models={sid:[m['model_id'] for m in models] for sid in ['DIRECT','T1','T2']})
    predictions = dict(schema_version='1.0',request_id='token-test',predictor_version='synthetic',
        predictions=[dict(subtask_id=sid,model_id=mid,input_tokens_est=10,
                         output_tokens_est=190 if mid=='cheap-long' else 10)
                     for sid,mids in candidates['eligible_models'].items() for mid in mids])
    return request, plan, candidates, predictions, models


class TokenObjectiveTests(unittest.TestCase):
    def test_total_tokens_selects_shorter_even_when_more_expensive(self):
        r,p,c,n,m=fixture()
        policy=CostPolicy(allow_unknown_quality=True, objective='total_tokens')
        result=rank_routes(r,p,c,n,m,policy=policy)
        self.assertEqual(result['routes'][0]['steps'][0]['model_id'],'costly-short')
        self.assertEqual(result['routes'][0]['estimated_total_tokens'],20)
        self.assertEqual(result['objective'],'total_tokens')
        self.assertGreater(result['routes'][0]['estimated_total_cost_usd'],.0002)

    def test_usd_default_still_selects_cheaper(self):
        r,p,c,n,m=fixture()
        result=rank_routes(r,p,c,n,m,policy=CostPolicy(allow_unknown_quality=True))
        self.assertEqual(result['routes'][0]['steps'][0]['model_id'],'cheap-long')

    def test_unconfigured_quality_is_not_claimed_in_token_explanation(self):
        from syh.src.optimizer.plan_selector import choose_execution_plan
        r,p,c,n,m=fixture()
        r['constraints']['quality_priority']='quality_first'
        policy=CostPolicy(allow_unknown_quality=True,objective='total_tokens')
        view=rank_routes(r,p,c,n,m,policy=policy)
        self.assertFalse(view['quality_priority_differentiated'])
        self.assertTrue(any('质量取舍策略未配置' in note for note in view['notes']))
        decision=choose_execution_plan(r,assign_models(p,c,n,r['constraints'],m,request=r,policy=policy))
        self.assertIn('quality preferences inactive',decision['assignments'][0]['selection_reason'])

    def test_token_minimization_keeps_independent_usd_budget(self):
        r,p,c,n,m=fixture()
        r['constraints']['budget_usd']=.0003
        result=rank_routes(r,p,c,n,m,policy=CostPolicy(allow_unknown_quality=True,objective='total_tokens'))
        self.assertEqual(result['routes'][0]['steps'][0]['model_id'],'cheap-long')
        self.assertTrue(all(x['estimated_total_cost_usd']<=.0003 for x in result['routes']))

    def test_full_accounting_context_planner_merge_and_retry_reserve(self):
        from syh.src.optimizer.costs import estimate_workflow_tokens
        r,p,c,n,m=fixture()
        preds={('T1','a'):dict(input_tokens_est=10,output_tokens_est=20),
               ('T2','a'):dict(input_tokens_est=10,output_tokens_est=10)}
        policy=CostPolicy(input_includes_context=False,max_retries=1,
                          planner=ExtraCall('a',2,3),merge=ExtraCall('a',3,4),objective='total_tokens')
        tally=estimate_workflow_tokens(p['subtasks'],dict(T1='a',T2='a'),preds,policy,split=True)
        self.assertEqual(tally['total'],159)
        self.assertEqual(tally['context_input'],20)
        self.assertEqual(tally['retry_reserve'],77)
        policy.input_includes_context=True
        self.assertEqual(estimate_workflow_tokens(p['subtasks'],dict(T1='a',T2='a'),preds,policy,split=True)['total'],119)

    def test_zero_api_prices_do_not_hide_token_difference(self):
        r,p,c,n,m=fixture()
        for model in m:
            model['pricing']=dict(input_usd_per_1m=0,output_usd_per_1m=0)
        result=rank_routes(r,p,c,n,m,policy=CostPolicy(allow_unknown_quality=True,objective='total_tokens'))
        self.assertEqual(result['routes'][0]['estimated_total_tokens'],20)

    def test_all_priorities_match_independent_enumeration(self):
        rng=random.Random(822)
        for case in range(15):
            for priority in ('cost_first','balanced','quality_first'):
                r,p,c,n,m=fixture()
                r['constraints']['quality_priority']=priority
                r['constraints']['budget_usd']=rng.choice([.001,.01,1])
                for model in m:
                    model['quality_scores']['math']=rng.choice([.5,.7,.9])
                for pred in n['predictions']:
                    pred['input_tokens_est']=rng.randrange(1,35)
                    pred['output_tokens_est']=rng.randrange(1,70)
                policy=CostPolicy(objective='total_tokens',input_includes_context=False,
                    minimum_quality=dict(math=.4),quality_mode='bottleneck_0_1',
                    quality_source='synthetic-unit-test',max_retries=1,
                    planner=ExtraCall('cheap-long',2,3),merge=ExtraCall('cheap-long',3,4))
                actual=rank_routes(r,p,c,n,m,policy=policy,_profiles=False)
                predmap={(x['subtask_id'],x['model_id']):x for x in n['predictions']}
                catalog={x['model_id']:x for x in m}
                expected=[]
                for kind,tasks in [('direct',[p['direct_task']]),('split',p['subtasks'])]:
                    sids=[x['subtask_id'] for x in tasks]
                    for mids in product(*[c['eligible_models'][sid] for sid in sids]):
                        assignment=dict(zip(sids,mids)); amount=0; dollar=Decimal(0)
                        for task in tasks:
                            sid=task['subtask_id']; mid=assignment[sid]; pr=predmap[sid,mid]
                            context=sum(predmap[parent,assignment[parent]]['output_tokens_est']
                                        for parent in task['depends_on'])
                            size=pr['input_tokens_est']+pr['output_tokens_est']+context
                            amount+=size
                            dollar+=Decimal(size)*Decimal(str(catalog[mid]['pricing']['input_usd_per_1m']))/1000000
                        merge=7 if kind=='split' else 0
                        amount=5+2*(amount+merge)
                        dollar=Decimal(5)/1000000+2*(dollar+Decimal(merge)/1000000)
                        if dollar>Decimal(str(r['constraints']['budget_usd'])): continue
                        q=min(Decimal(str(catalog[mid]['quality_scores']['math'])) for mid in mids)
                        if priority=='cost_first': key=(amount,-q)
                        elif priority=='quality_first': key=(-q,amount)
                        else:
                            from fractions import Fraction
                            key=(1,-Fraction(q)/amount,amount,-q)
                        expected.append(((*key,kind!='direct',mids),kind,mids,amount))
                expected.sort()
                got=[(x['plan_type'],tuple(s['model_id'] for s in x['steps']),x['estimated_total_tokens']) for x in actual['routes']]
                self.assertEqual(got,[(x[1],x[2],x[3]) for x in expected[:3]],(case,priority))

if __name__=='__main__':
    unittest.main()
