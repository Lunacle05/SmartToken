"""YJR planning-only eligibility. API reachability is NOT a planning constraint.

Capability/context checks are hard. Historic quality thresholds are hard only
for *verified* observations. Missing or unauthenticated quality is explicitly
provisional, never silently treated as a pass. No scoring data is fabricated.
"""
from __future__ import annotations

from optimization.src.optimizer.dimension_policy import quality_dimensions


def assess_planning_candidate(task, model, input_tokens, output_tokens, max_output_tokens):
    dims = list(quality_dimensions(task))
    labels = set(task.get('dimensions') or ())
    reason = None
    if 'text' not in set(model.get('input_modalities') or ()):
        reason = 'TEXT_UNSUPPORTED'
    elif 'agents' in labels and not model.get('supports_tools', False):
        reason = 'TOOLS_UNSUPPORTED'
    elif 'multimodal' in labels and not (set(model.get('input_modalities') or ()) - {'text'}):
        reason = 'MODALITY_UNSUPPORTED'
    window = model.get('context_window_tokens')
    if reason is None and (type(window) is not int or window <= 0):
        reason = 'CONTEXT_UNKNOWN'
    reservation = output_tokens if max_output_tokens is None else max(output_tokens, max_output_tokens)
    if reason is None and input_tokens + reservation > window:
        reason = 'CONTEXT_TOO_SMALL'

    verified = model.get('quality_evidence_verified') is True
    scores = model.get('quality_scores') or {}
    minimum = model.get('minimum_quality') or {}
    known, missing, below = {}, [], []
    for dimension in dims:
        score, threshold = scores.get(dimension), minimum.get(dimension)
        if not verified or type(score) not in (int, float) or type(threshold) not in (int, float):
            missing.append(dimension)
        elif score < threshold:
            below.append(dimension)
            known[dimension] = score
        else:
            known[dimension] = score
    if reason or below:
        status = 'excluded'
        reason = reason or 'QUALITY_BELOW_THRESHOLD'
    elif not dims:
        status, reason = 'unscored', 'NO_HARD_QUALITY_DIMENSIONS'
    elif missing:
        status, reason = 'provisional', 'QUALITY_EVIDENCE_INCOMPLETE'
    else:
        status, reason = 'qualified', 'QUALITY_EVIDENCE_PASSED'
    # Separate matched independent evaluation results from historical YJR scores.
    # Both can be displayed; only the original verified historical scale gates
    # quality thresholds. A same-protocol independent result is observational.
    task_dims = list(dict.fromkeys(task.get('dimensions') or ()))
    research = model.get('independent_dimension_evidence') or {}
    independent = {dim: float(research[dim]) for dim in task_dims
                   if dim in research and type(research[dim]) in (int, float)}
    independent_missing = [dim for dim in task_dims if dim not in independent]
    complete = bool(task_dims) and not independent_missing
    benchmark_mean = (sum(independent.values())/len(task_dims)) if complete else None
    # Partial observations are NOT a substitute for a complete task score.
    # They may support an explicitly caveated research-only tie break for
    # candidates measured on the SAME dimensions under the SAME protocol.
    partial_mean = (sum(independent.values())/len(independent)) if independent else None
    observed_dimensions = sorted(independent)
    vendor_rows = model.get('official_dimension_evidence') or {}
    vendor_by_dimension = {dim: vendor_rows.get(dim, {
        'status': 'no_provider_evidence_loaded', 'benchmarks': [],
        'capability_claim': None, 'claim_source_url': None})
        for dim in task.get('dimensions') or ()}
    epoch_by_dimension = {dim: (model.get('epoch_ai_dimension_evidence') or {}).get(dim, [])
                          if model.get('epoch_ai_match_status') == 'exact_release_family_and_version' else []
                          for dim in task_dims}
    return {
        'epoch_source_native_evidence_by_dimension': epoch_by_dimension,
        'epoch_evaluated_label': model.get('epoch_ai_evaluated_label'),
        'epoch_evidence_source_url': model.get('epoch_ai_source_url'),
        'epoch_match_status': model.get('epoch_ai_match_status'),
        'epoch_native_metrics_not_quality_certification': True,
        'official_raw_evidence_by_dimension': vendor_by_dimension,
        'official_raw_benchmark_coverage': sum(
            bool(value.get('benchmarks')) for value in vendor_by_dimension.values()),
        'nonblocking_dimensions': [d for d in task.get('dimensions') or () if d not in dims],
        'model_id': model['model_id'],
        'status': status, 'reason': reason,
        'required_dimensions': dims,
        'known_quality_scores': known,
        'missing_dimensions': missing,
        'below_threshold_dimensions': below,
        'quality_evidence_verified': verified,
        'independent_benchmark_scores': independent,
        'independent_benchmark_missing': independent_missing,
        'independent_benchmark_complete': complete,
        'independent_benchmark_mean': benchmark_mean,
        'independent_observed_dimensions': observed_dimensions,
        'independent_observed_count': len(independent),
        'independent_total_dimensions': len(task_dims),
        'independent_partial_mean_observed_only': partial_mean,
        'independent_partial_not_complete_quality': not complete,
        'independent_benchmark_protocol': model.get('independent_evidence_protocol'),
        'independent_evaluated_label': model.get('independent_evaluated_label'),
        'independent_benchmark_source_url': model.get('independent_source_url'),
        'independent_benchmark_not_quality_guarantee': True,
        'quality_score': min(known.values()) if status == 'qualified' and dims else None,
        'callable': model.get('callable', False),
    }


def planning_candidate_sort_key(row, preference):
    """Evidence tiers then preference; never mix original benchmark scales.

    LiveBench values rank only candidates whose task-relevant dimensions have
    complete same-protocol scores. They do NOT certify a quality threshold.
    """
    score = row.get('independent_benchmark_mean')
    verified = row.get('planning_status') == 'qualified'
    measured = type(score) in (float, int)
    partial = row.get('independent_partial_mean_observed_only')
    partial_measured = type(partial) in (float, int)
    tier = 3 if verified else 2 if measured else 1 if partial_measured else 0
    cost = float(row.get('estimated_cost_usd') or 0)
    # Historical quality is only a tie-break within verified LMSpeed evidence.
    historical = row.get('known_comparable_historical_scores') or {}
    historical_min = min(historical.values()) if verified and historical else None
    if preference == 'quality_first':
        # Partial observations are research clues, never a quality certificate.
        # The route allocator performs stricter same-dimension comparisons.
        quality = (historical_min if verified else score if measured else
                   partial if partial_measured else None)
        return (-tier, -(float(quality) if quality is not None else -1), cost, row['model_id'])
    if preference == 'balanced':
        quality = historical_min if verified else score if measured else None
        value = float(quality)/max(cost, 1e-12) if quality is not None else -1.0
        return (-tier if measured or verified else 0, -value if measured or verified else 0,
                cost, row['model_id'])
    # Cost first is genuinely the cheapest among capability-feasible plans;
    # evidence gaps remain visibly provisional, not silently passed.
    return (cost, -tier, row['model_id'])


def _candidate_full_quality_scale(row):
    """Use one full and non-interchangeable task scoring scale."""
    historic = row.get('known_comparable_historical_scores') or {}
    if row.get('planning_status') == 'qualified' and historic:
        return ('historical_yjr_lower80', float(min(historic.values())))
    benchmark = row.get('independent_benchmark_mean')
    if (row.get('independent_benchmark_complete') is True and
            type(benchmark) in (int, float) and row.get('independent_benchmark_protocol')):
        return ('independent:' + row['independent_benchmark_protocol'], float(benchmark))
    return ('unavailable', None)


def _rank_shortlist_options(options, preference):
    """Order budget-feasible alternatives with the same objective as routing.

    A selected model is always displayed first by the caller. Candidate
    quality values are compared only if ALL options share one complete scale;
    otherwise the balanced shortlist honestly falls back to cost ordering.
    """
    if preference == 'cost_first':
        return sorted(options,key=lambda r:(float(r.get('estimated_cost_usd') or 0),r['model_id']))
    scored=[_candidate_full_quality_scale(r) for r in options]
    bases={basis for basis,_ in scored}
    if preference == 'balanced' and len(bases)==1 and 'unavailable' not in bases:
        qvals=[v for _,v in scored]
        costs=[float(r.get('estimated_cost_usd') or 0) for r in options]
        qmin,qmax=min(qvals),max(qvals)
        cmin,cmax=min(costs),max(costs)
        def knee(row):
            score=_candidate_full_quality_scale(row)[1]
            cost=float(row.get('estimated_cost_usd') or 0)
            qregret=(qmax-score)/(qmax-qmin) if qmax!=qmin else 0.0
            cregret=(cost-cmin)/(cmax-cmin) if cmax!=cmin else 0.0
            return (max(qregret,cregret),qregret+cregret,cost,row['model_id'])
        return sorted(options,key=knee)
    if preference == 'balanced':
        return sorted(options,key=lambda r:(float(r.get('estimated_cost_usd') or 0),r['model_id']))
    if preference == 'quality_first':
        # Different protocols and different observed dimension sets do not
        # permit numeric comparison. If uniform, numeric candidate scores
        # are useful; otherwise prefer stronger evidence tier then cost.
        if len(bases)==1 and 'unavailable' not in bases:
            return sorted(options,key=lambda r:(-_candidate_full_quality_scale(r)[1],
                       float(r.get('estimated_cost_usd') or 0),r['model_id']))
        def evidence(row):
            scores=row.get('independent_benchmark_scores') or {}
            partial=row.get('independent_partial_mean_observed_only')
            if row.get('planning_status')=='qualified':tier=0
            elif row.get('independent_benchmark_complete') is True:tier=1
            elif scores and row.get('independent_benchmark_protocol'):tier=2
            else:tier=3
            return (tier,-len(scores),float(row.get('estimated_cost_usd') or 0),row['model_id'])
        return sorted(options,key=evidence)
    raise ValueError('Unknown preference '+str(preference))


def top_planning_candidates(rows, *, selected_model_id, preference, remaining_budget_usd=None, limit=3):
    """Return selected model and at most two real budget-feasible alternatives.

    Source rows remain unchanged and retain the full audit in the backend.
    No excluded candidate may be shown as a selectable alternative.
    """
    from copy import deepcopy
    options = [r for r in rows if r.get('planning_status') != 'excluded'
               and isinstance(r.get('model_id'), str)]
    if remaining_budget_usd is not None:
        options = [r for r in options if float(r.get('estimated_cost_usd') or 0) <= float(remaining_budget_usd) + 1e-10]
    matched = next((r for r in options if r['model_id'] == selected_model_id), None)
    options = _rank_shortlist_options(options, preference)
    alternatives = [r for r in options if r['model_id'] != selected_model_id]
    chosen = ([matched] if matched else []) + alternatives
    result = []
    for rank, row in enumerate(chosen[:max(0, limit)], start=1):
        item = deepcopy(row)
        item['rank'] = rank
        item['is_selected'] = item['model_id'] == selected_model_id
        item['rank_preference'] = preference
        item['top_three_method'] = 'selected_model_first_plus_preference_ranked_budget_feasible_alternatives'
        result.append(item)
    return result
