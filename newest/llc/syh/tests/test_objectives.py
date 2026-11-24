from copy import deepcopy
from decimal import Decimal
from fractions import Fraction
from itertools import product
import random
import unittest
from syh.src.mocks import load
from syh.src.optimizer.costs import CostPolicy, ExtraCall
from syh.src.optimizer.solver import assign_models
from syh.src.optimizer.plan_selector import choose_execution_plan
from syh.src.optimizer.objectives import allocation_key, efficiency


def fixture():
    r,p,m,c,pred=[load(s) for s in ('01_','02_','03_','04_','05_')]
    m=[dict(deepcopy(m[0]),model_id=mid,quality_source='test-cohort',
            quality_scores={d:q for d in ('math','coding','reasoning','multilingual','instruction_following')},
            pricing=dict(input_usd_per_1m=price,output_usd_per_1m=price))
       for mid,q,price in [('cheap',.6,1),('value',.8,1.2),('strong',.95,3)]]
    for t in [p['direct_task']]+p['subtasks']:
        t['dimensions']=['math'];t.pop('dimension_confidence',None)
    c['eligible_models']={t['subtask_id']:[x['model_id'] for x in m] for t in [p['direct_task']]+p['subtasks']}
    pred['predictions']=[dict(subtask_id=sid,model_id=mid,input_tokens_est=1000,output_tokens_est=0)
                         for sid,mids in c['eligible_models'].items() for mid in mids]
    policy=CostPolicy(minimum_quality={'math':.5},quality_mode='bottleneck_0_1',quality_source='test-cohort')
    return r,p,m,c,pred,policy


class ObjectiveTests(unittest.TestCase):
    def test_three_preferences_choose_different_models(self):
        r,p,m,c,pred,policy=fixture();r['constraints']['allow_split']=False
        for priority,expected in [('cost_first','cheap'),('balanced','value'),('quality_first','strong')]:
            r['constraints']['quality_priority']=priority
            allocations=assign_models(p,c,pred,r['constraints'],m,request=r,policy=policy)
            decision=choose_execution_plan(r,allocations)
            self.assertEqual(decision['assignments'][0]['model_id'],expected)
            self.assertIn(priority,decision['assignments'][0]['selection_reason'])

    def test_zero_cost_and_zero_quality_have_explicit_semantics(self):
        r,p,m,c,pred,policy=fixture();r['constraints'].update(allow_split=False,quality_priority='balanced')
        m[0]['pricing']=dict(input_usd_per_1m=0,output_usd_per_1m=0)
        rows=assign_models(p,c,pred,r['constraints'],m,request=r,policy=policy)
        self.assertEqual(rows[0]['best']['assignment']['DIRECT'],'cheap')
        self.assertEqual(efficiency(rows[0]['best']['total'],rows[0]['best']['quality']),(None,'zero_cost_positive_quality'))
        policy.minimum_quality={'math':0}
        for model in m:
            model['quality_scores']['math']=0
            model['pricing']=dict(input_usd_per_1m=0,output_usd_per_1m=0)
        rows=assign_models(p,c,pred,r['constraints'],m,request=r,policy=policy)
        self.assertIsNone(rows[0]['best'])
        self.assertIn('EFFICIENCY_UNDEFINED_ZERO_COST_ZERO_QUALITY',rows[0]['reasons'])

    def test_mixed_or_unknown_quality_source_is_not_ranked(self):
        r,p,m,c,pred,policy=fixture()
        for model in m:
            model['quality_source']='another-cohort'
        rows=assign_models(p,c,pred,r['constraints'],m,request=r,policy=policy)
        self.assertTrue(all(row['best'] is None for row in rows))
        self.assertIn('QUALITY_OBJECTIVE_EVIDENCE_UNAVAILABLE',' '.join(rows[0]['reasons']))

    def test_quality_preference_respects_budget(self):
        r,p,m,c,pred,policy=fixture();r['constraints'].update(allow_split=False,quality_priority='quality_first',budget_usd=.0015)
        rows=assign_models(p,c,pred,r['constraints'],m,request=r,policy=policy)
        self.assertEqual(rows[0]['best']['assignment']['DIRECT'],'value')

    def test_all_objective_top_three_match_independent_exhaustive_reference(self):
        rng=random.Random(20261120)
        for case in range(60):
            r,p,m,c,pred,policy=fixture()
            policy.input_includes_context=case%2==0;policy.max_retries=case%3
            policy.planner=ExtraCall('cheap',5,10) if case%4==0 else None
            policy.merge=ExtraCall('value',10,15) if case%3==0 else None
            policy.minimum_quality={'math':0}
            for model in m:
                model['quality_scores']['math']=rng.choice([0,.3,.6,.9])
                model['pricing']={k:rng.choice([0,.5,1,3]) for k in ('input_usd_per_1m','output_usd_per_1m')}
                model['context_window_tokens']=rng.randint(400,1600)
            template=p['subtasks'][0]
            p['subtasks']=[dict(deepcopy(template),subtask_id=f'T{i+1}',depends_on=[f'T{i}'] if i else [],
                 input_refs=['original_prompt']+([f'T{i}.output'] if i else [])) for i in range(2+case%3)]
            c['eligible_models']={t['subtask_id']:[x['model_id'] for x in m] for t in [p['direct_task']]+p['subtasks']}
            pred['predictions']=[dict(subtask_id=sid,model_id=mid,input_tokens_est=rng.randint(20,300),output_tokens_est=rng.randint(10,400))
                for sid,mids in c['eligible_models'].items() for mid in mids]
            r['generation']['max_output_tokens']=100
            r['constraints']['budget_usd']=rng.choice([0,.0005,.001,.002,.01])
            catalog={x['model_id']:x for x in m};ps={(x['subtask_id'],x['model_id']):x for x in pred['predictions']}
            def charge(mid,inp,out):
                prices=catalog[mid]['pricing']
                return (Decimal(inp)*Decimal(str(prices['input_usd_per_1m']))+Decimal(out)*Decimal(str(prices['output_usd_per_1m'])))/1000000
            for priority in ('cost_first','balanced','quality_first'):
                r['constraints']['quality_priority']=priority;expected=[]
                for kind,tasks in [('direct',[p['direct_task']]),('split',p['subtasks'])]:
                    for mids in product(*(c['eligible_models'][t['subtask_id']] for t in tasks)):
                        allocation=dict(zip([t['subtask_id'] for t in tasks],mids));base=Decimal(0);valid=True
                        for task,mid in zip(tasks,mids):
                            sid=task['subtask_id'];row=ps[sid,mid]
                            ctx=0 if policy.input_includes_context else sum(ps[ref[:-7],allocation[ref[:-7]]]['output_tokens_est'] for ref in task['input_refs'] if ref.endswith('.output'))
                            if row['input_tokens_est']+ctx+max(100,row['output_tokens_est'])>catalog[mid]['context_window_tokens']:valid=False
                            base+=charge(mid,row['input_tokens_est']+ctx,row['output_tokens_est'])
                        if not valid:continue
                        merge=charge(policy.merge.model_id,policy.merge.input_tokens,policy.merge.output_tokens) if policy.merge and kind=='split' else Decimal(0)
                        planner=charge(policy.planner.model_id,policy.planner.input_tokens,policy.planner.output_tokens) if policy.planner else Decimal(0)
                        total=planner+(base+merge)*(1+policy.max_retries)
                        if total>Decimal(str(r['constraints']['budget_usd'])):continue
                        q=min(Decimal(str(catalog[mid]['quality_scores']['math'])) for mid in mids)
                        if priority=='cost_first':key=(total,-q)
                        elif priority=='quality_first':key=(-q,total)
                        elif total==0:
                            if q==0:continue
                            key=(0,-q,total)
                        else:key=(1,-Fraction(q)/Fraction(total),total,-q)
                        expected.append(((*key,kind!='direct',mids),kind,allocation,total,q))
                expected.sort(key=lambda row:row[0]);expected=expected[:3]
                rows=assign_models(p,c,pred,r['constraints'],m,request=r,policy=policy,top_k=3)
                actual=sorted([(allocation_key(a,b),a['plan_type'],b['assignment'],b['total'],b['quality'])
                    for a in rows for b in a.get('ranked',[])],key=lambda row:row[0])[:3]
                with self.subTest(case=case,priority=priority):
                    self.assertEqual(actual,expected)


if __name__=='__main__':unittest.main()
