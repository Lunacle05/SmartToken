"""FIX4 合成回归；不导入 syh.app.api，不加载权重或联网。"""
from copy import deepcopy
from decimal import Decimal
import json
from pathlib import Path
import shutil
import subprocess
from types import SimpleNamespace

import pytest

from syh.src.contracts import ContractError
from syh.src.execution_view import execution_view, metadata_tag
from syh.src.optimizer.costs import CostPolicy
from syh.src.run_store import SQLiteRunStore
from syh.src.service import RunService


RID = 'course-fixture'
SECRET = 'PRIVATE_SYNTHETIC_CONTENT'
ROOT = Path(__file__).resolve().parents[2]


def event(kind, **fields):
    return dict(schema_version='1.0', request_id=RID, kind=kind, **fields)


def model(mid, rate=1):
    return dict(model_id=mid, provider='synthetic', callable=True,
                input_modalities=['text'], context_window_tokens=4096, supports_tools=False,
                pricing=dict(input_usd_per_1m=rate, output_usd_per_1m=rate+1),
                quality_scores={}, quality_source=None, price_date='2026-01-01')


def task(sid, deps=()):
    return dict(subtask_id=sid, instruction=SECRET, dimensions=[], dimension_confidence={},
                depends_on=list(deps), input_refs=['original_prompt'], output_type='text')


def fixture(mode='real_execution', provenance='provider'):
    plan = dict(schema_version='1.0', request_id=RID, direct_task=task('DIRECT'),
                subtasks=[task('T1'), task('T2', ['T1'])])
    predictions = dict(schema_version='1.0', request_id=RID, predictor_version='synthetic-dl',
                       predictions=[dict(subtask_id=sid, model_id=mid, input_tokens_est=20, output_tokens_est=30)
                                    for sid in ('DIRECT', 'T1', 'T2') for mid in ('model-a', 'model-b')])
    decision = event('decision', selected_plan='split', status='feasible', estimated_total_cost_usd=.1,
                     overhead_cost_est_usd=.04, assignments=[dict(subtask_id=sid, model_id='model-a',
                     estimated_task_cost_usd=.03) for sid in ('T1', 'T2')])
    events = [event('execution_metadata', metadata_version='1.0', mode=mode,
                    source=dict(planner='synthetic-ly', usage_provenance=provenance)),
              event('catalog_snapshot', models=[model('model-a'), model('model-b', 2)]),
              event('task_plan', task_plan=plan),
              event('candidate_matrix', candidate_matrix=dict(schema_version='1.0', request_id=RID,
                    eligible_models={sid:['model-a', 'model-b'] for sid in ('DIRECT', 'T1', 'T2')})),
              event('prediction_matrix', prediction_matrix=predictions), decision]
    trace, overhead = [], []
    calls = [('PLANNER', 'model-a', 1, True, 'succeeded'),
             ('T1', 'model-a', 1, False, 'failed'), ('T1', 'model-a', 2, False, 'succeeded'),
             ('T2', 'model-b', 1, False, 'succeeded'),
             ('MERGE', 'model-b', 1, True, 'failed'), ('MERGE', 'model-b', 2, True, 'succeeded')]
    for sid, mid, attempt, extra, status in calls:
        row = dict(subtask_id=sid, model_id=mid, actual_input_tokens=10, actual_output_tokens=10,
                   actual_cost_usd=.00003 if mid=='model-a' else .00005, latency_ms=1,
                   status=status, output=SECRET, usage_source='provider')
        if status=='failed':
            row['error'] = dict(code='MODEL_API_ERROR', message=SECRET)
        (overhead if extra else trace).append(row)
        events += [event('call_started', subtask_id=sid, model_id=mid, attempt=attempt),
                   event('overhead' if extra else 'execution', **deepcopy(row))]
    total = lambda rows: float(sum((Decimal(str(r['actual_cost_usd'])) for r in rows), Decimal(0)))
    result = dict(schema_version='1.0', request_id=RID, status='completed', selected_plan='split',
                  final_answer=SECRET, execution_trace=trace, overhead_trace=overhead,
                  actual_total_cost_usd=total(trace+overhead), actual_overhead_cost_usd=total(overhead),
                  total_latency_ms=6, quality_check_passed=None)
    events.append(dict(kind='result', **deepcopy(result)))
    return dict(state='finished', result=result, events=events)


def view(record):
    service = SimpleNamespace(run_store=SimpleNamespace(inspect=lambda _: deepcopy(record)),
                              pipeline_source='changed-current-source', execution_mode='course_mock')
    return execution_view(service, RID)


def refresh(record):
    record['events'][-1] = dict(kind='result', **deepcopy(record['result']))


def test_retry_overhead_actual_model_and_accounting_are_complete_without_mutation():
    record = fixture()
    before = deepcopy(record)
    detail = view(record)
    assert record == before
    assert detail['attempt_count'] == 6 and detail['overhead_attempt_count'] == 3
    assert [(s['subtask_id'], s['model_id'], s['attempt']) for s in detail['steps']] == [
        ('PLANNER', 'model-a', 1), ('T1', 'model-a', 1), ('T1', 'model-a', 2),
        ('T2', 'model-b', 1), ('MERGE', 'model-b', 1), ('MERGE', 'model-b', 2)]
    assert detail['steps'][3]['planned_model_id'] == 'model-a'
    assert detail['steps'][3]['input_tokens_est'] == 20
    assert detail['steps'][3]['actual_input_tokens'] == 10
    assert detail['actual_usage_complete'] is True
    assert detail['actual_total_cost_usd'] == record['result']['actual_total_cost_usd']
    assert sum(Decimal(str(s['actual_cost_usd'])) for s in detail['steps']) == Decimal(str(detail['actual_total_cost_usd']))
    assert detail['accounting']['ledger_accounting_consistent'] is True
    assert all(s['cost_matches_catalog'] for s in detail['steps'])
    assert detail['steps'][1]['error'] == dict(code='MODEL_API_ERROR', stage='unspecified')
    assert SECRET not in json.dumps(detail)
    assert all('instruction' not in s and 'output' not in s for s in detail['steps'])


@pytest.mark.parametrize('mode,provenance', [('course_mock','mock'), ('course_mock','provider'),
    ('mock','provider'), ('simulation_only','provider'), ('real_execution','mock'),
    ('real_execution','unspecified'), ('unspecified','unspecified')])
def test_mock_and_unknown_provenance_never_become_actual(mode, provenance):
    record = fixture(mode, provenance)
    detail = view(record)
    assert detail['mode'] == mode
    assert detail['actual_usage_complete'] is False
    assert detail['actual_total_cost_usd'] is None
    assert detail['actual_overhead_cost_usd'] is None
    assert all(s['actual_input_tokens'] is None and s['actual_output_tokens'] is None and s['actual_cost_usd'] is None for s in detail['steps'])
    assert detail['accounting']['ledger_total_cost_usd'] == record['result']['actual_total_cost_usd']
    assert detail['accounting']['ledger_accounting_consistent'] is True
    assert detail['steps'][0]['reported_input_tokens'] == 10


def test_history_without_metadata_is_unspecified_not_current_configuration():
    record = fixture()
    record['events'] = [e for e in record['events'] if e['kind']!='execution_metadata']
    detail = view(record)
    assert detail['mode'] == 'unspecified'
    assert detail['source'] == dict(planner='unspecified', predictor='synthetic-dl', usage_provenance='unspecified')
    assert detail['actual_total_cost_usd'] is None


def test_legacy_trace_only_keeps_all_attempts_but_cannot_certify_actual():
    record = fixture()
    record['events'] = []
    detail = view(record)
    assert detail['attempt_count'] == 6
    assert detail['accounting']['journal_receipts_verified'] is False
    assert all(s['attempt_source']=='trace_order' for s in detail['steps'])
    assert detail['mode'] == 'unspecified' and detail['actual_total_cost_usd'] is None


@pytest.mark.parametrize('which,source', [('execution_trace','unavailable'), ('overhead_trace','unavailable'),
                                        ('overhead_trace','estimated')])
def test_unknown_and_estimated_usage_null_complete_including_merge(which, source):
    record = fixture()
    row = record['result'][which][-1]
    sid = row['subtask_id']
    row.update(actual_input_tokens=None, actual_output_tokens=None, actual_cost_usd=None,
               reported_input_tokens=500 if source=='estimated' else None, usage_source=source)
    kind = 'execution' if which=='execution_trace' else 'overhead'
    target = [e for e in record['events'] if e['kind']==kind and e['subtask_id']==sid][-1]
    target.update(deepcopy(row))
    record['result']['actual_total_cost_usd'] = None
    if which=='overhead_trace':
        record['result']['actual_overhead_cost_usd'] = None
    refresh(record)
    detail = view(record)
    assert detail['actual_usage_complete'] is False and detail['actual_total_cost_usd'] is None
    assert detail['accounting']['ledger_accounting_consistent'] is True
    step = [s for s in detail['steps'] if s['subtask_id']==sid][-1]
    assert step['actual_cost_usd'] is None and step['usage_source']==source
    if which=='overhead_trace':
        assert detail['actual_overhead_cost_usd'] is None


def test_inconsistent_total_or_prices_does_not_certify_usage():
    for field in ('actual_total_cost_usd','actual_overhead_cost_usd'):
        record = fixture()
        record['result'][field] = 999
        refresh(record)
        detail = view(record)
        assert detail['actual_total_cost_usd'] is None and not detail['actual_usage_complete']
        assert not detail['accounting']['ledger_accounting_consistent']
    record = fixture()
    record['events'][1]['models'][0]['pricing']['input_usd_per_1m'] = 9
    assert view(record)['accounting']['ledger_accounting_consistent'] is False


@pytest.mark.parametrize('kind', ['result', 'catalog_snapshot', 'call_started'])
def test_partial_evidence_never_certifies_complete_actual(kind):
    record = fixture()
    record['events'] = [e for e in record['events'] if e['kind']!=kind]
    detail = view(record)
    assert detail['actual_total_cost_usd'] is None and detail['actual_usage_complete'] is False
    if kind=='catalog_snapshot':
        assert detail['accounting']['catalog_prices_verified'] is False
    else:
        assert detail['accounting']['journal_receipts_verified'] is False
    assert detail['attempt_count']==6


def test_explicit_mock_receipt_is_not_provider_even_with_provider_run_metadata():
    record = fixture()
    record['result']['execution_trace'][0]['usage_source'] = 'mock'
    next(e for e in record['events'] if e['kind']=='execution')['usage_source'] = 'mock'
    refresh(record)
    detail = view(record)
    assert detail['steps'][1]['usage_source']=='mock'
    assert detail['actual_total_cost_usd'] is None


def test_nonexecuted_assignment_keeps_prediction_without_fake_actual():
    record = fixture()
    decision = next(e for e in record['events'] if e['kind']=='decision')
    decision['assignments'].append(dict(subtask_id='T3', model_id='model-a', estimated_task_cost_usd=.01))
    next(e for e in record['events'] if e['kind']=='task_plan')['task_plan']['subtasks'].append(task('T3', ['T2']))
    next(e for e in record['events'] if e['kind']=='candidate_matrix')['candidate_matrix']['eligible_models']['T3'] = ['model-a']
    next(e for e in record['events'] if e['kind']=='prediction_matrix')['prediction_matrix']['predictions'].append(
        dict(subtask_id='T3', model_id='model-a', input_tokens_est=20, output_tokens_est=30))
    record['result'].update(status='failed', error=dict(code='CONTEXT_TOO_SMALL', stage='runner'))
    refresh(record)
    step = view(record)['steps'][-1]
    assert step['execution_status']=='not_executed' and step['attempt'] is None
    assert step['actual_cost_usd'] is None


@pytest.mark.parametrize('mutation', [
    lambda r: r.update(events=None),
    lambda r: r.update(result=[]),
    lambda r: r['events'].insert(0, None),
    lambda r: r['result'].update(request_id='other'),
    lambda r: r['events'][0].update(request_id='other'),
    lambda r: r['events'][2].update(task_plan=[]),
    lambda r: r['events'][2]['task_plan'].update(request_id='other'),
    lambda r: r['events'][3]['candidate_matrix'].update(eligible_models=[]),
    lambda r: r['events'][4]['prediction_matrix'].update(predictions=[None]),
    lambda r: r['events'][4]['prediction_matrix']['predictions'][0].update(input_tokens_est=True),
    lambda r: r['events'][5].update(assignments='bad'),
    lambda r: r['events'][5]['assignments'][0].update(model_id=[]),
    lambda r: r['events'][6].update(attempt=7),
    lambda r: r['result'].update(execution_trace={}),
    lambda r: r['result']['execution_trace'].__setitem__(0, None),
    lambda r: r['result']['execution_trace'][0].update(request_id='other'),
    lambda r: r['result']['execution_trace'][0].update(subtask_id=SECRET),
    lambda r: r['result']['execution_trace'][0].update(model_id=[]),
    lambda r: r['result']['execution_trace'][0].update(actual_input_tokens=-1),
    lambda r: r['result']['execution_trace'][0].update(actual_cost_usd=float('nan')),
    lambda r: r['result']['execution_trace'][0].update(error=[]),
    lambda r: r['events'][-1].update(status='failed'),
    lambda r: r['events'].append(event('execution_metadata', metadata_version='1.0')),
    lambda r: r['events'].pop(7),
    lambda r: r['events'][1].update(models=[None]),
])
def test_bad_journal_is_controlled_and_does_not_echo_content(mutation):
    record = fixture()
    mutation(record)
    with pytest.raises(ContractError) as caught:
        view(record)
    assert caught.value.code == 'INVALID_JOURNAL'
    assert SECRET not in str(caught.value)


def test_invalid_store_json_is_controlled():
    def inspect(_):
        raise json.JSONDecodeError(SECRET, '', 0)
    with pytest.raises(ContractError, match='Invalid execution journal') as caught:
        execution_view(SimpleNamespace(run_store=SimpleNamespace(inspect=inspect)), RID)
    assert caught.value.code=='INVALID_JOURNAL'


@pytest.mark.parametrize('record,code_value', [(None,'RUN_NOT_FOUND'), (dict(state='running'),'RUN_IN_PROGRESS')])
def test_not_found_or_running_remains_controlled(record, code_value):
    with pytest.raises(ContractError) as caught:
        view(record)
    assert caught.value.code==code_value


def service_fixture(store=None):
    request = dict(schema_version='1.0', request_id=RID, original_prompt=SECRET,
                   constraints=dict(budget_usd=1, quality_priority='balanced', max_subtasks=4, allow_split=False),
                   generation=dict(temperature=.2, max_output_tokens=32))
    def analyze(req):
        return dict(schema_version='1.0', request_id=req['request_id'], direct_task=task('DIRECT'), subtasks=[])
    def candidates(plan):
        return dict(schema_version='1.0', request_id=plan['request_id'], eligible_models={'DIRECT':['model-a']})
    def predict(plan, candidates, generation):
        return dict(schema_version='1.0', request_id=plan['request_id'], predictor_version='synthetic-dl',
                    predictions=[dict(subtask_id='DIRECT', model_id='model-a', input_tokens_est=20, output_tokens_est=20)])
    adapter = SimpleNamespace(calls=0)
    def call(**kwargs):
        adapter.calls += 1
        return dict(schema_version='1.0', request_id=kwargs['request_id'], subtask_id=kwargs['subtask_id'],
                    model_id=kwargs['model_id'], text=SECRET, input_tokens=10, output_tokens=10,
                    usage_source='provider', latency_ms=1, status='succeeded', error=None)
    adapter.call_llm = call
    service = RunService(analyze=analyze, filter_candidates=candidates, predict_tokens=predict,
                         models=[model('model-a')], adapter=adapter, build_messages=lambda t,c:[],
                         count_input_tokens=lambda m,x:1, policy=CostPolicy(allow_unknown_quality=True),
                         run_store=store, capture_pipeline=True, pipeline_source='synthetic-ly')
    return service, request


def test_service_metadata_is_additive_and_survives_restart_and_cached_replay(tmp_path):
    store = SQLiteRunStore(tmp_path/'execution.db')
    service, request = service_fixture(store)
    service.execution_mode, service.usage_provenance = 'course_mock', 'mock'
    result = service.run(request)
    assert result['status']=='completed'
    assert 'mode' not in result and 'source' not in result and 'usage_provenance' not in result
    assert result['execution_trace'][0]['usage_source']=='provider'
    assert result['actual_total_cost_usd']==.00003
    before = store.inspect(RID)
    assert before['events'][0]['kind']=='execution_metadata'
    assert all(e.get('metadata_version')=='1.0' for e in before['events'] if e['kind'].endswith('_metadata'))
    restarted, _ = service_fixture(SQLiteRunStore(store.path))
    restarted.execution_mode, restarted.usage_provenance = 'real_execution', 'provider'
    restarted.pipeline_source = 'changed-planner'
    assert restarted.run(request)==result and restarted.adapter.calls==0
    detail = execution_view(restarted, RID)
    assert detail['mode']=='course_mock' and detail['source']['planner']=='synthetic-ly'
    assert detail['source']['predictor']=='synthetic-dl'
    assert detail['actual_total_cost_usd'] is None
    assert store.inspect(RID)==before
    assert SECRET not in json.dumps(detail)


def test_service_without_new_attributes_uses_unspecified_and_jsonl_keeps_core_events(tmp_path):
    service, request = service_fixture()
    service.capture_pipeline = False
    service.log_path = tmp_path/'journal.jsonl'
    result = service.run(request)
    rows = [json.loads(line) for line in service.log_path.read_text(encoding='utf-8').splitlines()]
    assert rows[0]['mode']=='unspecified' and rows[0]['source']['usage_provenance']=='unspecified'
    assert [e['kind'] for e in rows if not e['kind'].endswith('_metadata')] == [
        'catalog_snapshot','decision','call_started','execution','result']
    assert {k:v for k,v in rows[-1].items() if k!='kind'}==result
    assert execution_view(service, RID)['source']['predictor']=='synthetic-dl'


def test_metadata_write_failure_prevents_upstream_and_does_not_replay():
    service, request = service_fixture()
    service.run_store.append = lambda *args: (_ for _ in ()).throw(OSError('synthetic write failure'))
    service.analyze = lambda _: pytest.fail('不得调用上游')
    with pytest.raises(OSError):
        service.run(request)
    assert service.adapter.calls==0
    assert service.run(request)['error']['code']=='RUN_IN_PROGRESS'


def test_additive_metadata_does_not_change_existing_ledger_reconciliation():
    from syh.src.reconcile import reconcile
    service, request = service_fixture()
    result = service.run(request)
    events = service.run_store.inspect(RID)['events']
    report = reconcile(result, service.models, events=events)
    assert report['journal_consistent'] is True
    assert report['accounting_consistent'] is True
    assert report['recorded_attempts']==1


def test_provider_fixture_opt_in_and_history_source_ignore_current_service():
    service, request = service_fixture()
    service.execution_mode, service.usage_provenance = 'real_execution', 'provider'
    result = service.run(request)
    service.execution_mode, service.usage_provenance = 'course_mock', 'mock'
    service.pipeline_source = 'changed-planner'
    detail = execution_view(service, RID)
    assert detail['mode']=='real_execution' and detail['source']['planner']=='synthetic-ly'
    assert detail['actual_usage_complete'] is True
    assert detail['actual_total_cost_usd']==result['actual_total_cost_usd']


FRONTEND_FIXTURE = r'''
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
class Element {
  constructor(){this.children=[];this.handlers={};this.value='';this.textContent='';this.disabled=false;}
  addEventListener(k,f){this.handlers[k]=f;}
  append(...nodes){this.children.push(...nodes);}
  replaceChildren(...nodes){this.children=nodes;this.textContent='';}
  click(){this.clicked=true;}
}
const ids=Object.fromEntries(['prompt','budget','priority','maxsub','maxtokens','split','routes','execution','preview','run','download','notice','status'].map(k=>[k,new Element()]));
let exported=null;
const context={document:{getElementById:k=>ids[k],createElement:()=>new Element()},
  crypto:{randomUUID:()=> 'fixture-id'},Blob:class{constructor(parts){exported=parts.join('');}},
  URL:{createObjectURL:()=> 'blob:fixture',revokeObjectURL:()=>{}},
  fetch:async()=>({ok:true,json:async()=>({mode:'integrated',real_configured:true})})};
// The app is an ES module. The old VM fixture treated it as a plain script,
// producing SyntaxError before any assertions ran. Evaluate the real shared
// safety module in an isolated closure instead of copying/rewriting its logic.
const path=require('node:path');
const safetyPath=path.join(path.dirname(process.argv[1]),'../core/execution-view.js');
const safetyText=fs.readFileSync(safetyPath,'utf8')
  .replace(/^export function safeView/m,'function safeView')
  .replace(/^export const viewFormatters/m,'const viewFormatters');
vm.createContext(context);
const sharedSafeView=vm.runInContext('(function(){'+safetyText+'; return safeView;})()',context);
context.safeView=(data, expected)=>sharedSafeView(data,expected||{request_id:'real-fixture-id'});
const pageText=fs.readFileSync(process.argv[1],'utf8')
  .replace(/^import \{ safeView \} from '\.\.\/core\/execution-view\.js';/m,'')
  .replace(/^export \{ safeView \};/m,'');
vm.runInContext(pageText,context);
const run=source=>vm.runInContext(source,context);
run("request={request_id:'real-fixture-id'}; result={request_id:'real-fixture-id',status:'completed'}");
context.detail={execution_view_version:'1.1',request_id:'real-fixture-id',status:'completed',mode:'course_mock',source:{planner:'fixture-ly',predictor:'fixture-dl',usage_provenance:'mock'},
 actual_usage_complete:true,actual_total_cost_usd:.1,actual_overhead_cost_usd:.03,attempt_count:3,overhead_attempt_count:1,
 accounting:{ledger_total_cost_usd:.1,ledger_overhead_cost_usd:.03,ledger_accounting_consistent:true,journal_receipts_verified:true,catalog_prices_verified:true,trace_task_cost_usd:.07,trace_overhead_cost_usd:.03},
 instruction:'PRIVATE_SYNTHETIC_CONTENT',final_answer:'PRIVATE_SYNTHETIC_CONTENT',steps:[
 {subtask_id:'T1',model_id:'model-a',step_kind:'task',attempt:1,execution_status:'failed',usage_source:'provider',actual_input_tokens:10,actual_output_tokens:10,actual_cost_usd:.02,output:'PRIVATE_SYNTHETIC_CONTENT'},
 {subtask_id:'T1',model_id:'model-b',step_kind:'task',attempt:1,execution_status:'succeeded',usage_source:'provider',actual_input_tokens:20,actual_output_tokens:20,actual_cost_usd:.05},
 {subtask_id:'MERGE',model_id:'model-b',step_kind:'merge',is_overhead:true,attempt:1,execution_status:'succeeded',usage_source:'provider',actual_input_tokens:0,actual_output_tokens:20,actual_cost_usd:.03}]};
for(const step of context.detail.steps){
 step.attempt_source='call_started';step.cost_matches_catalog=true;step.ledger_cost_usd=step.actual_cost_usd;
 step.pricing={pricing:{input_usd_per_1m:1000,output_usd_per_1m:step.model_id==='model-a'?1000:1500},price_date:'2026-01-01'};
}
run('view=safeView(detail);showResult(result,view)');
assert.equal(run('view.actual_total_cost_usd'),null);assert.equal(run('view.steps[0].actual_input_tokens'),null);
const text=n=>[n.textContent,...n.children.map(text)].join(' ');
let rendered=text(ids.execution);assert(rendered.includes('MERGE'));assert(rendered.includes('model-a'));assert(rendered.includes('model-b'));assert(!rendered.includes('PRIVATE_SYNTHETIC_CONTENT'));
ids.download.handlers.click();assert(!exported.includes('PRIVATE_SYNTHETIC_CONTENT'));assert(!exported.includes('run_result'));assert.equal(JSON.parse(exported).mode,'course_mock');
context.detail.mode='real_execution';context.detail.source.usage_provenance='provider';run('view=safeView(detail)');assert.equal(run('view.actual_total_cost_usd'),.1);
const validDetail=structuredClone(context.detail);
context.detail.request_id='other';assert.throws(()=>run('safeView(detail)'));
run('showResult(result,null)');assert(!text(ids.execution).includes('model-a'));
context.previewData={request_id:'real-fixture-id',status:'ready',routes:[{plan_type:'direct',steps:[{subtask_id:'DIRECT',model_id:'model-a',function:'PRIVATE_SYNTHETIC_CONTENT'}]}]};
run('showPreview(previewData)');assert(!text(ids.routes).includes('PRIVATE_SYNTHETIC_CONTENT'));
context.detail=structuredClone(validDetail);
console.log('FRONTEND_FIXTURE_PASS: 13 assertions; synthetic DOM; no network/provider');
'''


def frontend_check(extra=''):
    node = shutil.which('node')
    assert node is not None, '前端离线回归需要 Node.js'
    process = subprocess.run([node, '-e', FRONTEND_FIXTURE + '\n' + extra,
                              str(ROOT/'llc/frontend/js/pages/real-page.js')],
                             cwd=ROOT, capture_output=True, text=True, encoding='utf-8', timeout=30)
    assert process.returncode == 0, process.stdout + process.stderr


def test_frontend_existing_synthetic_dom_fixture():
    frontend_check()


@pytest.mark.parametrize('kind', ['task_plan', 'candidate_matrix', 'prediction_matrix'])
@pytest.mark.parametrize('version', [None, '0.0', 1])
def test_existing_nested_pipeline_schema_is_required(kind, version):
    record = fixture()
    matrix = next(e for e in record['events'] if e['kind']==kind)[kind]
    if version is None:
        matrix.pop('schema_version')
    else:
        matrix['schema_version'] = version
    with pytest.raises(ContractError) as caught:
        view(record)
    assert caught.value.code == 'INVALID_JOURNAL'


@pytest.mark.parametrize('mutation', [
    lambda e: e['task_plan']['task_plan']['subtasks'][0].update(depends_on=['T2']),
    lambda e: e['task_plan']['task_plan']['subtasks'][0].update(depends_on=['T1']),
    lambda e: e['task_plan']['task_plan']['subtasks'][0].update(depends_on=['T99']),
    lambda e: e['task_plan']['task_plan']['subtasks'][1].update(depends_on=['T1','T1']),
    lambda e: e['task_plan']['task_plan']['direct_task'].update(depends_on=['T1']),
    lambda e: e['task_plan']['task_plan']['direct_task'].update(subtask_id='T0'),
    lambda e: e['task_plan']['task_plan']['subtasks'][0].update(input_refs=['T2.output']),
    lambda e: e['task_plan']['task_plan']['subtasks'][0].update(dimensions=['coding','coding']),
    lambda e: e['candidate_matrix']['candidate_matrix']['eligible_models'].pop('T1'),
    lambda e: e['candidate_matrix']['candidate_matrix']['eligible_models'].update(T99=['model-a']),
    lambda e: e['candidate_matrix']['candidate_matrix']['eligible_models'].update(T1=['nonexistent-model']),
    lambda e: e['candidate_matrix']['candidate_matrix']['eligible_models'].update(T1=['model-a','model-a']),
    lambda e: e['candidate_matrix']['candidate_matrix']['eligible_models'].update(PLANNER=[]),
    lambda e: e['prediction_matrix']['prediction_matrix'].update(predictions=[]),
    lambda e: e['prediction_matrix']['prediction_matrix']['predictions'].pop(),
    lambda e: e['prediction_matrix']['prediction_matrix']['predictions'][0].update(subtask_id='T99'),
    lambda e: e['prediction_matrix']['prediction_matrix']['predictions'][0].update(model_id='nonexistent-model'),
    lambda e: e['decision']['assignments'][0].update(model_id='nonexistent-model'),
    lambda e: e['decision']['assignments'][0].update(subtask_id='T99'),
    lambda e: e['decision']['assignments'].pop(),
    lambda e: e['decision']['assignments'].append(dict(subtask_id='DIRECT',model_id='model-a')),
    lambda e: e['decision'].update(status='infeasible'),
    lambda e: e['decision'].pop('schema_version'),
    lambda e: e['decision'].update(selected_plan='direct'),
    lambda e: e['catalog_snapshot'].update(models=[model('model-a')]),
])
def test_present_pipeline_cross_record_contradictions_are_rejected(mutation):
    record = fixture()
    mutation({e['kind']: e for e in record['events']})
    with pytest.raises(ContractError) as caught:
        view(record)
    assert caught.value.code == 'INVALID_JOURNAL'
    assert SECRET not in str(caught.value)


@pytest.mark.parametrize('mask', range(16))
def test_absent_optional_history_pipeline_events_remain_compatible(mask):
    record = fixture()
    optional = ['task_plan', 'candidate_matrix', 'prediction_matrix', 'decision']
    missing = {kind for bit, kind in enumerate(optional) if mask & (1 << bit)}
    record['events'] = [e for e in record['events'] if e['kind'] not in missing]
    detail = view(record)
    assert detail['actual_usage_complete'] is True
    assert detail['attempt_count'] == 6


@pytest.mark.parametrize('missing', ['candidate_matrix', 'prediction_matrix'])
def test_assignment_must_exist_in_each_available_evidence_even_without_other_matrix(missing):
    record = fixture()
    record['events'] = [e for e in record['events'] if e['kind'] != missing]
    next(e for e in record['events'] if e['kind']=='decision')['assignments'][0]['model_id'] = 'nonexistent-model'
    with pytest.raises(ContractError) as caught:
        view(record)
    assert caught.value.code == 'INVALID_JOURNAL'


@pytest.mark.parametrize('target', ['task_missing', 'task_last_failed', 'overhead_last_failed'])
def test_completed_requires_selected_tasks_and_last_attempts_to_succeed(target):
    record = fixture()
    if target == 'task_missing':
        record['result']['execution_trace'] = [r for r in record['result']['execution_trace'] if r['subtask_id']!='T2']
        record['events'] = [e for e in record['events'] if e.get('subtask_id')!='T2']
    else:
        extra = target == 'overhead_last_failed'
        record['result']['overhead_trace' if extra else 'execution_trace'][-1]['status'] = 'failed'
        [e for e in record['events'] if e['kind']==('overhead' if extra else 'execution')][-1]['status'] = 'failed'
    refresh(record)
    with pytest.raises(ContractError) as caught:
        view(record)
    assert caught.value.code == 'INVALID_JOURNAL'


@pytest.mark.parametrize('kind', ['task_plan', 'candidate_matrix', 'prediction_matrix', 'decision', 'catalog_snapshot'])
def test_existing_pipeline_event_envelope_requires_schema(kind):
    record = fixture()
    next(e for e in record['events'] if e['kind']==kind).pop('schema_version')
    with pytest.raises(ContractError) as caught:
        view(record)
    assert caught.value.code == 'INVALID_JOURNAL'


@pytest.mark.parametrize('absent', [[], ['prediction_matrix'], ['candidate_matrix'],
                                  ['candidate_matrix','prediction_matrix']])
def test_assignment_model_must_be_eligible_predicted_and_catalogued(absent):
    record = fixture()
    record['events'] = [e for e in record['events'] if e['kind'] not in absent]
    events = {e['kind']: e for e in record['events']}
    if 'candidate_matrix' in events:
        events['candidate_matrix']['candidate_matrix']['eligible_models']['T1'] = ['model-b']
    if 'prediction_matrix' in events:
        matrix = events['prediction_matrix']['prediction_matrix']
        matrix['predictions'] = [p for p in matrix['predictions'] if (p['subtask_id'],p['model_id'])!=('T1','model-a')]
    if set(absent)=={'candidate_matrix','prediction_matrix'}:
        events['decision']['assignments'][0]['model_id'] = 'not-in-catalog'
    with pytest.raises(ContractError) as caught:
        view(record)
    assert caught.value.code == 'INVALID_JOURNAL'


@pytest.mark.parametrize('missing', ['task_plan', 'candidate_matrix'])
def test_existing_prediction_ids_must_be_in_remaining_task_or_catalog_evidence(missing):
    record = fixture()
    record['events'] = [e for e in record['events'] if e['kind'] not in (missing,'decision')]
    matrix = next(e for e in record['events'] if e['kind']=='prediction_matrix')['prediction_matrix']
    matrix['predictions'][0]['model_id' if missing=='task_plan' else 'subtask_id'] = 'outside-evidence' if missing=='task_plan' else 'T99'
    with pytest.raises(ContractError) as caught:
        view(record)
    assert caught.value.code == 'INVALID_JOURNAL'


UNSAFE_IDS = ['C:/private/fixture.txt', 'C:\\private\\fixture.txt', '/private/fixture.txt',
              '//host/private', 'C:private', '../private', 'relative/private',
              'https://user:secret@host/file', 'user:secret@host', 'file:///private/fixture',
              'token=synthetic-secret', 'Bearer:synthetic-secret', 'sk-synthetic-secret',
              'ghp_syntheticsecret', 'github_pat_syntheticsecret', 'AKIASYNTHETICSECRET', 'safe-id\n']


@pytest.mark.parametrize('value', UNSAFE_IDS)
def test_metadata_ids_reject_paths_and_credentials_in_view_and_service_events(value):
    assert metadata_tag(value) == 'unspecified'
    record = fixture()
    record['events'][0]['source']['planner'] = value
    record['events'].insert(1, event('prediction_metadata', metadata_version='1.0', predictor=value))
    detail = view(record)
    assert detail['source']['planner'] == detail['source']['predictor'] == 'unspecified'
    assert value not in json.dumps(detail)
    service, request = service_fixture()
    service.pipeline_source = value
    predict = service.predict_tokens
    service.predict_tokens = lambda *args: dict(predict(*args), predictor_version=value)
    assert service.run(request)['status'] == 'completed'
    events = service.run_store.inspect(RID)['events']
    assert next(e for e in events if e['kind']=='execution_metadata')['source']['planner'] == 'unspecified'
    assert next(e for e in events if e['kind']=='prediction_metadata')['predictor'] == 'unspecified'


@pytest.mark.parametrize('value', ['dl:v1.0', 'token-predictor:2026-11+cpu', 'ly-v051', '2026-01-01'])
def test_safe_metadata_versions_with_colons_are_preserved(value):
    assert metadata_tag(value) == value
    record = fixture()
    record['events'][0]['source']['planner'] = value
    record['events'][4]['prediction_matrix']['predictor_version'] = value
    assert view(record)['source']['planner'] == view(record)['source']['predictor'] == value


@pytest.mark.parametrize('mid', ['provider/model-name', 'org/model:7b', 'qwen3:8b'])
def test_model_ids_allow_provider_slashes_and_versions_without_relaxing_metadata(mid):
    record = fixture()
    def rename(obj):
        if isinstance(obj, dict):
            for key, value in obj.items():
                if key == 'model_id' and value == 'model-a':
                    obj[key] = mid
                else:
                    rename(value)
        elif isinstance(obj, list):
            for i, value in enumerate(obj):
                if value == 'model-a':
                    obj[i] = mid
                else:
                    rename(value)
    rename(record)
    detail = view(record)
    assert detail['actual_usage_complete'] is True
    assert any(s['model_id']==mid for s in detail['steps'])


@pytest.mark.parametrize('version', [None, '0.0', '1.0', 1])
def test_frontend_rejects_unknown_or_missing_view_version(version):
    frontend_check('context.detail.execution_view_version='+json.dumps(version)+';assert.throws(()=>run("safeView(detail)"));')


@pytest.mark.parametrize('mutation', [
    "detail.accounting.journal_receipts_verified=false",
    "detail.accounting.catalog_prices_verified=false",
    "detail.accounting.ledger_accounting_consistent=false",
    "detail.accounting.journal_receipts_verified='true'",
    "delete detail.accounting.catalog_prices_verified",
    "detail.actual_total_cost_usd=.2",
    "detail.accounting.ledger_total_cost_usd=.2",
    "detail.accounting.trace_task_cost_usd=.2",
    "detail.accounting.trace_overhead_cost_usd=.2",
    "detail.attempt_count=4",
    "detail.overhead_attempt_count=0",
    "detail.steps[0].actual_cost_usd=.03",
    "detail.steps[0].pricing.pricing.input_usd_per_1m=1",
    "detail.steps[0].cost_matches_catalog=false",
    "detail.steps[0].ledger_cost_usd=.03",
    "detail.steps[0].attempt_source='receipt_order'",
    "detail.steps[0].usage_source='unavailable'",
    "detail.steps[0].actual_input_tokens=null",
    "detail.steps.push({subtask_id:'T3',model_id:'model-a',attempt:null,execution_status:'not_executed'})",
])
def test_frontend_complete_actual_requires_flags_counts_prices_and_full_scope_sums(mutation):
    frontend_check('run('+json.dumps(mutation+';view=safeView(detail)')+');'
                   'assert.equal(run("view.actual_usage_complete"),false);assert.equal(run("view.actual_total_cost_usd"),null);')


@pytest.mark.parametrize('mutation', [
    "detail.steps[2].usage_source='unavailable';detail.steps[2].actual_input_tokens=null;detail.steps[2].actual_output_tokens=null;detail.steps[2].actual_cost_usd=null",
    "detail.steps[2].cost_matches_catalog=false",
    "detail.steps[2].attempt_source='trace_order'",
    "detail.accounting.journal_receipts_verified=false",
    "detail.accounting.ledger_accounting_consistent=false",
    "detail.accounting.ledger_overhead_cost_usd=.04",
    "detail.accounting.trace_overhead_cost_usd=.04",
    "detail.actual_overhead_cost_usd=.04",
])
def test_frontend_overhead_actual_needs_independent_verified_receipts(mutation):
    frontend_check('run('+json.dumps('detail.actual_usage_complete=false;'+mutation+';view=safeView(detail)')+');'
                   'assert.equal(run("view.actual_overhead_cost_usd"),null);')


def test_frontend_verified_overhead_can_survive_unknown_task_usage():
    frontend_check('run("detail.actual_usage_complete=false;detail.accounting.catalog_prices_verified=false;'
                   'detail.steps[0].usage_source=\'unavailable\';detail.steps[0].actual_cost_usd=null;'
                   'detail.actual_total_cost_usd=null;view=safeView(detail)");'
                   'assert.equal(run("view.actual_total_cost_usd"),null);assert.equal(run("view.actual_overhead_cost_usd"),.03);')


@pytest.mark.parametrize('value', UNSAFE_IDS)
def test_frontend_metadata_paths_and_credentials_never_enter_dom_or_download(value):
    frontend_check('context.detail.source.planner='+json.dumps(value)+';context.detail.source.predictor='+json.dumps(value)+';'
                   'run("view=safeView(detail);showResult(result,view)");'
                   'assert.equal(run("view.source.planner"),"unspecified");assert.equal(run("view.source.predictor"),"unspecified");'
                   'ids.download.handlers.click();assert(!text(ids.execution).includes(context.detail.source.planner));'
                   'assert(!exported.includes(context.detail.source.planner));')


def test_frontend_metadata_colons_and_model_slashes_are_field_specific():
    frontend_check('run("detail.source.predictor=\'dl:v1.0\';detail.steps[0].model_id=\'provider/model:7b\';'
                   'detail.steps[0].planned_model_id=\'provider/model:7b\';view=safeView(detail);showResult(result,view)");'
                   'assert.equal(run("view.source.predictor"),"dl:v1.0");assert.equal(run("view.steps[0].model_id"),"provider/model:7b");'
                   'ids.download.handlers.click();assert(exported.includes("dl:v1.0"));assert(exported.includes("provider/model:7b"));')


@pytest.mark.parametrize('case', ['provider', 'mock', 'unknown_task', 'unknown_overhead', 'inconsistent_total'])
def test_frontend_accepts_real_backend_projection_without_upgrading_unknown_actual(case):
    record = fixture('course_mock', 'mock') if case=='mock' else fixture()
    if case in ('unknown_task','unknown_overhead'):
        extra = case=='unknown_overhead'
        row = record['result']['overhead_trace' if extra else 'execution_trace'][-1]
        row.update(usage_source='unavailable', actual_input_tokens=None, actual_output_tokens=None, actual_cost_usd=None)
        [e for e in record['events'] if e['kind']==('overhead' if extra else 'execution')][-1].update(deepcopy(row))
        record['result']['actual_total_cost_usd'] = None
        if extra:
            record['result']['actual_overhead_cost_usd'] = None
        refresh(record)
    elif case=='inconsistent_total':
        record['result']['actual_total_cost_usd'] = 999
        refresh(record)
    detail = view(record)
    detail['request_id'] = 'real-fixture-id'
    frontend_check('context.detail='+json.dumps(detail)+';run("view=safeView(detail)");'
                   'assert.equal(run("view.actual_usage_complete"),'+json.dumps(detail['actual_usage_complete'])+');'
                   'assert.equal(run("view.actual_total_cost_usd"),'+json.dumps(detail['actual_total_cost_usd'])+');'
                   'assert.equal(run("view.actual_overhead_cost_usd"),'+json.dumps(detail['actual_overhead_cost_usd'])+');')
