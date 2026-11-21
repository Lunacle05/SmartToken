"""Offline exact-solver benchmark; synthetic data and local CPU timings only.

Run from the repository root: python -m syh.benchmark --output PATH
The exhaustive reference intentionally does not use solver cost or feasibility
helpers. No upstream modules, API credentials, or model calls are required.
"""
import argparse
from decimal import Decimal
from itertools import product
import json
from pathlib import Path
import platform
import random
from time import perf_counter

from syh.src.optimizer.costs import CostPolicy, ExtraCall
from syh.src.optimizer.plan_selector import choose_execution_plan
from syh.src.optimizer.solver import assign_models


SEED = 20261023


def synthetic_case(model_count, includes_context, *, zero_prices=False):
    rng = random.Random(SEED + model_count)
    rid = f'synthetic-{model_count}-{includes_context}-{zero_prices}'
    request = dict(schema_version='1.0', request_id=rid,
        original_prompt='Synthetic optimizer benchmark; no real quality claim.',
        constraints=dict(budget_usd=.1, quality_priority='cost_first', max_subtasks=4, allow_split=True),
        generation=dict(temperature=0, max_output_tokens=400))
    def task(sid, dependencies):
        return dict(subtask_id=sid, instruction='Synthetic math step', dimensions=['math'],
                    depends_on=dependencies, input_refs=['original_prompt'] + [f'{d}.output' for d in dependencies],
                    output_type='text')
    plan = dict(schema_version='1.0', request_id=rid,
        direct_task=task('DIRECT', []),
        subtasks=[task('T1', []), task('T2', ['T1']), task('T3', ['T1', 'T2']), task('T4', ['T2', 'T3'])])
    catalog = [dict(model_id=f'synthetic-{i:03d}', provider='synthetic-only', callable=True,
        input_modalities=['text'], supports_tools=False,
        context_window_tokens=5000 if zero_prices else rng.randint(1500, 4000),
        pricing=dict(input_usd_per_1m=0 if zero_prices else rng.randint(1, 50)/10,
                     output_usd_per_1m=0 if zero_prices else rng.randint(1, 100)/10),
        quality_scores={'math': None}, quality_source=None, price_date='synthetic-only') for i in range(model_count)]
    tasks = [plan['direct_task']] + plan['subtasks']
    candidates = dict(schema_version='1.0', request_id=rid,
        eligible_models={t['subtask_id']: [m['model_id'] for m in reversed(catalog)] for t in tasks}, rejected=[])
    predictions = dict(schema_version='1.0', request_id=rid, predictor_version='synthetic-benchmark-v1',
        predictions=[dict(subtask_id=t['subtask_id'], model_id=m['model_id'],
            input_tokens_est=20 if zero_prices else rng.randint(800, 2000) if t['subtask_id'] == 'DIRECT' else rng.randint(50, 350),
            output_tokens_est=10 if zero_prices else rng.randint(400, 1200) if t['subtask_id'] == 'DIRECT' else rng.randint(30, 450))
            for t in tasks for m in catalog])
    policy = CostPolicy(planner=ExtraCall(catalog[0]['model_id'], 90, 40),
        merge=ExtraCall(catalog[1]['model_id'], 100, 70), max_retries=1,
        input_includes_context=includes_context, allow_unknown_quality=True)
    return request, plan, catalog, candidates, predictions, policy


def exhaustive_reference(request, plan, catalog, candidates, predictions, policy):
    """Independent small reference for this benchmark's synthetic quality domain."""
    models = {m['model_id']: m for m in catalog}
    rows = {(p['subtask_id'], p['model_id']): p for p in predictions['predictions']}
    budget = Decimal(str(request['constraints']['budget_usd']))
    cap = request['generation']['max_output_tokens']
    def cost(mid, n_in, n_out):
        price = models[mid]['pricing']
        return (Decimal(n_in)*Decimal(str(price['input_usd_per_1m'])) +
                Decimal(n_out)*Decimal(str(price['output_usd_per_1m']))) / Decimal(1000000)
    reference = {}
    for kind, tasks in [('direct', [plan['direct_task']]), ('split', plan['subtasks'])]:
        tasks = sorted(tasks, key=lambda t: t['subtask_id'])
        best, examined = None, 0
        extras = [x for x in (policy.planner, policy.merge if kind == 'split' else None) if x is not None]
        overhead_ok = all(models[x.model_id]['callable'] and 'text' in models[x.model_id]['input_modalities'] and
            x.input_tokens + x.output_tokens <= models[x.model_id]['context_window_tokens'] for x in extras)
        for selected in product(*(candidates['eligible_models'][t['subtask_id']] for t in tasks)):
            examined += 1
            if not overhead_ok:
                continue
            assignment = dict(zip((t['subtask_id'] for t in tasks), selected))
            valid, base, transfer = True, Decimal(0), Decimal(0)
            for task in tasks:
                sid = task['subtask_id']; mid = assignment[sid]
                model, row = models[mid], rows[sid, mid]
                if not model['callable'] or 'text' not in model['input_modalities']:
                    valid = False
                context = 0 if policy.input_includes_context else sum(rows[r[:-7], assignment[r[:-7]]]['output_tokens_est'] for r in task['input_refs'] if r.endswith('.output'))
                if row['input_tokens_est'] + context + max(row['output_tokens_est'], cap) > model['context_window_tokens']:
                    valid = False
                base += cost(mid, row['input_tokens_est'], row['output_tokens_est'])
                transfer += cost(mid, context, 0)
            if not valid:
                continue
            planner = cost(policy.planner.model_id, policy.planner.input_tokens, policy.planner.output_tokens) if policy.planner else Decimal(0)
            merge = cost(policy.merge.model_id, policy.merge.input_tokens, policy.merge.output_tokens) if kind == 'split' and policy.merge else Decimal(0)
            total = planner + (base + transfer + merge) * (1 + policy.max_retries)
            if total > budget:
                continue
            key = total, tuple(selected)
            if best is None or key < best['key']:
                best = dict(key=key, total=total, assignment=assignment)
        reference[kind] = dict(best=best, examined_allocations=examined)
    return reference


def check(condition, message):
    if not condition:
        raise AssertionError(message)


def benchmark_case(model_count, includes_context, *, zero_prices=False):
    request, plan, catalog, candidates, predictions, policy = synthetic_case(model_count, includes_context, zero_prices=zero_prices)
    diagnostics = {}
    start = perf_counter()
    allocations = assign_models(plan, candidates, predictions, request['constraints'], catalog,
        request=request, policy=policy, diagnostics=diagnostics)
    decision = choose_execution_plan(request, allocations)
    solver_seconds = perf_counter() - start
    row = dict(model_count=model_count, split_steps=4, input_includes_context=includes_context,
               zero_price_tie_case=zero_prices, solver_seconds=solver_seconds, diagnostics=diagnostics)
    if zero_prices:
        # Analytical optimum: all costs are zero, all windows fit. Minimum IDs
        # win each plan's tie, and Direct wins the final equal-cost comparison.
        minimum_id = min(m['model_id'] for m in catalog)
        for allocation in allocations:
            best = allocation['best']; kind = allocation['plan_type']
            check(best is not None and best['total'] == 0, f'{kind}: zero-cost optimum missing')
            check(set(best['assignment'].values()) == {minimum_id}, f'{kind}: unstable zero-price tie')
            step_count = 1 if kind == 'direct' else 4
            check(diagnostics[kind]['visited_nodes'] <= 1 + step_count*model_count, f'{kind}: equal-bound pruning regressed')
            check(diagnostics[kind]['complete_allocations'] == 1, f'{kind}: redundant equal-cost leaves')
        check(decision['selected_plan'] == 'direct', 'Direct must win equal total costs')
        row.update(reference='analytical_zero_price_tie', exhaustive_reference_run=False)
    else:
        start = perf_counter()
        reference = exhaustive_reference(request, plan, catalog, candidates, predictions, policy)
        reference_seconds = perf_counter() - start
        for allocation in allocations:
            kind = allocation['plan_type']; actual, expected = allocation['best'], reference[kind]['best']
            check((actual is None) == (expected is None), f'{kind}: feasibility differs')
            if expected is not None:
                check(actual['total'] == expected['total'], f'{kind}: exact total differs')
                check(actual['assignment'] == expected['assignment'], f'{kind}: assignment/tie differs')
        eligible = [(x['best']['total'], kind != 'direct', kind) for kind, x in reference.items() if x['best'] is not None]
        check(decision['status'] == ('feasible' if eligible else 'infeasible'), 'Final feasibility differs')
        if eligible:
            expected = min(eligible)
            check(decision['selected_plan'] == expected[2], 'Selected plan differs')
            check(decision['estimated_total_cost_usd'] == float(expected[0]), 'Final JSON cost differs')
        row.update(reference='independent_decimal_exhaustive', exhaustive_reference_run=True,
            reference_seconds=reference_seconds,
            reference_over_solver_time_ratio=reference_seconds/solver_seconds if solver_seconds else None,
            reference_allocations={kind: x['examined_allocations'] for kind, x in reference.items()})
    row.update(passed=True, decision=decision)
    return row


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=Path('syh/logs/benchmark.json'))
    args = parser.parse_args(argv)
    cases = []
    specifications = [(n, context, False) for n in (3, 5, 10) for context in (True, False)] + [(100, False, True)]
    for count, context, zero in specifications:
        try:
            cases.append(benchmark_case(count, context, zero_prices=zero))
        except Exception as exc:
            cases.append(dict(model_count=count, input_includes_context=context, zero_price_tie_case=zero,
                              passed=False, error=f'{type(exc).__name__}: {exc}'))
    report = dict(synthetic_only=True, local_cpu_timing_only=True, real_llm_calls=0,
        real_cost_or_quality_savings_claimed=False, seed=SEED, python=platform.python_version(),
        timing_note='Single local runs include validation; timings vary by machine and load, and do not measure LLM latency or financial savings.',
        passed=all(c['passed'] for c in cases), cases=cases)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2), encoding='utf-8')
    print(json.dumps(dict(passed=report['passed'], cases=len(cases), synthetic_only=True, output=str(args.output)), indent=2))
    for case in cases:
        if not case['passed']:
            print(case['error'])
    return 0 if report['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
