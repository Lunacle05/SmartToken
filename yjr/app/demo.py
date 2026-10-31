"""Launch from repository root: python -m streamlit run yjr/app/demo.py"""
import json
from pathlib import Path
import streamlit as st
from yjr.app.components.dag_view import render_dag

st.title('YJR TaskPlan DAG · Mock 演示')
st.warning('仅演示组件；没有真实模型调用、价格或质量验收。')
path = Path(__file__).resolve().parents[1] / 'fixtures' / 'TaskPlan.mock.json'
raw = st.text_area('TaskPlan JSON（可编辑依赖以检查错误）', path.read_text(encoding='utf-8'), height=260)
try:
    plan = json.loads(raw)
    render_dag(plan)
except (ValueError, TypeError) as exc:
    st.error(f'JSON 解析失败：{exc}')
