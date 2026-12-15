"""YJR reference evaluation: capabilities -> quality evidence -> cost.

Reference tokens are reused from an EXECUTABLE route as a proxy. Only catalog
entries with complete, verified quality evidence could be ranked as qualified,
and NONE of these entries may be executed. A cheapest-price floor is retained
for research but never promoted as a quality-aware recommendation.
"""
from __future__ import annotations
from decimal import Decimal
import math
from optimization.src.optimizer.dimension_policy import quality_dimensions


def _step_valid(step):
    return isinstance(step,dict) and all(type(step.get(k)) is int and step[k]>=0
                                         for k in ('input_tokens_est','output_tokens_est'))


def _quote_cost(input_tokens,output_tokens,model):
    return (Decimal(input_tokens)*Decimal(str(model['input_usd_per_1m'])) +
            Decimal(output_tokens)*Decimal(str(model['output_usd_per_1m'])))/Decimal(1_000_000)


def _model_allowed_for_step(step,model,generation_cap):
    modalities=set(model.get('input_modalities',('text',)))
    dimensions=set(step.get('dimensions') or ())
    if 'text' not in modalities: return 'TEXT_UNSUPPORTED'
    if 'agents' in dimensions and not model.get('supports_tools',False): return 'TOOLS_UNSUPPORTED'
    if 'multimodal' in dimensions and not (modalities-{'text'}): return 'MODALITY_UNSUPPORTED'
    context=model.get('context_window_tokens')
    if type(context) is int and context>0:
        if step['input_tokens_est']+max(step['output_tokens_est'],generation_cap)>context:
            return 'CONTEXT_TOO_SMALL_PROXY'
    return None


def _assess_step(step,model,generation_cap):
    """Never equate capability support with verified quality or callability."""
    active=quality_dimensions({'dimensions':list(step.get('dimensions') or [])})
    hard=_model_allowed_for_step(step,model,generation_cap)
    scores=model.get('quality_scores') or {}
    limits=model.get('minimum_quality') or {}
    scored,missing,below=[],[],[]
    for dim in active:
        val=scores.get(dim)
        threshold=limits.get(dim)
        if (type(val) not in (int,float) or type(threshold) not in (int,float)):
            missing.append(dim)
        elif val < threshold:
            below.append(dim)
        else:
            scored.append(dim)
    integrity=model.get('quality_evidence_verified') is True
    # A snapshot whose hash cannot be verified cannot safely exclude candidates
    # using those untrusted scores or certify a winning candidate.
    if hard:
        status='excluded'; reason=hard
    elif not active:
        status='pending'; reason='QUALITY_DIMENSION_UNSCORED'
    elif not integrity:
        status='pending'; reason=model.get('quality_integrity_reason') or 'QUALITY_SOURCE_UNVERIFIED'
    elif below:
        status='excluded'; reason='QUALITY_BELOW_THRESHOLD'
    elif missing:
        status='pending'; reason='QUALITY_UNKNOWN'
    else:
        status='qualified'; reason='QUALITY_EVIDENCE_PASSED'
    cost=_quote_cost(step['input_tokens_est'],step['output_tokens_est'],model) if not hard else None
    return dict(model_id=model['model_id'],status=status,reason=reason,
                capability_supported=hard is None,
                quality_evidence_verified=integrity,
                required_dimensions=active,scored_dimensions=scored,
                missing_dimensions=missing,recorded_below_threshold=below,
                # A score is reported as a historic observation, not a probability.
                recorded_quality_scores={d:scores[d] for d in active if type(scores.get(d)) in (int,float)},
                cost_est_usd=float(cost) if cost is not None else None,
                runnable=False)


def _task_assessments(steps,models,generation_cap):
    tasks=[]
    for step in steps:
        assessments=[_assess_step(step,model,generation_cap) for model in models]
        qualified=sorted((a for a in assessments if a['status']=='qualified'),
                         key=lambda a:(a['cost_est_usd'],a['model_id']))
        # Provisional items are not recommended. Supply candidates with the
        # strongest observed partial coverage for an honest inspection list;
        # never silently turn this heuristic into a formal route.
        provisional=sorted((a for a in assessments if a['status']=='pending'),
            key=lambda a:(-len(a['scored_dimensions']),len(a['missing_dimensions']),
                          a['cost_est_usd'] if a['cost_est_usd'] is not None else float('inf'),a['model_id']))
        observed_pending=[a for a in provisional if a['scored_dimensions'] and not a['recorded_below_threshold']]
        tasks.append(dict(subtask_id=step['subtask_id'],dimensions=list(step.get('dimensions') or []),
                          qualified_count=len(qualified),
                          pending_count=len(provisional),
                          excluded_count=sum(a['status']=='excluded' for a in assessments),
                          cheapest_qualified=qualified[0] if qualified else None,
                          provisional_shortlist=observed_pending[:3],
                          candidates=assessments))
    return tasks


def build_reference_quotes(view,model_pool,*,budget_usd,generation_cap):
    if type(budget_usd) not in (int,float) or not math.isfinite(budget_usd) or budget_usd<0:
        raise ValueError('Budget must be nonnegative and finite')
    if type(generation_cap) is not int or generation_cap<=0:
        raise ValueError('Generation cap must be positive')
    models=list(model_pool or [])
    if not models:return []
    if any(model.get('callable') is not False for model in models):
        raise ValueError('Reference model pool must be non-executable')
    candidates,seen=[],set()
    for row in [*(view.get('routes') or []),*[g.get('route') for g in
                 view.get('recommendations',[]) if isinstance(g,dict)]]:
        if not isinstance(row,dict) or not isinstance(row.get('steps'),list) or not row['steps']:
            continue
        identity=(row.get('plan_type'),tuple((s.get('subtask_id'),s.get('model_id')) for s in row['steps']))
        if identity in seen:continue
        seen.add(identity)
        if not all(_step_valid(s) for s in row['steps']): continue
        steps=row['steps']
        per_task=_task_assessments(steps,models,generation_cap)
        quotes=[]
        for model in models:
            quote_steps,total=[],Decimal(0)
            for step in steps:
                if _model_allowed_for_step(step,model,generation_cap):break
                cost=_quote_cost(step['input_tokens_est'],step['output_tokens_est'],model)
                total+=cost
                quote_steps.append(dict(subtask_id=step['subtask_id'],
                    input_tokens_proxy=step['input_tokens_est'],output_tokens_proxy=step['output_tokens_est'],
                    cost_est_usd=float(cost)))
            else:
                quote_statuses=[next(a for a in t['candidates'] if a['model_id']==model['model_id'])['status']
                                for t in per_task]
                quotes.append(dict(model_id=model['model_id'],provider=model.get('provider','unknown'),
                    price_date=model.get('price_date') or 'unknown',
                    input_usd_per_1m=model['input_usd_per_1m'],
                    output_usd_per_1m=model['output_usd_per_1m'],
                    price_basis=model.get('price_basis','historical_configured_rate'),
                    price_exact_for_all_requests=model.get('price_exact_for_all_requests') is True,
                    total_est_usd=float(total),fits_budget=total<=Decimal(str(budget_usd)),
                    quality_status='qualified' if all(s=='qualified' for s in quote_statuses) else
                                   ('excluded' if 'excluded' in quote_statuses else 'pending'),
                    steps=quote_steps,callable=False,quality_verified=all(s=='qualified' for s in quote_statuses)))
        quotes.sort(key=lambda item:(item['total_est_usd'],item['model_id']))
        # Legacy-only price floor for auditing; never displayed as SYH recommendation.
        minima=[]
        for step in steps:
            prices=[(_quote_cost(step['input_tokens_est'],step['output_tokens_est'],m),m)
                    for m in models if _model_allowed_for_step(step,m,generation_cap) is None]
            if not prices:
                minima=[];break
            cost,model=min(prices,key=lambda item:(item[0],item[1]['model_id']))
            minima.append(dict(subtask_id=step['subtask_id'],model_id=model['model_id'],
                input_tokens_proxy=step['input_tokens_est'],output_tokens_proxy=step['output_tokens_est'],
                cost_est_usd=float(cost)))
        min_cost=sum((Decimal(str(step['cost_est_usd'])) for step in minima),Decimal(0)) if minima else None
        all_qualified=bool(per_task) and all(t['qualified_count']>0 for t in per_task)
        # This is the ONLY proposed allocation, constrained by complete verified
        # quality evidence BEFORE optimizing the cost. It may correctly be null.
        verified_allocation=[]
        if all_qualified:
            for t in per_task:
                model=t['cheapest_qualified']
                verified_allocation.append(dict(subtask_id=t['subtask_id'],model_id=model['model_id'],
                    cost_est_usd=model['cost_est_usd']))
        candidates.append(dict(plan_type=row['plan_type'],
            executable_route_signature=row.get('plan_type','')+'|'+
                ','.join(f"{s['subtask_id']}:{s['model_id']}" for s in steps),
            token_basis_model_ids=sorted({step['model_id'] for step in steps}),
            token_basis='existing_executable_route_llc_token_proxy',
            pricing_basis='yjr_historical_reference_not_live',
            cost_scope='task_steps_only_excludes_planner_merge_retries',
            runnable=False,quality_verified=all_qualified,
            quality_strategy='capability_then_verified_quality_then_price',
            quality_source_integrity='verified' if all(m.get('quality_evidence_verified') is True for m in models)
                else 'unverified',
            task_quality_assessments=per_task,
            capability_first_cost_allocation=dict(status='qualified' if all_qualified else 'unavailable',
               steps=verified_allocation,runnable=False,token_basis='route_proxy',
               total_est_usd=sum((s['cost_est_usd'] for s in verified_allocation),0.0)
                       if verified_allocation else None),
            single_model_quotes=quotes,
            cheapest_unverified_allocation=dict(steps=minima,
                total_est_usd=float(min_cost) if min_cost is not None else None,
                fits_budget=(min_cost<=Decimal(str(budget_usd))) if min_cost is not None else None,
                runnable=False,quality_verified=False,price_only=True)))
    return candidates
