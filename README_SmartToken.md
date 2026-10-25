# SmartToken — 多维任务拆分与成本优化平台

> **前端 1.0 + 本地 Qwen3 LLM 接入：** 代码和中文运行指南见 [`llc/README.md`](llc/README.md)。该版本的聊天、报告和任务执行已连接 Ollama；ML 拆分与 DL Token 预测仍是演示数据，完整多模型链路以各成员模块联调结果为准。

> **组员阅读版 README｜2026-10-22**  
> **项目类型：** Machine Learning for Business 工程项目（5 人）  
> **项目目标：** 用户输入一个复杂 Prompt 后，系统使用 ML 识别并拆分其中的子任务，将每个子任务映射至八个能力维度；预测**每个子任务由不同候选 LLM 执行时**的 Token 与费用，在质量与预算约束下分配模型、执行并汇总结果。  
> **核心必做：** ML 多维子任务划分 + 模型候选池 + 子任务 × 模型 Token 预测 + 静态维度能力参考 + 成本约束分配 + 执行及 Dashboard。  
> **两个选做：** ① Prompt-specific 动态能力预测／优化；② Agent 间上下文智能压缩。  
> **重要区别：** **多步骤执行是必做**，但复杂的自主 Multi-Agent 规划、动态优化及神经网络上下文压缩不是必做。

## 1. 先理解产品：用户提交 Prompt 后会发生什么？

```mermaid
flowchart TD
    U[用户输入复杂 Prompt + 预算/质量要求] --> T[1. ML Task Decomposer\n识别并拆出可执行子任务]
    T --> D[2. 八维任务标签\n每个子任务可同时属于多个维度]
    D --> P[3. 模型候选池过滤\n按子任务支持能力/上下文/可用性筛选]
    P --> N[4. Token Predictor\n逐个 子任务 × 模型 预测输出 Tokens]
    P --> Q[5. 静态能力参考\n按相关维度取得模型历史表现]
    N --> O[6. 成本与质量约束优化\n选择每个子任务的执行模型]
    Q --> O
    O --> E[7. 按依赖顺序执行子任务\n传递必要上下文]
    E --> A[8. 汇总答案 + 记录真实用量]
    A --> V[9. Dashboard / 离线评估]
    Q -.选做 A.-> X[动态能力校正]
    E -.选做 B.-> C[任务感知上下文压缩]
```

**一句话：** 不再对“整个 Prompt”只选一个模型；而是**先识别子任务，再分别估算每个子任务在各模型上的成本和能力，最后选择一套完整的模型分配方案**。始终保留“一个模型直接完成整个任务”的候选方案，防止拆分后反而更贵、更差。

### 具体例子

用户输入：

> “读取销售记录，写 Python 计算各季度增长率，分析销售下滑的原因，最后用中文生成一页总结，并列出计算依据。”

系统可输出如下**示例执行计划**（真实子任务由 Task Decomposer 生成，不是按标签机械拆成八份）：

| 子任务 | 需要完成的事情 | 维度标签（可多选） | 与下一任务的关系 |
|---|---|---|---|
| T1 | 理解数据列、提取销售记录及必要事实 | 知识、指令遵循 | 产出数据结构给 T2 |
| T2 | 编写/执行计算季度增长率的代码 | 编程、数学、推理 | 产出计算结果给 T3 |
| T3 | 根据数值和证据解释下滑因素 | 推理、知识 | 产出分析给 T4 |
| T4 | 用中文写简洁总结并列出依据 | 多语言、指令遵循 | 最终输出 |

系统再对 T1–T4 **各自**预测各候选模型的 Token 用量；T2 可以选擅长编程的模型，T4 可以选便宜且中文输出稳定的模型。整个任务是否真的比单个强模型更好，需通过实际端到端对照判断。

**不能混淆：** 识别“编程 + 推理”是**分类**；生成 T1–T4 并确定输入、输出、依赖，才是**真正的任务拆分**。你们的工程实现必须同时覆盖两者。

---

## 2. 第一步：ML 识别和拆分子任务（项目入口）

### 2.1 统一采用这八个维度

它们来自你提供的 LMSpeed 能力维度截图，将用于 **Task Analyzer 的任务标签**，随后匹配模型能力表。

| 维度（系统字段） | 对应含义 | 典型子任务 | 主要识别线索 |
|---|---|---|---|
| **AGENTS** (`agents`) | 工具使用、工作流规划和多步骤行动 | 调工具、跨步骤执行、操作外部系统 | 需要调用 API/工具或执行动作 |
| **编程** (`coding`) | 代码生成、理解、调试 | 写 Python、修 Bug、单元测试 | 语言、函数、代码、调试 |
| **推理** (`reasoning`) | 多步逻辑、比较、因果分析 | 解释异常、推断原因、方案权衡 | 分析、比较、推导 |
| **知识** (`knowledge`) | 事实知识、检索与问答 | 提取事实、回答背景问题 | 定义、事实、文档证据 |
| **数学** (`math`) | 计算、公式和数值推导 | 增长率、统计、代数计算 | 数值、公式、计算 |
| **多语言** (`multilingual`) | 翻译及跨语言生成/理解 | 翻译、英文资料中文总结 | 翻译、语言切换 |
| **多模态** (`multimodal`) | 图像/音频/视频理解与生成 | 读图片中的表格、理解图表 | 图片、音频、视频、图表 |
| **指令遵循** (`instruction_following`) | 严格格式、约束和指定规则 | 输出 JSON、限制字数、按模板写作 | 格式、字数、禁止项、步骤要求 |

**重要实现规则：** 这八个维度不是互斥分类。一个子任务可能同时是 `coding + math + reasoning`。`multilingual`、`multimodal` 和 `instruction_following` 还可能是**横跨多个子任务的要求**；`AGENTS` 也不表示“只要有多个子任务就自动打标签”。不要强迫每个 Prompt 必须恰好分成八个子任务。

### 2.2 我们具体怎么做？

1. **解析 Prompt：** 提取用户明确提出的目标、输入资料、目标语言、格式约束、预算及质量偏好。
2. **切出可执行单元：** 第一版以句子/动作词切分、少量**固定拆分模板**为主；如果输入过于复杂，使用一个预训练 LLM 生成结构化子任务计划（记录额外 Token 费用）。
3. **使用 ML 多标签分类：** 对每个任务单元使用 `Sentence Transformer Embedding + 多标签分类头（Logistic Regression / MLP）`，预测上面八个维度；同时记录置信度。
4. **建立依赖 DAG：** 标注 `depends_on`、每步需要的输入、希望产生的输出；检查无循环、无遗漏、没有凭空增加原任务不需要的步骤。
5. **确定是否需要拆分：** 对简单 Prompt 直接保持一个子任务；始终生成 `Direct-Single-LLM` 候选以供优化器比较。

> **数据现实：** xRouteBench / LLMRouterBench 的原始基准标签并不直接提供“每道复杂 Prompt 的八维子任务 DAG”真值。不能声称下载数据就能训练完整自动拆分器。你们需要：① 映射已有任务类别得到**部分维度的弱标签**；② 抽取少量 Prompt 手工标注多个标签和子任务边界；③ 首版用固定模板/轻量规划器产出执行步骤。这是最可行的工程解法。

**建议初版验收：** 完成一套人工检查的 100–200 条 Prompt 测试集，分别测量多标签 Macro-F1、子任务覆盖率、计划可执行率、依赖正确率。人工标注量根据时间可调整；不要只报告分类 Accuracy 就说“拆分完成”。

**接口示例：**

```json
{
  "original_prompt": "根据销售数据计算增长率并用中文解释原因",
  "subtasks": [
    {"id":"T1", "instruction":"计算增长率", "dimensions":["math","coding"], "depends_on":[]},
    {"id":"T2", "instruction":"根据 T1 结果用中文解释变化", "dimensions":["reasoning","multilingual","instruction_following"], "depends_on":["T1"]}
  ]
}
```

---

## 3. 第二步：建立模型候选池，并用八维能力匹配子任务

### 3.1 候选池是什么？

候选池是**已经有历史 Token 记录、可用于预测的模型集合**，不是每次 ML 临时“生成”的新模型。对于每个子任务，用输入类型、上下文窗口、支持工具、价格及能力证据筛出其可用子池。

需要区分三层：

- **统一模型目录（Catalog）：** 所有已知历史模型、来源数据集、版本、单价、能力、是否仍可调用。
- **离线可比较子池：** **同一原始任务/同一实验条件下**有多个模型执行记录的集合；不同基准不能未经对齐就拼成一个完整排序。
- **线上执行池：** 选 3–5 个目前可实际调用并经过少量 Token 校准的模型做 Demo，不要求部署所有历史模型。

### 3.2 我们用哪些数据集，包含什么？

| 数据源 | 模型条目 | 给我们的关键字段/价值 | 适合哪一阶段 |
|---|---:|---|---|
| **[xRouteBench](https://huggingface.co/datasets/ulab-ai/xRouteBench)** | 18 | `query`、`task_name`、`model_name`、`input_tokens`、`output_tokens`、`performance`、`response_time`；另有历史价格表 | **第一阶段主数据：** 逐模型 Token 预测 + 静态能力统计 + 离线路由 |
| **[LLMRouterBench](https://github.com/ynulihao/LLMRouterBench)** | 33（分 20 轻量 + 13 高性能） | `origin_query`、`prompt`、`score`、`prompt_tokens`、`completion_tokens`、`cost`、模型输出；覆盖 Coding、Math、Knowledge、Instruction/Tool Use 等 | **第二阶段优先：** 增加 GPT-5、Claude Sonnet 4、Gemini 2.5、DeepSeek、Qwen 等历史模型 |
| **[R2-Bench](https://huggingface.co/datasets/JiaqiXue/R2-Bench)** | 10 | `original_prompt`、`templated_prompt`、`actual_token_count`、`correctness_score`，有 16 档输出长度预算 | **后期扩展：** 研究输出预算—质量—费用，不先混入主训练集 |
| **[RouterBench](https://huggingface.co/datasets/withmartian/routerbench)** | 11（历史辅助） | 历史模型回答、成本/质量字段；逐条实际 Token 计数需先核对 | 备用；不是当前主 Token 标签来源 |
| **[LMSpeed](https://lmspeed.net/)** | 动态目录（非上述固定池） | 八维能力分数、价格、速度/规格等**汇总元数据**；尚未证实有公开批量逐条 `Prompt × Model × Actual Tokens` | **任务维度参考 + 能力表元数据**；不直接充当输出 Token 训练集 |

数据集间存在重名模型、不同版本、任务不同及质量评测口径差异。上表 `18+33+10+11=72` 是**原始模型条目总和，不是 72 个可在同一任务上公平比较的独立可调用模型**。

### 3.3 我们到底如何使用八维能力表？

每条模型能力记录按维度保存：

```text
model_id, version, source, score_coding, score_reasoning, score_knowledge,
score_math, score_multilingual, score_multimodal, score_agents,
score_instruction_following, sample_size, metric, price_date
```

1. 读取模型在子任务相关维度上的**可用能力参考**。
2. 对需要的能力设置门槛。例：`math` 子任务必须满足数学能力规则；`coding + math` 要分别检查所需能力，不能简单用高编程分数抵消数学短板。
3. LMSpeed 上的 `—` 表示**没有分数**，不表示 0，也不可以凭空填平均值。
4. **不同来源的原始分数不能直接加权相加。** 主离线实验优先使用同一基准内的历史任务质量；LMSpeed 分数可在明确同口径/校准后作为另一个参考层。
5. 若质量数据不足，则将模型标记为 `unknown_quality`，不能宣称“已保证达标”。

**交付：** `models.json`、`capability_scores.parquet`、`filter_candidates(subtask)`。

---

## 4. 第三步：逐个“子任务 × 候选模型”预测 Token（核心 DL）

### 4.1 预测的是哪个 Token？

| 类型 | 推荐做法 |
|---|---|
| 已知输入 Prompt 的 Tokens | 对不同候选模型采用其 Tokenizer/服务端计数；离线用对应的历史 `input_tokens` |
| 尚未生成的输出 Tokens | **训练 ML/DL 预测**，按 `subtask_prompt + model_id + generation_settings` 分别预测 |
| 后续任务需要读取的中间结果 | 规划阶段**估计**；上游执行后再用实际文本**重新计数并更新预测** |
| 额外规划、汇总、重试 Tokens | 计入完整工作流费用，不能漏算 |

### 4.2 数据和模型如何准备？

- **训练标签：** xRouteBench 的 `output_tokens`；扩展时使用 LLMRouterBench 的 `completion_tokens`。R2-Bench 的 `actual_token_count` 有额外的长度约束，应保留该条件。
- **基线 1：** `任务维度 × 模型 ID` 平均输出长度。
- **基线 2：** XGBoost，输入 Prompt 长度、维度、文本 Embedding、模型 ID。
- **主要 DL：** 冻结 Sentence Transformer + Model Embedding + MLP，输出预计的 `output_tokens`（可训练 `log1p(tokens)`）。
- **训练划分：** 同一原始问题所有模型执行记录必须在同一 train/test 分组；跨数据集检查重复问题。

```text
子任务文本 ──> Sentence Transformer ─┐
Model ID ────> Model Embedding ──────┼─> 小型 MLP ─> 预计输出 Tokens
任务维度/输入长度/生成设置 ────────────┘
```

**一个预测器**循环处理全部候选模型，而不是提前真实调用所有 LLM。

**特别重要的局限：** 上述数据集主要是**完整基准问题**的执行记录，并没有自动提供你们新拆出来的依赖型子任务标签。它们能训练基础 Token Predictor，但不能据此保证对子任务、跨步骤上下文同样准确。必须用一小批实际拆分任务的执行记录做**分布校准和独立评估**；首版可以按任务类型 × 模型长度修正来实现。

**交付：** `predict_tokens(subtask, model_id, settings, known_context)`；MAE、RMSE、按维度与模型分组的误差报告。

---

## 5. 第四步：模型能力约束 + 每个子任务的成本估计

### 5.1 单个子任务执行费用

对第 `i` 个子任务、第 `m` 个候选模型：

\[
\widehat C_{i,m}=\frac{T_{\mathrm{in},i,m}p_{\mathrm{in},m}+\widehat T_{\mathrm{out},i,m}p_{\mathrm{out},m}}{10^6}
\]

`T_in` 应包含当前子任务 Prompt、系统指令、已知依赖结果和必要上下文；计划尚未运行时，对未知中间结果只能做估计。

### 5.2 优化到底优化什么？

- **决策变量：** `x[i,m] = 1` 表示子任务 `i` 交给模型 `m`，每个子任务恰好分配一个模型。
- **目标：** 最小化**整个执行方案**的预计美元费用，而不是最少 Token、也不是每个任务都选最强模型。
- **必要约束：** 模型能力与子任务要求匹配、预算上限、模态/工具/上下文兼容；有可靠数据时再加入延迟约束。

\[
\min_x\; \sum_i\sum_m x_{i,m}\widehat C_{i,m}+\widehat C_{\mathrm{planner}}+\widehat C_{\mathrm{merge}}+\widehat C_{\mathrm{retry}}
\]

\[
\sum_m x_{i,m}=1;\qquad x_{i,m}=0\text{ if model }m\text{ is incompatible or fails quality rules}
\]

\[
\widehat C_{\mathrm{workflow}}\le B
\]

要记录中间上下文传递费用，尤其当不同子任务调用不同模型时，不要把同一段上下文当成免费。

**策略：** 对少量模型/子任务直接枚举，或先按每个子任务费用排序再组合；如果有共享预算、依赖和复杂约束，再考虑动态规划或 OR-Tools。**不为了显得高级而强行上强化学习。**

**质量约束的准确表述：** 现阶段是在历史质量参考基础上做**预估可行**的选择，不等于保证整条工作流一定达到用户质量要求。多个子任务的分数不能简单相加成最终质量。对数值、代码、结构化输出等关键任务，执行后增加校验与必要回退。

### 5.3 必须比较“拆分”与“不拆分”

- **Plan A：** 原始 Prompt 交给一个候选 LLM，预测费用与质量。
- **Plan B：** 拆成 T1…Tk，各步骤分别选择模型，计入上下文传递、规划/汇总和失败重试。
- **Optimizer：** 比较两条计划的**预计完整成本**与已知质量风险，在同等用户约束下做选择。若证据不足以比较最终质量，使用保守规则、直接方案或人工确认，不要伪称精确最优。

这一步是项目相较于“查榜单后直接推荐单个模型”的工程差异所在。

**交付：** `estimate_workflow(plan)`、`assign_models(subtasks, constraints)`、模型拒绝原因清单。

---

## 6. 第五步：执行工作流、实时更新并汇总

1. 按 `depends_on` 拓扑顺序调用分配好的模型。每个子任务只调用其**被选中的模型**。
2. 上游产出后，把实际中间文本整理成结构化字段传给下游；**必做版不使用额外 LLM 压缩**，仅做必要字段传递与长度上限检查。
3. 已知上下文变更后，重新计数下游输入 Token、更新预计费用和剩余预算；不足则触发回退或请求用户允许调整。
4. 执行必要的代码/数字/格式验证，汇总最终回答，保留可追溯中间结果。
5. 记录每次真实 `model_id`、输入/输出 Tokens、单价、费用、延迟、失败/重试、是否通过质量校验。

**接口：** `execute_plan(plan)` → `final_answer, execution_trace, cost_breakdown`。

**选做 B：Task-Aware Context Compression** 放在上游输出与下游输入之间；在保证下游可用信息的前提下选择性减少上下文。可以使用 HotpotQA 的 Supporting Facts 做信息选择器训练；要额外比较压缩率、答案质量、**净成本**（包括压缩器）和延迟。

---

## 7. 第六步：评价系统是否真的更便宜、更可靠

### 最少需要的对照组

| 组别 | 执行策略 | 验证重点 |
|---|---|---|
| **A. Single Strong** | 强模型直接完成整个 Prompt | 完整任务的质量/成本基线 |
| **B. Fixed Multi-Step** | 固定拆分、固定模型分配、不做预测优化 | 多步骤本身的开销 |
| **C. SmartToken** | ML 拆分 + 模型感知 Token 预测 + 静态能力约束 + 模型分配 | 优化的实际增益 |
| **D. 选做消融** | 关闭 Token 预测、开启动态能力校正、开启上下文压缩等 | 各模块的边际价值 |

### 核心指标

- **拆分正确性：** 八维标签的 Macro/Micro-F1；子任务覆盖率、依赖正确率。
- **Token 预测：** MAE、RMSE、不同模型/任务维度上的偏差。
- **实际经济性：** 平均总费用、平均实际 Tokens、成本节省率、超预算率。
- **任务完成：** 最终正确率（有标准答案）、代码测试通过率、事实一致性、人工盲评（开放任务）。
- **效率：** 端到端延迟、失败/重试率。

**关键规则：** 单次调用的“历史类别平均分高”不意味着当前答案一定正确。**离线数据回放**只能模拟已观察到的模型–Prompt 执行；新拆分子任务的实际质量与费用必须通过**真实执行**来验证。不要使用测试问题的真实质量提前选择模型。

---

## 8. 实施阶段与五人分工

| 人员 | 主要负责 | 完成标准 |
|---|---|---|
| **成员 1：任务分析/拆分** | 八维标签规范、样本标注、ML 多标签分类、子任务 DAG | 输出结构化 `subtasks`，有分类和拆分评价 |
| **成员 2：Token 预测** | 数据整合、XGBoost/MLP、模型级校准 | 能针对每个子任务 × 模型输出预测和误差 |
| **成员 3：候选池/能力/优化** | Catalog、静态维度评分、价格、约束模型分配 | 可解释地输出每步模型、预计成本和拒绝原因 |
| **成员 4：工程执行** | Workflow Runner、LLM API、状态/重试/日志、后端 | 同一个 Prompt 可运行完整多步骤流程 |
| **成员 5：前端与商业评价** | UI、Dashboard、基线、质量与成本指标、展示 | 直观看到任务拆分、模型分配与最终节省 |

### 推荐开发顺序（每阶段都要有可运行成果）

| 阶段 | 交付物 | 数据集 / 成本 |
|---|---|---|
| **M1 最小系统** | 规则拆分 + 2–3 个固定模型 + 成本表 + 真实调用 + 日志 | 少量自制复杂 Prompt、少量 API / 本地模型 |
| **M2 ML 拆分** | 八维多标签分类、结构化子任务输出、依赖检查 | 映射 LLMRouterBench/xRouteBench 类别 + 少量自标注样本 |
| **M3 Token 预测** | Prompt × Model 回归；再对拆分子任务做校准 | xRouteBench 18 → LLMRouterBench 13 |
| **M4 优化与对照** | 质量约束模型分配、Direct vs Split、真实端到端评价 | 当前可运行模型 + 历史离线记录 |
| **M5 完成产品** | Streamlit、说明文档、测试报告、15 分钟 Demo | 展示实际数据，非假设收益 |
| **M6 选做** | 动态质量校正、智能上下文压缩 | 有余力再做 |

### 最终建议（项目范围定稿）

1. **先支持两个执行计划：** `Direct` 和 `2–4 步结构化 Split`，避免通用任意 DAG 的工程复杂度。
2. **先让 ML 做八维多标签识别，拆分动作采用规则/模板 + 预训练规划器兜底。** 不把“识别八个维度”错当成已经拥有八个真实子任务。
3. **核心 Token Predictor 使用 xRouteBench 的 18 个模型训练/离线评价，随后新增 LLMRouterBench 的 13 个高性能历史模型；两套数据先分开评估。** 更多型号列入 Catalog 但不强行跨源排序。
4. **能力参考按八维需求做映射和过滤，缺失评分就是未知。** LMSpeed 作为能力展示/候选目录辅助来源，主离线实验用同一数据集的任务能力统计。
5. **优化目标是“完整工作流预计最低美元费用”，不是“每个步骤最少 Token”。** 真实执行必须比较不拆分方案，否则无法证明工程价值。
6. **动态能力预测 + 学习式上下文压缩保持选做。** 即使不实现，也能交付完整的多模型任务分配产品。

---

## 附录 A：各公开数据集的模型名单（用于 Catalog 初始化）

> **注意：** 下述是历史数据集的原始模型命名；名单不是当前可调用 API 保证。保留原始版本 ID，去重时不要把不同版本强行合并。

### A1. xRouteBench — 18 个

1. `qwen2.5-7b-instruct`
2. `gemma-2-9b-it`
3. `llama-3-8b-instruct-lite`
4. `qwen2.5-7b-instruct-turbo`
5. `mistral-7b-instruct-v0.3`
6. `qwen3-next-80b-a3b-instruct`
7. `llama3-70b-instruct`
8. `mixtral-8x7b-instruct-v0.1`
9. `mixtral-8x22b-instruct-v0.1`
10. `gpt-oss-20b`
11. `mistral-small-3-24b-instruct`
12. `llama-4-maverick`
13. `rnj-1-instruct`
14. `gpt-oss-120b`
15. `qwen3-coder-next`
16. `deepseek-v3.1`
17. `llama-3.3-70b-instruct-turbo`
18. `cogito-v2-1-671b`

### A2. LLMRouterBench — 高性能池 13 个

1. `Claude-sonnet-4`
2. `Gemini-2.5-flash`
3. `Gemini-2.5-pro`
4. `GPT-5-chat`
5. `GPT-5-medium`
6. `Qwen3-235b-a22b-2507`
7. `Qwen3-235b-a22b-thinking-2507`
8. `Deepseek-v3-0324`
9. `Deepseek-v3.1-terminus`
10. `Deepseek-r1-0528`
11. `GLM-4.6`
12. `Kimi-k2-0905`
13. `Intern-s1`

### A3. LLMRouterBench — 轻量池 20 个

1. `DeepHermes-3-Llama-3-8B-Preview`
2. `DeepSeek-R1-0528-Qwen3-8B`
3. `DeepSeek-R1-Distill-Qwen-7B`
4. `Fin-R1`
5. `GLM-Z1-9B-0414`
6. `Intern-S1-mini`
7. `Llama-3.1-8B-Instruct`
8. `Llama-3.1-8B-UltraMedical`
9. `Llama-3.1-Nemotron-Nano-8B-v1`
10. `MiMo-7B-RL-0530`
11. `MiniCPM4.1-8B`
12. `NVIDIA-Nemotron-Nano-9B-v2`
13. `OpenThinker3-7B`
14. `Qwen2.5-Coder-7B-Instruct`
15. `Qwen3-8B`
16. `Cogito-v1-preview-llama-8B`
17. `Gemma-2-9b-it`
18. `Glm-4-9b-chat`
19. `Granite-3.3-8b-instruct`
20. `Internlm3-8b-instruct`

### A4. R2-Bench — 10 个

1. `Qwen3-235B-A22B-Instruct-2507`
2. `Qwen3-Next-80B-A3B-Instruct`
3. `Qwen3-30B-A3B-Instruct-2507`
4. `Qwen2.5-Math-7B-Instruct`
5. `Qwen2.5-Math-1.5B-Instruct`
6. `Qwen3-0.6B`
7. `Llama-3.1-70B-Instruct`
8. `Llama-3.2-3B-Instruct`
9. `GLM-4.5-Air`
10. `GLM-4.6`

### A5. RouterBench — 11 个（旧版参考，正式导入前核对实际模型列）

1. `gpt-4-1106-preview`
2. `gpt-3.5-turbo-1106`
3. `claude-v2`
4. `claude-v1`
5. `claude-instant-v1`
6. `mistralai/mixtral-8x7b-chat`
7. `mistralai/mistral-7b-chat`
8. `meta/llama-2-70b-chat`
9. `meta/code-llama-instruct-34b-chat`
10. `zero-one-ai/Yi-34B-Chat`
11. `WizardLM/WizardLM-13B-V1.2`

## 附录 B：建议代码结构

```text
smarttoken/
├── README.md
├── configs/                # 八维标签、候选模型、价格、任务模板
├── data/                   # 数据清洗；大文件不提交仓库
├── src/
│   ├── task_decomposer/   # prompt -> subtasks + dimensions + DAG
│   ├── model_catalog/     # 候选池 + 维度能力 + 价格
│   ├── token_predictor/   # subtask x model -> estimated tokens
│   ├── optimizer/         # Plan A/B 费用与约束分配
│   ├── workflow_runner/   # 顺序/依赖执行、上下文传递、重试
│   ├── evaluation/        # 实际质量、成本、时间、对照实验
│   └── optional/          # 动态质量预测、学习式上下文压缩
├── app/                   # Streamlit / FastAPI
├── experiments/
└── tests/
```

**成功交付的判断标准：** 用户输入复杂 Prompt，系统能展示合理的八维子任务拆分；每个子任务的候选模型、预测 Token 与费用；有约束的模型分配理由；实际执行答案和成本；并能与直接调用强模型做真实可复现的比较。
