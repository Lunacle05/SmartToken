# simple_direct · Mock 输入

场景：计算2加3。

依赖：仅 DIRECT，subtasks 为空。此案例有 0 个拆分步骤，并提供 Direct 对照。
目录中的计划、预测和响应都是合成数据，输出文本不代表经过验证的答案。

从仓库根目录执行：

```powershell
python -m syh.handoff validate syh/examples/handoffs/simple_direct
python -m syh.handoff run syh/examples/handoffs/simple_direct --mock --output-dir syh/logs/readme-simple_direct
```

[历史回放结果](../../handoff_results/simple_direct/README.md) · [案例索引](../README.md)
