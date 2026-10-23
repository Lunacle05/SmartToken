# SmartToken — 五人分工、阶段 DDL、验收标准与统一接口规范

> **版本：** V1.7（项目最终 DDL 提前至 2026-11-25；全员个人节点及团队里程碑同步压缩；人员职责和 JSON Schema V1.0 不变）  
> **原方案制定日期：** 2026-10-22  
> **本版修订日期：** 2026-10-23  
> **项目最终 DDL：** 2026-11-25  
> **项目类型：** Machine Learning for Business（5 人）  
> **依据：** `README_SmartToken.md`（2026-10-22）  
> **人员展示顺序：** LLC、LY、YJR、SYH、WYP（按前端/模型开发协作 → 优化集成 → 实验展示排列；并非模块实际调用顺序）

---

## 0. 项目目标与范围

### 0.1 一句话目标

用户输入复杂 Prompt 后，SmartToken 通过 **ML 子任务拆分 → 八维任务识别 → 候选模型筛选 → 子任务 × 模型 Token 预测 → 质量与预算约束优化 → 分配模型执行 → 汇总回答与真实费用 → Dashboard 评估**，寻找符合约束的完整工作流执行方案。

```mermaid
flowchart TD
    U[用户输入 Prompt + 预算/质量偏好] --> A[LY + YJR: ML 拆分 + 八维标签 + DAG]
    A --> C[YJR: 候选池 / 能力约束]
    C --> P[LLC: Token 预测 DL + 数据 + 基线]
    P --> O[SYH: 全流程最优化 + Direct/Split 最终选择]
    C --> O
    O --> E[SYH: Runner 调度 / LLC: LLM 调用与 Usage]
    E --> R[回答 + Trace + 真实 Token / 费用]
    R --> D[WYP: A-B-C 实验 / Dashboard]
    A -.前端输入与拆分.-> F[LY + YJR: Prompt/DAG 页面]
    P -.预测与执行展示.-> G[LLC + YJR: 结果页面]
    O -.优化协作.-> H[YJR: 约束检查 / 求解测试]
```

### 0.2 必做与选做

| 优先级 | 内容 | 判断是否完成 |
|---|---|---|
| P0 必做 | ML 多标签识别、实际子任务拆分、依赖 DAG | `TaskPlan` 合法、可执行，不将 8 个维度误认为 8 个子任务 |
| P0 必做 | 候选模型 Catalog 与静态维度能力参考 | 可按能力、模态、上下文和可用性筛选模型 |
| P0 必做 | 子任务 × 模型 Token 预测 | 所有候选组合有输出 Token 预测及评估结果 |
| P0 必做 | 成本与质量约束分配 | 能比较 Direct 与 Split；预算不可行时明确拒绝 |
| P0 必做 | 多步骤执行与上下文传递 | 真实调用模型，返回完整结果及用量日志 |
| P0 必做 | UI、Dashboard、基线实验及展示 | 可查看拆分、选择原因、实际成本/质量、对照实验 |
| P2 选做 | Prompt-specific 动态能力预测/校正 | 核心任务完成且时间允许才启动 |
| P2 选做 | Task-aware 上下文智能压缩 | 核心任务完成且时间允许才启动 |

**第一版范围锁定：** 支持简单 Prompt 不拆分、复杂 Prompt 拆成 **2–4 个子任务**；真实 Demo 优先使用 **3–5 个可实际调用模型**。必须保留 **Direct-Single-LLM** 方案，不能默认拆分必然更优。不要求通用自主 Multi-Agent，也不为了展示技术而强行引入强化学习。

**八维标签字段固定为：** `agents`、`coding`、`reasoning`、`knowledge`、`math`、`multilingual`、`multimodal`、`instruction_following`。它们是**可多选的能力维度**，不是互斥类别。

---

## 1. 五人具体分工

> **本章人员排序：LLC → LY → YJR → SYH → WYP。** 这是小组分工的展示顺序；运行时必须遵循 `LY.TaskPlan → YJR.CandidateMatrix → LLC.PredictionMatrix → SYH.OptimizationDecision/RunResult → WYP.Dashboard`。LLC 同时在执行阶段向 SYH 提供 LLM 服务。

### 1.1 LLC — **DL Token Predictor 主责 / API Adapter / 结果前端**

**主责：**（1）**DL Token Predictor 与全套 Token 训练数据**；（2）**全部 LLM 相关开发（唯一负责人）**：模型 API 接入、调用封装、Prompt 模板、可选的 LLM 规划兜底与 LLM 汇总、Token/Usage/费用日志、调用异常；（3）执行结果前端。**LLC 不承担八维分类/Task Decomposer 的 ML 主线，也不负责 SYH 的优化求解和 Runner 调度。**

**具体任务：**

1. 主责 xRouteBench 数据获取、清洗和模型版本统一；扩展 LLMRouterBench 时按数据源分开评估。**同一个原始 Prompt 的全部模型执行记录必须分入同一个训练/验证/测试组**。
2. 自行实现 Token 预测对照基线（任务维度 × 模型均值、XGBoost），与 DL 主模型使用同一数据划分；这些是**DL 效果比较所必需的实验基线**，不意味着把任务拆分 ML 分给 LLC。
3. 训练 Sentence Transformer Embedding + Model Embedding + MLP，预测 `subtask × model` 的输出 Tokens；对实际拆分子任务做必要的长度分布校准，报告 MAE/RMSE 与按模型/维度的误差。
4. 主责 `predict_tokens(task_plan, candidates, settings)`，返回所有可用 `subtask_id × model_id` 的 `PredictionMatrix`；**预测阶段不实际调用全部候选 LLM**。
5. **唯一主责 LLM 模块**：封装 3–5 个 Demo 候选模型的实际调用接口 `call_llm(model_id, messages, generation)`；管理系统/任务 Prompt 模板、服务商 SDK/鉴权环境变量、统一响应文本、Token 计数、供应商 Usage、费用、延迟和错误码；API Key 不提交仓库。
6. **所有需要额外 LLM 的功能统一经 LLC 模块**：为 LY 提供可选 `plan_with_llm()`（仅返回结构化规划候选，TaskPlan 最终校验仍由 LY 负责）；为 SYH 提供 `merge_with_llm()`（如需要 LLM 汇总）和可调用模型执行服务。Planner/Merge/重试产生的 Token 与费用都必须进入运行账本。
7. LLC 负责 API 层重试/超时的技术封装与错误返回；**是否重试、何时重选模型和预算是否允许，由 SYH Runner 决策**。LLC 不能绕过优化器自行选择模型。
8. 主责 Streamlit Results/Execution 页面：预测与实际 Tokens、调用步骤、最终答案、费用和 Trace；复用 YJR 的模型比较组件和 WYP 的展示规范。

**交付：** `src/token_predictor/data_pipeline.py`、`baselines.py`、`train.py`、`predictor.py`、`src/llm/adapter.py`、`src/llm/prompts.py`、`src/llm/planner.py`（可选兜底）、`src/llm/merger.py`（按需）、`tests/test_llm_adapter.py`、`app/pages/02_results_and_execution.py`、`PredictionMatrix.json`、统一 LLM Usage/错误样例、DL 与基线对照报告。

**验收：** 独立测试集有均值/XGBoost/MLP 的可重复 MAE/RMSE；预测矩阵覆盖全部候选组合；**所有实际 LLM 请求只能通过 LLC 的统一 Adapter**，至少一款模型在 10/30 前真实跑通、11/17 前 3–5 款 Demo 模型在可用条件下完成联调；Planner/Merge 用量可追踪；真实 Token/费用可核对；Results 页面与运行 Trace 一致。

### 1.2 LY — **ML Task Decomposer 主责 / 八维分类 / 前端输入与 DAG**

**主责：** 原始 Prompt → 可执行子任务及依赖 DAG；训练和评估八维多标签 ML 分类器。**LY 对 `TaskPlan` 的数据、模型和接口结果负责，YJR 协助训练与前端。**

**具体任务：**

1. 从 Prompt 提取目标、动作、输入、语言和格式约束；以规则/模板拆分为第一版。需要结构化 LLM 规划兜底时，**仅调用 LLC 的 `plan_with_llm()`，不由 LY 自行接入 LLM API**；LY 负责审核其输出、修复 DAG 和保证 `TaskPlan` 合法，LLC 负责调用费用记录。
2. **自行准备 ML 标注/弱标签数据，决定 train/val/test 划分**，与 YJR 协作训练 Sentence Transformer + Logistic Regression / MLP 的八维多标签分类器，输出置信度。
3. 完成真正的任务拆分、`depends_on`、`input_refs` 和 `output_type`，检查 DAG 无环、引用有效、任务覆盖完整；不能把八维标签直接等同八个子任务。
4. 保留 `direct_task`，允许简单 Prompt 不拆分，所有输出遵守 `TaskPlan` JSON V1.0。
5. 主责 Streamlit Prompt 输入、预算/质量设置及 TaskPlan 展示；YJR 负责协助 DAG 可视化、页面交互和测试。这里的“API 对接”仅指应用后端/TaskPlan 接口，不包括供应商 LLM API（归 LLC）。
6. 报告 Macro/Micro-F1、任务覆盖率、依赖正确率和计划可执行率；建议人工检查 100–200 条 Prompt，实际样本量如实记录。

**交付：** `src/task_decomposer/decomposer.py`、`classifier.py`、`data/annotations/`、`app/pages/01_prompt_and_task_plan.py`、`TaskPlan.json`、`plan_with_llm()` 调用/校验测试（LLM 服务由 LLC 提供）、ML 分类及拆分评估报告。

**验收：** `TaskPlan` 合法且可执行；多标签可并存；依赖无环、引用有效；前端正确显示输入、任务标签与 DAG；ML 质量指标可复现。

### 1.3 YJR — **与 LY 协作 ML 和前端；辅助 SYH 最优化**

**角色定位：** YJR 是跨模块协作成员：**主要与 LY 一起做 Task Decomposer 的 ML 和前端**，同时帮助 SYH 做候选池、约束与优化验证。**不承担 LLC 的 DL 训练或 Token 预测数据清洗，也不独立开发另一套优化器。** 建议投入比例：**40% 任务 ML、30% 前端、30% 优化辅助与候选池**；视集成需求调整。

**A. 与 LY 合作 Machine Learning（主任务）**

1. 在 **LY 负责清洗与标注的任务拆分数据**上协助八维多标签分类：共同制定标注规则、整理弱标签、人工核查复杂 Prompt，并补充错误样本。
2. 配合 LY 开发 Sentence Transformer 特征、Logistic Regression / MLP 分类基线；分担训练、调参、Macro/Micro-F1 与分类阈值分析，重点排查类别不平衡与数据泄漏。
3. 辅助 LY 做规则/模板拆分、依赖 DAG 和错误案例检查，尤其验证 `depends_on`、`input_refs`、子任务覆盖率。
4. **LY 负责 ML 原始数据与训练/验证/测试划分，并对 `TaskPlan` 对外输出负责；YJR 贡献独立可验收的训练脚本、评估代码和测试案例。** Token 预测数据、均值/XGBoost 基线、DL 主模型归 LLC。

**B. 与 LY 合作前端（主任务）**

5. 与 LY 共建 Streamlit 的 Prompt 输入、预算/质量设置、八维标签以及子任务 DAG 页面；**LY 主责输入/API 对接和 TaskPlan 展示，YJR 主责 DAG 可视化和页面交互测试**。
6. 同时维护可复用的模型比较组件 `app/components/model_comparison.py`：展示候选模型、预计 Tokens/费用、排除原因和最终分配理由；**LLC 负责 Results 页最终整合**。
7. 所有前端组件只读统一 `request_id` 下的 `TaskPlan`、`CandidateMatrix`、`PredictionMatrix`、`OptimizationDecision` 和 `RunResult`，不写死模拟数据。

**C. 协助 SYH 最优化（可独立验收）**

8. 维护最小可用的 Model Catalog（价格、模态、上下文、是否可调用、来源日期），实现 `filter_candidates()` 及可解释的排除原因。
9. 按 SYH 的优化定义实现 `is_feasible()`，覆盖能力匹配、预算、上下文、工具/模态、未知质量处理，并编写单元测试。
10. 用小规模穷举、无可行解及极端预算案例核对 SYH 的 `assign_models()`；**最终求解器和 Direct/Split 选择仍由 SYH 唯一主责**。

**交付：** `src/task_decomposer/ml_baselines.py`、`experiments/task_ml_metrics.csv`、`tests/test_task_plan.py`、`app/components/dag_view.py`、`app/components/model_comparison.py`、`src/model_catalog/catalog.py`、`src/optimizer/constraints.py`、`tests/test_constraints.py`、`CandidateMatrix.json`。

**验收：** 能基于 LY 提供的分组数据复现至少一套多标签 ML 基线与 Macro-F1；DAG / 模型比较组件读真实接口；候选筛选和约束测试覆盖边界条件；SYH 能直接复用约束组件。

### 1.4 SYH — **最优化核心负责人 / 最终方案选择 / Runner 与集成**

**主责：** 优化问题定义、模型分配求解器、Direct/Split 最终选择、Workflow Runner 调度与后端主入口。**YJR 协助约束与测试；LLC 独立负责所有 LLM 调用、Prompt 模板与模型接入。**

**具体任务：**

1. 建立最优化目标与决策变量：每个子任务选一个满足要求的候选模型；最小化**完整工作流预计美元成本**，预算、能力、质量可行性、模态、上下文和工具支持作为约束。
2. 主责 `assign_models()`：对 Direct 和 Split 分别求模型分配方案，首版可用枚举/剪枝，必要时使用 OR-Tools；调用 YJR 编写的 `filter_candidates()` / `is_feasible()`。
3. 主责 `estimate_workflow()`：计算输入/输出、Planner、Merge、上下文传递、重试的费用；不能只统计最终回答对应的 API 调用。
4. 主责 `choose_execution_plan()`：比较 Direct 与 Split 的预计完整成本、质量证据与不可行原因，给出最终 `OptimizationDecision` 和选择解释。
5. 主责 `execute_plan()`：按 DAG 依赖安排步骤、调用 LLC 暴露的 `call_llm()` / `merge_with_llm()`、根据 LLC 返回的 Usage 更新实际预算，决定工作流层面的重试/回退，汇总答案与 Trace；**不自行编写供应商 SDK 调用、LLM Prompt 模板或第二套 Adapter**。
6. 维护 `POST /api/v1/run`、后端编排、全链路联调和集成测试；与 LLC 对齐统一的 `call_llm()` 返回结构，接收真实 Usage、延迟、错误与 WYP 的实验反馈。
7. 与 YJR 共同排查优化边界问题，**核心求解器、最终方案选择和端到端验收由 SYH 签收**。

**交付：** `src/optimizer/solver.py`、`src/optimizer/plan_selector.py`、`src/workflow_runner/runner.py`、`app/api.py`、`tests/test_solver.py`、`OptimizationDecision.json`、`RunResult.json`。

**验收：** Direct / Split 都有合法可行解或明确 `infeasible`；小规模例子优化结果与穷举一致；可真实执行并返回用量、费用和完整 Trace。

### 1.5 WYP — **实验、基线对照、Dashboard、包装与最终展示**

**主责：** 证明 SmartToken 的实际商业价值和局限，组织 A/B/C 实验并形成可展示的数据和材料。

**具体任务：**

1. 设计统一实验测试集（建议正式实验不少于 30 条 Prompt，覆盖编程、数学、知识、推理、多语言等）；标记任务类型并定义质量评估依据。
2. 三组对照：A `Single Strong`，B `Fixed Multi-Step`，C `SmartToken`；同一测试集和可比设置下统计成本、质量、Token、延迟、失败率和超预算率。
3. 主责 Dashboard 数据加工与页面，读取统一 RunResult / CSV；展示真实成本节省率、预测与实际偏差、分配原因和最终质量。
4. 与 LLC、LY、YJR 对齐页面导航/样式，复用实际运行数据，不把 Mock 数据写成实验成果。
5. 负责最终 PPT、实验报告、项目卖点包装、15 分钟 Demo 流程、演示录屏/备份。

**交付：** `src/evaluation/evaluate.py`、`experiments/prompts.csv`、`experiment_results.csv`、`app/pages/03_dashboard.py`、实验报告/PPT/演示脚本。

**验收：** 三组对照可复现，质量和成本同时报告；图表可追溯真实日志；有成功与失败/局限案例；能按演示脚本走通全链路。

### 1.6 最终责任矩阵：谁主责，谁协助

| 模块 | **唯一主责** | 协助 | 边界约定 |
|---|---|---|---|
| **ML 训练数据、八维分类及子任务 DAG** | **LY** | **YJR** | LY 负责训练数据与 TaskPlan；YJR 做特征/基线与评测支持 |
| **Token 预测数据清洗、均值/XGBoost 基线** | **LLC** | — | LLC 完成数据分组与 DL 评价基线；不用 YJR/LY 重复清洗 |
| **Token 预测 DL（MLP）、`PredictionMatrix`** | **LLC** | — | LLC 对 Token 预测接口及误差负责 |
| 模型 Catalog / `filter_candidates()` | **YJR** | SYH | YJR 维护候选配置和筛选原因 |
| 优化约束校验 `is_feasible()` | **YJR** | SYH | SYH 定义约束目标，YJR 落地规则与测试 |
| **最优化求解 `assign_models()`** | **SYH** | **YJR** | 唯一求解器归 SYH，YJR 不重复实现 |
| **Direct vs Split 最终选择** | **SYH** | YJR | SYH 输出最终 OptimizationDecision |
| Workflow Runner / FastAPI 主入口 | **SYH** | LLC（提供 LLM 调用服务） | SYH 负责 DAG 调度、最终选型、预算与工作流状态 |
| **所有 LLM API / SDK / Prompt 模板 / 真实模型调用 / Usage 归一化** | **LLC** | SYH（消费结果）、LY（消费规划结果） | **LLC 唯一维护 LLM 接入层；无其他成员各自调用 LLM** |
| **LLM 规划兜底与 LLM 汇总调用** | **LLC** | LY（定义拆分规则并验证 DAG）、SYH（决定何时汇总及执行顺序） | LLC 实现 `plan_with_llm()` / `merge_with_llm()`，所有费用进入总账 |
| **前端 Prompt 输入 / 标签 / DAG** | **LY** | **YJR** | LY 主责页面，YJR 主责 DAG 交互组件 |
| **前端模型比较 / 选择理由组件** | **YJR** | LLC、LY | 由 LLC Results 页面复用 |
| **前端执行进度 / 答案 / 用量** | **LLC** | YJR | 读取真实 RunResult |
| 实验、Dashboard、PPT | **WYP** | 全员 | WYP 主责对照实验及最终展示 |

### 1.7 模块数据交接（禁止重复开发）

```text
LY + YJR：ML Task Decomposer（标注、八维分类、子任务 DAG）
                      │
                      └── TaskPlan ──────────────────┐
YJR：Model Catalog + filter_candidates() ─ CandidateMatrix ──┤
                                                          ↓
LLC：Token 数据 + 均值/XGBoost 基线 + DL MLP ── PredictionMatrix
                                                          ↓
YJR：is_feasible() + 约束测试 ────────────────────────────────┤
                                                          ↓
SYH：assign_models() + estimate_workflow() + choose_execution_plan()
                                                          ↓
SYH：execute_plan() ← LLC：LLM API Adapter / Usage
                                                          ↓
LY + YJR：输入/DAG UI｜LLC + YJR：预测/结果 UI｜WYP：Dashboard
```

**固定边界：** LY = **ML（任务拆分）**；LLC = **DL（Token 预测）+ 全部 LLM 接入与调用**；YJR = **协助 LY 的 ML 和前端 + 协助 SYH 约束优化**；SYH = **最优化 + Runner 调度**。LY/SYH 等需要调用大模型时都只能使用 LLC 的统一 LLM 服务，不能另建第二套 SDK 接入、优化器或 API Schema。

### 1.8 LLM 模块的唯一归属与接口交接（V1.5 新增）

**决定：LLM 全部交给 LLC。** 这里的 LLM 指“真实大语言模型的使用与接入”，不是把 LY 的 ML 分类器或 SYH 的优化算法转给 LLC。

| 具体工作 | 唯一负责人 | 谁来调用 / 验收 |
|---|---|---|
| 第三方 LLM SDK / API、密钥环境变量、模型调用封装 | **LLC** | SYH 调度、LY 可调用规划服务 |
| LLM 提示词模板（子任务执行、可选规划和汇总） | **LLC** | LY 审核规划结果；SYH 审核执行/汇总需求 |
| `call_llm()`：根据已分配 `model_id` 执行并统一响应 | **LLC** | SYH Runner |
| `plan_with_llm()`：复杂 Prompt 的可选结构化规划兜底 | **LLC**（调用与结构化响应） | LY 决定是否触发、负责校验 `TaskPlan` |
| `merge_with_llm()`：必要时用 LLM 汇总上游结果 | **LLC**（调用） | SYH 决定调用时点与预算 |
| LLM Usage、延迟、成本证据、API 异常与调用日志 | **LLC** | SYH 入账；WYP 做实验统计 |
| 工作流编排、DAG 调度、最终模型选择、预算及回退决策 | **SYH** | LLC 提供调用能力，不代替优化与调度 |

统一内部函数约定（**保留现有对外 JSON Schema 1.0，不新增前端公共协议**）：

```python
call_llm(model_id, messages, generation, request_id, subtask_id) -> LLMCallResult
plan_with_llm(original_prompt, constraints, request_id) -> LLMCallResult  # 按需启用
merge_with_llm(outputs, requirements, model_id, request_id) -> LLMCallResult  # 按需启用
```

`LLMCallResult` 最少提供 `model_id`、`text`、`input_tokens`、`output_tokens`、`usage_source`（`provider` / `estimated` / `unavailable`）、`latency_ms`、`status` 和 `error`；费用由 SYH 使用 YJR 的 Catalog 价格统一核算，**LLC 提供实际 Token 和调用证据，不再维护第二份价格表**。若用于规划或汇总，必须同时写入 Trace/overhead；没有真实 Usage 时不能写成真实值。

**代码所有权：** `src/llm/*`、`tests/test_llm_adapter.py` 归 LLC；`src/workflow_runner/runner.py` 归 SYH；`src/task_decomposer/*` 归 LY（YJR 协作）。任何成员需要 LLM 时先调用 LLC 的服务，禁止分别硬编码供应商 API。

## 2. 阶段 DDL 与验收标准

> **统一规则：** 每个阶段必须交可运行代码、符合协议的 Mock/真实输入输出、测试记录；日期均为 2026 年。

**时间压缩说明（V1.7）：** 相比原 12/05 截止，本版提前 10 天提交。11/17 前锁定可真实执行的 P0 链路；WYP 从 11/10 起准备正式测试集和评价脚本，11/17 真实联调通过后立即启动 A/B/C 实验；11/21 完成实验，11/23 完成文档与展示，11/24 全组冻结彩排。选做项不纳入承诺交付。

| 阶段 | 组内 DDL | 具体任务与负责人 | 通过验收的最低标准 |
|---|---|---|---|
| **M0 接口冻结** | **10/25** | SYH 冻结优化/执行协议；**LY+YJR** 冻结 TaskPlan 及输入/DAG UI；**LLC** 冻结 PredictionMatrix、LLM Adapter/Prompt/Usage 调用契约；YJR 冻结候选池/约束；WYP 冻结实验字段 | 每个模块可读统一 Mock JSON；明确 LY 的 ML、LLC 的 DL、SYH 的优化、YJR 的跨模块支持 |
| **M1 最小系统** | **10/30** | **LY** 规则拆分+输入页；**LLC** Mock Token + 首次真实 API；**YJR** Catalog/筛选 + Task ML 特征/评估脚本 + DAG 组件；SYH 枚举优化 + Direct/Split；WYP 建样本集 | ≥5 条复杂 Prompt 跑通 Mock 链路，≥1 条真实调用；页面能读 Mock |
| **M2 数据与基线** | **11/04** | **LY+YJR** 完成八维多标签 ML 基线与 Macro-F1；**LLC** 完成 Token 训练数据分组、均值/XGBoost 基线与 MAE/RMSE；SYH 完成优化初版；WYP 固定实验方案 | 分类指标和 Token 误差可复现；YJR 候选/约束组件可由 SYH 使用 |
| **M3 核心算法** | **11/10** | **LY** 完成 TaskPlan/DAG；**LLC** 完成 Token DL MLP + PredictionMatrix + 统一 LLM API 层；**YJR** 完成约束测试、DAG/模型比较 UI；**SYH** 完成唯一 `assign_models()` 和 Direct/Split 选择 | 预测覆盖所有候选；优化结果与小规模穷举一致；UI 可解释选择 |
| **M4 真实端到端联调** | **11/17** | **SYH** Runner/动态预算，**LLC** 全部 LLM 调用/Usage/错误；**LY+YJR** 输入/DAG 页面联调；WYP 接入运行日志 | ≥10 条真实端到端案例，Direct/Split 都可执行，Trace/费用可对账 |
| **M5 正式实验与 Dashboard** | **11/21** | WYP 主责 A/B/C 实验；**LLC** 提供 Token 误差对照；**LY+YJR** 提供分类/拆分指标；SYH 提供优化结果 | ≥30 条统一测试 Prompt、三组实验可复现、Dashboard 读真实结果 |
| **M6 文档与展示** | **11/23** | 全员修复问题；WYP 完成 PPT/实验报告/15 分钟 Demo；SYH 更新部署和接口说明 | README 可部署，实验图、局限案例和备用演示齐全 |
| **冻结与彩排** | **11/24** | 不增加新功能，只修阻断 Bug；完成全流程演示彩排 | 至少一次完整彩排，材料与运行结果备份 |
| **FINAL 提交** | **11/25** | 全员按课程平台要求提交 | 材料完整、链接可访问、能运行；以 11 月 25 日的组内截止要求为准；若课程平台另有正式截止时刻，以平台为准 |

### 2.1 LLC 个人专项 DDL（DL Token 预测 / 全部 LLM / Results 页面）

| 个人 DDL | 本阶段具体工作 | 必须提交的交付物 | 验收标准（可检查） | 依赖与交接 |
|---|---|---|---|---|
| **10/25** | 定义 Token 预测样本字段、分组划分方法、`PredictionMatrix` 结构；确定统一 LLM 调用、Prompt 模板、Usage / 错误响应格式及 Results 页面所需字段 | `PredictionMatrix.mock.json`、数据字典、`LLMCallResult.mock.json`、`call_llm()`/`plan_with_llm()` 接口说明、页面结构草图 | SYH 能读预测 Mock，YJR 能据此做模型比较，WYP 能确认结果指标字段 | 读取 LY 的 TaskPlan 字段、YJR 的模型 ID/价格单位 |
| **10/30** | 获取 xRouteBench、清洗模型/Token 字段、按原始 Prompt 分组；提供简易 Mock Predictor 和至少 1 款真实 LLM Adapter、基础 Prompt 模板 | `data_pipeline.py` 初版、`predictor.py` Mock、`src/llm/adapter.py` 初版、`prompts.py` | 数据存在 train/val/test 分组且无同 Prompt 跨集合泄漏；至少一次真实 LLM 调用可回传输出/Usage/错误与延迟 | SYH 联调最小真实调用，LY 提供演示 TaskPlan |
| **11/04** | 完成分组训练数据与均值、XGBoost 基线，统一评估 MAE/RMSE；实现各候选模型预测批处理，并将 LLM Adapter 扩展到至少 2 个可用模型 | `baselines.py`、基线指标表、候选组合预测接口初版、LLM 多模型调用样例 | 给出明确的样本数、划分和 MAE/RMSE；不提前真实调用所有候选模型 | YJR 提供候选池与 `model_id`，SYH 验证预测可用于成本计算 |
| **11/10** | 训练 Model Embedding + MLP/DL，进行模型级误差和拆分任务长度校准；完善全量 `PredictionMatrix`，并实现 LLM `plan_with_llm()`（如启用）/`merge_with_llm()`（如使用模型汇总）的统一调用 | `train.py`、模型权重加载代码、`predictor.py`、DL/基线对照报告、`src/llm/planner.py`（按需）和 `merger.py`（按需） | 对 `eligible_models` 的全部 `subtask_id × model_id` 组合有预测；MAE/RMSE 可复现；预测阶段不执行候选 LLM | LY 提供真实子任务样例，YJR 提供有效候选池 |
| **11/17** | 完成 Demo 模型的统一 LLM Adapter、Usage 归一化、调用错误和 Planner/Merge 费用回传；对接 SYH Runner，并完成 Results 页面 | `src/llm/adapter.py`、`prompts.py`、`tests/test_llm_adapter.py`、`02_results_and_execution.py`、真实 Usage/Trace 样例 | **至少 10 条**端到端调用的输入/输出 Tokens 与费用记录可对账；执行页面从真实 JSON 读取 | SYH 主责执行器，YJR 提供模型比较组件，WYP 消费日志 |
| **11/21** | 提供各模型/维度的 Token 误差及预测 vs 实际可视化数据；支持 WYP 三组实验 | DL 预测误差报告、实验用 `PredictionMatrix`/Trace 对照、分布校准说明 | 报告均值、XGBoost、MLP 同划分结果与实际拆分任务偏差；预测/真实值不混用 | WYP 汇总实验，SYH 输出执行结果 |
| **11/23** | 修复 Token 计数、模型版本、调用失败等问题；完成 DL 训练复现说明与 Results 页面交互 | 最终预测模型配置、环境和训练说明、结果页测试证据 | 训练/推理可在说明环境中复现；结果页不写死 Token/费用 | 向 SYH 和 WYP 提供确定版本及日志字段 |
| **11/24** | 彩排模型调用与结果展示，检查超时、用量缺失和错误状态 | Adapter/Results 演示检查单、备用真实运行 Trace | LLM API 不可用时不展示伪造 Usage，页面能明确提示失败或估算状态 | 配合 SYH Runner 和 WYP 演示 |
| **11/25** | 提交 DL 训练脚本、模型说明、误差图表、完整 LLM 模块（Adapter / Prompt / Usage / 可选规划与汇总）、Results 页面 | 已合并代码、指标报告、复现说明 | 运行端到端可取得一致的预测矩阵与真实 Trace | 与 SYH 确认仓库可运行、与 WYP 确认图表一致 |

**LLC 的完成定义：** Token 预测要能用真实候选组合进行批量推理，并相对均值/XGBoost 报告实际误差；**所有 LLM 的 SDK、Prompt、真实调用、Usage、错误及成本均由 LLC 的统一接口输出**，SYH/LY 不单独实现模型调用。DL 的主责不与 LY/YJR 的任务 ML 混淆。

### 2.2 LY 个人专项 DDL（ML 任务拆分 / 八维分类 / 输入与 DAG 页面）

| 个人 DDL | 本阶段具体工作 | 必须提交的交付物 | 验收标准（可检查） | 依赖与交接 |
|---|---|---|---|---|
| **10/25** | 冻结八维多标签定义、标注与数据拆分规则；确定 `TaskPlan` 子任务、依赖及 `direct_task` Schema；绘制输入页 | 标注规则、ML 数据字典、`TaskPlan.mock.json`、输入页草图 | Schema 能通过验证；YJR 理解训练标签和页面字段；LLC/SYH 可直接消费 Mock | 向 YJR 交任务 ML 数据计划；向 LLC/SYH 交 TaskPlan 接口 |
| **10/30** | 完成规则/模板 2–4 步拆分初版；收集/标注起始样本；实现输入、预算、质量参数基础页面 | `decomposer.py` 初版、标注样本、`01_prompt_and_task_plan.py` 初版 | 至少 5 条演示 Prompt 输出包含 `subtasks`、`depends_on`、`direct_task` 的合法 JSON；页面可提交 Mock | YJR 提供初版 DAG 组件；SYH 提供 RunRequest/主 API；如需 LLM 规划兜底，由 LLC 提供 `plan_with_llm()` |
| **11/04** | 完成任务 ML 训练/验证/测试数据划分，与 YJR 做多标签基线；定义错误案例记录 | `classifier.py` 初版、ML 数据切分说明、Macro/Micro-F1 表 | 相同划分可重复训练并输出八维 F1；不只报告 Accuracy；同类样本和标签定义可追溯 | YJR 贡献特征/评估；向 SYH 提供预测接口样例 |
| **11/10** | 完成分类置信度、子任务边界、DAG 引用检查、Direct 方案保留；联调真实 TaskPlan 与 DAG 页；如调用 LLC 的 LLM 规划服务，验证其输出并保证合法 DAG | `decomposer.py` 稳定版、DAG 校验测试、`TaskPlan.json`、UI 联调记录 | 多标签允许共存；DAG 无环、引用有效、无关键任务遗漏；报告覆盖率和依赖正确率 | YJR 提供 DAG 可视化；LLC 消费 TaskPlan 进行 Token 预测，并负责可选 LLM 规划调用 |
| **11/17** | 修复真实复杂 Prompt 拆分错误，配合全链路联调；确保 UI 向后端传入统一预算/质量字段 | 真实 TaskPlan/RunRequest 样例、联调缺陷清单、前端修复记录 | 至少 10 条真实端到端样例有合法拆分结果（简单题允许 Direct）；UI 的任务和执行结果 ID 一致 | SYH Runner、YJR 前端、LLC Predictor |
| **11/21** | 对正式测试集提供八维标签、拆分覆盖、依赖与可执行性指标；解释误判和失败原因 | ML 分类/拆分指标报告、错例/边界案例、测试集输出 | WYP 能复现或追踪 Macro-F1、覆盖率、依赖正确率、可执行率；如实说明样本量与局限 | WYP 实验集，YJR 错例分析，SYH 实际执行结果 |
| **11/23** | 整理 ML 数据来源、训练方式、阈值和规则/规划器兜底；修复输入/DAG UI | Task Decomposer 文档、可复现脚本、输入页测试记录 | 新环境能运行推理；UI 不遗漏格式/语言/预算约束 | 向 SYH/WYP 交稳定版、示例输入和演示边界 |
| **11/24** | 彩排复杂 Prompt 与简单 Direct Prompt；处理 DAG 可视化失败、空标签或长输入等边界 | ML/输入页演示检查单和回退示例 | 拆分失败时有错误状态或保守 Direct 退路，不返回无效 DAG | 与 YJR、SYH、WYP 现场联调 |
| **11/25** | 提交任务 ML 分类器、标注和评价、TaskPlan 校验及输入/DAG 页面 | 已合并代码、评估报告、接口说明 | 能重复生成合法 TaskPlan；测试和前端均可运行 | 告知 SYH/WYP 最终分支及依赖 |

**LY 的完成定义：** 输出必须是**可执行的多标签子任务 DAG**，不是“给 Prompt 打八个标签”；自有任务 ML 数据和评估可复现，并能被 LLC/SYH 直接使用。**如果采用 LLM 规划兜底，LY 只负责何时触发与输出校验，LLM 调用本身归 LLC。**

### 2.3 YJR 个人专项 DDL（与 LY 的 ML / 前端；协助 SYH 优化）

| 个人 DDL | 本阶段具体工作 | 必须提交的交付物 | 验收标准（可检查） | 依赖与交接 |
|---|---|---|---|---|
| **10/25** | 与 LY 确定八维标签和标注规范、分类数据划分；明确 DAG/模型比较前端字段；与 SYH 冻结 Catalog 和约束函数签名 | 分类基线任务清单、前端组件字段表、`models.mock.json`、`CandidateMatrix.mock.json` | LY、SYH、LLC 均能读取相应 Mock；明确不参与 Token DL 数据清洗 | 向 LY 拿任务 ML 数据规范；向 SYH 拿约束规则 |
| **10/30** | 配合 LY 建立八维多标签分类基线脚手架与样本检查；完成 DAG 可视化初版；完成 Catalog/候选筛选初版 | `ml_baselines.py` 初版、`dag_view.py`、`catalog.py`、`CandidateMatrix` 初版 | 分类代码能训练/推理；DAG 可显示 Mock；候选筛选能给出剔除原因 | LY 提供 ML 训练数据/标签；SYH 给定筛选约束 |
| **11/04** | 分担分类调参、阈值与类别不平衡分析，和 LY 输出 F1；前端输入/DAG 初联调；完成 `is_feasible()` 初版 | 多标签基线评估脚本与 `task_ml_metrics.csv`、`constraints.py`、`tests/test_constraints.py` | 同一数据划分可复现 Macro/Micro-F1；约束测试覆盖预算、模态、上下文与未知质量 | LY 提供分组数据；向 SYH 交接可调用约束函数 |
| **11/10** | 协助 LY 检查子任务覆盖、DAG 依赖错误；完成真实 DAG/模型比较组件；用边界测试核对 SYH 求解器 | `dag_view.py`、`model_comparison.py` 稳定版、DAG 错例分析、约束边界测试 | 前端显示真实 TaskPlan 和候选/费用/选择理由；无解及小规模穷举测试通过；不另写优化器 | LY 提供 TaskPlan，LLC 提供 PredictionMatrix，SYH 提供决策结果 |
| **11/17** | 修复真实 Prompt 的 DAG 与前端兼容问题；Catalog 接入真实可调用模型；协助 SYH 调试候选筛选与优化边界 | 真实页面集成记录、Catalog 价格/版本/日期、约束回归测试 | 至少 10 条端到端样例在输入/DAG/模型比较页面显示一致；无不兼容模型误入候选池 | 与 LY 前端、LLC 结果页、SYH Runner 联调 |
| **11/21** | 向 WYP 提供分类错误分析、模型分配解释和前端图表数据字段；核对候选规则与实验记录一致 | `task_ml_metrics.csv`、分类及拆分案例、候选/分配解释样例 | ML 评估有可复现结果；Dashboard 对同一 `request_id` 的模型及分配原因匹配 | WYP 实验、SYH 决策与 LY 任务指标 |
| **11/23** | 完成前端交互收尾、Catalog/约束模块文档、页面兼容性测试 | 组件文档、Catalog 字段说明、前端/约束测试记录 | 页面无 Mock 冒充真实数据，组件能被 LY/LLC/WYP 复用 | 协助各页面负责人整合风格与数据 |
| **11/24** | 参与彩排，重点检查 DAG 显示、模型对比、无解/超预算提示 | UI 演示检查单、约束边界复测记录 | 至少一轮演示无字段错位；不可行分配提示正确 | 向 SYH/WYP 反馈最终阻断问题 |
| **11/25** | 提交任务 ML 协作代码、UI 组件、候选池/约束代码和测试证据 | 已合并 PR/代码、指标及测试记录 | 按统一环境可调用，文档与实际字段一致 | 报告 SYH/WYP 最终提交状态 |

**YJR 的完成定义：** 至少有可运行的任务分类基线贡献、可复用前端组件、可被 SYH 直接调用的 Catalog/约束函数三类成果；不承担独立 DL 训练，也不重复开发 SYH 的优化求解器。

### 2.4 SYH 个人专项 DDL（最优化主责 / Runner / 后端集成）

| 个人 DDL | 本阶段具体工作 | 必须提交的交付物 | 验收标准（可检查） | 依赖与交接 |
|---|---|---|---|---|
| **10/25** | 与 YJR 确定候选池/约束和预算计算规则；和 LY、LLC 冻结优化输入输出、Direct/Split 的字段；列出 Runner 步骤与异常状态 | `docs/optimizer_spec.md`、`OptimizationDecision.mock.json`、`RunResult.mock.json`、主 API 协议 | 能说明输入从哪里来、何时拒绝方案；Mock 可被前端/WYP 正确读取；成本包含 Planner / Merge / 重试 | 接收 LY `TaskPlan`、YJR `CandidateMatrix`、LLC `PredictionMatrix` 的 V1.0 约定 |
| **10/30** | 实现可运行的最简 Direct/Split 枚举比较及后端 API 编排骨架；用固定模型和模拟预测把链路跑起来 | `src/optimizer/solver.py` 初版、`app/api.py`、`tests/test_solver.py` 初版 | **至少 5 条**复杂 Prompt 能由主 API 返回完整 Mock 决策；至少 1 个用例通过 LLC Adapter 完成真实 LLM API 调用 | YJR 提供 Catalog 初版；LLC 提供 API Adapter/用量 Mock |
| **11/04** | 完成完整工作流成本计算；接入 `filter_candidates()` / `is_feasible()`；处理无候选、超预算、质量未知、Direct-only 情况 | `estimate_workflow()`、完整成本单元测试、优化计算结果 JSON | 费用计算可按价格表手工核对；约束无解返回 `infeasible`，不进入执行；同一任务至少有 Direct 方案比较 | 使用 YJR 候选和约束函数、LLC 基线 Token 预测 |
| **11/10** | 完成唯一 `assign_models()` 求解器与 `choose_execution_plan()`；实现计划解释、拒绝原因、预算边界 | `solver.py` 稳定版、`plan_selector.py`、`OptimizationDecision` 正式输出 | 小规模测试与全枚举结果一致；Direct/Split 可比较；任一子任务恰好分配一个兼容模型；输出选择理由 | 依赖 LLC 的 `PredictionMatrix`、YJR 的候选/约束；向 LLC/WYP 交付选择数据 |
| **11/17** | 整合 Workflow Runner：依赖执行、上游结果传递、Token 重新计数、预算更新、失败/重试、最终汇总 | `runner.py`、`POST /api/v1/run`、真实 `RunResult` 与 Trace、集成测试记录 | **至少 10 条**真实端到端 Prompt；Direct 与 Split 均能运行；实际 Tokens/费用可对账；故障有清楚状态 | LLC 提供唯一 LLM Adapter/Usage/LLM 汇总接口；LY/YJR 联调前端；WYP 收集日志 |
| **11/21** | 固定可复现实验运行环境；输出各方案选择理由和优化成功/失败统计，协助排查三组基线异常 | 运行配置、优化结果导出、边界案例与成本计算说明 | WYP 的 A/B/C 对照有同一批 Prompt 对应的完整决策/运行记录；预测和真实费用明确分开 | 向 WYP 提供 `OptimizationDecision`、`RunResult` 及失败说明 |
| **11/23** | 修复阻断性 Bug、整理部署指南、接口说明及系统架构图；核查整体代码与配置 | 可复现 README 部署步骤、集成测试结果、冻结候选版本 | 按 README 能从干净环境启动 Demo；示例无需硬编码模拟结果；不包含密钥 | 与其他四人核对入口、依赖版本和最终演示数据 |
| **11/24** | 冻结主分支；主持至少一次全链路彩排及故障兜底演练 | 演示检查单、稳定版本标记、备用日志/录屏 | 现场输入 Prompt 能走完整流程；断 API 或预算不可行时有可解释退路 | 全员确认可用版本，WYP 按该版本演示 |
| **11/25** | 统一核对代码、文档、运行方法、实验及展示材料并完成提交 | 最终代码仓库和指定提交材料 | 按课程要求在正式截止前提交；最终内容可打开、可执行、可追溯 | 逐人收齐交付并检查没有旧版接口文件 |

**SYH 的完成定义：** 不是只给出数学公式；必须让 `OptimizationDecision → RunResult` 真正运行，且 Direct/Split、约束与全流程费用都能被核验。**SYH 调度 LLC 的 LLM 服务，不自行维护模型 SDK、Prompt 或模型 API Key。**

### 2.5 WYP 个人专项 DDL（实验 / Dashboard / PPT 展示）

| 个人 DDL | 本阶段具体工作 | 必须提交的交付物 | 验收标准（可检查） | 依赖与交接 |
|---|---|---|---|---|
| **10/25** | 确定三组策略定义、评价维度和日志 CSV 字段；规划 Dashboard 六区和演示故事线 | `experiments/experiment_protocol.md`、`experiment_results.mock.csv`、Dashboard 草图 | A/B/C 评分口径固定，能从 RunResult 定义成本/质量/延迟字段；Mock 标记清楚 | 向 SYH、LLC、LY、YJR 确认日志与前端字段 |
| **10/30** | 建立起始 Prompt 测试集、任务类别与质量评分规则；用模拟数据开发实验读取脚本/看板骨架 | `experiments/prompts.csv` 初版、`evaluate.py` 初版、Dashboard Mock 页 | 样本按维度可识别；能载入 Mock CSV 并生成首张图；明确质量评估标准 | LY 提供任务类型、SYH 提供 Trace Mock |
| **11/04** | 确定正式评估协议：train/test 隔离、API 参数、任务正确性、盲评规则、失败与重试记录；完善图表 | 实验执行清单、质量评分 rubric、Dashboard 成本/Token/质量组件 | A/B/C 三组指标在同一测试集有定义；Mock 与真实结果有显式区别 | LLC 提供 Token 指标、LY/YJR 提供分类指标、SYH 提供成本口径 |
| **11/10** | 锁定不少于 30 条正式测试 Prompt 的分类与参考标准；完成实验预跑准备，并对接 `TaskPlan`、`PredictionMatrix`、`OptimizationDecision` 数据 | 正式测试集版本、评价脚本、Dashboard 接口读取代码 | 数据有唯一 `prompt_id`；每个质量评价可追溯；可加载真实预测与分配 JSON | 接收各模块 V1.0 输出，检查字段完整性 |
| **11/17** | 基于真实 RunResult 做联调试跑并立即启动正式 A/B/C 批量执行；核验实际 Token、费用、延迟、失败率和展示页面 | ≥10 条联调运行记录、Dashboard 真实数据页面、问题清单 | Dashboard 与 Trace 对同一 request_id 的结果一致；费用核对正确；失败不被静默过滤 | SYH/LLC 输出真实执行日志，LY/YJR 提供解释字段 |
| **11/21** | **主责完成不少于 30 条统一测试 Prompt 的 A/B/C 三组对照**；形成节省率、质量/成本权衡、误差与局限分析（实验应从 11/17 开始分批运行） | `experiment_results.csv`、实验报告初稿、Dashboard 六区完整真实图表 | 三组运行设置与样本可对齐、指标可复现；质量和费用一起报告；不能用 Mock 宣称成果 | 全员提供稳定模型/运行接口和单模块评价 |
| **11/23** | 完成 PPT、项目价值论述、15 分钟 Demo 脚本、总结与局限、演示录屏/截图备份 | PPT/展示大纲、最终实验报告、Demo 讲稿与备份 | 演示覆盖输入→拆分→分配→执行→成本/质量对照；每张重要图都能追溯数据 | SYH 提供稳定运行版本；其他成员复核技术表述 |
| **11/24** | 组织完整彩排、控制时长并准备现场异常时的备用演示；最后校对所有数据图表 | 彩排记录、备用录屏、最终讲稿/材料版本 | 至少一次 15 分钟流程彩排；图表、单位、样本数和口头描述一致 | 全员参与，SYH 确认程序版本 |
| **11/25** | 核对实验数据、报告、PPT、演示附件和项目说明的最终文件版本 | 最终实验数据与展示材料清单 | 无 Mock 误标真实，材料可打开、关键结果可复核 | 与 SYH 核对最终提交包 |

**WYP 的完成定义：** 有同一测试集上的 A/B/C **真实**对照及正确的统计口径；Dashboard 全部对接运行/实验记录；展示中能讲清系统的实际收益、质量代价与局限。

### 2.6 全体成员提交规范与完成状态

> 五个人都按同一规则验收：**写了代码 ≠ 接口可用 ≠ 实际联调成功**。每个人至少应在各阶段提交：

1. **可运行代码**：对应文件/模块、环境与启动命令，提交 Git commit/PR 链接或明确版本。
2. **接口输入输出**：与 V1.0 一致的最小 JSON 样例；产生 CSV 的模块另交列定义。
3. **量化验收证据**：测试通过记录、实验指标、执行日志或可复现页面；不只交截图。
4. **交接说明**：上游由谁提供什么数据、下游如何调用、是否有阻塞及预计解决日期。
5. **状态标记**：`TODO`（未开始）→ `IN_PROGRESS`（开发中）→ `READY_FOR_REVIEW`（待验收）→ `ACCEPTED`（已通过）。只有下游调用成功且主责确认，才标记 `ACCEPTED`。

**固定交接顺序：** LY 的 `TaskPlan` → YJR 的 `CandidateMatrix` → LLC 的 `PredictionMatrix` → SYH 的 `OptimizationDecision` / `RunResult` → WYP 的实验与 Dashboard。YJR 的 `is_feasible()` 在优化阶段供 SYH 调用；LLC 的统一 LLM 服务由 SYH 的 Runner（执行/汇总）和 LY 的 Decomposer（可选规划兜底）调用。

### 2.7 全组硬节点（进度追踪）

| 组内日期 | 必须完成的团队成果 | 风险处理 |
|---|---|---|
| **10/25** | JSON V1.0 接口 / 负责人 / Mock 冻结 | 字段争议先解决，避免各写各的 |
| **10/30** | 至少 5 条 Mock 流程 + 至少 1 条真实模型调用 | 优先打通 P0 主链路 |
| **11/04** | LY+YJR 任务 ML 基线 / LLC Token 基线 / YJR 候选约束 / SYH 优化初版 | 缺模块先用符合 Schema 的 Mock 补位 |
| **11/10** | ML、DL、优化三项核心算法可联调；UI 显示真实任务/模型信息 | 停止无计划加功能 |
| **11/17** | 至少 10 条真实端到端样例；Direct/Split 均可执行 | 若未通过，暂停动态能力预测与上下文压缩等选做 |
| **11/21** | 至少 30 条 Prompt、A/B/C 三组实验和可追溯 Dashboard | 从 11/17 起分批跑实验；若实际 API/预算不足，保留缺失记录并如实注明，绝不伪造实测数据 |
| **11/23** | 训练/部署文档、实验报告、PPT、Demo 完成 | 进入 Bug 修复与展示模式 |
| **11/24** | 代码冻结与全组彩排 | 不加新功能；保留运行备份 |
| **11/25** | 按课程规定提交 | 以 11 月 25 日的组内截止要求为准；若课程平台另有正式截止时刻，以平台为准 |

---

## 3. 统一技术栈、目录与传参规则

### 3.1 技术栈

| 部分 | 统一方案 |
|---|---|
| 语言 | Python 3.11 |
| 前端 | Streamlit |
| 后端接口 | FastAPI |
| 任务 ML | Sentence Transformers + scikit-learn |
| Token DL | PyTorch + XGBoost（基线） |
| 优化 | Python 枚举 / 有需要再引入 OR-Tools |
| API 传参 | **UTF-8 JSON** |
| 训练/大数据 | CSV 或 Parquet |
| 每次运行日志 | JSONL |
| 实验汇总 | CSV |
| 金额 | USD；单价按 USD / 1,000,000 Tokens |
| 预测和实际 Tokens | 非负整数 |
| 延迟 | 毫秒 `ms` |

### 3.2 推荐目录

```text
smarttoken/
├── README.md
├── configs/
│   ├── models.json
│   └── dimension_config.json
├── data/
│   ├── annotations/
│   └── capability_scores.parquet
├── src/
│   ├── task_decomposer/       # LY：ML 分类与任务拆分；YJR：基线和评测协助
│   ├── model_catalog/        # YJR：模型目录 / 候选池
│   ├── token_predictor/      # LLC：Token 数据/基线/DL/统一预测接口
│   ├── optimizer/            # SYH：solver/plan_selector；YJR：constraints/测试
│   ├── llm/                  # LLC：LLM Adapter / Prompt / Usage / 可选 Planner/Merger
│   ├── workflow_runner/      # SYH：DAG 调度 / 预算 / 回退；调用 LLC 的 llm/
│   └── evaluation/           # WYP
├── app/
│   ├── api.py
│   └── pages/
│       ├── 01_prompt_and_task_plan.py
│       ├── 02_results_and_execution.py # LLC（复用 YJR 模型比较组件）
│       └── 03_dashboard.py            # WYP
├── experiments/
├── tests/
└── docs/
```

### 3.3 全局字段约定（冻结 V1.0）

1. **所有 JSON 顶层包含：** `schema_version: "1.0"`、`request_id`。
2. **ID：** 每次请求一个 `request_id`；子任务为 `T1`、`T2`……；直接完成方案的任务 ID 为 `DIRECT`。
3. **字段命名：** 小写 `snake_case`；模型唯一标识始终为 `model_id`。
4. **标签类型：** `dimensions` 是字符串数组，可多选；仅能使用第 0 节定义的八种值。
5. **关系：** `depends_on` 是上游 `subtask_id` 数组；`input_refs` 用 `original_prompt`、`T1.output` 等显式引用。
6. **空值：** 未知分数、未知质量、缺失用量用 JSON `null`；绝不使用 0 假装未知。
7. **费用：** `*_cost_usd` = 美元；`*_tokens` = 个；`*_usd_per_1m` = 每百万 Tokens 美元价格。
8. **计费：** 输入/输出价格分别计算；必须计入 Planner、Merge、上下文、重试的实际费用。预测和实际不得混用。
9. **版本：** 字段破坏性变更才更新 `schema_version`，并同步所有组员的 Mock 与测试。
10. **安全：** 不在 JSON、GitHub、日志里保存 API Key、个人凭据或敏感原始数据。

### 3.4 模块签名表（统一调用方向）

| 调用 | 输入 | 输出 | 唯一主责 / 协作 |
|---|---|---|---|
| `analyze(request)` | `RunRequest` | `TaskPlan` | **LY** / YJR 辅助 ML |
| `filter_candidates(task_plan)` | `TaskPlan` + Catalog | `CandidateMatrix` | **YJR** |
| `train_task_classifier(dataset)` | LY 准备的任务标注数据 | 多标签分类器 + Macro/Micro-F1 | **LY** / YJR 训练与评估 |
| `train_token_baselines(dataset)` | LLC 分组的 Token 记录 | 均值 / XGBoost 基线 + MAE/RMSE | **LLC** |
| `predict_tokens(task_plan, candidates, settings)` | `TaskPlan` + `CandidateMatrix` | `PredictionMatrix` | **LLC** |
| `is_feasible(subtask, model, constraints)` | 任务、模型与约束 | `bool` + 原因 | **YJR** / SYH 定义规则 |
| `assign_models(task_plan, candidates, predictions, constraints, costs)` | 候选、预测、约束、费用 | Direct / Split 的可行分配 | **SYH** / YJR 测试与约束 |
| `choose_execution_plan(request, allocations)` | 可行分配 + 完整费用/风险 | `OptimizationDecision` | **SYH** |
| `call_llm(model_id, messages, generation, request_id, subtask_id)` | 已选模型及消息 | `LLMCallResult` | **LLC（唯一 LLM 调用负责人）** |
| `plan_with_llm(original_prompt, constraints, request_id)`（可选） | 原始 Prompt 与约束 | 结构化规划候选及 LLM Usage | **LLC** / LY 校验并形成 TaskPlan |
| `merge_with_llm(outputs, requirements, model_id, request_id)`（按需） | 上游结果与汇总要求 | 汇总文本及 LLM Usage | **LLC** / SYH 决定是否执行 |
| `execute_plan(request, decision)` | 请求及选择方案 | `RunResult` | **SYH** / LLC 提供唯一 LLM 调用与 Usage |
| `evaluate(run_results)` | 真实日志与测试标签 | `experiment_results.csv` | **WYP** |

**对前端统一开放：** `POST /api/v1/run`。ML 任务拆分入口由 LY 维护，DL Token 预测与所有 LLM 调用入口由 LLC 维护，YJR 提供候选/约束及前端协作，SYH 维护唯一优化器与执行主流程。**JSON Schema 保持 1.0，不因负责人调整而改变字段。**

## 4. 六份核心 JSON 协议（可直接复制作为 Mock）

> **重要：** 此节模型名称、价格、预测 Token、费用与响应文本均为 **Mock 演示数据**；不能直接引用为项目实验结果。

### 4.1 前端 → 后端：`RunRequest`

**负责人：** LY 输入页（YJR 协作）；SYH API；LLC/YJR/WYP 按需读取。  
**用途：** 用户输入原始 Prompt、预算、质量偏好及生成参数。

```json
{
  "schema_version": "1.0",
  "request_id": "demo-001",
  "original_prompt": "写Python计算Q1销售额100和Q2销售额120的增长率，并用中文解释和总结。",
  "constraints": {
    "budget_usd": 0.05,
    "quality_priority": "balanced",
    "max_subtasks": 4,
    "allow_split": true
  },
  "generation": {
    "temperature": 0.2,
    "max_output_tokens": 1024
  }
}
```

**约定：**

- `quality_priority` 仅允许：`cost_first`、`balanced`、`quality_first`。
- `quality_priority` 是策略偏好，**不是**已验证的数值质量保证。
- `budget_usd` 为本次完整工作流费用上限，而非单个子任务上限。
- `max_subtasks` 第一版允许 1–4；`allow_split=false` 时只执行 Direct。

### 4.2 LY → YJR / LLC / SYH：`TaskPlan`

**负责人：** LY（ML 拆分及分类主责）；YJR 协助模型训练、标注评价和 DAG UI。  
**用途：** 子任务及其多标签、依赖、上下文引用，同时保留 Direct 候选。

```json
{
  "schema_version": "1.0",
  "request_id": "demo-001",
  "subtasks": [
    {
      "subtask_id": "T1",
      "instruction": "编写Python代码计算季度增长率",
      "dimensions": ["coding", "math"],
      "dimension_confidence": {
        "coding": 0.94,
        "math": 0.96
      },
      "depends_on": [],
      "input_refs": ["original_prompt"],
      "output_type": "text"
    },
    {
      "subtask_id": "T2",
      "instruction": "根据T1结果，用中文解释并总结",
      "dimensions": [
        "reasoning",
        "multilingual",
        "instruction_following"
      ],
      "dimension_confidence": {
        "reasoning": 0.89,
        "multilingual": 0.95,
        "instruction_following": 0.91
      },
      "depends_on": ["T1"],
      "input_refs": ["original_prompt", "T1.output"],
      "output_type": "text"
    }
  ],
  "direct_task": {
    "subtask_id": "DIRECT",
    "instruction": "写Python计算Q1销售额100和Q2销售额120的增长率，并用中文解释和总结。",
    "dimensions": [
      "coding", "math", "reasoning",
      "multilingual", "instruction_following"
    ],
    "depends_on": [],
    "input_refs": ["original_prompt"],
    "output_type": "text"
  }
}
```

**强制校验：**

- `subtask_id` 唯一；`depends_on` 不自指、不成环。
- `input_refs` 引用的上游结果必须存在；不得凭空添加原 Prompt 没有的任务。
- 不遗漏明确的语言、格式、约束及计算目标。
- `dimension_confidence` 在 0–1，必须与该任务已返回的 `dimensions` 对应。

### 4.3 YJR → LLC / SYH：模型 Catalog 与 `CandidateMatrix`

**负责人：** YJR（最优化辅助组件）。  
**用途：** 统一模型元数据、价格及各子任务的可用候选池。

`configs/models.json` 单个模型条目：

```json
{
  "model_id": "demo-model-a",
  "provider": "mock",
  "callable": true,
  "input_modalities": ["text"],
  "context_window_tokens": 8192,
  "supports_tools": false,
  "pricing": {
    "input_usd_per_1m": 0.5,
    "output_usd_per_1m": 2.0
  },
  "quality_scores": {
    "coding": null,
    "math": null
  },
  "quality_source": null,
  "price_date": "2026-10-22"
}
```

单次筛选返回 `CandidateMatrix`：

```json
{
  "schema_version": "1.0",
  "request_id": "demo-001",
  "eligible_models": {
    "DIRECT": ["demo-model-b"],
    "T1": ["demo-model-a", "demo-model-b"],
    "T2": ["demo-model-a", "demo-model-b"]
  },
  "rejected": [
    {
      "subtask_id": "T1",
      "model_id": "demo-model-c",
      "reason_code": "NO_CODING_SUPPORT"
    }
  ]
}
```

**约定：**

- 候选模型必须存在于 Catalog；不可用模型不得进入 `eligible_models`。
- `quality_scores` 只存来源、尺度明确且可以解释的原始/经校准能力信息；不能直接混合不同数据源的分数。
- `reason_code` 可约定为 `UNAVAILABLE`、`UNSUPPORTED_MODALITY`、`CONTEXT_TOO_SMALL`、`UNSUPPORTED_TOOLS`、`QUALITY_RULE_FAILED` 等；上面的 `NO_CODING_SUPPORT` 是示例扩展码。
- 历史模型“能在基准中比较”不等于“目前能通过 API 真实调用”。

### 4.4 LLC → SYH / YJR：`PredictionMatrix`

**负责人：** LLC（Token 数据、均值/XGBoost 对照基线、DL 主模型及统一预测接口）。  
**用途：** 提供每组子任务 × 候选模型的预计输入和输出 Tokens。

```json
{
  "schema_version": "1.0",
  "request_id": "demo-001",
  "predictor_version": "mlp-v1",
  "predictions": [
    {
      "subtask_id": "DIRECT",
      "model_id": "demo-model-b",
      "input_tokens_est": 500,
      "output_tokens_est": 1300
    },
    {
      "subtask_id": "T1",
      "model_id": "demo-model-a",
      "input_tokens_est": 110,
      "output_tokens_est": 240
    },
    {
      "subtask_id": "T2",
      "model_id": "demo-model-b",
      "input_tokens_est": 400,
      "output_tokens_est": 600
    }
  ]
}
```

**特别说明：** 以上只展示 3 条记录以便阅读，**实际正式接口必须覆盖 `eligible_models` 中全部候选组合**，不能只预测最终选中的模型。

**约定：**

- 输入 Tokens 以实际对应模型 Tokenizer 或服务端计数为优先；未知上下文须标记为估计。
- 输出 Tokens 由训练好的回归模型预测。
- 预测器不提前调用每一个候选 LLM 生成完整答案。
- LLC **不重复维护单价**；YJR 维护 Catalog、候选筛选和约束检查；SYH 使用 YJR 的 Catalog 价格及 LLC 的 Token 预测进行约束优化、完整费用核算与 Direct/Split 最终比较。

### 4.5 SYH 求解与决策 → Runner / 前端：`OptimizationDecision`

**负责人：** **SYH 主责 `assign_models()`、`estimate_workflow()`、`choose_execution_plan()` 和最终 JSON 组装；YJR 负责 `filter_candidates()`、`is_feasible()` 与约束测试。**  
**用途：** 输出 Direct/Split 方案比较、最终选择及其原因。

```json
{
  "schema_version": "1.0",
  "request_id": "demo-001",
  "status": "feasible",
  "selected_plan": "split",
  "plan_comparison": [
    {
      "plan_type": "direct",
      "estimated_total_cost_usd": 0.0045
    },
    {
      "plan_type": "split",
      "estimated_total_cost_usd": 0.0038
    }
  ],
  "assignments": [
    {
      "subtask_id": "T1",
      "model_id": "demo-model-a",
      "estimated_task_cost_usd": 0.000535,
      "selection_reason": "满足当前约束，费用较低"
    },
    {
      "subtask_id": "T2",
      "model_id": "demo-model-b",
      "estimated_task_cost_usd": 0.00212,
      "selection_reason": "满足当前能力和质量规则"
    }
  ],
  "overhead_cost_est_usd": 0.001145,
  "estimated_total_cost_usd": 0.0038
}
```

费用基本式：

\[
\widehat C_{i,m} = \frac{T_{\mathrm{in},i,m}\,p_{\mathrm{in},m} + \widehat T_{\mathrm{out},i,m}\,p_{\mathrm{out},m}}{10^6}
\]

**约定：**

- 目标是完整流程**预计总费用**最低，不是最少 Tokens；**SYH** 实现唯一的模型分配求解器并比较 Direct/Split；**YJR** 提供候选约束与测试支持。
- 每个子任务分配一个且仅一个兼容模型；预算不可行返回 `status: "infeasible"` 和原因，不调用实际模型。
- 必须考虑 `overhead_cost_est_usd`：规划、汇总、上下文、必要重试等。
- 对质量数据不足的选项保守处理，不宣称可以数学上保证最终答案质量。
- `selected_plan` 只允许 `direct`、`split`（可行时）。

### 4.6 SYH / LLC → 前端 / WYP：`RunResult`

**负责人：** SYH（Runner、预算与 RunResult 组装）/ **LLC（唯一 LLM API Adapter、Prompt 模板、真实调用、Usage 归一化和执行页面）**。  
**用途：** 真实执行的最终结果、Trace、Tokens、费用、延迟、质量校验结果。

```json
{
  "schema_version": "1.0",
  "request_id": "demo-001",
  "status": "completed",
  "selected_plan": "split",
  "final_answer": "季度增长率为20%，以下是分析...",
  "execution_trace": [
    {
      "subtask_id": "T1",
      "model_id": "demo-model-a",
      "actual_input_tokens": 110,
      "actual_output_tokens": 250,
      "actual_cost_usd": 0.000555,
      "latency_ms": 1300,
      "status": "succeeded",
      "output": "增长率为20%"
    },
    {
      "subtask_id": "T2",
      "model_id": "demo-model-b",
      "actual_input_tokens": 400,
      "actual_output_tokens": 650,
      "actual_cost_usd": 0.00227,
      "latency_ms": 2200,
      "status": "succeeded",
      "output": "中文分析结果..."
    }
  ],
  "actual_overhead_cost_usd": 0.0012,
  "actual_total_cost_usd": 0.004025,
  "total_latency_ms": 4800,
  "quality_check_passed": null
}
```

**约定：**

- `actual_total_cost_usd = SUM(execution_trace.actual_cost_usd) + actual_overhead_cost_usd`；如有额外调用，必须记入 Trace 或 overhead 并可追溯。
- `quality_check_passed: null` 表示**尚无可靠质量检验结果**，不是通过也不是失败。
- 失败时可返回 `status: "failed"`，同时保留已完成 Trace 和错误原因；不得返回伪造的完整答案。
- API 供应商未提供 Usage 时，使用估算值须额外记录来源，不要冒充真实返回。

### 4.7 统一错误响应（建议作为实现补充）

```json
{
  "schema_version": "1.0",
  "request_id": "demo-001",
  "status": "failed",
  "error": {
    "code": "NO_FEASIBLE_PLAN",
    "message": "当前预算和能力约束下没有可执行方案",
    "stage": "optimizer"
  }
}
```

建议统一错误码：`INVALID_REQUEST`、`INVALID_DAG`、`NO_ELIGIBLE_MODEL`、`NO_FEASIBLE_PLAN`、`PREDICTOR_ERROR`、`MODEL_API_ERROR`、`BUDGET_EXCEEDED`。

---

## 5. WYP 实验方案和 Dashboard 验收规范

### 5.1 必须做的三组实验

| 组别 | 策略 | 目的 |
|---|---|---|
| **A — Single Strong** | 固定强模型直接完成整个 Prompt | 完整任务的费用与质量对照 |
| **B — Fixed Multi-Step** | 固定规则拆分、固定模型选择，不做优化 | 测量多步骤本身的开销 |
| **C — SmartToken** | ML 拆分 + Token 预测 + 能力筛选 + 约束分配 | 测量完整系统的实际收益 |

**实验实施规则：**

1. 三组使用**同一组**最终测试 Prompt（至少 30 条）；不同组尽量统一生成设置及可比执行条件。
2. 不允许在正式测试时用测试集的真实质量预先指导路由选择。
3. 离线基准回放与真实 API 执行分开报告；不能把历史回放当成新拆分任务的真实验证。
4. 质量、成本、延迟一起展示，不能为“节省费用”牺牲质量却不说明。
5. 报告各指标的样本数、定义、来源，以及成功/失败或不确定案例。

### 5.2 `experiment_results.csv` 固定列

```csv
prompt_id,strategy,quality_score,quality_method,actual_input_tokens,actual_output_tokens,actual_cost_usd,latency_ms,success,retry_count
```

**字段说明：**

- `strategy`：`single_strong`、`fixed_multi_step`、`smarttoken`。
- `quality_score`：最终质量评价数值；不同评价方法不直接混合平均。
- `quality_method`：如 `exact_match`、`unit_test`、`human_blind_review`。
- `actual_cost_usd`：整条流程真实费用，不是仅主任务费用。
- `success`：是否满足定义好的任务完成标准；需要留存判定依据。

### 5.3 Dashboard 固定六区

1. **Prompt 与任务拆分**：用户输入、八维标签、子任务依赖 DAG。
2. **Direct / Fixed / SmartToken 成本对比**：实际成本、预计成本、节省率。
3. **Token 预测与实际用量**：预测 vs 实际、按模型/任务类型误差。
4. **模型能力及分配解释**：候选模型、被排除原因、最终分配理由。
5. **质量与效率**：最终质量、耗时、超预算、失败/重试率。
6. **最终回答与 Execution Trace**：每步模型、输入输出、用量和费用。

成本节省率定义：

\[
\mathrm{SavingRate}=\frac{C_{\mathrm{SingleStrong}}-C_{\mathrm{SmartToken}}}{C_{\mathrm{SingleStrong}}}\times 100\%
\]

**必须区分：** `estimated_total_cost_usd`（执行前预测）与 `actual_total_cost_usd`（执行后真实记录）。统计图不得用 Mock 数值作为成果。

---

## 6. 最终验收清单（11 月 23–24 日核对）

### LLC — DL + LLM

- [ ] 清洗并按原始 Prompt 分组 xRouteBench 等 Token 数据，建立训练/验证/测试集。
- [ ] 完成均值、XGBoost 基线与 MLP/DL 预测器的可复现 MAE/RMSE 和分组误差。
- [ ] `PredictionMatrix` 覆盖全部 `subtask_id × model_id` 候选组合，对真实拆分任务完成必要校准。
- [ ] **全体 LLM 接口唯一主责**：`call_llm()`、Prompt 模板、3–5 个 Demo 模型配置、可选的 `plan_with_llm()`/`merge_with_llm()`、Usage/延迟/错误归一化和 Results 页面可用；费用与 RunResult Trace 一致。

### LY — ML

- [ ] 独立准备/清洗 Task Decomposer 数据；与 YJR 训练八维多标签 ML 分类器。
- [ ] 输出合法 TaskPlan，DAG 无环、引用有效、保留 Direct 方案，不将八维标签误当八步任务。
- [ ] 报告 Macro-F1、子任务覆盖率、依赖正确率和计划可执行率。
- [ ] Streamlit Prompt 输入、预算/质量设置与 DAG 页面可用，接入 YJR 的交互组件；如需规划 LLM 仅调 LLC 接口。

### YJR

- [ ] **与 LY 合作任务拆分 ML**：多标签分类基线、标注检查、Macro/Micro-F1、错误分析有可复现输出。
- [ ] **与 LY 共建前端输入和 DAG**；模型比较组件展示候选、预测成本、Direct/Split 和选择理由，且数据来自真实 JSON。
- [ ] 维护 Catalog、`filter_candidates()`，模型价格/能力信息可追溯，排除原因可解释。
- [ ] 完成 `is_feasible()` 和约束测试，协助 SYH 验证唯一求解器。
- [ ] **不重复清洗 LLC 的 Token 数据，不主责 DL，也不单独写第二个优化器。**

### SYH

- [ ] 主责 `assign_models()`、`estimate_workflow()`、`choose_execution_plan()`；Direct/Split 均可比较并解释完整成本。
- [ ] 接入 YJR 的 Catalog、候选筛选和 `is_feasible()`；小规模求解与穷举一致；无解时正确拒绝。
- [ ] Runner 可运行依赖工作流，动态更新费用，返回最终答案及完整 Trace。
- [ ] FastAPI 主入口调用 LLC 唯一 `call_llm()`/`merge_with_llm()`，测试失败、重试和预算变化；不单独实现 LLM SDK。

### WYP

- [ ] 同一正式测试集 ≥30 条 Prompt，完成 A/B/C 三组真实对照。
- [ ] Dashboard 从 RunResult/实验日志读取真实成本、质量、Token、延迟和失败率。
- [ ] 实验可复现，有成功与至少一个失败/局限案例。
- [ ] PPT、实验报告、15 分钟 Demo、部署说明与备用演示齐备。

### 全组

- [ ] JSON Schema V1.0 一致，所有接口有 Mock 与真实示例；**实际 LLM 调用只保留 LLC 的一套服务**。
- [ ] README 能说明部署/依赖，不提交 API Key。
- [ ] Mock 与真实结果严格区分；质量、成本、延迟口径一致。
- [ ] 11/24 前完成全流程彩排，11/25 按要求提交。

## 7. 决策规则与风险处理

**必须遵守的三条：**

1. **先接口，后并行开发。** 10/25 冻结 JSON 结构；LY 向 YJR 交接任务 ML 数据/标签规范，LLC 独立准备 Token 预测训练数据并统一维护全部 LLM 接口，SYH 向 YJR 交接约束定义；变更需更新上下游测试。
2. **先真实链路，后扩展创新。** 11/17 未跑通端到端，则动态能力校正、上下文压缩一律暂停。
3. **先证据，后宣传。** 11/21 输出 A/B/C 同一测试集上的真实质量、成本和延迟；没有证据就不宣称节省或质量保证。

**项目完成的最终定义：** 用户提交复杂 Prompt 后，可在页面上看到**任务拆分 → 候选模型及预测 Token → 质量/预算约束下的模型选择 → 实际执行答案 → 真实费用和用量 → 相较直接强模型的可复现对照结果**。

> **总进度线：** 10/25 锁接口 → 10/30 MVP → 11/04 LY+YJR 任务 ML 与 LLC 的 Token 基线 → 11/10 SYH 优化与 LLC 的 DL 齐套 → 11/17 联调 → 11/21 实验 → 11/23 收尾 → 11/24 冻结 → **11/25 提交**。
