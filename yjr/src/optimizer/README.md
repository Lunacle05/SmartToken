# 约束回调

仅 `is_feasible(subtask, model, constraints) -> (bool, reason)`，没有求解器。复用 SYH 能力检查，并逐维检查 minimum_quality、quality_source 和未知值。完整预算、预测窗口及依赖组合继续由 SYH 唯一求解器核查。

内部策略须与 SYH CostPolicy 对齐。三种 quality_priority 不在缺乏证据时转成虚构的质量门槛。
