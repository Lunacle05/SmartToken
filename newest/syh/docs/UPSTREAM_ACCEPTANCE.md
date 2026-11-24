# LY / YJR → SYH 离线接入验收

2026-11-08。上游基线为 SmartToken 的 `8a66a70`。从仓库根目录执行：

```powershell
python -B -m syh.verify_upstream
```

报告默认保存至 `syh/logs/upstream-acceptance.json`。[本次验收记录](upstream-acceptance-2026-11-08.json)包含 YJR 的 CandidateMatrix、SYH 的 OptimizationDecision、RunResult 和账本核对结果。

三组用例均读 `ly/ly/fixtures/RunRequest.json` 和 `TaskPlan.json`。每组只为请求及计划加唯一 ID 后缀，保留 LY 的三步 DAG 和 Direct 候选。预测矩阵按候选生成合成用量。Adapter、输入计数及调用回执使用 SYH 测试替身，因此报告中的实际费用字段和 provider 用量来源模拟成功回执。真实调用数为零。

- **Direct**：YJR 以 Mock Catalog 筛选，Direct 预计 0.000124 USD，Split 预计 0.001680 USD。选 Direct，一次模拟调用，模拟回执费用 0.000555 USD。
- **Split**：同一 DAG 和 Mock Catalog，Direct 预计 0.001660 USD，Split 预计 0.000372 USD。选 Split，执行顺序为 T1 → T2 → T3，逐步验证上游输出传递。三次模拟回执合计 0.001665 USD。
- **无候选**：加载 YJR 的 RealCatalog 和对应质量规则。当前七个型号均未获准执行，Direct 和三个子任务候选池均为空。优化返回 infeasible，Runner 返回 NO_FEASIBLE_PLAN，调用数和账本费用均为零。

实际 LY 模型推理验收需要适配仓库中的嵌套模块路径，并获取模型包和运行依赖。真实模型联调需要 LLC 提供单任务 Adapter、输入计数、归一化 Usage 和完整预测矩阵，并与 YJR 确认可调用模型的 ID、价格及质量规则。先接通一条真实调用并对账，再执行 V1.7 的 10 条真实端到端案例。
