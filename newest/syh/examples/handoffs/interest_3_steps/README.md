# interest_3_steps · Mock 输入

场景：计算本金1000年利率5%的三年复利，解释公式并翻译为英文。

依赖：T1 ← 原始输入；T2 ← T1；T3 ← T1, T2。此案例有 3 个拆分步骤，并提供 Direct 对照。
目录中的计划、预测和响应都是合成数据，输出文本不代表经过验证的答案。

从仓库根目录执行：

```powershell
python -m syh.handoff validate syh/examples/handoffs/interest_3_steps
python -m syh.handoff run syh/examples/handoffs/interest_3_steps --mock --output-dir syh/logs/readme-interest_3_steps
```

[历史回放结果](../../handoff_results/interest_3_steps/README.md) · [案例索引](../README.md)
