# SmartToken｜SYH 需要 LY、LLC 交付的接口与结果清单

> **对应主文档：** `SmartToken_分工_阶段DDL_接口规范_v1.7.md`（最终 DDL：2026-11-25）  
> **交付对象：** SYH（最优化、Direct/Split 选择、Workflow Runner、FastAPI 集成）  
> **直接上游：** LY（ML TaskPlan）、LLC（DL PredictionMatrix 与 LLM Adapter）  
> **辅助依赖：** YJR（Catalog、CandidateMatrix、约束函数）  
> **状态：** 接口规范/Mock 样例；下方所有示例数据都是虚拟值，不是实验结果。

## 0. SYH 具体需要什么（先看这个）

| 来源 | SYH 必须获得的交付物 | 何时使用 | 责任边界 |
|---|---|---|---|
| **LY** | `RunRequest`（用户的原始 Prompt、预算、策略、生成参数） | 系统入口 | LY 前端提交，SYH 接收并负责后端入口 |
| **LY** | `TaskPlan`（`subtasks`、多标签、`depends_on`、`input_refs`、`direct_task`） | 优化前及 Runner 执行 | LY 保证 DAG 合法，SYH 不重新做 ML 拆分 |
| **LLC** | `PredictionMatrix`（全部有效的 子任务×模型 预计输入/输出 Tokens） | 优化前 | LLC 预测 Tokens，SYH 根据 YJR 价格计算预计费用 |
| **LLC** | `call_llm(...)` + `LLMCallResult`（模型响应、真实 Tokens、来源、延迟、错误） | Runner 执行中 | LLC 唯一维护 LLM SDK/Prompt/Usage；SYH 决定模型、执行顺序和预算 |
| **LLC** | `plan_with_llm()` / `merge_with_llm()`（仅使用时）及额外调用 Usage | 规划兜底/汇总（按需） | LLC 调用；LY 验证规划结果，SYH 负责何时汇总/计费 |
| **YJR** | `models.json`、`CandidateMatrix`、`filter_candidates()`、`is_feasible()` | 模型筛选和优化约束 | YJR 提供候选及费用/质量依据，SYH 维护唯一优化器 |

**固定数据流：**

```text
RunRequest ──> LY.analyze() ──> TaskPlan ──> YJR.filter_candidates() ──> CandidateMatrix
                                             │                            │
                                             └────────────────────────────┤
                                                                          ↓
                                                   LLC.predict_tokens() → PredictionMatrix
                                                                          │
                                            YJR.models.json + is_feasible() ┤
                                                                          ↓
                                                 SYH.assign_models()/choose_execution_plan()
                                                                          ↓
                                             SYH.execute_plan() → LLC.call_llm() → LLMCallResult
                                                                          ↓
                                                        SYH.RunResult → WYP / 前端
```

### 统一协议，不许各自改名

- JSON UTF-8；顶层 `schema_version: "1.0"`、`request_id`（调用内部结构沿用已定签名）；所有人用同一个 `request_id`。
- 子任务用 `T1`、`T2`，不拆分候选用 `DIRECT`，模型唯一 ID 用 `model_id`。
- 八维标签：`agents`、`coding`、`reasoning`、`knowledge`、`math`、`multilingual`、`multimodal`、`instruction_following`。
- 金额 USD；价格 `input_usd_per_1m` 和 `output_usd_per_1m`；时延 ms。
- 未知值是 JSON `null`，不能填 `0` 假装确定。预测 Tokens 与真实 Usage 必须分开。
- 不在提交物中出现 API Key，Mock 与真实记录必须明确区分。

---

## 1. LY → SYH：两份输入

### 1.1 `RunRequest`：前端直接提交给 SYH 的请求

**必交字段：** `request_id`、`original_prompt`、`constraints.budget_usd`、`constraints.quality_priority`、`constraints.max_subtasks`、`constraints.allow_split`、`generation.temperature`、`generation.max_output_tokens`。

**样例文件：** `01_run_request.json`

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

约定：`quality_priority` 只能是 `cost_first` / `balanced` / `quality_first`；`allow_split=false` 时 SYH 只比较 Direct；预算是**完整工作流**预算，不是单任务预算。

### 1.2 `TaskPlan`：LY 的核心交付

**必须一次性给 SYH 完整结构**，不是一个 Prompt 只交“coding、math”几个标签。SYH 要用 `depends_on` 做拓扑执行，用 `input_refs` 找上游输出，用 `direct_task` 比较不拆分成本。

**样例文件：** `02_task_plan_LY.json`

```json
{
  "schema_version": "1.0",
  "request_id": "demo-001",
  "subtasks": [
    {
      "subtask_id": "T1",
      "instruction": "编写Python代码计算季度增长率",
      "dimensions": [
        "coding",
        "math"
      ],
      "dimension_confidence": {
        "coding": 0.94,
        "math": 0.96
      },
      "depends_on": [],
      "input_refs": [
        "original_prompt"
      ],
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
      "depends_on": [
        "T1"
      ],
      "input_refs": [
        "original_prompt",
        "T1.output"
      ],
      "output_type": "text"
    }
  ],
  "direct_task": {
    "subtask_id": "DIRECT",
    "instruction": "写Python计算Q1销售额100和Q2销售额120的增长率，并用中文解释和总结。",
    "dimensions": [
      "coding",
      "math",
      "reasoning",
      "multilingual",
      "instruction_following"
    ],
    "depends_on": [],
    "input_refs": [
      "original_prompt"
    ],
    "output_type": "text"
  }
}
```

**LY 必须保证：**

1. `subtasks` 中的 `subtask_id` 唯一；首版复杂任务通常 2–4 步，简单任务允许不拆分。
2. `dimensions` 是数组，可多标签；`dimension_confidence` 若返回，范围为 0–1。
3. `depends_on` 必须是合法 DAG，无环、无不存在的任务 ID。
4. `input_refs` 如 `T1.output` 可由 SYH Runner 解析，引用的上游结果必须存在。
5. `direct_task` 始终保留（即便最后选择 Split），用于 Direct vs Split 对照。
6. 提供至少 5 个不同复杂 Prompt 的合法 Mock / 实际 TaskPlan，以及 **1 个无需拆分/回退 Direct 的案例**；非法输入返回清晰错误。

**LY 交付代码与结果：**

- `src/task_decomposer/decomposer.py`、`classifier.py`、`tests/test_task_plan.py`（可由 LY/YJR 分工）
- `TaskPlan.mock.json`（10/25）→ 真实 `TaskPlan.json`（11/10）
- `analyze(request) -> TaskPlan` 可调用函数和样例
- 输入/DAG 页与 `RunRequest` 的真实传递样例

**SYH 验收动作：** 取 `TaskPlan`，不调用 LY 的前端，也能完成 DAG 检查、生成 Direct 与 Split 两套候选执行结构；`request_id` 与 `RunRequest` 一致。

---

## 2. LLC → SYH：Token 预测、真实 LLM 执行两条接口

### 2.1 `PredictionMatrix`：最优化的数值输入

**输入给 LLC：** `TaskPlan` + YJR 的 `CandidateMatrix` + `generation`。  
**输出给 SYH：** `predict_tokens(task_plan, candidates, settings) -> PredictionMatrix`。

**样例文件：** `05_prediction_matrix_LLC.json`（示例特意列全了所有组合）

```json
{
  "schema_version": "1.0",
  "request_id": "demo-001",
  "predictor_version": "mlp-v1-mock",
  "predictions": [
    {
      "subtask_id": "DIRECT",
      "model_id": "demo-model-b",
      "input_tokens_est": 500,
      "output_tokens_est": 900
    },
    {
      "subtask_id": "T1",
      "model_id": "demo-model-a",
      "input_tokens_est": 110,
      "output_tokens_est": 240
    },
    {
      "subtask_id": "T1",
      "model_id": "demo-model-b",
      "input_tokens_est": 114,
      "output_tokens_est": 220
    },
    {
      "subtask_id": "T2",
      "model_id": "demo-model-a",
      "input_tokens_est": 395,
      "output_tokens_est": 600
    },
    {
      "subtask_id": "T2",
      "model_id": "demo-model-b",
      "input_tokens_est": 410,
      "output_tokens_est": 600
    }
  ]
}
```

**SYH 对预测结果的硬要求：**

- 不是只预测“LLC 想选的模型”，而是 **所有 `eligible_models` 的 `(subtask_id, model_id)` 组合都必须有记录**，包括 `DIRECT`。
- `input_tokens_est`、`output_tokens_est` 为非负整数；即使上游上下文还没生成，也给出有依据的估计，并写明估算方法/局限。
- `predictor_version` 固定可追溯；真实 DL 模型完成前允许符合协议的 Mock，**必须标明 Mock**。
- 输出 Tokens 是预测，不可伪造为 API 真实使用量；预测过程中不能提前真实调用所有候选模型。
- SYH 需要可重复调用的推理函数和模型加载说明，而不只是训练代码或报告图片。
- T2 依赖 T1，计划阶段输入 Token 可能包含估计的中间输出；真正执行 T1 后，应允许重新计算/更新下游预计费用。

**LLC 最少提交：** `PredictionMatrix.mock.json`、可调用 `predict_tokens()`、训练完成后的预测模型及加载代码、均值/XGBoost/MLP 比较表（MAE/RMSE）。

### 2.2 `call_llm()`：SYH 调度时唯一能使用的 LLM 接口

```python
call_llm(model_id, messages, generation, request_id, subtask_id) -> LLMCallResult
```

**SYH 发给 LLC 的标准化调用示例：** `06_call_llm_input_SYH.json`

```json
{
  "request_id": "demo-001",
  "subtask_id": "T1",
  "model_id": "demo-model-a",
  "messages": [
    {
      "role": "user",
      "content": "编写Python代码计算Q1=100、Q2=120的季度增长率。"
    }
  ],
  "generation": {
    "temperature": 0.2,
    "max_output_tokens": 1024
  }
}
```

**LLC 必须回传成功调用结果：** `07_llm_call_result_success_LLC.json`

```json
{
  "schema_version": "1.0",
  "request_id": "demo-001",
  "subtask_id": "T1",
  "model_id": "demo-model-a",
  "text": "增长率 = (120 - 100) / 100 = 20%",
  "input_tokens": 110,
  "output_tokens": 250,
  "usage_source": "provider",
  "latency_ms": 1300,
  "status": "succeeded",
  "error": null
}
```

**LLC 必须回传失败/缺失 Usage 的结果：** `08_llm_call_result_failed_LLC.json`

```json
{
  "schema_version": "1.0",
  "request_id": "demo-001",
  "subtask_id": "T1",
  "model_id": "demo-model-a",
  "text": null,
  "input_tokens": null,
  "output_tokens": null,
  "usage_source": "unavailable",
  "latency_ms": 4000,
  "status": "failed",
  "error": {
    "code": "MODEL_API_ERROR",
    "message": "模拟调用超时"
  }
}
```

**最低字段：** `model_id`、`text`、`input_tokens`、`output_tokens`、`usage_source`、`latency_ms`、`status`、`error`；建议同样包含 `request_id`、`subtask_id`，以便 Trace 对齐。成功可 `error:null`；失败要有 `error.code` / `error.message`。  
`usage_source` 枚举为 `provider`（供应商真实 Usage）、`estimated`（仅估算）、`unavailable`（没有可用用量）。`estimated` **不是** `actual`；Usage 不可用时 Token 用 `null`，SYH 不得按 0 入账。

**LLC 要负责的事情：** 模型 SDK 接入、鉴权环境变量、统一 Prompt 模板、输出文本、真实 Usage、超时/异常、调用日志；模型价格 **不另维护第二份**，由 YJR Catalog 提供并由 SYH 统一算费用。

**SYH 要负责的事情：** 选模型、DAG 调度、拼接上游上下文、预算与是否重试/回退的决策、实际账本和最终 RunResult。LLC 不可根据便宜或贵擅自换 `model_id`。

**异常与重试约定：** 即使供应商层已发生实际计费，也必须报告调用状态和可获得的 Usage；不应进行 SYH 不知情、无法统计费用的隐藏自动重试。

### 2.3 Planner / Merge：按需用，不是默认每次都调用

```python
plan_with_llm(original_prompt, constraints, request_id) -> LLMCallResult
merge_with_llm(outputs, requirements, model_id, request_id) -> LLMCallResult
```

- LY 负责是否采用 LLM 规划兜底和 `TaskPlan` 最终 DAG 校验，LLC 负责规划模型调用。
- SYH 决定是否进行 LLM 汇总及其预算；LLC 只负责实际调用与 Usage。
- 如果规划/汇总/重试有额外费用，需能以相同 `request_id` 在日志中单独识别，纳入 `overhead_cost_est_usd` 或 `actual_overhead_cost_usd`；**不要把额外费用遗漏或重复计入**。
- 对于无需 Merge LLM 的场景，Runner 可直接按原任务要求汇总子结果。

---

## 3. 不能漏掉 YJR：否则 SYH 还算不出最优方案

以下不是让 LY / LLC 多做工作，而是 SYH 另需从 YJR 收到的依赖：

### 3.1 `models.json`（含统一价格）

**样例文件：** `03_models_YJR.json`

```json
[
  {
    "model_id": "demo-model-a",
    "provider": "mock",
    "callable": true,
    "input_modalities": [
      "text"
    ],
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
  },
  {
    "model_id": "demo-model-b",
    "provider": "mock",
    "callable": true,
    "input_modalities": [
      "text"
    ],
    "context_window_tokens": 8192,
    "supports_tools": false,
    "pricing": {
      "input_usd_per_1m": 1.0,
      "output_usd_per_1m": 4.0
    },
    "quality_scores": {
      "reasoning": null,
      "multilingual": null
    },
    "quality_source": null,
    "price_date": "2026-10-22"
  }
]
```

### 3.2 `CandidateMatrix`（逐子任务可选哪些模型）

**样例文件：** `04_candidate_matrix_YJR.json`

```json
{
  "schema_version": "1.0",
  "request_id": "demo-001",
  "eligible_models": {
    "DIRECT": [
      "demo-model-b"
    ],
    "T1": [
      "demo-model-a",
      "demo-model-b"
    ],
    "T2": [
      "demo-model-a",
      "demo-model-b"
    ]
  },
  "rejected": []
}
```

还需可调用：

```python
filter_candidates(task_plan) -> CandidateMatrix
is_feasible(subtask, model, constraints) -> (bool, reason)
```

YJR 必须保证 `eligible_models` 中模型存在于 Catalog，不能把不可调用、模态/上下文不兼容或明确未通过能力规则的模型放进来。未知质量可为 `null`，不能冒充保证满足质量要求。SYH 的最优化求解器仍是唯一主责。

---

## 4. SYH 拿到交付物后应该怎样用

1. 接受 LY 的 `RunRequest`（原 Prompt、预算、偏好）并获取 `TaskPlan`。
2. 检查 `TaskPlan` 的 DAG，准备 Direct 和 Split 两种方案。
3. 获取 YJR 的模型筛选结果与价格，交给 LLC 预测 **全部**有效组合的 Tokens。
4. 计算逐任务费用：

   `task_cost_usd = (input_tokens_est * input_usd_per_1m + output_tokens_est * output_usd_per_1m) / 1000000`

5. 加上已知/估计的 Planner、Merge、上下文传递、重试开销，比较 Direct / Split 在预算与质量证据下的**完整费用**。
6. 调用 `assign_models()` 并生成 `OptimizationDecision`；无解则 `status=infeasible`、停止执行。
7. 通过 `execute_plan()` 按 DAG 拓扑顺序调用 LLC 的 `call_llm()`，把上游 `T1.output` 传入依赖的 T2；根据返回的真实用量更新剩余预算。
8. 输出 `RunResult`（最终文本、Trace、预测与实际费用、延迟、错误），给前端及 WYP Dashboard。

**边界注意：** 优化不能仅依据每个子任务独立的最低费用，忽略共享预算/质量和额外调用；也不能把多步骤历史预测的质量分数当作真实最终答案质量。

---

## 5. 实际交付日期（沿用 V1.7，不另改组内 DDL）

| DDL | LY 必须给 SYH | LLC 必须给 SYH | SYH 此时可以完成 |
|---|---|---|---|
| **10/25** | `RunRequest`/`TaskPlan.mock.json`、字段定义、Direct 例子 | `PredictionMatrix.mock.json`、`LLMCallResult.mock.json`、函数签名 | 不等训练结束即可搭起优化器与 Runner Mock |
| **10/30** | ≥5 个合法复杂 Prompt 的 TaskPlan、规则拆分初版 | Mock Predictor + ≥1 个真实 LLM API 调用/Usage | ≥5 条 Mock 决策流程，≥1 次真实调用 |
| **11/04** | ML 初版推理结果，字段保持兼容 | Token 均值/XGBoost 基线，候选批量预测，≥2 模型调用示例 | 使用真实/基线预测计算完整费用、测试可行性 |
| **11/10** | 稳定 `TaskPlan`、合法 DAG、Direct 方案 | 正式 `PredictionMatrix`、MLP Predictor、统一 LLM Adapter | 正式 Direct/Split 分配与方案选择 |
| **11/17** | ≥10 条真实联调 TaskPlan，UI IDs 一致 | 实际 Usage、错误、Planner/Merge 费用、Runner 调用接口 | ≥10 条真实端到端、费用可对账 |
| **11/21** | 分类/DAG 评价、错例 | Token 预测误差/执行对照 | 将结果交 WYP 做 A/B/C 实验 |
| **11/23–24** | 文档、测试、稳定输入/DAG 组件 | 模型加载、Adapter、Trace 的稳定版本 | 部署收尾、冻结与彩排 |
| **11/25** | 最终代码和资料 | 最终代码和资料 | 全组最终交付 |

**截止日期说明：** 文件明确采用 **2026-11-25** 为最终 DDL；上游接口冻结 **10/25**。未完成正式训练时，可以先使用 Mock，但不能让字段与 ID 随训练过程随意改变。

---

## 6. 一分钟验收（交付不是丢一张 JSON 截图）

**交付文件结构建议：**

```text
handoff_to_syh/
├── 01_run_request.json                 # LY / 前端
├── 02_task_plan_LY.json                # LY
├── 03_models_YJR.json                  # YJR
├── 04_candidate_matrix_YJR.json        # YJR
├── 05_prediction_matrix_LLC.json       # LLC
├── 06_call_llm_input_SYH.json          # SYH 给 LLC 的测试输入
├── 07_llm_call_result_success_LLC.json # LLC 成功响应
├── 08_llm_call_result_failed_LLC.json  # LLC 失败响应
└── validate_handoff.py                 # 本包内一键结构检查
```

运行：

```bash
python validate_handoff.py
```

**通过后再做 4 个真实检查：**

- **LY**：同一个 `RunRequest` 能跑出 `TaskPlan`；至少测试 1 个有依赖 DAG、1 个简单 Direct；不能仅提供静态 Mock。
- **LLC**：同一个 `TaskPlan + CandidateMatrix` 能现场产生完整 `PredictionMatrix`；实际模型加载和推理可运行。
- **LLC**：同一个 `call_llm` 输入能够用至少一款真实模型返回成功/Usage；超时或 API 出错返回明确状态，不丢错误。
- **SYH**：无需改字段，把上述结果接入 `assign_models()` 和 `execute_plan()`，成功与失败都可以继续生成结构化 Trace。

### 6.1 可直接发群里的交付要求

> **@LY：** 请按 JSON Schema V1.0 给我 `RunRequest` 和完整 `TaskPlan`，必须包含 `subtasks`、多标签、`depends_on`、`input_refs` 和 `direct_task`；10/25 先交 Mock，10/30 交可运行拆分函数，11/10 交稳定输出。DAG 必须合法并可供后端直接解析。
>
> **@LLC：** 请按 JSON Schema V1.0 给我覆盖全部候选组合（含 `DIRECT`）的 `PredictionMatrix`；另外把统一 LLM `call_llm()` 的调用方式、成功/失败两种 `LLMCallResult`（含真实/估算 Usage 来源、延迟和错误）交给我。10/25 冻结 Mock/接口，10/30 跑通首个真实 API，11/10 Predictor 和 Adapter 稳定，11/17 与我的 Runner 完成真实联调。模型单价从 YJR Catalog 读取，不要另做价格表。
>
> **@YJR：** 请交给我 `models.json`、`CandidateMatrix`、`filter_candidates()` / `is_feasible()`，确保模型 ID、能力筛选、价格与约束依据可追溯。

---

**备注：** 附带 JSON 与校验脚本仅用于字段契约和联调演示，文件里 `mock` 模型、Token 与结果均非真实实验数据。LLC/LY 的实际 ML/DL 模型与真实 LLM 接口仍需按阶段开发、验收。 
