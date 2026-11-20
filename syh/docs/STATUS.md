# SYH 阶段记录

更新日期：2026-11-20（Asia/Shanghai）；最终 DDL：2026-11-25。以下早期验证数字保留为历史记录。

## 11/20 后续：零 API 离线与差异化策略

用户确认采用历史多模型离线评估及质量/费用取舍。已启用省钱 / 均衡 / 质量优先的不同目标；质量参考、价格推导仅用五模型共同训练题，本地 DL 生成输出 Token 缓存。32 道固定测试题的 96 条策略记录已生成，Split 模拟单列。SYH 116 项与前端五组通过；60 个随机 DAG × 三目标的前三名与独立穷举一致。详情见 OFFLINE_TRADEOFF.md。此交付不将离线候选标记为真实已部署模型，也不将模拟答案计为实际质量验收。

## 11/20 三条模型路径

已实现同约束内完整预计美元费用的前三名精确排名、独立展示 API 和网页路径卡片。每步包含模型 ID、具体任务功能、能力标签、依赖、Token 与费用；不足三条如实展示。原冻结 JSON 不变，预览不调用执行模型。SYH 107 项、前端 5 组通过，90 组独立穷举扩展至核对前三名。浏览器验证卡片和旧输入失效行为通过；上游质量筛选的淘汰原因直接传入用户视图。单模型部署、质量策略未区分、备选选择后执行及真实评测的未完成项详见 TOP_THREE_ROUTES.md。

## 11/18 LLC 接入进度

同源质量参考已补齐。已从当前 DL 对应的 LLMRouterBench 数据精确匹配 Qwen3-8B 的 15,527 条逐题评分，恢复四项训练部分的历史能力参考，其他四维保留未知。文件为 yjr/data/catalog/qwen3_dataset_quality.json，量化部署差异和口径详见 yjr/docs/QWEN_DATASET_QUALITY.md。

服务器合并已完成。单任务 Ollama Adapter、真实输入计数、RunService 工厂、冻结 API 网关及 SQLite 已部署。服务器 LLC 241 项、SYH 99 项回归通过。默认质量模式的 12 个拒绝路径均有对账记录且生成调用数为零。

用户随后明确要求继续，已在独立联调进程使用未评分 Qwen，完成三条真实 ML/DL Direct 链路及两个经审核的 Split Runner 专项。7 次调用计数与账本一致。独立答案核查四个场景通过，一个两期复利错误（应 121、输出 110）。至少十条完整真实自动端到端仍待 ML 复核和更多案例支持，详见 SERVER_INTEGRATION_2026_11_18.md。

补充部署准备已完成。提供 syh.server 的 check/serve/run、配置模板及 AutoDL 操作说明。本地全量 99 项测试和五项统一验收通过，部署 CLI 的 HTTP/重启防重/对账实跑通过。Linux 服务器与真实模型调用待连接后验证，见 AUTODL_PREPARATION.md。

已核对 02924a2 的预测交付，新增 LLC 原生结果到 SYH 冻结优化接口的适配。使用已保存的真实权重预测证据与合成输入计数进行求解验证，待复核、缺上下文、缺输入计数及规划回执的路径有明确阻断。

本地 Python 3.11 共 96 项测试通过，统一验收五项通过。LY 历史样例与 YJR 的 Direct、Split、无候选三路径复验通过。LLC 本地测试为 15/19，通过其余四项需 joblib/numpy。记录见 LLC_HANDOFF_2026_11_18.md 和 llc-handoff-verification-2026-11-18.json。

11/17 至少 10 条真实端到端仍待交付。后续需要精确模型 ID 的可执行候选、完整输入计数、单任务调用回执，并对齐依赖步骤预测与全流程预选的时序。

## 第六批：SYH 独立加固完成

- Python 3.11.14 与 3.14.3 各 91 项测试通过；保留 150 组独立穷举核对。
- 135 组预算压力模拟覆盖预测偏差、已计费重试和未知用量；独立整数微美元参考计算与执行结果一致。
- 加强剩余上下文转移费用下界：特定 4 步 × 8 候选困难案例从 4,681 个搜索节点降至 33 个，最优费用和分配与穷举一致。
- 修复日志写入失败后可能被误标为完成的问题；覆盖 SQLite 锁、日志导出失败、提交后确认丢失及重启防重。
- 提供四个独立手算案例及复现命令，见 ALGORITHM_WALKTHROUGH.md。
- 最新完整验收证据见 acceptance-stage6-py311/，另一个 Python 版本见 verification-stage6-py314.json。
- 本批全部使用 Mock，没有真实模型调用；冻结 JSON 与原始 fixtures 未修改。状态仍为 READY_FOR_REVIEW。

## 已完成：本地代码与 Mock 验证

状态 **READY_FOR_REVIEW**，尚无团队下游签收，因此不标记 ACCEPTED。

- 已读取 V1.7 分工计划及 SYH 上游交付清单；已解压原 Mock ZIP。
- 原包 validate_handoff.py 通过；fixtures 原 JSON 与校验脚本保持不变。
- 优化器接受原 TaskPlan / CandidateMatrix / PredictionMatrix / models.json，校验完整预测覆盖。
- 唯一枚举求解器比较 Direct 与给定的 2–4 步 Split；含全部启用开销、约束和无解理由。
- Runner 拓扑执行、传递上游上下文、调用前重数输入和预算预检、失败账本及显式重试可运行。
- FastAPI POST /api/v1/run 及依赖注入骨架可运行；显式 Mock 模式与未配置真实入口有不同状态。
- 单元/集成测试、5 条合成 Mock API 请求、60 组随机独立穷举核对已执行。
- 运行记录见 verification.json / test-results.txt；可复现样例见 examples/。
- 已整合用户提供的 SmartToken-main.zip：全部 SYH 代码位于仓库现有的小写 syh/；读取真实 README，确认 V1.7 与原依据一致。
- 已将导入调整为 syh.src / syh.app，从仓库根目录运行，避免与队友模块命名冲突。
- 畸形 Adapter 响应为 null 或数组时也保留未知用量的失败尝试，防止误记为零费用。
- 新增交付目录验收入口 `python -m syh.handoff`：按原 8 份 JSON 文件名读取，支持校验、优化和显式 Mock 执行。
- 新提供的微信附件与现有规范/Mock 内容一致；原始 JSON 和脚本未修改。
- 已补齐 5 个不同复杂 TaskPlan 与 1 个 Direct-only 的独立 Mock，并经文件加载器和 HTTP 入口执行验证。
- 新增无源码执行的 JSON 验收，拒绝重复键、非有限数值、ID/参数错配与非法用量。
- 全量及交付包验证记录见 verification-stage2.json；具体上游下一步清单见 UPSTREAM_NEXT.md。
- 第三阶段已补齐运行可靠性：同 ID 请求防重、单机 SQLite 持久化、并发冲突处理和重启后结果复用。
- 已修复 Planner 费用在上游失败时丢失的路径，并保留缺失 Usage 的未知账目。
- 调用前为后续步骤及 Merge 预留预算；费用按本次 Catalog 快照记录并可自动对账。
- 一键离线验证 `python -m syh.verify`，真实集成工厂入口和运行检查工具已备好。
- Python 3.11.14 与 3.14.3 各 55 项测试通过；本地 HTTP 启动/重复提交/重启/对账验证通过。记录见 verification-stage3-* 和 live-http-stage3.json。
- 第四批独立加固：Planner 调用前的配置/预算/窗口检查，记录调用起点；异常数值或歧义回执保留未知费用，不误记零或重复扣费。
- 模型硬约束不会被质量回调绕过；上游参数隔离，避免预算、价格或计划被回调意外修改。
- 日志、回执与最终账本交叉核对已实现；提供可重复运行的本地 HTTP 验收命令 `python -m syh.verify_http`。
- 最新 Python 3.11.14 / 3.14.3 各 73 项测试；合计 150 组独立穷举（原 60 + 新增 90），覆盖 2–4 步约束与费用。
- 最新记录见 verification-stage4-py311 / py314 和 live-http-stage4-py311 / py314；原始 fixtures 未修改。
- 第五批优化：默认上下文口径使用可分离精确求解，另计上下文时使用拓扑分支定界及同价剪枝；任务/候选顺序不会影响同价选择。
- 选择解释沿用 selection_reason，增加具体费用、预算和另一方案比较；没有增加冻结 JSON 字段。
- 新增 12 个随机 DAG × 3 策略的性质验证，以及 7 组独立性能/解析核对；新增数学模型与精确性说明 SOLVER_DESIGN.md。
- 当前 Python 3.11.14 / 3.14.3 各 83 项测试通过，保留 150 组独立成本核对；统一验收入口 `python -m syh.acceptance` 已实跑通过。
- 最新证据：acceptance-stage5-py311/（测试、HTTP、性能和汇总）、verification-stage5-py314；后续工作边界见 SYH_NEXT_STEPS.md。

## 2026-10-25：接口冻结评审

SYH 本地骨架就绪。仍需团队核对后签收：

1. LLC 确认 input_tokens_est 是否已包含依赖输出与消息封装；原 JSON 不加字段，以内部配置记录。
2. LLC 对接消息构建/精确计数回调，以及 planner receipts / 按需 merge 的可追溯接口。
3. YJR 提交真实 filter_candidates / is_feasible，确认质量来源、阈值尺度和未知质量策略。
4. LY / LLC / WYP 读取生成的 Decision 与 RunResult Mock，确认错误、来源、overhead_trace 补充记录。
5. 已通过终端克隆真实仓库并复验 31 项测试；SYH 代码通过 Git 提交/推送交付，仍需上下游读取样例签收。

## 下一节点：2026-10-30 MVP

SYH 可独立完成的本地枚举、API、Mock 流程已实现。
已从最初的 5 条 Prompt 冒烟请求扩展为 5 个不同复杂任务与 1 个简单 Direct 的独立交付包。
这些用例均为合成 Mock，不是 LY 的真实拆分，也不算实验数据。
至少 1 次真实模型调用尚未完成：需 LLC Adapter 及本机安全配置，不在聊天收集密钥。
接入真实上游后复测真实拆分与 Token 预测，不把 Mock 通过当作核心 ML/DL 验收。

后续仍按 V1.7：11/04 完整成本/约束验收 → 11/10 优化联调稳定 → 11/17 至少 10 条真实端到端
→ 11/21 支持至少 30 条 Prompt A/B/C → 11/23 文档/展示 → 11/24 冻结彩排 → 11/25 最终交付。

## 当前未完成与限制

- 已读取用户提供的真实仓库 ZIP 与 README；ZIP 未包含 AGENTS.md，也不含 Git 提交历史。
- 当前开发仓库位于 Desktop/Machine Learning/group project/SmartToken-integration-review；最新远程同步状态由 Git 记录确认。
- 团队目标 Python 3.11 已实际复验通过；上游新增依赖仍需进入同一环境联调。
- 真实 ML/DL、模型 API、质量评测、UI 和实验均未由本次 Mock 验证替代。
- JSON 核心字段 V1.0 不变；补充诊断与开销日志的本地表示须由上下游评审。
- 无自动模型重选、跨机器防重、自动断点续跑与并发 DAG 执行；预算预测不构成供应商超额计费的硬保证。
