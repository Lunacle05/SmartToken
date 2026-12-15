"""Offline, non-executing task-to-model allocation for SmartToken.

LY produces V1 TaskPlan, YJR screens capability/benchmarked quality, LLC
supplies a Qwen-anchored token proxy, and SYH optimizes price/budget. The
model API/callability bit is deliberately NOT part of planning eligibility.
No response is generated, no provider is contacted, and unknown quality is
never silently scored as if verified. All prices are dated catalog estimates.
"""
from __future__ import annotations

from decimal import Decimal
from itertools import product
from copy import deepcopy

from optimization.src.contracts import ContractError, topological, validate_request
from optimization.src.optimizer.dimension_policy import quality_dimensions
from model_evaluation.src.model_catalog.planning_catalog import assess_planning_candidate, top_planning_candidates
from model_evaluation.src.model_catalog.coverage_audit import audit_coverage


PREFERENCES = ('cost_first', 'balanced', 'quality_first')


def _rates(model, *, prompt_tokens):
    """Use reviewed prompt-length tier when provided; otherwise catalog price.

    Tier rates are original provider USD rates, not converted scores or token
    estimates. Ignore cache and off-peak discounts unless separately modeled.
    """
    for tier in model.get('price_tiers') or ():
        if not isinstance(tier, dict):
            continue
        maximum=tier.get('prompt_tokens_max')
        minimum=tier.get('prompt_tokens_min_exclusive')
        if maximum is not None and prompt_tokens > maximum:
            continue
        if minimum is not None and prompt_tokens <= minimum:
            continue
        return (tier['input'], tier['output'])
    return (model['input_usd_per_1m'], model['output_usd_per_1m'])


def _usd(input_tokens, output_tokens, model, *, prompt_tokens=None):
    prompt = input_tokens if prompt_tokens is None else prompt_tokens
    inp_rate, out_rate = _rates(model, prompt_tokens=prompt)
    return (Decimal(input_tokens)*Decimal(str(inp_rate)) +
            Decimal(output_tokens)*Decimal(str(out_rate))) / Decimal(1_000_000)


def _token_basis(plan, predictions, model_id):
    expected = {t['subtask_id'] for t in [plan['direct_task'], *plan['subtasks']]}
    if predictions.get('request_id') != plan['request_id']:
        raise ContractError('LLC baseline request_id mismatch', 'PREDICTION_IDENTITY_MISMATCH')
    rows = {}
    for p in predictions.get('predictions', []):
        if p.get('model_id') != model_id:
            continue
        sid = p.get('subtask_id')
        a, b = p.get('input_tokens_est'), p.get('output_tokens_est')
        if sid in rows or type(a) is not int or a < 0 or type(b) is not int or b < 0:
            raise ContractError('Invalid LLC baseline token row', 'PREDICTION_INVALID')
        rows[sid] = (a, b)
    if set(rows) != expected:
        raise ContractError('LLC baseline missing DIRECT or split tasks', 'PREDICTION_COVERAGE_MISSING')
    return rows


def _plan_type_options(plan, request):
    yield 'direct', [plan['direct_task']]
    tasks = plan.get('subtasks') or []
    limit = request['constraints']['max_subtasks']
    if request['constraints']['allow_split'] and len(tasks) >= 2 and (limit is None or len(tasks) <= limit):
        yield 'split', topological(tasks)


def _topology_absence_reason(plan, request):
    """Explain when LY's Split plan cannot enter SYH optimization."""
    count = len(plan.get('subtasks') or [])
    if not request['constraints']['allow_split']:
        return ('SPLIT_DISABLED', '未开启允许拆分，因此本次没有比较 Split。')
    if count < 2:
        return ('SPLIT_NOT_GENERATED', 'LY 本次没有提供至少两个子任务，Split 未进入候选。')
    if request['constraints']['max_subtasks'] is not None and count > request['constraints']['max_subtasks']:
        return ('SPLIT_SUBTASK_LIMIT', 'LY 子任务数超过本次设置的拆分上限。')
    return None


def _step_options(task, token_basis, models, generation_cap):
    sid = task['subtask_id']
    base_input, output = token_basis[sid]
    transfer = sum(token_basis[parent][1] for parent in task.get('depends_on', []))
    full_input = base_input + transfer
    options, excluded, audit = [], [], []
    for model in models:
        assessment = assess_planning_candidate(task, model, full_input, output, generation_cap)
        cost = _usd(full_input, output, model)
        effective_in, effective_out = _rates(model, prompt_tokens=full_input)
        audit.append({
            'model_id': model['model_id'],
            'planning_status': assessment['status'],
            'reason_code': assessment['reason'],
            'required_dimensions': assessment['required_dimensions'],
            'all_task_dimensions': list(task.get('dimensions') or []),
            'missing_quality_dimensions': assessment['missing_dimensions'],
            'below_threshold_dimensions': assessment['below_threshold_dimensions'],
            'known_comparable_historical_scores': assessment['known_quality_scores'],
            'official_raw_evidence_by_dimension': assessment['official_raw_evidence_by_dimension'],
            'official_raw_benchmark_coverage': assessment['official_raw_benchmark_coverage'],
            'epoch_source_native_evidence_by_dimension': assessment['epoch_source_native_evidence_by_dimension'],
            'epoch_evaluated_label': assessment['epoch_evaluated_label'],
            'epoch_evidence_source_url': assessment['epoch_evidence_source_url'],
            'epoch_match_status': assessment['epoch_match_status'],
            'epoch_native_metrics_not_quality_certification': True,
            'independent_benchmark_scores': assessment['independent_benchmark_scores'],
            'independent_benchmark_missing': assessment['independent_benchmark_missing'],
            'independent_benchmark_complete': assessment['independent_benchmark_complete'],
            'independent_benchmark_mean': assessment['independent_benchmark_mean'],
            'independent_observed_dimensions': assessment['independent_observed_dimensions'],
            'independent_observed_count': assessment['independent_observed_count'],
            'independent_total_dimensions': assessment['independent_total_dimensions'],
            'independent_partial_mean_observed_only': assessment['independent_partial_mean_observed_only'],
            'independent_benchmark_protocol': assessment['independent_benchmark_protocol'],
            'independent_evaluated_label': assessment['independent_evaluated_label'],
            'independent_benchmark_source_url': assessment['independent_benchmark_source_url'],
            'independent_benchmark_not_quality_guarantee': True,
            'estimated_cost_usd': float(cost),
            'input_tokens_est': full_input, 'output_tokens_est': output,
            'input_usd_per_1m': effective_in,
            'output_usd_per_1m': effective_out,
            'price_tier_applied': bool(model.get('price_tiers')),
            'price_date': model.get('price_date'),
            'model_lifecycle': model.get('official_lifecycle'),
            'token_basis': 'llc_qwen_reference_proxy',
            'uncalibrated_official_metrics_used_for_ranking': False,
        })
        if assessment['status'] == 'excluded':
            excluded.append({'subtask_id': sid, 'model_id': model['model_id'],
                             'reason_code': assessment['reason']})
            continue
        options.append({'model': model, 'assessment': assessment, 'cost': cost,
                        'input': full_input, 'output': output,
                        'transfer': transfer})
    return options, excluded, audit


def _route_quality_metric(choices):
    """One *consistent* quality scale per complete allocation, never mixed.

    Prefer verified YJR historical lower-80 scores when every task is
    qualified. Otherwise use same-protocol independent observations ONLY
    when every task has complete task-relevant benchmark dimensions.
    Partial evidence stays visible but is not extrapolated to missing tasks.
    Neither score predicts the correctness of the final composed answer.
    """
    historic = [c['assessment'].get('quality_score') for c in choices]
    if all(type(v) in (int, float) for v in historic):
        return ('verified_yjr_historical_lower80', Decimal(str(min(historic))))
    rows = [c['assessment'] for c in choices]
    planning_protocols = {r.get('planning_score_protocol') for r in rows}
    if (len(planning_protocols) == 1 and None not in planning_protocols
            and all(r.get('planning_score_complete') for r in rows)):
        return ('estimated_planning_proxy', Decimal(str(min(r['planning_score_mean'] for r in rows))))
    history_protocols = {r.get('historical_observation_protocol') for r in rows}
    history_scores = [r.get('historical_observation_mean') for r in rows]
    if (len(history_protocols) == 1 and None not in history_protocols
            and all(r.get('historical_observation_complete') is True for r in rows)
            and all(type(v) in (int, float) for v in history_scores)):
        return ('historical_common_train_observational', Decimal(str(min(history_scores))))
    protocols = {r.get('independent_benchmark_protocol') for r in rows}
    scores = [r.get('independent_benchmark_mean') for r in rows]
    if (len(protocols) == 1 and None not in protocols
            and all(r.get('independent_benchmark_complete') is True for r in rows)
            and all(type(v) in (int, float) for v in scores)):
        return ('independent_same_protocol_observational', Decimal(str(min(scores))))
    return ('unavailable', None)


def _rating_details(choices, total_cost):
    """Auditable separation between full scores and research-only partial data.

    Missing values are NEVER imputed as zero, or as another model's score.
    Different benchmark protocols are NEVER mixed. Incomplete observations
    cannot certify task quality or compare different Direct/Split task sets.
    """
    n = len(choices)
    if not n:
        raise ValueError('Cannot rank an empty planning route')
    historical = sum(c['assessment'].get('quality_score') is not None for c in choices)
    independent = sum(c['assessment'].get('independent_benchmark_complete') is True for c in choices)
    evidence_basis, metric = _route_quality_metric(choices)
    ratio = metric / total_cost if metric is not None and total_cost else (
        Decimal('Infinity') if metric is not None and total_cost == 0 else None)

    observations = []
    partial_protocols = set()
    total_labels = 0
    for c in choices:
        assessment = c['assessment']
        dims = tuple(sorted(set(assessment.get('independent_observed_dimensions') or ())))
        scores = assessment.get('independent_benchmark_scores') or {}
        # Provider-native or other independent metrics never enter this scale.
        protocol = assessment.get('independent_benchmark_protocol')
        total_labels += int(assessment.get('independent_total_dimensions') or 0)
        if scores and protocol:
            partial_protocols.add(protocol)
            observations.append((len(dims), Decimal(str(sum(scores.values())/len(scores)))))
        else:
            observations.append((0, None))
    observed = sum(count for count, _ in observations)
    measured_tasks = sum(count > 0 for count, _ in observations)
    coverage = Decimal(observed) / Decimal(total_labels) if total_labels else Decimal(0)
    single_protocol = (len(partial_protocols) == 1)
    # A partial observed mean is only rankable if EACH task has at least one
    # same-protocol observation. No numeric proxy for completely missing tasks.
    observed_bottleneck = (min(value for _, value in observations if value is not None)
                           if single_protocol and measured_tasks else None)
    partial_bottleneck = observed_bottleneck if measured_tasks == n else None
    # Signature describes the OBSERVED dimensions for each fixed task, without
    # referring to model IDs. It may only be compared within one topology.
    dimension_signature = tuple(tuple(sorted(c['assessment'].get('independent_benchmark_scores') or ()))
                                for c in choices)
    return {
        'historical_quality_task_count': historical,
        'independent_complete_task_count': independent,
        'total_task_count': n,
        'missing_historical_quality_share': Decimal(n-historical)/n,
        'independent_complete_share': Decimal(independent)/n,
        'quality_metric_basis': evidence_basis,
        'planning_score_estimated_dimension_count': sum(len(c['assessment'].get('planning_score_estimated_dimensions') or []) for c in choices),
        'quality_metric_protocol': (choices[0]['assessment'].get('planning_score_protocol')
            if evidence_basis == 'estimated_planning_proxy' else
            choices[0]['assessment'].get('historical_observation_protocol')
            if evidence_basis == 'historical_common_train_observational' else
            choices[0]['assessment'].get('independent_benchmark_protocol')
            if evidence_basis == 'independent_same_protocol_observational' else evidence_basis),
        'quality_metric_value': metric,
        'research_quality_per_usd': ratio,
        'research_partial_measured_task_count': measured_tasks,
        'research_partial_observed_dimension_count': observed,
        'research_partial_total_dimension_count': total_labels,
        'research_partial_coverage_share': coverage,
        'research_partial_min_observed_mean': partial_bottleneck,
        'research_partial_observed_only_bottleneck': observed_bottleneck,
        'research_partial_dimension_signature': dimension_signature,
        'research_partial_protocol': next(iter(partial_protocols)) if single_protocol else None,
        'estimated_total_cost_usd': total_cost,
    }


def _score_tier(details):
    basis = details['quality_metric_basis']
    if basis == 'verified_yjr_historical_lower80':
        return 0
    if basis in ('independent_same_protocol_observational','historical_common_train_observational','estimated_planning_proxy'):
        return 1
    if details['research_partial_min_observed_mean'] is not None:
        return 2
    if details['research_partial_measured_task_count']:
        return 3
    return 4


def _allocation_key(choices):
    return tuple(c['model']['model_id'] for c in choices)


def _balanced_knee(items, *, quality, cost, identity):
    """Scale-local minimax regret: seek the cost/quality Pareto knee.

    Only call with ALL candidates having complete quality values on ONE
    protocol/scale. No universal 0..100 cross-benchmark transformation and no
    arbitrary per-dollar ratio (which strongly rewards almost-zero prices).
    If only two extremes exist, equal max regret ties go to lower cost.
    """
    qs = [quality(item) for item in items]
    cs = [cost(item) for item in items]
    qmin, qmax = min(qs), max(qs)
    cmin, cmax = min(cs), max(cs)
    def key(item):
        q, c = quality(item), cost(item)
        quality_regret = ((qmax-q)/(qmax-qmin)) if qmax != qmin else Decimal(0)
        cost_regret = ((c-cmin)/(cmax-cmin)) if cmax != cmin else Decimal(0)
        return (max(quality_regret, cost_regret), quality_regret+cost_regret,
                c, identity(item))
    return min(items, key=key)


def _select_best_assignment(configurations, priority):
    """Choose models WITHIN one fixed LY task topology.

    Cost: least USD among capability-feasible allocations.
    Balance: choose a normalized cost/quality Pareto knee ONLY when all
    compared allocations share one complete quality scale; else use cost.
    Quality: prefer complete measured scores. If none, use same-protocol
    partial observations only when the OBSERVED dimension signature is the
    same; different observed dimension sets are not numerically compared.
    """
    records = [(cost, group, _rating_details(group, cost)) for cost, group in configurations]
    if priority == 'cost_first':
        cost, group, _ = min(records, key=lambda r: (r[0], _allocation_key(r[1])))
        return cost, group
    if priority == 'balanced':
        bases = {r[2]['quality_metric_basis'] for r in records}
        if len(bases) == 1 and 'unavailable' not in bases:
            cost, group, _ = _balanced_knee(
                records, quality=lambda r: r[2]['quality_metric_value'],
                cost=lambda r: r[0], identity=lambda r: _allocation_key(r[1]))
        else:
            cost, group, _ = min(records, key=lambda r: (r[0], _allocation_key(r[1])))
        return cost, group
    if priority != 'quality_first':
        raise ValueError('Unknown route preference: '+str(priority))
    tier = min(_score_tier(r[2]) for r in records)
    eligible = [r for r in records if _score_tier(r[2]) == tier]
    if tier in (0, 1):
        cost, group, _ = min(eligible, key=lambda r: (
            -r[2]['quality_metric_value'], r[0], _allocation_key(r[1])))
        return cost, group
    if tier in (2, 3):
        coverage = max(r[2]['research_partial_coverage_share'] for r in eligible)
        eligible = [r for r in eligible if r[2]['research_partial_coverage_share'] == coverage]
        # Scores for math-only and reasoning-only observations cannot be
        # compared. Rank only within identical observed-dimension signatures.
        groups = {}
        for r in eligible:
            key = (r[2]['research_partial_protocol'],
                   r[2]['research_partial_dimension_signature'])
            groups.setdefault(key, []).append(r)
        representatives = [min(items, key=lambda r: (
            -(r[2]['research_partial_observed_only_bottleneck']
              if r[2]['research_partial_observed_only_bottleneck'] is not None
              else Decimal(-1)), r[0], _allocation_key(r[1])))
                           for items in groups.values()]
        cost, group, _ = min(representatives, key=lambda r: (r[0], _allocation_key(r[1])))
        return cost, group
    # With no independent observations anywhere, no score can be compared.
    cost, group, _ = min(eligible, key=lambda r: (r[0], _allocation_key(r[1])))
    return cost, group


def _select_best_topology(best_by_topology, priority):
    """Compare Direct vs Split without equating their different task rubrics.

    Complete same-scale observational metrics are still *research proxies*,
    not validation of the final integrated answer. When coverage is partial,
    structure ranking uses cost; each topology's per-task model assignment has
    already been optimized independently according to the preference.
    """
    entries = list(best_by_topology.items())
    if len(entries) < 2:
        return entries[0] if entries else (None, None)
    if priority != 'cost_first':
        bases = {(entry[1][5]['quality_metric_basis'],entry[1][5].get('quality_metric_protocol')) for entry in entries}
        if len(bases) == 1 and not any(b[0] == 'unavailable' for b in bases):
            if priority == 'quality_first':
                return min(entries, key=lambda item: (
                    -item[1][5]['quality_metric_value'], item[1][3],
                    0 if item[0] == 'direct' else 1))
            if priority == 'balanced':
                return _balanced_knee(entries,
                    quality=lambda item: item[1][5]['quality_metric_value'],
                    cost=lambda item: item[1][3],
                    identity=lambda item: (0 if item[0] == 'direct' else 1,))
    if priority == 'quality_first':
        # With unmatched/incomplete score scales, prioritize *how much can
        # be checked*, NOT an invented numerical quality difference. These
        # are evidence-confidence tiers, explicitly not answer-quality tiers.
        return min(entries, key=lambda item: (
            _score_tier(item[1][5]),
            -item[1][5]['research_partial_coverage_share'], item[1][3],
            0 if item[0] == 'direct' else 1))
    return min(entries, key=lambda item: (item[1][3], 0 if item[0] == 'direct' else 1))


def _rating(choices, total_cost, priority):
    """Retain a stable diagnostic rank; NOT a cross-topology quality claim."""
    details = _rating_details(choices, total_cost)
    metric = details['quality_metric_value']
    value = details['research_quality_per_usd']
    ids = _allocation_key(choices)
    if priority == 'cost_first':
        return (total_cost, _score_tier(details), ids)
    if priority == 'balanced':
        return (_score_tier(details), -(value if value is not None else Decimal(-1)), total_cost, ids)
    if priority == 'quality_first':
        return (_score_tier(details), -(metric if metric is not None else Decimal(-1)), total_cost, ids)
    raise ValueError('Unknown route preference: '+str(priority))


def _comparison_explanation(priority, winner, other, winner_detail=None, other_detail=None):
    if other is None:
        return '另一种结构不可行或未由 LY 生成；请查看对应结构的具体原因。'
    if priority == 'cost_first':
        return ('两种结构按当前策略独立计算；当前策略以满足能力、上下文和预算约束后'
                '的完整预计费用最低为目标。未知质量依旧是待核验，不代表已通过质量认证。')
    if winner_detail and other_detail:
        both_comparable = (winner_detail['quality_metric_basis'] != 'unavailable'
                           and winner_detail['quality_metric_basis'] == other_detail['quality_metric_basis'])
        if both_comparable:
            if priority == 'quality_first':
                return ('两种结构都有同一尺度的完整质量代理指标；当前策略优先比较该研究性指标，'
                        '费用用于同分决胜。这不代表最终答案质量已经实测。')
            return ('两种结构都有同一尺度的完整质量代理指标；当前策略比较研究性质量/费用比。'
                    '这不是实际答案的正确率，也不是实测节省。')
    if priority == 'quality_first':
        return ('当前策略优先完整同口径质量证据；若结构间缺少同尺度可比数值，'
                '只比较证据级别与已测维度覆盖，再用完整预计费用破同分。'
                '相同已测维度的局部独立分项只参与固定结构内的模型研究性选择。'
                '证据覆盖更高不代表最终答案质量更高。')
    return ('当前策略仅在完整同尺度质量数据可比较时使用质量/费用指标；'
            '本次结构间质量证据不足，因此由完整预计费用决胜，'
            '不代表 Direct 和 Split 的答案质量相同。')


def _rating_details_public(details):
    """JSON-safe provenance for the interface and exported report."""
    ratio = details['research_quality_per_usd']
    observed = details['research_partial_min_observed_mean']
    return {
        'historical_quality_task_count': details['historical_quality_task_count'],
        'independent_complete_task_count': details['independent_complete_task_count'],
        'total_task_count': details['total_task_count'],
        'missing_historical_quality_share': float(details['missing_historical_quality_share']),
        'independent_complete_share': float(details['independent_complete_share']),
        'quality_metric_basis': details['quality_metric_basis'],
        'quality_metric_protocol': details.get('quality_metric_protocol'),
        'planning_score_is_heuristic': details['quality_metric_basis'] == 'estimated_planning_proxy',
        'planning_score_estimated_dimension_count': details.get('planning_score_estimated_dimension_count',0),
        'quality_metric_value': (float(details['quality_metric_value'])
                                 if details['quality_metric_value'] is not None else None),
        'research_quality_per_usd': (float(ratio) if ratio is not None and ratio.is_finite() else None),
        'partial_same_protocol_observed_dimensions': details['research_partial_observed_dimension_count'],
        'partial_total_required_dimensions': details['research_partial_total_dimension_count'],
        'partial_same_protocol_coverage_share': float(details['research_partial_coverage_share']),
        'partial_observed_research_bottleneck': float(observed) if observed is not None else None,
        'partial_observed_only_task_bottleneck': (float(details['research_partial_observed_only_bottleneck'])
                                                    if details['research_partial_observed_only_bottleneck'] is not None else None),
        'partial_research_protocol': details['research_partial_protocol'],
        'partial_research_observations_not_verified_quality': True,
        'partial_evidence_not_comparable_between_topologies': True,
        'quality_score_is_final_answer_accuracy': False,
        'unknown_quality_assumed_zero': False,
    }


def _make_route(plan_type, tasks, choices, total_cost, priority):
    steps = []
    for task, choice in zip(tasks, choices):
        model, evidence = choice['model'], choice['assessment']
        quality_evidence = [
            {'dimension': dim, 'score': evidence['known_quality_scores'].get(dim),
             'minimum': model.get('minimum_quality', {}).get(dim),
             'source': model.get('quality_source'),
             'configured_evidence_complete': dim in evidence['known_quality_scores'],
             'used_for_routing': dim in evidence['required_dimensions'],
             'official_raw_evidence': evidence['official_raw_evidence_by_dimension'].get(dim, {
                 'status': 'no_provider_evidence_loaded', 'benchmarks': []}),
             'official_raw_metrics_not_normalized': True}
            for dim in task.get('dimensions') or ()
        ]
        steps.append({
            'subtask_id': task['subtask_id'], 'model_id': model['model_id'],
            'provider': model['provider'], 'function': task['instruction'],
            'dimensions': list(task.get('dimensions') or []),
            'depends_on': list(task.get('depends_on') or []),
            'input_refs': list(task.get('input_refs') or []),
            'input_tokens_est': choice['input'], 'output_tokens_est': choice['output'],
            'base_input_tokens_est': choice['input'] - choice['transfer'],
            'context_transfer_tokens_est': choice['transfer'],
            'estimated_step_cost_usd': float(choice['cost']),
            'base_task_cost_est_usd': float(choice['cost']),
            'context_cost_est_usd': float(_usd(choice['transfer'], 0, model, prompt_tokens=choice['input'])),
            'effective_input_usd_per_1m': _rates(model, prompt_tokens=choice['input'])[0],
            'effective_output_usd_per_1m': _rates(model, prompt_tokens=choice['input'])[1],
            'token_basis': choice.get('token_basis','llc_qwen_reference_proxy'),
            'pricing_basis': model.get('price_basis', 'historical_configured_rate'),
            'price_date': model.get('price_date'),
            'planning_quality_status': evidence['status'],
            'missing_quality_dimensions': evidence['missing_dimensions'],
            'quality_evidence': quality_evidence,
            'epoch_source_native_evidence_by_dimension': evidence['epoch_source_native_evidence_by_dimension'],
            'epoch_evidence_source_url': evidence['epoch_evidence_source_url'],
            'independent_benchmark_scores': evidence['independent_benchmark_scores'],
            'independent_benchmark_complete': evidence['independent_benchmark_complete'],
            'independent_benchmark_mean': evidence['independent_benchmark_mean'],
            'independent_observed_dimensions': evidence['independent_observed_dimensions'],
            'independent_partial_mean_observed_only': evidence['independent_partial_mean_observed_only'],
            'independent_benchmark_protocol': evidence['independent_benchmark_protocol'],
            'historical_quality_observations': deepcopy(model.get('historical_quality_observations') or []),
            'historical_observation_scores': evidence.get('historical_observation_scores') or {},
            'historical_observation_protocol': evidence.get('historical_observation_protocol'),
            'planning_scores': deepcopy(evidence.get('planning_scores') or {}),
            'planning_score_complete': evidence.get('planning_score_complete',False),
            'planning_score_protocol': evidence.get('planning_score_protocol'),
            'planning_score_estimated_dimensions': list(evidence.get('planning_score_estimated_dimensions') or []),
            'planning_score_is_heuristic': evidence.get('planning_score_is_heuristic',False),
            'context_capacity_basis': model.get('context_capacity_basis'),
            'context_capacity_verified': evidence.get('context_capacity_verified'),
            'observed_context_tokens': model.get('observed_context_tokens'),
        })
    scoped = [c['assessment']['quality_score'] for c in choices]
    comparable = all(score is not None for score in scoped)
    fully_verified = comparable and all(c['assessment']['status'] == 'qualified' for c in choices)
    planning_complete = all(c['assessment'].get('planning_score_complete') for c in choices)
    planning_quality = min(c['assessment']['planning_score_mean'] for c in choices) if planning_complete else None
    mixed = any(c['assessment']['status'] == 'provisional' for c in choices)
    status = 'verified' if fully_verified else ('provisional' if mixed else 'unscored')
    return {'rank': 1, 'label': {'cost_first':'省钱方案', 'balanced':'均衡方案', 'quality_first':'质量方案'}[priority],
            'plan_type': plan_type, 'steps': steps, 'auxiliary_calls': [],
            'estimated_total_cost_usd': float(total_cost),
            'total_input_tokens_est': sum(c['input'] for c in choices),
            'total_output_tokens_est': sum(c['output'] for c in choices),
            'total_context_transfer_tokens_est': sum(c['transfer'] for c in choices),
            'overhead_cost_est_usd': 0.0,
            'estimated_quality': min(scoped)/100.0 if comparable else planning_quality,
            'quality_definition': 'verified_yjr_historical_lower80' if comparable else 'estimated_planning_proxy' if planning_complete else None,
            'quality_evidence_status': 'configured' if fully_verified else 'estimated' if planning_complete else 'incomplete',
            'planning_status': status, 'planning_only': True,
            'runnable': False, 'cost_basis': 'yjr_historical_per_token_proxy',
            'token_basis': choices[0].get('token_basis','llc_qwen_reference_proxy'),
            'quality_per_usd': None, 'efficiency_status': 'not_comparable' if mixed else 'plan_only',
            'answer_quality_verified': False}


def build_planning_routes(request, plan, baseline, model_pool, *, baseline_model_id=None):
    """Return the existing /routes view shape, populated with planning candidates.

    Exact enumeration for the 7-model research catalog, at most four tasks.
    Provisional allocations remain visible but never masquerade as certified.
    """
    validate_request(request)
    if plan.get('request_id') != request['request_id']:
        raise ContractError('LY TaskPlan request identity mismatch', 'TASK_PLAN_MISMATCH')
    models = list(model_pool or [])
    if not models:
        raise ContractError('YJR planning catalog is empty', 'PLANNING_CATALOG_EMPTY')
    matrix_mode = baseline_model_id is None
    if len(models) > 20 and not matrix_mode:
        raise ContractError('Planning catalog exceeds exact-search limit (20)', 'PLANNING_CATALOG_TOO_LARGE')
    if matrix_mode:
        from optimization.src.model_dependent_planning import validate_prediction_matrix, ExactAssignments
        basis = validate_prediction_matrix(plan, baseline, models)
    else:
        basis = _token_basis(plan, baseline, baseline_model_id)
    cap = request['generation']['max_output_tokens']
    requested_budget = request['constraints']['budget_usd']
    budget = Decimal('Infinity') if requested_budget is None else Decimal(str(requested_budget))
    allocations, rejected, candidate_comparisons, engines = {}, [], {}, {}
    topology_audit = {
        'direct': {'status': 'not_generated', 'reason_code': None,
                   'reason': '尚未评估 Direct。', 'tasks': [], 'candidate_count_per_task': {}},
        'split': {'status': 'not_generated', 'reason_code': None,
                  'reason': '尚未评估 Split。', 'tasks': [], 'candidate_count_per_task': {}},
    }
    absence = _topology_absence_reason(plan, request)
    if absence is not None:
        topology_audit['split'].update(status='unavailable', reason_code=absence[0], reason=absence[1])

    for plan_type, tasks in _plan_type_options(plan, request):
        if matrix_mode:
            engine=ExactAssignments(tasks,models,basis,cap,budget)
            engines[plan_type]=engine
            candidate_comparisons[plan_type]=engine.audits
            rejected.extend(engine.rejections)
            info=topology_audit[plan_type]
            info.update(tasks=[t['subtask_id'] for t in tasks],
                        candidate_count_per_task={t['subtask_id']:len(opts) for t,opts in zip(tasks,engine.options)})
            best=engine.select('cost_first')
            if best is None:
                reason='NO_ELIGIBLE_MODEL' if not all(engine.options) else 'BUDGET_EXCEEDED'
                info.update(status='infeasible',reason_code=reason,
                    reason='没有通过能力、可追溯价格、上下文及预算约束的完整路线。')
                continue
            info.update(status='feasible',reason_code=None,reason='已精确求解模型相关 Token 与上下文传递费用。',
                        minimum_estimated_cost_usd=float(best[0]),budget_feasible_allocations=None,
                        exact_feasible_count_computed=False)
            allocations[plan_type]=(tasks,engine)
            continue
        options = []
        candidate_comparisons[plan_type] = {}
        info = topology_audit[plan_type]
        info.update(tasks=[t['subtask_id'] for t in tasks], candidate_count_per_task={})
        for task in tasks:
            step_options, reasons, audit = _step_options(task, basis, models, cap)
            options.append(step_options)
            rejected.extend(reasons)
            candidate_comparisons[plan_type][task['subtask_id']] = audit
            info['candidate_count_per_task'][task['subtask_id']] = len(step_options)
        if not all(options):
            info.update(status='infeasible', reason_code='NO_ELIGIBLE_MODEL',
                        reason='至少一个任务没有通过能力、上下文和质量硬约束的候选模型。',
                        no_eligible_tasks=[task['subtask_id'] for task, opts in zip(tasks, options) if not opts])
            continue
        # All tasks have eligible candidates. The minimum total cost is exact
        # because step-level costs do not depend on the other model IDs.
        minimum_cost = sum((min(choice['cost'] for choice in step_options)
                            for step_options in options), Decimal(0))
        info['minimum_estimated_cost_usd'] = float(minimum_cost)
        if minimum_cost > budget:
            info.update(status='infeasible', reason_code='BUDGET_EXCEEDED',
                        reason='按当前 Token 及报价计算，最便宜的完整路线也超出预算。',
                        budget_usd=float(budget))
            continue
        # Exact enumeration: at most 7**4 assignments in today's research catalog.
        choices = []
        for group in product(*options):
            total = sum((choice['cost'] for choice in group), Decimal(0))
            if total <= budget:
                choices.append((total, group))
        info.update(status='feasible', reason_code=None,
                    reason='已形成满足当前硬约束与总预算的候选路线。',
                    budget_feasible_allocations=len(choices))
        allocations[plan_type] = (tasks, choices)

    recommendations, route_map = [], {}
    shortlisted_by_preference = {}
    shortlisted_by_preference_and_topology = {}
    topology_comparison_by_preference = {}
    for priority in PREFERENCES:
        best_by_topology = {}
        for plan_type, (tasks, configurations) in allocations.items():
            if not configurations:
                continue
            # Compare the best model assignment for EACH topology first.
            # A nonwinning Split remains visible as an auditable alternative.
            cost, choices = configurations.select(priority) if matrix_mode else _select_best_assignment(configurations, priority)
            rank = _rating(choices, cost, priority)
            route = _make_route(plan_type, tasks, choices, cost, priority)
            if matrix_mode:
                route['cost_basis']='per_model_forecast_historical_rates_with_output_reference_transfer'
            best_by_topology[plan_type] = (rank, tasks, choices, cost, route, _rating_details(choices, cost))
        # Top 3 must also be budget-checked for the non-recommended topology.
        # Otherwise clicking a Split preview can accidentally display unvetted
        # full-catalog candidates as though they were affordable alternatives.
        topology_shortlists = {}
        for kind, (_, tasks, choices, cost, route, details) in best_by_topology.items():
            route['ranking_evidence'] = _rating_details_public(details)
            shortlist = engines[kind].alternatives((cost,choices),priority) if matrix_mode else {}
            for task, chosen in zip(tasks, choices):
                if matrix_mode:
                    continue
                sid = task['subtask_id']
                affordable_for_task = budget - (cost - chosen['cost'])
                shortlist[sid] = top_planning_candidates(
                    candidate_comparisons[kind][sid],
                    selected_model_id=chosen['model']['model_id'],
                    preference=priority,
                    remaining_budget_usd=affordable_for_task, limit=3)
            topology_shortlists[kind] = {
                'plan_type': kind,
                'candidate_count_per_task': ({t['subtask_id']:len(opts) for t,opts in zip(tasks,engines[kind].options)}
                    if matrix_mode else {t['subtask_id']:len(candidate_comparisons[kind][t['subtask_id']]) for t in tasks}),
                'candidates_by_task': shortlist,
                'budget_verified': True,
            }
        shortlisted_by_preference_and_topology[priority] = topology_shortlists
        selected_kind = None
        selected_data = None
        if best_by_topology:
            selected_kind, selected_data = _select_best_topology(best_by_topology, priority)
        comparison = {
            'selected_plan_type': selected_kind,
            'preference': priority,
            'comparison_basis': 'three_stage_feasibility_then_within_topology_quality_then_cross_topology_evidence_guard',
            'partial_evidence_does_not_validate_final_answer_quality': True,
            'topology_quality_caveat':
                'Direct 与 Split 的子任务集合不同；分项评分覆盖和费用不证明最终答案质量高低。',
            'structures': {},
        }
        for kind in ('direct', 'split'):
            audit = topology_audit[kind]
            if kind not in best_by_topology:
                comparison['structures'][kind] = {
                    **deepcopy(audit), 'plan_type': kind, 'is_selected': False,
                    'route': None}
                continue
            _, tasks, choices, cost, route, rank_details = best_by_topology[kind]
            verified_count = sum(c['assessment']['status'] == 'qualified' for c in choices)
            research_count = sum(type(c['assessment'].get('independent_benchmark_mean')) in (int,float)
                                 for c in choices)
            comparison['structures'][kind] = {
                **deepcopy(audit), 'plan_type': kind,
                'is_selected': kind == selected_kind, 'route': route,
                'verified_quality_task_count': verified_count,
                'same_protocol_complete_task_count': research_count,
                'total_task_count': len(choices),
                'estimated_total_cost_usd': float(cost),
                'ranking_evidence': _rating_details_public(rank_details),
                'total_input_tokens_est': route['total_input_tokens_est'],
                'total_output_tokens_est': route['total_output_tokens_est'],
                'total_context_transfer_tokens_est': route['total_context_transfer_tokens_est'],
            }
        if selected_data is not None:
            rank, tasks, choices, cost, route, rank_details = selected_data
            route['comparison_method'] = 'normalized_step_evidence_then_objective_no_fixed_split_bias'
            route['ranking_evidence'] = _rating_details_public(rank_details)
            route['model_quality_claim'] = ('historical_threshold_evidence_covered' if route['quality_evidence_status'] == 'configured'
                                            else 'research_planning_only_quality_not_certified')
            route['topology_quality_comparison_caveat'] = comparison['topology_quality_caveat']
            # Backward-compatible selected-only shortlist; both topologies
            # are now available in the separate V5.8.3 matrix.
            shortlisted_by_preference[priority] = topology_shortlists[selected_kind]
            identity = (selected_kind, tuple((s['subtask_id'],s['model_id']) for s in route['steps']))
            route_map.setdefault(identity, route)
            status = 'ready' if route['planning_status']=='verified' else 'provisional'
            recommendations.append({'preference':priority, 'label':route['label'],
                                    'route':route, 'routes':[route], 'status':status})
        else:
            recommendations.append({'preference':priority, 'label':priority,
                                    'route':None, 'routes':[], 'status':'infeasible'})
        if selected_data is None:
            comparison['selection_explanation'] = 'Direct 和 Split 均没有形成满足预算及能力硬约束的可行路线。'
        else:
            other_kind = 'split' if selected_kind == 'direct' else 'direct'
            other_data = best_by_topology.get(other_kind)
            comparison['selection_explanation'] = _comparison_explanation(
                priority, selected_data[0], other_data[0] if other_data is not None else None,
                selected_data[5], other_data[5] if other_data is not None else None)
        topology_comparison_by_preference[priority] = comparison
    distinct = list(route_map.values())
    snapshot = deepcopy(plan)
    # V1.0 upstream fields are unmodified; the view adds only derived metadata.
    result = {
        'routing_view_version':'1.0', 'request_id':request['request_id'],
        'status':'ready' if distinct else 'infeasible',
        'planning_only':True, 'execution_available':False,
        'planning_policy':dict(budget_usd=requested_budget,
            max_subtasks=request['constraints']['max_subtasks'],
            output_reservation='per_model_forecast' if cap is None else 'max_forecast_and_manual_cap',
            max_output_tokens=cap,physical_context_limits_enforced=True),
        'planning_model_count':len(models), 'callable_model_count':0,
        'data_mode':'planning_only', 'task_plan':snapshot,
        'quality_priority':request['constraints']['quality_priority'],
        'quality_priority_differentiated':any(r['quality_evidence_status']=='configured' for r in distinct),
        'distinct_strategy_recommendation_count':len(distinct),
        'observational_quality_evidence_used_for_ranking':any(
            (r.get('ranking_evidence') or {}).get('partial_same_protocol_observed_dimensions',0)>0
            for r in distinct),
        'strategy_objective_version':'5.8.4-source-aware-quality-vs-value',
        'recommendations':recommendations, 'routes':distinct,
        'requested_routes':3, 'missing_routes':sum(not row['route'] for row in recommendations),
        'predictor_version':baseline.get('predictor_version','unknown') + ':planning_proxy',
        'token_prediction_basis':f'llc_{baseline_model_id}_proxy_not_per_candidate',
        'cost_scope':'subtask_input_output_with_DAG_transfer_no_provider_execution',
        'pricing_basis':'YJR_catalog_dated_historical',
        'scope':'task_planning_not_execution',
        'candidate_rejections':rejected,
        'candidate_top3_by_preference':shortlisted_by_preference,
        'candidate_top3_by_preference_and_topology':shortlisted_by_preference_and_topology,
        'topology_comparison_by_preference':topology_comparison_by_preference,
        'candidate_model_evidence_by_plan_type':candidate_comparisons,
        'independent_model_evidence_protocol':'LiveBench-v1-2026-06-25-category-mean',
        'evidence_coverage_summary':audit_coverage(models)['summary'],
        'official_model_evidence_matrix':[{
            'model_id':m['model_id'],
            'version':m.get('official_provider_version'),
            'dimensions':m.get('official_dimension_evidence') or {},
            'independent_category_scores':m.get('independent_dimension_evidence') or {},
            'epoch_source_native_category_metrics':m.get('epoch_ai_dimension_evidence') or {},
            'epoch_match_status':m.get('epoch_ai_match_status'),
            'official_metrics_are_normalized_quality_scores':False,
        } for m in models],
        'notes':['仅生成规划，不调用任何候选模型 API。',
                 '质量缺失的路径为待核验规划，不代表模型已经满足全部质量门槛。',
                 'Token 为 LLC 单一基础模型代理预测，非每个候选模型独立 Tokenizer 预测。',
                 '费用使用 YJR 历史输入/输出单价；不包含外部运行时增值费用。',
                 '官方模型卡提供的原始 benchmark 不等于 YJR 八维统一评分。',
                 'LiveBench 同一版本分项成绩仅在型号和评测条件匹配时作为研究性排序依据，不等于质量达标认证。',
                 'Epoch AI 原生基准仅是独立来源补充，不参与跨协议优化或质量门槛计算。',
                 '每个任务仅展示选中模型与两项预算内备选；后台保留完整候选审计。',
                 'Direct 与 Split 的最优可行分配独立保留作对照；未选中不代表未生成。',
                 '省钱优先首先比较完整预计费用；待核验候选不会被当作质量已认证。',
                 '均衡仅在完整、同一尺度分数可比较时寻找成本/质量折中点；否则由费用决胜。',
                 '质量优先在固定任务结构内可利用相同维度的同协议局部测量作研究性优选；缺失维度仍未知。',
                 '不同结构最终质量若缺统一校准，质量优先以证据级别和可核验覆盖排序，均衡以费用排序；不虚构质量优势。']
    }
    if matrix_mode:
        from optimization.src.model_dependent_planning import _has_price
        unpriced=[m['model_id'] for m in models if not _has_price(m)]
        result.update(strategy_objective_version='6.0-exact-model-dependent-minimax-regret',
            planning_model_count=len(models)-len(unpriced),prediction_model_count=len(models),
            excluded_unpriced_count=len(unpriced),excluded_unpriced_models=unpriced,
            predictor_version=baseline.get('predictor_version','unknown'),
            token_prediction_basis='llc_per_model_output_train_ratio_input_estimated',
            pricing_basis='source_audited_historical_bills_missing_excluded',
            independent_model_evidence_protocol=None,
            historical_model_evidence_protocols=sorted({m['historical_quality_protocol'] for m in models if m.get('historical_quality_protocol')}),
            prediction_coverage=dict(model_count=len(models),task_count=1+len(plan.get('subtasks',[])),
                row_count=len(basis),complete=True,model_ids=[m['model_id'] for m in models]),
            optimization_diagnostics={kind:deepcopy(e.diag) for kind,e in engines.items()},
            missing_price_policy='exclude_PRICE_UNAVAILABLE_keep_prediction_and_audit',
            notes=['仅离线预测与规划；不会调用候选模型 API。',
                   '每个模型使用独立输出 Token 预测；输入 Token 是训练集字符比例估计，非精确 Tokenizer。',
                   '费用包含真实 .output 引用的上游预测传递；顺序依赖不会自动传递输出。',
                   '历史费用来自可识别非负双费率账单拟合；无价格的模型保留预测和审计但不进入费用优化。',
                   '历史质量仅为同一训练问题队列的原始指标，不是 LiveBench、YJR 认证或最终答案准确率。',
                   '未知真实上下文窗口保持未知；若采用训练观测长度下界，明确标为暂定研究约束。',
                   '均衡仅在完整且同一协议质量尺度上最小化成本/质量最大遗憾；其他情况以费用回退。',
                   '候选替换会重新计算整条路线、后继输入、费率阶梯与总预算。'])
    if any(m.get('planning_score_profile') for m in models):
        result['strategy_objective_version']='6.1-explicit-heuristic-score-completion'
        result['planning_score_mode']='historical_and_published_metrics_with_explicit_nearest_model_estimates'
        result['heuristic_quality_objective_enabled']=True
        result['notes'].append('规划分包含明确标注的估计值，用于三策略比较，不是实测准确率；实际能力和价格约束仍独立生效。')
    return result
