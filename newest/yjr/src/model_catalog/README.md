# Catalog

真实目录入口为 real_catalog.py 的 `filter_candidates(task_plan)`，不需要额外配置参数即可直接注入 SYH。RealCatalog 加载真实配置和已固化的 LMSpeed 证据；unknown/估算分拒绝、同源校验、调用保持未验证。来源提取在 lmspeed.py。详细规则及生成输出见 yjr/docs/REAL_CATALOG.md。

原 catalog.py 的顶层 `filter_candidates(task_plan)` 也已默认转向真实目录；需要注入自定义 Catalog 时可显式传 catalog=，没有静默 Mock 回退。

`Catalog.load(path, minimum_quality=..., allow_unknown_quality=False)` 校验冻结裸数组；把绑定方法 `catalog.filter_candidates` 注入 SYH RunService 即满足单参数签名。

默认未知质量拒绝；Mock 才显式放行。完整 Token 预留未知时只做静态资格初筛，后续 SYH 负责预测窗口、预算与执行重计数。内部 token_reservations 是 `(task_id, model_id) -> (完整输入, 输出上限)`，不得加进 TaskPlan JSON。
