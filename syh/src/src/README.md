# SYH 核心实现

数据流：LY TaskPlan → YJR 候选 → LLC 预测 → 优化决策 → Runner 调用 LLC → RunResult。

- `contracts.py`：冻结 JSON、DAG、候选覆盖、模型配置和用量校验。
- `service.py`：RunService 依赖注入与主链路，规划前预算检查。
- `handoff.py`：按固定文件名读取上游交付包，不执行交付方脚本。
- `run_store.py`：进程内/SQLite 防重与日志；中断请求不会自动重放。
- `reconcile.py`：按价格快照对账，并核对调用起点、回执和最终结果。
- `mocks.py`：测试替身，不是真实 ML/DL 或供应商 Adapter。
- [optimizer](optimizer/README.md)：模型分配与 Direct/Split 选择。
- [workflow_runner](workflow_runner/README.md)：执行、预算与费用记录。

从仓库根目录运行 `python -m syh.verify` 验证行为；接入说明见 [联调手册](../docs/INTEGRATION_RUNBOOK.md)。
此目录不维护第二套模型 SDK、真实提示词或价格表。
