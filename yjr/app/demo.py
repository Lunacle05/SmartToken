"""Launch from repository root: python -m streamlit run yjr/app/demo.py"""
import json
from pathlib import Path
import streamlit as st
from yjr.app.components.dag_view import render_dag
from yjr.app.components.request_input import render_request_input
from yjr.app.components.model_comparison import render_model_comparison

st.title('YJR TaskPlan DAG · Mock 演示')
st.warning('仅演示组件；没有真实模型调用、价格或质量验收。')
path = Path(__file__).resolve().parents[1] / 'fixtures' / 'TaskPlan.mock.json'
raw = st.text_area('TaskPlan JSON（可编辑依赖以检查错误）', path.read_text(encoding='utf-8'), height=260)
try:
    plan = json.loads(raw)
    render_dag(plan)
except (ValueError, TypeError) as exc:
    st.error(f'JSON 解析失败：{exc}')

st.subheader('输入页组件预览')
st.caption('生成冻结 RunRequest；LY 的 analyze 与主 API 由集成页面注入，预览不会生成新的任务计划。')
request = render_request_input()
if request is not None:
    st.json(request)

st.subheader('模型比较组件 · Mock 基础')
root = path.parent
mock_plan = json.loads(path.read_text(encoding='utf-8'))
render_model_comparison(mock_plan,
                        json.loads((root / 'CandidateMatrix.mock.json').read_text(encoding='utf-8')),
                        json.loads((root / 'models.mock.json').read_text(encoding='utf-8')))
