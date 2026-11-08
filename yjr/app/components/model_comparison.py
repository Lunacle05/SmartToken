"""Read-only comparison; exact prediction costs are estimates, not actual charges."""
from syh.src.contracts import envelope, number, require, validate_models, tokens
from syh.src.optimizer.costs import usd
from yjr.src.plan_validation import validate_plan


def _decision_assignments(plan, decision, pairs):
    envelope(decision, plan['request_id'])
    status = decision['status']
    require(status in ('feasible', 'infeasible'), 'invalid decision status')
    alternatives = decision['plan_comparison']
    require(isinstance(alternatives, list) and len(alternatives) == 2, 'invalid plan comparison')
    by_type = {row['plan_type']: row for row in alternatives}
    require(set(by_type) == {'direct', 'split'}, 'missing Direct or Split comparison')
    for row in alternatives:
        cost = row['estimated_total_cost_usd']
        reasons = row.get('reasons', [])
        require(cost is None or number(cost), 'invalid estimated plan cost')
        require(isinstance(reasons, list) and all(isinstance(reason, str) for reason in reasons),
                'invalid plan rejection reasons')
    assignments = {}
    rows = decision['assignments']
    require(isinstance(rows, list), 'invalid decision assignments')
    for assignment in rows:
        sid, mid = assignment['subtask_id'], assignment['model_id']
        require((sid, mid) in pairs and sid not in assignments, 'invalid decision assignment')
        require(isinstance(assignment['selection_reason'], str), 'invalid selection reason')
        assignments[sid] = assignment
    if status == 'infeasible':
        require(not assignments and all(row['estimated_total_cost_usd'] is None for row in alternatives),
                'infeasible decision contains a selected allocation')
    else:
        selected = decision['selected_plan']
        require(selected in by_type and by_type[selected]['estimated_total_cost_usd'] is not None,
                'invalid selected plan')
        require(selected != 'split' or len(plan['subtasks']) >= 2, 'split requires at least two subtasks')
        expected = {'DIRECT'} if selected == 'direct' else {t['subtask_id'] for t in plan['subtasks']}
        require(bool(expected) and set(assignments) == expected, 'selected plan assignment coverage mismatch')
    return assignments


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
        version = predictions['predictor_version']
        require(isinstance(version, str) and bool(version.strip()), 'missing predictor version')
        for p in predictions['predictions']:
            pair = p['subtask_id'], p['model_id']
            require(pair in pairs and pair not in estimates and
                    all(tokens(p[k]) for k in ('input_tokens_est', 'output_tokens_est')), 'invalid prediction coverage or tokens')
            estimates[pair] = p
        require(set(estimates) == pairs, 'prediction coverage mismatch')
    assignments = _decision_assignments(plan, decision, pairs) if decision is not None else {}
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
        rejected = candidates['rejected']
        require(isinstance(rejected, list), 'invalid rejected candidates')
        st.caption('逐任务预计费用以 USD 展示。完整流程费用与选择理由来自 SYH 决策。')
        if predictions is None:
            st.info('等待 LLC PredictionMatrix，预计 Tokens 和逐任务费用待提供。')
        if decision is None:
            st.info('等待 SYH OptimizationDecision。')
        else:
            if decision['status'] == 'feasible':
                st.success('SYH 选择 ' + {'direct': 'Direct', 'split': 'Split'}[decision['selected_plan']])
            else:
                st.warning('当前约束下无可行方案。')
            st.dataframe([{
                '方案': row['plan_type'].title(),
                '完整预计费用 USD': row['estimated_total_cost_usd'],
                '约束原因': ' · '.join(row.get('reasons', [])),
            } for row in decision['plan_comparison']], hide_index=True)
        if rows:
            st.dataframe(rows, hide_index=True)
        else:
            st.info('当前没有符合筛选规则的候选模型。')
        st.write('模型排除原因')
        st.json(rejected)
        return True
    except (ValueError, KeyError, TypeError, AttributeError) as exc:
        st.error(f'模型比较数据无效：{exc}')
        return False


def render_theoretical_comparison(matrix, *, key='theoretical', st=None):
    if st is None:
        import streamlit as st
    st.caption('理论比较使用目录质量证据和单价。待定表示仍有维度需要证据。')
    sid = st.selectbox('选择要比较的任务', list(matrix['tasks']), key=key)
    task = matrix['tasks'][sid]
    labels = {'qualified': '达到参考门槛', 'provisional': '待定', 'excluded': '排除'}
    st.dataframe([{
        '型号': row['model_id'],
        '状态': labels[row['status']],
        '缺少证据': ' · '.join(row['pending_reasons']),
        '排除原因': ' · '.join(row['exclusion_reasons']),
        **row['quality_scores'],
        '窗口 Tokens': row['context_window_tokens'],
        '输入 USD / 百万 Tokens': row['pricing']['input_usd_per_1m'],
        '输出 USD / 百万 Tokens': row['pricing']['output_usd_per_1m'],
        '单价核对日期': row['price_date'],
    } for row in task['models']], hide_index=True)
