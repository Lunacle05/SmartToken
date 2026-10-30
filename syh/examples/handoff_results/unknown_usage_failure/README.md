# unknown_usage_failure · 历史 Mock 结果

模拟调用缺失真实用量后停止，总费用应为 null，不得当作零费用。

输入见 [sales_2_steps](../../handoffs/sales_2_steps/README.md)。本目录不是供应商实测记录，不能据此宣称质量或真实节省。

重新回放（仓库根目录执行，输出到新位置）：

```powershell
python -m syh.handoff run syh/examples/handoffs/sales_2_steps --mock --mock-failure --output-dir syh/logs/readme-unknown_usage_failure
```

运行时间和解释可能随代码更新而变化；本目录保留原阶段证据。[结果索引](../README.md)
