# ML 算法目录（待接入）

这个目录预留给任务拆分、维度分类与 TaskPlan 生成算法。当前前端的 ML 页面使用演示数据，**这里没有已训练模型或真实 ML 服务**。

后续实现建议把代码、训练脚本、测试和数据说明分别放入 `src/`、`scripts/`、`tests/`、`docs/`；原始数据、权重和虚拟环境不要提交到 Git。对外输出应遵守 `../frontend/docs/FRONTEND_ML_DL_INTEGRATION.md` 中的 `task_plans.json` 约定，并与负责该模块的组员确认最终字段。Node 网关预留 `ML_PLAN_SERVICE_URL` 转发地址；接入前不要将示例计划显示为真实预测。
