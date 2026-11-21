# 下一阶段上游交付与联调入口

当前日期：2026-10-23。接口评审节点：10/25；MVP 真实调用节点：10/30；最终 DDL：11/25。

## 现在可以独立继续

SYH 已支持从真实交付文件夹直接读取 8 份 V1.7 文件、验收、优化及 Mock 回放。
6 份独立合成任务覆盖 2/3/4 步串行依赖、分支后汇合、简单 Direct。
所有任务计划、预测、调用文本均明确为 Mock，不替代 LY 的任务模型或 LLC 的预测器。

交付目录文件名保持原清单：

```text
01_run_request.json
02_task_plan_LY.json
03_models_YJR.json
04_candidate_matrix_YJR.json
05_prediction_matrix_LLC.json
06_call_llm_input_SYH.json
07_llm_call_result_success_LLC.json
08_llm_call_result_failed_LLC.json
```

运行 `python -m syh.handoff validate 交付目录`；退出码 0 表示本地字段/引用验收通过，2 表示文件/契约失败。
验收不等于真实算法或质量签收。优化/执行业务无解或失败时返回码为 1。
JSON 不允许重复键、NaN、Infinity；缺失用量沿用 null，不改为零。
交付方附带的脚本不会被自动执行；原 validate_handoff.py 保持不变。
原脚本要求 subtasks 至少一项，不能验收空列表的 Direct-only；新验收器依据 V1.7 支持简单任务不拆分。

## LY：从静态文件走向可运行入口时需要

1. `analyze(request) -> TaskPlan` 的 Python 模块路径、调用方式、依赖与启动说明。
2. 5 个不同复杂 Prompt 和 1 个简单 Direct 的真实函数输出；使用相同 request_id，保留 direct_task。
3. depends_on / input_refs 的合法关系，维度及置信度遵循 V1.0；任务不得超出原 Prompt。

10/25 可先交同格式 Mock；不要求等训练完成才联调。
LY 尚未交真实代码时，SYH 使用文件回放，不自行训练或替代 Task Decomposer。

## LLC：10/30 首次真实调用前需要

1. `call_llm(model_id, messages, generation, request_id, subtask_id)` 的可导入模块与至少一款可调用 model_id。
2. 按 07/08 样例返回成功/失败响应，真实 provider Usage 或明确 estimated/unavailable，不隐藏重试。
3. LLC 的消息构建函数和当前模型输入 Token 计数函数的调用说明，便于 Runner 传上下文及调用前预算检查。
4. `predict_tokens(task_plan, candidates, settings)` 的可运行 Mock 函数或阶段预测器，覆盖含 DIRECT 的全部候选组合。
5. 确认 input_tokens_est 含消息封装与依赖上下文。若使用 Planner/Merge，另交费用可追溯的 Usage receipt / 合并函数。
   Merge 启用时，Adapter 另声明内部 merge_max_output_tokens，并确保实际调用遵守该上限；冻结 JSON 与 merge_with_llm 签名不变。
   Planner 回执读取函数需在 analyze 抛异常时仍能返回已发生调用的 Usage，防止失败时丢账。
   Planner 启用前确认 ExtraCall 配置中的输入预留和输出上限；SYH 会在 analyze 前检查预算/窗口，LLC/LY 负责实际遵守该预留。
   当前仅允许一个明确的 Planner 调用；回执重复或无法对应本次调用时停止执行并保留未知费用。

API 密钥在本机环境变量或安全凭据系统配置，不发聊天、不提交仓库；SYH 不另接供应商 SDK。
前四项足以开始最小真实链路，Planner/Merge 未启用时无需等待它们。

## YJR：保守规则替换时需要

1. 与 LLC model_id 一致的 models.json：真实价格、价格日期、可用性、窗口和能力依据。
2. `filter_candidates(task_plan)` 与 `is_feasible(subtask, model, constraints) -> (bool, reason)`。
3. 质量分数的来源、尺度、门槛与未知质量策略。当前真实模式默认拒绝未知质量，不把 Mock 放行带入真实运行。

## 验收与结果位置

`syh/examples/handoff_results/` 提供六个成功回放及一个缺失 Usage 失败回放，包含：
OptimizationDecision.json、RunResult.json、handoff_report.json、calls.mock.jsonl。
它们全部是 Mock 证据；source_sha256 可追溯输入文件。
真实交付通过结构验收后，再以真实函数/模型调用验证并由主责签收，才进入 ACCEPTED。
