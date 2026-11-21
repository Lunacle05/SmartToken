"""Reusable RunRequest form; caller owns backend submission and LY analyze()."""
from syh.src.contracts import validate_request
from syh.src.contracts import envelope, require
from yjr.src.plan_validation import validate_plan


def analyze_request(request, analyze):
    """Inject LY's analyze; no local alternative decomposer and no API calls."""
    from copy import deepcopy
    validate_request(request)
    plan = analyze(deepcopy(request))
    validate_plan(plan)
    envelope(plan, request['request_id'])
    require(len(plan['subtasks']) <= request['constraints']['max_subtasks'], 'plan exceeds max_subtasks')
    return plan


def build_request(request_id, prompt, budget, quality, max_subtasks, allow_split):
    request = dict(schema_version='1.0', request_id=request_id, original_prompt=prompt,
                   constraints=dict(budget_usd=budget, quality_priority=quality,
                                    max_subtasks=max_subtasks, allow_split=allow_split),
                   generation=dict(temperature=0.2, max_output_tokens=1024))
    validate_request(request)
    return request


def render_request_input(*, key='request', st=None):
    if st is None:
        import streamlit as st
    with st.form(key):
        rid = st.text_input('request_id', value='demo-001')
        prompt = st.text_area('原始 Prompt', value='根据销售数据计算增长率并用中文解释')
        budget = st.number_input('完整工作流预算 USD', min_value=0.0, value=0.05, step=0.01)
        quality = st.selectbox('质量偏好', ['cost_first', 'balanced', 'quality_first'], index=1)
        count = st.number_input('最多子任务', min_value=1, max_value=4, value=4, step=1)
        split = st.checkbox('允许拆分', value=True)
        submitted = st.form_submit_button('生成请求预览')
    if not submitted:
        return None
    try:
        return build_request(rid, prompt, budget, quality, count, split)
    except ValueError as exc:
        st.error(f'请求无效：{exc}')
        return None
