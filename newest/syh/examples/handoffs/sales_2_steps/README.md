# sales_2_steps · Mock 输入

场景：写Python计算Q1=100、Q2=120的增长率，再用中文解释。

依赖：T1 ← 原始输入；T2 ← T1。此案例有 2 个拆分步骤，并提供 Direct 对照。
目录中的计划、预测和响应都是合成数据，输出文本不代表经过验证的答案。

从仓库根目录执行：

```powershell
python -m syh.handoff validate syh/examples/handoffs/sales_2_steps
python -m syh.handoff run syh/examples/handoffs/sales_2_steps --mock --output-dir syh/logs/readme-sales_2_steps
```

[历史回放结果](../../handoff_results/sales_2_steps/README.md) · [案例索引](../README.md)
