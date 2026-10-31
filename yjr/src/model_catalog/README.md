# Catalog

`Catalog.load(path, minimum_quality=..., allow_unknown_quality=False)` 校验冻结裸数组；把绑定方法 `catalog.filter_candidates` 注入 SYH RunService 即满足单参数签名。

默认未知质量拒绝；Mock 才显式放行。完整 Token 预留未知时只做静态资格初筛，后续 SYH 负责预测窗口、预算与执行重计数。内部 token_reservations 是 `(task_id, model_id) -> (完整输入, 输出上限)`，不得加进 TaskPlan JSON。
