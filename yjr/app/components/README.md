# 可复用 DAG 组件

`render_dag(plan, key='dag', st=None)` 接受原始 TaskPlan；返回 bool，非法数据显示可理解错误。`dot_source(plan)` 可独立测试，复用 SYH V1.0 契约。图中只有经校验的任务 ID，任务文字在详情区显示，避免 DOT 注入。DIRECT 独立显示，与 Split DAG 不连边。
