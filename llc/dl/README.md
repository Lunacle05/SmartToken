# DL 算法目录（待接入）

这个目录预留给 Token Predictor、模型基线、训练与推理代码。当前前端的 DL 预测展示使用演示数据，**这里没有已训练预测器，也没有真实预测 API**。

后续实现建议把数据处理、训练、模型与测试分目录管理，并记录数据版本、训练/测试划分和 MAE/RMSE。模型权重、大型数据集与缓存不要提交到 Git。预测输出需覆盖每个可用的 `subtask_id × model_id` 组合，接口约定见 `../frontend/docs/FRONTEND_ML_DL_INTEGRATION.md`；Node 网关预留 `DL_TOKEN_SERVICE_URL` 与 `DL_MODEL_POOL_SERVICE_URL`。真实 Token 用量由执行时 Ollama 的 `usage` 提供，不能拿预测值替代。
