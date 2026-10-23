# SYH 优化与执行规则 · 第一阶段实现

依据：本包 `plan_v1.7.md`、`upstream_v1.7.md` 与原始 `fixtures/`。
原始 JSON 不改名、不改版本，不向 RunRequest 添加上游矩阵字段。Catalog 沿用裸数组。
本实现为 2026-10-25 接口评审候选，不代表团队已签收冻结。

## 目标与可行性

对 Direct 单任务与 TaskPlan 给定的 2–4 步 Split 分别精确求解，每步选择一个候选模型。
预测已含上下文时使用可分离目标直接求最优；另计上下文时使用拓扑分支定界及安全同价剪枝。
数学定义、剪枝依据和验证方法见 `SOLVER_DESIGN.md`。
SYH 不生成另一套任务拆分，不训练 ML/DL，也不构造额外的 2/3/4 步任务计划。
目标为完整预计 USD 最低；费用相同优先 Direct，同方案内按 subtask_id 排序后的 model_id 元组稳定选择。
使用 Decimal 累加，到输出 JSON 时转数值，不提前按美分舍入。
不以少 Token 等同低美元成本。

模型必须属于对应 eligible_models、存在于统一 Catalog、可调用、支持文本，且满足上下文窗口。
V1 执行器仅支持文本输出；带 multimodal 的任务保守拒绝；agents 在本地临时约束中要求工具支持。
质量语义由 YJR 的 `is_feasible(subtask, model, constraints) -> (bool, reason)` 注入替换。
可用性、当前执行器支持的模态/工具能力与窗口限制始终先检查；质量回调不能绕过这些执行条件。
临时校验位于 SYH solver 中，不冒充 YJR 已交付的约束实现。
未知质量默认拒绝；只有明确的 Mock 服务允许未知质量。
数值阈值/来源通过内部 CostPolicy 注入；不混合不明尺度，不把 quality_priority 映射成虚构质量分。
三种偏好字段均接受，但目前仍在同一可行域内最小化成本；差异化质量策略待 YJR 提供可验证规则。

## 费用口径

单次费用 = (input_tokens × input_usd_per_1m + output_tokens × output_usd_per_1m) / 1,000,000。

完整预测 = 每步预计费用之和 + planner + merge + 尚未包含的上下文传递 + 重试储备。
重试储备按每步以及 merge 最多 max_retries 次完整重做保守计入；planner 已发生，不重复预留重试。
planner/merge 未启用时是真正没有该调用，费用为零；启用时必须显式给出内部 ExtraCall 数值。
planner 的真实 usage receipt 必须交给 Runner，否则拒绝执行。Merge 只针对 Split。
Catalog 和内部 CostPolicy 在 analyze 前校验；非有限价格/质量门槛、错误字段类型均在调用前拒绝。
收费 Planner 在 analyze 前检查可用性、窗口与配置 Token 的预算，并先记录 call_started。
该检查使用 ExtraCall 的配置输入/输出量，不能替代 LLC 的精确消息计数或供应商端输出上限。
LLC/LY 必须确认 Planner 的输入不会超过该预留，且输出上限被实际执行；否则需先关闭该可选调用。
未发起 Planner 就被前置检查拒绝时费用为零；已发起但缺失/畸形/多份歧义回执时费用未知，不重复累计回执。
不可执行的 Merge 仅淘汰 Split，Direct 仍可参与比较；不可执行的 Planner 影响所有方案。

`input_includes_context=True` 表示 LLC 输入预测已包含依赖结果和消息封装，不再重复加费。
False 时按 input_refs 中前驱预测输出加入下游输入成本和窗口检查。
不同模型 Tokenizer 的转码差异仍需 LLC 校准，不能把输出 Token 数当成跨模型精确计数。
仓库 README 第 5.1 节明确 T_in 应含系统指令、依赖结果和必要上下文，因此默认采用已包含语义。
10/25 仍需与 LLC 确认其实际 Predictor 遵循这一约定，不额外重复加计上下文。

## Runner 与账本

按 depends_on 拓扑顺序串行执行，先满足依赖再从 input_refs 传入原 Prompt / 上游输出。
消息构建和 Token 计数回调由 LLC 注入；SYH 只组织上下文，不维护供应商 SDK 或真实 Prompt 模板。
每次调用前重数当前消息输入，并以 generation.max_output_tokens 预留本次最高输出费用和上下文。
同时为尚未执行步骤预留预测输入加配置输出上限的费用，并为启用的 Merge 预留费用。
上游预测误差可能使后续步骤停止，不保证整个流程必能在预算内完成；预测可行但执行预留不足时会明确拒绝。
供应商若返回超过预留的计费用量，保留真实超支并立即停止，不截断或改写账本。

只把 usage_source=provider 且用量齐全的结果计为实际美元；estimated/unavailable 的实际成本为 null。
一旦缺真实用量，停止后续调用与重试，保留 Trace 和 reported_* 供检查。
失败但已计费的调用同样入账；重试由 Runner 显式决定，不能在 Adapter 隐藏发生。
重试沿用已选模型；暂不自动重选模型，后续回退必须重新满足约束/预算后接入。
异常/畸形响应保留一条未知用量的失败尝试，绝不当作免费失败。
启用 Merge 时，LLC Adapter 需声明并实际执行内部 merge_max_output_tokens 上限；不修改冻结的 merge_with_llm 签名。
规划回执在 analyze 完成或抛异常后收集。即使预测/优化失败，已发生的 Planner 费用仍进入 RunResult。
声明规划调用但缺回执时，总费用为 null 并停止执行。

任务调用含重试写入 execution_trace；planner/merge 写入 overhead_trace 和 JSONL，
其费用仅计入 actual_overhead_cost_usd。避免在两处加总。
总实际费用 = SUM(execution_trace.actual_cost_usd) + actual_overhead_cost_usd；任一必要项未知则总额 null。
正常的最终答案为 DAG 终点输出拼接，或调用 LLC merge_with_llm；quality_check_passed 始终 null，直到接入可靠评价。

失败保留已完成步骤及费用，final_answer=null；无可行解不调用模型。
统一失败响应沿用规范 4.7 的 error 对象；plan_comparison.reasons、usage_source、reported_*、overhead_trace
是规范要求的拒绝解释/来源/额外调用可追溯信息，本地补充形态待上下游评审，核心字段不变。
本地补充错误码 USAGE_UNAVAILABLE、CONTEXT_TOO_SMALL、UPSTREAM_NOT_CONFIGURED 同样需接口评审确认。

## 后端与边界

POST /api/v1/run 的 HTTP body 仅为 V1.0 RunRequest，返回 RunResult 或规范错误响应。
Decision 及每次调用进入 JSONL；RunService 通过构造函数注入 LY/YJR/LLC 组件。
syh.app.api 默认没有上游实现，返回 503，避免真实入口静默使用 Mock。
syh.app.mock_api 明确启用 Mock，输出不能用于实验结论。

RunService 默认提供进程内防重；Mock API 和 runtime_api 默认启用单机 SQLite 持久化防重。
相同 request_id 和内容返回缓存结果（包括已失败结果），不同内容返回 REQUEST_ID_CONFLICT / HTTP 409。
仍运行或中断的记录返回 RUN_IN_PROGRESS / HTTP 409；不会自动重放可能计费的调用。
每次外部调用前先持久化 call_started；结果返回后记录执行/费用。数据库无法持久化时停止后续操作。
catalog_snapshot 保存本次价格，防止模型表后来变化导致历史账目无法核对。SQLite 为权威日志，JSONL 为附加导出。
传给上游的请求、计划、候选与生成参数以及质量回调参数均为副本，防止回调修改本次预算或定价依据。
查询工具还交叉核对 call_started、execution/overhead 与最终 RunResult；漏回执、重复回执、身份错配与结果分歧会报告失败。

当前限制：无流式/并发 DAG 调度、无自动重选模型、无多机器分布式锁或自动断点续跑。
目前面向本地联调；正式公开服务仍需身份验证与日志留存配置。真实模型调用尚未验收。
