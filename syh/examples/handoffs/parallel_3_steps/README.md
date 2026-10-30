# parallel_3_steps · Mock 输入

场景：分别计算10到20的增长率与20到30的增长率，然后比较结果。

依赖：T1 ← 原始输入；T2 ← 原始输入；T3 ← T1, T2。此案例有 3 个拆分步骤，并提供 Direct 对照。
目录中的计划、预测和响应都是合成数据，输出文本不代表经过验证的答案。

从仓库根目录执行：

```powershell
python -m syh.handoff validate syh/examples/handoffs/parallel_3_steps
python -m syh.handoff run syh/examples/handoffs/parallel_3_steps --mock --output-dir syh/logs/readme-parallel_3_steps
```

[历史回放结果](../../handoff_results/parallel_3_steps/README.md) · [案例索引](../README.md)
