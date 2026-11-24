# 可复用 DAG 组件

11/07 前新增 request_input.py：render_request_input 返回冻结 RunRequest，analyze_request 注入 LY 入口并校验返回计划。model_comparison.py 提供 comparison_rows 与 render_model_comparison，读取候选/模型/可选预测与决策，不负责选择模型。单任务费用复用 SYH usd 函数；缺少预测显示未知。

`render_dag(plan, key='dag', st=None)` 接受原始 TaskPlan；返回 bool，非法数据显示可理解错误。`dot_source(plan)` 可独立测试，复用 SYH V1.0 契约。图中只有经校验的任务 ID，任务文字在详情区显示，避免 DOT 注入。DIRECT 独立显示，与 Split DAG 不连边。
