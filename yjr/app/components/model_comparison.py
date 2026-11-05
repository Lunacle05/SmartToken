"""Read-only comparison; exact prediction costs are estimates, not actual charges."""
from syh.src.contracts import envelope, require, validate_models, tokens
from syh.src.optimizer.costs import usd
from yjr.src.plan_validation import validate_plan


def comparison_rows(plan, candidates, models, predictions=None, decision=None):
    validate_plan(plan)
    rid = plan['request_id']
    envelope(candidates, rid)
    validate_models(models)
    model_map = {m['model_id']: m for m in models}
    ids = {t['subtask_id'] for t in plan['subtasks']} | {'DIRECT'}
    eligible = candidates['eligible_models']
    require(isinstance(eligible, dict) and set(eligible) == ids, 'candidate task coverage mismatch')
    pairs = set()
    for sid, mids in eligible.items():
        require(isinstance(mids, list) and all(isinstance(m, str) for m in mids)
                and len(mids) == len(set(mids)) and set(mids) <= set(model_map), 'invalid candidate models')
        pairs.update((sid, mid) for mid in mids)
    estimates = {}
    if predictions is not None:
        envelope(predictions, rid)
        for p in predictions['predictions']:
            pair = p['subtask_id'], p['model_id']
            require(pair in pairs and pair not in estimates and
                    all(tokens(p[k]) for k in ('input_tokens_est', 'output_tokens_est')), 'invalid prediction coverage or tokens')
            estimates[pair] = p
        require(set(estimates) == pairs, 'prediction coverage mismatch')
    assignments = {}
    if decision is not None:
        envelope(decision, rid)
        for a in decision.get('assignments', []):
            pair = a['subtask_id'], a['model_id']
            require(pair in pairs and a['subtask_id'] not in assignments, 'invalid decision assignment')
            assignments[a['subtask_id']] = a
    rows = []
    for sid, mid in sorted(pairs):
        p, model = estimates.get((sid, mid)), model_map[mid]
        cost = None
        if p is not None:
            cost = float(usd(p['input_tokens_est'], p['output_tokens_est'], model))
        a = assignments.get(sid, {})
        selected = a.get('model_id') == mid
        rows.append(dict(subtask_id=sid, model_id=mid, input_tokens_est=p['input_tokens_est'] if p else None,
                         output_tokens_est=p['output_tokens_est'] if p else None, estimated_task_cost_usd=cost,
                         selected=selected, selection_reason=a.get('selection_reason') if selected else None))
    return rows


def render_model_comparison(plan, candidates, models, predictions=None, decision=None, *, st=None):
    if st is None:
        import streamlit as st
    try:
        rows = comparison_rows(plan, candidates, models, predictions, decision)
        st.caption('逐任务预计费用；完整流程费用与最终选择以 SYH 决策为准。空值表示尚无预测。')
        if rows:
            st.dataframe(rows, hide_index=True)
        else:
            st.info('当前没有符合筛选规则的候选模型。')
        st.write('模型排除原因')
        st.json(candidates['rejected'])
        return True
    except (ValueError, KeyError, TypeError) as exc:
        st.error(f'模型比较数据无效：{exc}')
        return False
