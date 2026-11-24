"""Read saved TaskPlan and V1.0 handoffs in Streamlit."""
import json
from pathlib import Path

import streamlit as st

from syh.src.contracts import require
from syh.src.optimizer.plan_selector import choose_execution_plan
from syh.src.optimizer.solver import assign_models
from yjr.app.components.dag_view import render_dag
from yjr.app.components.model_comparison import render_model_comparison, render_theoretical_comparison
from yjr.app.components.request_input import analyze_request
from yjr.src.model_catalog.real_catalog import RealCatalog
from yjr.src.plan_validation import validate_plan


REPO = Path(__file__).resolve().parents[2]
LY_REQUEST = REPO / 'ly/ly/fixtures/RunRequest.json'
LY_PLAN = REPO / 'ly/ly/experiments/gold_test_v1/smoke_task_plan_active_learning_targeted.json'


def uploaded_json(label):
    uploaded = st.sidebar.file_uploader(label, type=['json'])
    if uploaded is None:
        return None
    value = json.loads(uploaded.getvalue().decode('utf-8-sig'))
    if value is None:
        raise ValueError(f'{label} 必须包含 JSON 对象或数组。')
    return value


def review():
    st.title('SmartToken 任务与候选审阅')
    source = st.sidebar.radio('任务计划来源', ['LY 已保存输出', '上传 TaskPlan'])
    try:
        if source == 'LY 已保存输出':
            request = json.loads(LY_REQUEST.read_text(encoding='utf-8'))
            plan = json.loads(LY_PLAN.read_text(encoding='utf-8'))
            st.caption('读取 LY 仓库中已保存的 Active Learning 样例。')
        else:
            plan = uploaded_json('TaskPlan')
            if plan is None:
                st.info('上传 TaskPlan JSON 后查看 DAG 与候选。')
                return
            request = uploaded_json('RunRequest（可选）')

        if request is None:
            validate_plan(plan)
        else:
            analyze_request(request, lambda _: plan)
            require(plan['direct_task']['instruction'] == request['original_prompt'],
                    'DIRECT instruction does not match the RunRequest prompt')
            st.text(request['original_prompt'])
            st.caption(f"预算 USD {request['constraints']['budget_usd']}")

        catalog = RealCatalog()
        candidates = uploaded_json('CandidateMatrix（可选）')
        models = uploaded_json('Model Catalog（可选）')
        predictions = uploaded_json('PredictionMatrix（可选）')
        decision = uploaded_json('OptimizationDecision（可选）')
        if candidates is None:
            if models is not None:
                raise ValueError('导入 Model Catalog 时请一并提供 CandidateMatrix。')
            candidates = catalog.filter_candidates(plan)
            if decision is None and predictions is None and request is not None:
                if not any(candidates['eligible_models'].values()):
                    empty = dict(schema_version='1.0', request_id=plan['request_id'],
                                 predictor_version='empty-candidate-set', predictions=[])
                    allocations = assign_models(plan, candidates, empty, request['constraints'], catalog.models,
                                                request=request, policy=catalog.cost_policy(),
                                                is_feasible=catalog.is_feasible)
                    decision = choose_execution_plan(request, allocations)
                    st.caption('本地 SYH 约束检查。当前候选集为空。')
        if models is None:
            models = catalog.models
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        st.error(f'无法读取审阅数据：{exc}')
        return

    dag, official, theoretical = st.tabs(['任务 DAG', '正式候选与费用', '理论模型比较'])
    with dag:
        render_dag(plan, key='review_dag')
    with official:
        render_model_comparison(plan, candidates, models, predictions, decision)
    with theoretical:
        render_theoretical_comparison(catalog.theoretical_candidate_matrix(plan))


review()
