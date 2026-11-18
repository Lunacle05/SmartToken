"""Explicit real-model acceptance. Uses the configured server and local SQLite."""
import argparse
from copy import deepcopy
import json
from pathlib import Path
import uuid

from syh.server import load_service
from syh.src.reconcile import reconcile
from syh.src.run_store import SQLiteRunStore
from syh.src.optimizer.solver import assign_models
from syh.src.optimizer.plan_selector import choose_execution_plan
from syh.src.workflow_runner.runner import execute_plan


PROMPTS = [
    'Write a Python function to check whether an integer is prime.',
    'Write a Python function to reverse a string.',
    'Write a Python function to compute factorial of a nonnegative integer.',
    'Write a Python function to find the maximum value in a list.',
    'Write a Python function to calculate the sum of a list of integers.',
    'Write a Python function to count vowels in a string.',
    'Write a Python function to remove duplicates from a list.',
    'Write a Python function to check whether a string is a palindrome.',
    'Write a Python function to generate the first n Fibonacci numbers.',
    'Write a Python function to sort a list of integers.',
]


def request(rid, prompt):
    return dict(schema_version='1.0', request_id=rid, original_prompt=prompt,
                constraints=dict(budget_usd=.05, quality_priority='cost_first', max_subtasks=4, allow_split=True),
                generation=dict(temperature=.2, max_output_tokens=512))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output-dir', type=Path, required=True)
    parser.add_argument('--prompts-file', type=Path, help='JSON list of development smoke prompts')
    args = parser.parse_args(argv)
    prompts = json.loads(args.prompts_file.read_text(encoding='utf-8')) if args.prompts_file else PROMPTS
    if not isinstance(prompts, list) or not prompts or any(not isinstance(p, str) or not p.strip() for p in prompts):
        parser.error('prompts must be a nonempty list of strings')
    args.output_dir.mkdir(parents=True, exist_ok=False)
    service = load_service()
    service.run_store = SQLiteRunStore(args.output_dir/'runs.sqlite3')
    original_analyze, original_predict = service.analyze, service.predict_tokens
    captured = {}

    def analyze(req):
        plan = original_analyze(req)
        captured['task_plan'] = deepcopy(plan)
        return plan

    def predict(plan, candidates, generation):
        result = original_predict(plan, candidates, generation)
        captured.update(candidate_matrix=deepcopy(candidates), prediction_matrix=deepcopy(result))
        return result

    service.analyze, service.predict_tokens = analyze, predict
    calls = []
    original_call = service.adapter.call_llm

    def call(**kwargs):
        counted = service.count_input_tokens(kwargs['model_id'], kwargs['messages'])
        result = original_call(**kwargs)
        calls.append(dict(request_id=kwargs['request_id'], subtask_id=kwargs['subtask_id'],
                          counted_input_tokens=counted, actual_input_tokens=result['input_tokens']))
        return result
    service.adapter.call_llm = call
    prefix = uuid.uuid4().hex[:10]
    records = []

    def save_case(name, req, result, scope):
        row = service.run_store.inspect(req['request_id'])
        accounting = reconcile(result, service.models, events=row['events'])
        payload = dict(request=req, scope=scope, **captured, result=result, journal=row['events'], accounting=accounting)
        (args.output_dir/(name+'.json')).write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding='utf-8')
        records.append(dict(case=name, status=result['status'], selected_plan=result.get('selected_plan'),
                            error=result.get('error'), accounting_consistent=accounting['accounting_consistent']))
        print(json.dumps(records[-1]), flush=True)

    for index, prompt in enumerate(prompts, 1):
        captured.clear()
        req = request(f'{prefix}-ml-{index}', prompt)
        before = len(calls)
        result = service.run(req)
        save_case(f'ml-{index:02d}', req, result, 'real ML/DL optimizer and execution')
        if service.run(req) != result or len(calls) - before != len(result['execution_trace']):
            raise RuntimeError('Repeated request replayed a provider call')

    # Exercise Split with an explicitly reviewed acceptance plan. A free local
    # model ties at zero USD, so the normal optimizer correctly prefers Direct.
    for index in (1, 2):
        captured.clear()
        prompt = ('Calculate growth from 100 to 120, then explain the result.' if index == 1 else
                  'Calculate the final amount starting at 100 with ten percent growth for two periods, then explain it.')
        calculation = ('Calculate the percentage growth from 100 to 120. Return only the percentage.' if index == 1 else
                       'Calculate the final amount starting at 100 with ten percent compound growth for two periods. Return only the amount.')
        req = request(f'{prefix}-split-{index}', prompt)
        tasks = [
            dict(subtask_id='T1', instruction=calculation,
                 dimensions=['math'], depends_on=[], input_refs=['original_prompt'], output_type='text'),
            dict(subtask_id='T2', instruction='Explain the numerical result from T1 in one short sentence.',
                 dimensions=['reasoning'], depends_on=['T1'], input_refs=['original_prompt','T1.output'], output_type='text'),
        ]
        direct = dict(subtask_id='DIRECT', instruction=req['original_prompt'], dimensions=['math','reasoning'],
                      depends_on=[], input_refs=['original_prompt'], output_type='text')
        plan = dict(schema_version='1.0', request_id=req['request_id'], direct_task=direct, subtasks=tasks)
        candidates = service.filter_candidates(plan)
        predictions = service.predict_tokens(plan, candidates, req['generation'])
        allocations = assign_models(plan, candidates, predictions, req['constraints'], service.models,
                                    request=req, policy=service.policy, is_feasible=service.is_feasible)
        natural = choose_execution_plan(req, allocations)
        decision = choose_execution_plan(req, [a for a in allocations if a['plan_type'] == 'split'])
        service.run_store.claim(req)
        def audit(event):
            service.run_store.append(req['request_id'], event)
        audit(dict(request_id=req['request_id'], kind='catalog_snapshot', models=service.models))
        audit(dict(kind='decision', **decision))
        result = execute_plan(req, decision, task_plan=plan, models=service.models, adapter=service.adapter,
                              build_messages=service.build_messages, count_input_tokens=service.count_input_tokens,
                              policy=service.policy, audit=audit, predictions=predictions)
        audit(dict(kind='result', **result))
        service.run_store.finish(req['request_id'], result)
        captured.update(task_plan=plan, natural_optimization_decision=natural,
                        acceptance_decision=decision, candidate_matrix=candidates, prediction_matrix=predictions)
        save_case(f'split-{index}', req, result, 'reviewed plan; Split Runner validation selected explicitly by harness')

    summary = dict(records=records, completed=sum(r['status']=='completed' for r in records),
                   total=len(records), input_count_matches=(
                       all(c['counted_input_tokens']==c['actual_input_tokens'] for c in calls) if calls else None),
                   provider_calls=len(calls), token_counts=calls,
                   unknown_quality_enabled=service.policy.allow_unknown_quality,
                   billing_scope='local Ollama token API charge only; GPU rent excluded',
                   models=service.models, model_count=len(service.models))
    (args.output_dir/'summary.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({k:v for k,v in summary.items() if k not in ('token_counts','records','models')}))
    return 0 if summary['completed']==summary['total'] and summary['input_count_matches'] else 2


if __name__ == '__main__':
    raise SystemExit(main())
