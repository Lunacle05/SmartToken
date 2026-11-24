"""Four-team Real integration with fake LY/LLC dependencies, no paid call/weights."""
import copy
import json
from fastapi.testclient import TestClient
from syh.app.api import create_app
from syh.src.contracts import ContractError
from syh.src.execution_view import execution_view
from syh.src.optimizer.costs import CostPolicy
from syh.team_integration import compose_service
from ly.src.task_decomposer.validator import validate_plan_for_request


def run_request(prompt='我要吃三种口味的冰淇淋', rid='test-real-direct'):
    return {'schema_version':'1.0','request_id':rid,'original_prompt':prompt,
            'constraints':{'budget_usd':0.05,'quality_priority':'balanced','max_subtasks':4,'allow_split':True},
            'generation':{'temperature':0.2,'max_output_tokens':64}}


def task(sid, prompt, labels=None, deps=None):
    dims=labels or []
    return {'subtask_id':sid,'instruction':prompt,'dimensions':dims,
            'dimension_confidence':{dim:0.8 for dim in dims},
            'depends_on':deps or [],'input_refs':['original_prompt']+[f'{d}.output' for d in deps or []],
            'output_type':'text'}


class FakeLY:
    def __init__(self): self.seen=[]; self.fail=False
    def analyze(self, request):
        self.seen.append(copy.deepcopy(request))
        if self.fail:raise ContractError('LY unavailable','LY_UPSTREAM_UNAVAILABLE')
        prompt=request['original_prompt']
        if '先' in prompt and '然后' in prompt:
            steps=[task('T1','计算增长率',['math']),task('T2','中文解释增长率',['reasoning'],['T1'])]
            direct=task('DIRECT',prompt,['reasoning'])
        elif '格式' in prompt:
            steps=[];direct=task('DIRECT',prompt,['instruction_following'])
        else:
            steps=[];direct=task('DIRECT',prompt,[])
        plan={'schema_version':'1.0','request_id':request['request_id'],
              'subtasks':steps,'direct_task':direct}
        validate_plan_for_request(plan,request)
        return plan


class FakePredictor:
    model_ids=['qwen3-8b']
    predictor_version='test-llc-dl'
    def __init__(self):self.calls=[]
    def predict(self,text,model_ids,*,dimensions,label_source):
        self.calls.append((text,model_ids,dimensions,label_source))
        return {mid:20 for mid in model_ids}


class FakeAdapter:
    model_id='qwen3-8b'
    merge_max_output_tokens=64
    def __init__(self):self.calls=[];self.with_usage=True
    def count_input_tokens(self,mid,messages):
        assert mid==self.model_id
        return 18
    def call_llm(self,*,model_id,messages,generation,request_id,subtask_id):
        self.calls.append((model_id,messages,request_id,subtask_id))
        return {'schema_version':'1.0','request_id':request_id,'subtask_id':subtask_id,
                'model_id':model_id,'text':'本次模拟 Provider 回答','input_tokens':12 if self.with_usage else None,
                'output_tokens':7 if self.with_usage else None,'usage_source':'provider' if self.with_usage else 'unavailable',
                'latency_ms':1,'status':'succeeded','error':None}


def configure():
    ly=FakeLY();predictor=FakePredictor();adapter=FakeAdapter()
    models=[{'model_id':'qwen3-8b','provider':'local_ollama','callable':True,
             'input_modalities':['text'],'context_window_tokens':8192,'supports_tools':False,
             'pricing':{'input_usd_per_1m':0,'output_usd_per_1m':0},
             'quality_scores':{},'quality_source':None,'price_date':'2026-11-18'}]
    service=compose_service(ly_client=ly,predictor=predictor,adapter=adapter,models=models,
        policy=CostPolicy(allow_unknown_quality=True,input_includes_context=False),
        base_prompt=lambda t,original:t['instruction'],
        messages_for_prompt=lambda text:[{'role':'user','content':text}],
        build_messages=lambda task,context:[{'role':'user','content':task['instruction']+
            '\n'+(context.get('T1.output') or '')}])
    return service,ly,predictor,adapter


def test_all_four_members_direct_and_idempotent():
    service,ly,dl,adapter=configure(); client=TestClient(create_app(service))
    req=run_request()
    preview=client.post('/api/v1/routes',json=req)
    assert preview.status_code==200 and preview.json()['status']=='ready'
    assert preview.json()['routes'][0]['steps'][0]['subtask_id']=='DIRECT'
    assert not adapter.calls and len(ly.seen)==1
    result=client.post('/api/v1/run',json=req)
    assert result.status_code==200 and result.json()['status']=='completed'
    assert result.json()['execution_trace'][0]['model_id']=='qwen3-8b'
    assert result.json()['actual_total_cost_usd']==0
    assert len(adapter.calls)==1 and len(ly.seen)==2
    assert client.post('/api/v1/run',json=req).json()==result.json()
    assert len(adapter.calls)==1 # no repeat Provider calls
    view=client.get('/api/v1/runs/'+req['request_id']+'/view')
    assert view.status_code==200
    detail=view.json();assert detail['source']['planner']=='ly_eight_head_ml'
    assert detail['source']['predictor'].startswith('test-llc-dl')
    assert detail['steps'][0]['input_tokens_est']==18
    assert detail['steps'][0]['actual_input_tokens']==12
    assert detail['steps'][0]['usage_source']=='provider'
    assert detail['steps'][0]['dimensions']==[]


def test_split_yjr_candidates_llc_matrix_syh_dag():
    service,ly,dl,adapter=configure();client=TestClient(create_app(service))
    req=run_request('先计算增长率，然后解释增长率', 'real-split')
    run=client.post('/api/v1/run',json=req).json()
    assert run['status']=='completed' and run['selected_plan'] in ('direct','split')
    journal=service.run_store.inspect(req['request_id'])['events']
    types=[event['kind'] for event in journal]
    assert types.index('task_plan')<types.index('candidate_matrix')<types.index('prediction_matrix')<types.index('decision')
    plan=next(e['task_plan'] for e in journal if e['kind']=='task_plan')
    assert plan['subtasks'][1]['depends_on']==['T1']
    matrix=next(e['prediction_matrix'] for e in journal if e['kind']=='prediction_matrix')
    assert {(r['subtask_id'],r['model_id']) for r in matrix['predictions']}=={('DIRECT','qwen3-8b'),('T1','qwen3-8b'),('T2','qwen3-8b')}
    assert all(call[0]=='qwen3-8b' for call in adapter.calls)
    detail=client.get('/api/v1/runs/real-split/view').json()
    assert detail['selected_plan']==run['selected_plan']
    assert len(detail['steps'])==len(run['execution_trace'])


def test_if_nonblocking_and_failure_isolation():
    service,ly,_,adapter=configure();client=TestClient(create_app(service))
    req=run_request('请严格按照指定格式输出', 'real-if')
    route=client.post('/api/v1/routes',json=req).json()
    assert route['status']=='ready'
    assert route['routes'][0]['steps'][0]['dimensions']==['instruction_following']
    ly.fail=True
    result=client.post('/api/v1/run',json=req).json()
    assert result['status']=='failed' and result['error']['code']=='LY_UPSTREAM_UNAVAILABLE'
    assert not adapter.calls
    demo_response=client.post('/api/v1/demo/plan',json={'original_prompt':'吃三种口味冰淇淋','budget_usd':0.05})
    # A separately configured demo remains independent of failed LY Real.
    assert demo_response.status_code in (200,422)


def test_unknown_provider_usage_is_not_marked_as_actual():
    service,_,_,adapter=configure();adapter.with_usage=False
    client=TestClient(create_app(service))
    req=run_request(rid='real-usage-unavailable')
    result=client.post('/api/v1/run',json=req).json()
    assert result['status']=='failed'
    assert result['execution_trace'][0]['actual_input_tokens'] is None
    view=client.get('/api/v1/runs/real-usage-unavailable/view').json()
    assert view['steps'][0]['actual_input_tokens'] is None
    assert view['steps'][0]['usage_source']=='unavailable'
    assert view['actual_total_cost_usd'] is None


def test_model_id_mismatch_rejected_before_model_execution():
    service,ly,pred,adapter=configure()
    from syh.src.contracts import ContractError
    pred.model_ids=['qwen3:8b']
    try:
        compose_service(ly_client=ly,predictor=pred,adapter=adapter,models=service.models,
            policy=service.policy,base_prompt=lambda task,prompt:task['instruction'],
            messages_for_prompt=lambda text:[],build_messages=lambda task,context:[])
    except ContractError as error:
        assert error.code=='MODEL_ID_MISMATCH'
    else:raise AssertionError('Bad model ID mapping was accepted')


def test_runner_can_actually_execute_ly_split_dag_when_cost_model_prefers_it():
    """Proof of split Runner wiring, not a real-model or multi-provider score."""
    ly=FakeLY();adapter=FakeAdapter()
    class SplitCheapPredictor(FakePredictor):
        def predict(self,text,model_ids,*,dimensions,label_source):
            self.calls.append((text,model_ids,dimensions,label_source))
            return {mid:(4000 if '先' in text and '然后' in text else 15) for mid in model_ids}
    predictor=SplitCheapPredictor()
    models=[{'model_id':'qwen3-8b','provider':'mock_ollama','callable':True,
             'input_modalities':['text'],'context_window_tokens':8192,
             'supports_tools':False,'pricing':{'input_usd_per_1m':1,'output_usd_per_1m':1},
             'quality_scores':{},'quality_source':None,'price_date':'2026-11-18'}]
    service=compose_service(ly_client=ly,predictor=predictor,adapter=adapter,models=models,
        policy=CostPolicy(allow_unknown_quality=True,input_includes_context=False),
        base_prompt=lambda t,original:t['instruction'],
        messages_for_prompt=lambda text:[{'role':'user','content':text}],
        build_messages=lambda task,ctx:[{'role':'user','content':task['instruction']+'\n'+ctx.get('T1.output','')}])
    request=run_request('先计算增长率，然后解释增长率','real-confirm-split')
    run=service.run(request)
    assert run['status']=='completed' and run['selected_plan']=='split'
    assert [r['subtask_id'] for r in run['execution_trace']]==['T1','T2']
    assert len(adapter.calls)==2
    assert '本次模拟 Provider 回答' in adapter.calls[1][1][0]['content']
    details=execution_view(service,request['request_id'])
    assert [s['subtask_id'] for s in details['steps']]==['T1','T2']
    assert details['steps'][1]['depends_on']==['T1']
