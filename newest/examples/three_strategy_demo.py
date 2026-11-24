#!/usr/bin/env python3
r"""Offline, synthetic SmartToken three-strategy demonstration.

IMPORTANT: all model labels, prices and quality scores below are INVENTED
TEST FIXTURES, not observations of any real provider. No model is called.
Use this to show that the SYH planner can produce different selections when
quality and price evidence is comparable. Run from the repository root:

    .\.venv\Scripts\python.exe examples\three_strategy_demo.py
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from syh.src.planning_allocator import build_planning_routes


def request(request_id: str, *, split: bool) -> dict:
    return {
        'schema_version': '1.0', 'request_id': request_id,
        'original_prompt': '离线合成测试：先分析推理，再核对事实并生成摘要',
        'constraints': {
            'budget_usd': 0.01, 'quality_priority': 'balanced',
            'max_subtasks': 4, 'allow_split': split,
        },
        'generation': {'max_output_tokens': 80, 'temperature': 0.2},
    }


def task(task_id: str, dims: list[str], deps: tuple[str, ...] = ()) -> dict:
    return {
        'subtask_id': task_id,
        'instruction': f'Synthetic task {task_id}',
        'dimensions': list(dims),
        'depends_on': list(deps),
        'input_refs': ['original_prompt'] + [f'{x}.output' for x in deps],
        'output_type': 'text', 'dimension_confidence': {},
    }


def model(label: str, reasoning: float, knowledge: float, price: float) -> dict:
    return {
        'model_id': label,
        'provider': 'SYNTHETIC_TEST_ONLY',
        'callable': False,
        'input_modalities': ['text'],
        'context_window_tokens': 8192,
        'supports_tools': True,
        'quality_evidence_verified': True,
        'minimum_quality': {'reasoning': 50, 'knowledge': 50},
        'quality_scores': {'reasoning': reasoning, 'knowledge': knowledge},
        'input_usd_per_1m': price,
        'output_usd_per_1m': price * 4,
        'quality_source': 'SYNTHETIC_FIXTURE_NOT_REAL_BENCHMARK',
        'price_date': 'SYNTHETIC',
    }


def calculate(case: str) -> dict:
    request_id = f'github-demo-{case}'
    split = case == 'structure_tradeoff'
    req = request(request_id, split=split)
    if split:
        direct = task('DIRECT', ['reasoning', 'knowledge'])
        subtasks = [task('T1', ['reasoning']), task('T2', ['knowledge'], ('T1',))]
        models = [
            model('synthetic-generalist', 70, 70, 0.2),
            model('synthetic-reasoning-specialist', 95, 55, 2.0),
            model('synthetic-knowledge-specialist', 55, 95, 2.0),
        ]
    else:
        direct = task('DIRECT', ['reasoning', 'knowledge'])
        subtasks = []
        models = [
            model('synthetic-economy', 60, 60, 0.2),
            model('synthetic-middle', 82, 82, 0.5),
            model('synthetic-premium', 96, 96, 2.0),
        ]
    plan = {
        'schema_version': '1.0', 'request_id': request_id,
        'direct_task': direct, 'subtasks': subtasks,
    }
    rows = [
        {'subtask_id': t['subtask_id'], 'model_id': 'qwen3-8b',
         'input_tokens_est': 100, 'output_tokens_est': 100}
        for t in [direct, *subtasks]
    ]
    baseline = {'schema_version': '1.0', 'request_id': request_id,
                'predictor_version': 'SYNTHETIC_TEST_PROXY', 'predictions': rows}
    return build_planning_routes(req, plan, baseline, models,
                                 baseline_model_id='qwen3-8b')


def summary(case: str) -> list[dict]:
    response = calculate(case)
    results = []
    for choice in response['recommendations']:
        route = choice['route']
        if route is None:
            raise AssertionError(f'Unexpected infeasible fixture: {choice["preference"]}')
        results.append({
            'strategy': choice['preference'],
            'structure': route['plan_type'],
            'models': [step['model_id'] for step in route['steps']],
            'estimated_cost_usd': route['estimated_total_cost_usd'],
            'evidence_basis': route['ranking_evidence']['quality_metric_basis'],
            'quality_score_synthetic': route['ranking_evidence']['quality_metric_value'],
            'not_real_model_execution': True,
        })
    return results


def verify_three_distinct(items: list[dict]) -> None:
    picked = {row['strategy']: row['models'][0] for row in items}
    expected = {
        'cost_first': 'synthetic-economy',
        'balanced': 'synthetic-middle',
        'quality_first': 'synthetic-premium',
    }
    if picked != expected:
        raise AssertionError(f'Three-way comparison changed: {picked!r}; expected {expected!r}')


def verify_structure_tradeoff(items: list[dict]) -> None:
    picked = {row['strategy']: row for row in items}
    if not (picked['cost_first']['structure'] == 'direct' and
            picked['balanced']['structure'] == 'direct' and
            picked['quality_first']['structure'] == 'split' and
            picked['quality_first']['models'] == [
                'synthetic-reasoning-specialist',
                'synthetic-knowledge-specialist',
            ]):
        raise AssertionError(f'Direct/Split fixture changed: {picked!r}')


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--case', choices=['three_distinct', 'structure_tradeoff', 'both'],
                        default='both')
    parser.add_argument('--json', action='store_true', help='Print machine-readable JSON')
    args = parser.parse_args()
    cases = (['three_distinct', 'structure_tradeoff'] if args.case == 'both'
             else [args.case])
    result = {case: summary(case) for case in cases}
    if 'three_distinct' in result:
        verify_three_distinct(result['three_distinct'])
    if 'structure_tradeoff' in result:
        verify_structure_tradeoff(result['structure_tradeoff'])
    if args.json:
        print(json.dumps({'kind': 'SYNTHETIC_DEMO_NOT_REAL_EVIDENCE', 'scenarios': result},
                         ensure_ascii=False, indent=2))
        return
    print('SmartToken — OFFLINE SYNTHETIC DEMO (not real model scores or API calls)')
    for case, rows in result.items():
        print(f'\n[{case}]')
        for row in rows:
            print(f"  {row['strategy']:<13} {row['structure']:<6} "
                  f"{', '.join(row['models'])}; cost=${row['estimated_cost_usd']:.8f}, "
                  f"synthetic score={row['quality_score_synthetic']}")
    print('\nPASS: all expected strategy choices reproduced without model execution.')


if __name__ == '__main__':
    main()
