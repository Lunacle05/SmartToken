"""Verify committed LY fixtures and YJR callbacks through the SYH RunService."""
import argparse
import json
from pathlib import Path

from syh.src.contracts import require
from syh.src.mocks import MockAdapter, load, mock_counter, mock_messages
from syh.src.optimizer.costs import CostPolicy
from syh.src.reconcile import reconcile
from syh.src.service import RunService
from yjr.src.model_catalog.catalog import Catalog
from yjr.src.model_catalog.real_catalog import RealCatalog


ROOT = Path(__file__).resolve().parents[1]
LY_FIXTURES = Path('syh/examples/ly-handoff-2026-11-08')


def run_case(case, catalog, policy):
    request, plan = [
        json.loads((ROOT / LY_FIXTURES / name).read_text(encoding='utf-8'))
        for name in ('RunRequest.json', 'TaskPlan.json')
    ]
    require(request['request_id'] == plan['request_id'], 'LY fixture IDs differ')
    request['request_id'] = plan['request_id'] = f"{request['request_id']}-{case}"

    # Vary only synthetic predictions: both plans compete with split enabled.
    output_estimates = {
        'direct': (32, 250),
        'split': (800, 32),
        'no_candidates': (800, 32),
    }
    direct_output, split_output = output_estimates[case]
    captured = {}

    def predict(p, candidates, generation):
        captured['candidates'] = candidates
        predictions = [
            dict(subtask_id=sid, model_id=mid, input_tokens_est=120,
                 output_tokens_est=direct_output if sid == 'DIRECT' else split_output)
            for sid, models in candidates['eligible_models'].items() for mid in models
        ]
        return dict(schema_version='1.0', request_id=p['request_id'],
                    predictor_version=f'syh-synthetic-upstream-{case}', predictions=predictions)

    expected_order = {'direct': ['DIRECT'], 'split': ['T1', 'T2', 'T3'], 'no_candidates': []}[case]
    receipt = load('07_')
    replies = [dict(receipt, text=f'Mock response {sid}') for sid in expected_order]
    adapter = MockAdapter(replies)
    service = RunService(analyze=lambda _: plan, filter_candidates=catalog.filter_candidates,
                         predict_tokens=predict, models=catalog.models, adapter=adapter,
                         build_messages=mock_messages, count_input_tokens=mock_counter,
                         is_feasible=catalog.is_feasible, policy=policy)
    result = service.run(request)
    decision = service.last_decision
    require(decision is not None, f'{case}: optimization did not finish: {result.get("error")}')
    candidates = captured['candidates']
    call_order = [call['subtask_id'] for call in adapter.calls]
    comparison = {row['plan_type']: row['estimated_total_cost_usd']
                  for row in decision['plan_comparison']}

    if case == 'no_candidates':
        require(all(not models for models in candidates['eligible_models'].values()), 'Expected empty pools')
        rejected = candidates['rejected']
        require(len(rejected) == len(candidates['eligible_models']) * len(catalog.models)
                and all(row['reason_code'] == 'UNAVAILABLE' for row in rejected), 'Missing availability evidence')
        require(decision['status'] == 'infeasible' and not decision['assignments']
                and result['status'] == 'failed' and result['error']['code'] == 'NO_FEASIBLE_PLAN'
                and not call_order and result['actual_total_cost_usd'] == 0,
                'Unavailable models must not execute')
    else:
        # Independent arithmetic for fixture model A (0.5 input / 2 output per million).
        expected_costs = {'direct': {'direct': .000124, 'split': .00168},
                          'split': {'direct': .00166, 'split': .000372}}
        require(comparison == expected_costs[case], f'{case}: wrong complete cost comparison')
        require(decision['status'] == 'feasible' and decision['selected_plan'] == case
                and result['status'] == 'completed' and result['selected_plan'] == case
                and call_order == expected_order, f'{case}: wrong decision or execution order')
        require(all(call['model_id'] == 'demo-model-a' for call in adapter.calls)
                and result['actual_total_cost_usd'] == (.000555 if case == 'direct' else .001665),
                f'{case}: wrong model assignment or simulated billing')
        if case == 'split':
            for parent, call in zip(call_order, adapter.calls[1:]):
                context = json.loads(call['messages'][0]['content'].rsplit('\n', 1)[1])
                require(context.get(f'{parent}.output') == f'Mock response {parent}',
                        f"{call['subtask_id']}: missing parent output")

    journal = service.run_store.inspect(request['request_id'])['events']
    accounting = reconcile(result, catalog.models, events=journal)
    require(accounting['recorded_attempts'] == len(call_order), 'Ledger attempt count differs')
    return dict(case=case, mock_call_order=call_order, candidate_matrix=candidates,
                optimization_decision=decision, run_result=result, reconciliation=accounting)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=Path('syh/logs/upstream-acceptance.json'))
    args = parser.parse_args(argv)
    mock = Catalog(load('03_'), allow_unknown_quality=True)
    real = RealCatalog()
    mock_policy = CostPolicy(allow_unknown_quality=True)
    cases = [run_case('direct', mock, mock_policy), run_case('split', mock, mock_policy),
             run_case('no_candidates', real, real.cost_policy())]
    report = dict(passed=True, real_llm_calls=0, ly_source=LY_FIXTURES.as_posix(),
                  prediction_source='synthetic', execution_source='mock', cases=cases)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False) + '\n',
                           encoding='utf-8')
    for case in cases:
        print(f"{case['case']}: PASS ({len(case['mock_call_order'])} Mock calls)")
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
