"""Deterministic budget stress simulation; no real models or tokenizer claims."""
import argparse
from copy import deepcopy
from decimal import Decimal
from itertools import product
import json
from pathlib import Path
from syh.src.mocks import load, mock_service
from syh.src.reconcile import reconcile

SCENARIOS = tuple(product((2, 3, 4), (.5, 1, 2, 5, 10), (.0007, .0013, .003),
                          ('success', 'billed_retry', 'unknown_second_call')))


def reference(steps, factor, budget, mode):
    """Independent integer micro-USD arithmetic for the synthetic price table."""
    budget_micro = Decimal(str(budget)) * 1000000
    repeats = 2 if mode == 'billed_retry' else 1
    if steps * 140 * repeats > budget_micro:
        return [], 0, 'failed', 'NO_FEASIBLE_PLAN'
    attempts, spent = [], 0
    for index in range(steps):
        n_in = 100 if index == 0 else int(100 * factor)
        for retry in range(repeats):
            if spent + n_in + 200 + (steps-index-1)*300 > budget_micro:
                return attempts, spent, 'failed', 'BUDGET_EXCEEDED'
            attempts.append(f'T{index+1}')
            if mode == 'unknown_second_call' and len(attempts) == 2:
                return attempts, None, 'failed', 'USAGE_UNAVAILABLE'
            spent += n_in + 2 * int(20 * factor)
            if spent > budget_micro:
                return attempts, spent, 'failed', 'BUDGET_EXCEEDED'
            if mode == 'billed_retry' and len(attempts) == 1:
                continue
            break
    return attempts, spent, 'completed', None


def run_case(steps, factor, budget, mode):
    service, request = mock_service(), load('01_')
    request['request_id'] = f'stress-{steps}-{factor}-{budget}-{mode}'
    request['constraints'].update(budget_usd=budget, max_subtasks=4)
    request['generation']['max_output_tokens'] = 100
    model = deepcopy(service.models[0])
    model['pricing'] = dict(input_usd_per_1m=1, output_usd_per_1m=2)
    model['context_window_tokens'] = 20000
    service.models = [model]
    mid = model['model_id']
    plan = load('02_'); plan['request_id'] = request['request_id']
    template = deepcopy(plan['subtasks'][0]); plan['subtasks'] = []
    for i in range(steps):
        task = deepcopy(template)
        task.update(subtask_id=f'T{i+1}', depends_on=[f'T{i}'] if i else [],
                    input_refs=['original_prompt'] + ([f'T{i}.output'] if i else []))
        plan['subtasks'].append(task)
    ids = ['DIRECT'] + [t['subtask_id'] for t in plan['subtasks']]
    candidates = dict(schema_version='1.0', request_id=request['request_id'],
                      eligible_models={sid:[mid] for sid in ids}, rejected=[])
    predictions = dict(schema_version='1.0', request_id=request['request_id'], predictor_version='stress-synthetic',
                       predictions=[dict(subtask_id=sid, model_id=mid,
                         input_tokens_est=5000 if sid=='DIRECT' else 100,
                         output_tokens_est=2000 if sid=='DIRECT' else 20) for sid in ids])
    service.analyze = lambda r: deepcopy(plan)
    service.filter_candidates = lambda p: deepcopy(candidates)
    service.predict_tokens = lambda *args: deepcopy(predictions)
    service.policy.max_retries = 1 if mode == 'billed_retry' else 0
    service.build_messages = lambda task, context: [dict(role='user', content=task['subtask_id'])]
    service.count_input_tokens = lambda mid, messages: 100 if messages[0]['content']=='T1' else int(100*factor)
    calls = []
    def invoke(**kwargs):
        calls.append(kwargs['subtask_id'])
        row = dict(load('07_'), request_id=kwargs['request_id'], subtask_id=kwargs['subtask_id'], model_id=mid,
                   input_tokens=service.count_input_tokens(mid, kwargs['messages']), output_tokens=int(20*factor),
                   text='[SYNTHETIC RESPONSE]')
        if mode == 'billed_retry' and len(calls) == 1:
            row.update(status='failed', text=None, error=dict(code='MODEL_API_ERROR', message='Synthetic billed failure'))
        if mode == 'unknown_second_call' and len(calls) == 2:
            row.update(status='failed', text=None, input_tokens=None, output_tokens=None, usage_source='unavailable',
                       error=dict(code='MODEL_API_ERROR', message='Synthetic missing usage'))
        return row
    service.adapter.call_llm = invoke
    result = service.run(request)
    expected_calls, expected_micro, status, error = reference(steps, factor, budget, mode)
    if calls != expected_calls or result['status'] != status or result.get('error', {}).get('code') != error:
        raise AssertionError('Execution differs from independent budget reference')
    if expected_micro is None:
        if result['actual_total_cost_usd'] is not None: raise AssertionError('Unknown usage was counted as known')
    elif abs(Decimal(str(result['actual_total_cost_usd'])) * 1000000 - expected_micro) > Decimal('.000001'):
        raise AssertionError('Actual total differs from independently computed bill')
    if [r['subtask_id'] for r in result['execution_trace']] != calls:
        raise AssertionError('An attempted call was dropped from the trace')
    row = service.run_store.inspect(request['request_id'])
    accounting = reconcile(result, service.models, events=row['events'])
    call_count = len(calls)
    if service.run(request) != result or len(calls) != call_count:
        raise AssertionError('Cached request repeated a call')
    return dict(steps=steps, actual_factor=factor, budget_usd=budget, mode=mode,
                status=status, error=error, calls=calls, actual_cost_usd=result['actual_total_cost_usd'],
                output_cap_violation_injected=int(20*factor)>100,
                accounting=accounting, passed=True)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=Path('syh/logs/budget-stress.json'))
    args = parser.parse_args(argv)
    rows = []
    for spec in SCENARIOS:
        try:
            rows.append(run_case(*spec))
        except Exception as exc:
            rows.append(dict(scenario=list(spec), passed=False, error=f'{type(exc).__name__}: {exc}'))
    report = dict(synthetic_only=True, real_llm_calls=0, scenario_count=len(rows),
                  passed=all(r['passed'] for r in rows),
                  note='Actual factor scales output and later-step input; large values intentionally simulate provider cap violations. No real tokenizer or prediction-accuracy claim.',
                  cases=rows)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2), encoding='utf-8')
    print(json.dumps({k:v for k,v in report.items() if k!='cases'}, indent=2))
    for row in rows:
        if not row['passed']: print(row)
    return 0 if report['passed'] else 1


if __name__ == '__main__': raise SystemExit(main())
