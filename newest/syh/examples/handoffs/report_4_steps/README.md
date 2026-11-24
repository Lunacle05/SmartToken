# report_4_steps · Mock 输入

场景：根据给定销售额100、120整理数据，计算增长率，解释变化，输出中文JSON总结。

依赖：T1 ← 原始输入；T2 ← T1；T3 ← T1, T2；T4 ← T2, T3。此案例有 4 个拆分步骤，并提供 Direct 对照。
目录中的计划、预测和响应都是合成数据，输出文本不代表经过验证的答案。

从仓库根目录执行：

```powershell
python -m syh.handoff validate syh/examples/handoffs/report_4_steps
python -m syh.handoff run syh/examples/handoffs/report_4_steps --mock --output-dir syh/logs/readme-report_4_steps
```

[历史回放结果](../../handoff_results/report_4_steps/README.md) · [案例索引](../README.md)
