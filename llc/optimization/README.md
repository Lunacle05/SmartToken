# 优化与 SYH 接入

solver.py 复用 syh.src.optimizer 的唯一求解器，比较 Direct 与完整 Split 的全部预测费用。仓库布局从上层根目录导入 SYH，服务器功能布局从同层 syh/ 导入。

## 四参数入口

`optimize(run_request=..., task_plan=..., prediction_matrix=..., candidate_matrix=...)` 返回冻结 OptimizationDecision。

- RunRequest、TaskPlan、CandidateMatrix、PredictionMatrix 使用 JSON V1.0。
- CandidateMatrix 包含 eligible_models/rejected。旧交付的 candidates 数组需要先经 Catalog 生成冻结矩阵。
- PredictionMatrix 每行须有 input_tokens_est 和 output_tokens_est，覆盖所有候选组合。LLC 原生输出只包含输出预测时，使用 syh.src.llc_handoff 及与执行一致的完整输入计数进行适配。
- SMARTTOKEN_MODELS_PATH 指向裸数组 Catalog JSON。SMARTTOKEN_QUALITY_POLICY_PATH 可指向已评审的质量规则。
- SMARTTOKEN_INPUT_INCLUDES_CONTEXT 默认为 1。另计依赖费用时配置为 0。
- 未知质量默认拒绝。SMARTTOKEN_INTEGRATION_ALLOW_UNKNOWN_QUALITY 默认为 0，联调例外需明确批准并记录。

build_optimization_input 保留旧数组交接的读取支持，同时接受冻结 eligible_models。完整契约、候选覆盖、质量、窗口及预算由求解器验证。

## 服务器真实组件入口

运行 bash scripts/start-syh.sh，监听 127.0.0.1:8200。Web 网关的认证 POST /api/v1/run 转发至此，返回 RunResult。该服务加载真实 ML/DL 小权重、官方固定版本 Qwen tokenizer、本地 Ollama 单任务调用、YJR 筛选和 SYH SQLite 账本。

消息模板沿用 LLC 的 server/prompts.js。调用前按实际消息重新计数，调用后按 provider Usage 记录。Qwen 的预测 ID qwen3-8b 与部署名 qwen3:8b 显式对应。未来模型需单独配置并验证。

## 预测与费用范围

原 pipeline.py 的复核及 pending 行为保留。服务器 RunService 使用已通过 ML audit 的计划，并从已有任务指令产生 DL 预测。未知的未来输出通过 SYH 上下文预测及生成上限预留处理，predictor_version 标记 instruction-only-context-forecast-v1，执行时使用真正的上游输出。

当前 Ollama 单模型逐 Token API 费用为零，GPU 租金另计。同价时默认选 Direct。Split Runner 的专门验收记录由测试脚本明确标注手工审核计划和强制选择范围。

needs_review、未知质量、超窗口、超预算、未知 Usage 都有明确停止路径。完整独立质量评估、多模型成本对照与正式 A/B/C 实验仍按团队验收完成。
