"""Read-only Streamlit DAG component over the frozen LY TaskPlan."""
from yjr.src.plan_validation import validate_plan
from syh.src.contracts import ContractError


def dot_source(plan):
    return _dot_source(validate_plan(plan))


def _dot_source(tasks):
    lines = ['digraph TaskPlan {', 'rankdir=LR;', 'DIRECT [shape=box];']
    # Validated IDs only, never interpolate untrusted instructions into DOT.
    for task in tasks:
        sid = task['subtask_id']
        lines.append(f'{sid} [shape=box];')
        for dep in task['depends_on']:
            lines.append(f'{dep} -> {sid};')
    lines.append('}')
    return '\n'.join(lines)


def render_dag(plan, *, key='dag', st=None):
    if st is None:
        import streamlit as st
    try:
        ordered = validate_plan(plan)
        dot = _dot_source(ordered)
    except (ContractError, TypeError, KeyError, ValueError) as exc:
        st.error(f'TaskPlan 无效：{exc}。请检查任务 ID、依赖、输入引用及八维标签。')
        return False
    st.caption(f"request_id: {plan['request_id']} · DIRECT 是独立备选方案")
    st.graphviz_chart(dot)
    if ordered:
        st.caption('子任务拓扑顺序 ' + ' → '.join(task['subtask_id'] for task in ordered))
    tasks = [plan['direct_task']] + ordered
    sid = st.selectbox('查看任务详情', [t['subtask_id'] for t in tasks], key=f'{key}_task')
    task = next(t for t in tasks if t['subtask_id'] == sid)
    st.text(task['instruction'])
    st.write('八维标签：' + ', '.join(task['dimensions']))
    confidence = task.get('dimension_confidence', {})
    if confidence:
        st.write('LY 分类置信度 ' + ', '.join(f'{d} {confidence[d]:.2%}' for d in task['dimensions'] if d in confidence))
    st.write('依赖：' + (', '.join(task['depends_on']) or '无'))
    st.write('输入引用：' + (', '.join(task['input_refs']) or '无'))
    st.json(task)
    return True
