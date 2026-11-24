# Workflow Runner

`runner.py` 的 `execute_plan()` 按 depends_on 拓扑顺序执行；每次实际调用均经过注入的 LLC Adapter。

执行前构建消息、重新计数输入、检查上下文及剩余预算；执行后接收 Usage，按 Catalog 价格记录真实费用。
任务和重试记入 execution_trace，Planner/Merge 记入 overhead_trace，避免重复计费。
用量缺失或仅为估算时，实际总费用为 null，并停止继续花费。

消息构建、Token 计数和真实调用由 LLC 提供；本目录负责顺序、预算和是否重试。
当前支持同模型显式重试，不支持自动换模型、并行 DAG 或自动断点续跑。
生产集成通过 RunService 使用该函数，以获得持久化防重和审计记录。

仓库根目录运行 `python -m unittest syh.tests.test_runner syh.tests.test_reliability syh.tests.test_preflight syh.tests.test_journal -v`。
详细费用口径见 [优化与执行规则](../../docs/optimizer_spec.md)。
