# 完整费用优化与方案选择

输入为 TaskPlan、CandidateMatrix、PredictionMatrix、models.json 和 RunRequest；输出供方案选择器组装为 OptimizationDecision。

- `costs.py`：Decimal 美元费用计算；内部 CostPolicy 配置规划、汇总、上下文、重试和质量门槛。
- `solver.py`：预测含上下文时可分离精确求解；另计上下文时采用拓扑分支定界。
- `plan_selector.py`：比较完整费用；同价优先 Direct，并输出具体选择原因。

只在上游给定计划和配置约束内求最优，不自动生成新拆分，也不保证最终答案质量。
未知质量默认拒绝；Mock 中的放行不能直接用于真实运行。

在仓库根目录运行：

```powershell
python -m unittest syh.tests.test_solver syh.tests.test_solver_search syh.tests.test_solver_properties -v
python -m syh.benchmark
```

数学定义、剪枝证明及限制见 [SOLVER_DESIGN](../../docs/SOLVER_DESIGN.md)。
# 11/20 质量/费用策略

objectives.py 定义同源 0..1 历史质量短板代理、三种目标及精确性价比比较；通过内部 CostPolicy 显式配置，不扩展冻结 JSON。routes.py 同时返回省钱、均衡、质量三种推荐，并说明重合。最新数学口径、离线数据范围及验证见 ../../docs/OFFLINE_TRADEOFF.md。
