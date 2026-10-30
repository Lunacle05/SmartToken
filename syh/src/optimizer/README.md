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
