# SmartSpace 前端 ↔ ML / DL / Executor 对接方案

> 当前部署状态（2026-10-25）：聊天、报告和计划执行已接本地 Ollama `qwen3:8b`；ML 任务计划仍使用前端规则演示，DL Token 预测仍待接入。执行计划不要求先有 DL 预测，实际 Token 只读取 Ollama 的 `usage`。`GET /api/model-pool` 默认列出本地 Qwen3；`POST /api/executions` 和 `GET /api/executions/:run_id` 默认由 Node 服务执行并查询。执行记录目前保存在 Node 进程内。

> **依据：** 本目录 `ML_DL_接口约定.md`（同学提供）。
>
> **强制区分：** `task_plans.json` 的字段、`planning_method`、八维标签、依赖约束、真实执行记录等来自同学的**原始约定**。下面写出的 HTTP URL、预测结果 JSON 包装、执行状态 JSON 是 **SmartSpace 前端额外提出的适配建议**，必须与 ML / DL / 执行模块同学确认，并不意味着他们已经提供了这些接口。

## 一、她们在源文件中实际要求什么？

| 类别 | 约定内容 | 前端责任 | 上游/后台责任 |
| --- | --- | --- | --- |
| 原始 Prompt | 完整保留 `original_prompt` | 收集/显示用户完整指令 | ML 不得把原文降格为关键词/八维标签 |
| 计划格式 | UTF-8 `task_plans.json`，`schema_version: "1.0"` | 接收、验证、可原样下载 | ML 生成 `plans`，一条原始 Prompt 对应一个 plan |
| 计划 ID | `prompt_id`、`step_id` 稳定且唯一 | 用于关联图形、预测和报告 | ML 保持执行日志的稳定关联 |
| 子任务 | `order`、`prompt_template`、`dimensions`、`depends_on`、`context_from` | 显示完整指令、顺序及依赖 | ML 保证指令可执行、约束完整、依赖无环 |
| 标签 | 八维：`agents`、`coding`、`reasoning`、`knowledge`、`math`、`multilingual`、`multimodal`、`instruction_following` | 展示标签 | ML 执行分类和规划 |
| 上游内容 | `context_from` 第一版 `mode:"full_output"`；占位符如 `{{T1.output}}` | 显示上下文流向，**不随意替换** | 执行模块在运行时替换真实上游输出 |
| 原始资料 | 不能只传文件名，可用 `input_refs` | 可把补充资料全文作为 `content` 传入 | 执行模块需拿到最终实际输入或可靠长度信息 |
| 规划方式 | `rules_ml` / `llm_assisted` | 显示生成方式 | 优先规则，确有必要再调用规划 LLM |
| 规划费用 | 外部规划 LLM 独立记录 input/output Token、模型和费用 | 预留展示 | 服务端计入总成本 |
| DL 预测 | 每个子任务 × 候选模型预测**输出 Token** | 显示预测，禁止当作实际值 | DL 结合模型、Tokenizer、生成设置和渲染后输入预测 |
| 执行前依赖 | 上游还未完成时，下游 context token 只是近似 | 显示「执行前 / 近似」 | DL 根据上游预测长度估计 |
| 执行后校准 | 上游真实输出回填后按**下游模型** Tokenizer 重计 | 显示「依赖已回填」 | 执行模块 + DL 更新输入计数/成本 |
| 训练日志 | 如 `execution_records.csv`，真实 `input_tokens` / `output_tokens` 等 | 后台/管理员可查看记录状态，不能在浏览器伪造日志 | **后端实际执行器**产出训练用真实标签 |

**注意：** 原始文件没有定义 HTTP 接口名称，也没有规定预测 JSON 的 `estimates` 字段或状态字段。下面都是前端适配层设计，不是 ML/DL 同学已有实现。

## 二、建议新增的接口和位置

| 建议 HTTP API | 请求/响应 | 前端调用模块 | 页面入口 |
| --- | --- | --- | --- |
| `POST /api/plans` | `prompt_id`、`original_prompt`、可选 `input_refs` → 原始 `task_plans.json` | `js/services/ml-plan-service.js` | 对话页 → 任务分析页 |
| `POST /api/token-predictions` | `task_plans`（完整对象）→ 预测结果 envelope | `js/services/dl-prediction-service.js` | 任务分析页「DL Token 预测」 |
| `GET /api/model-pool`（可选） | `models:[...]`（候选 `model_id`） | 同上 `getModelPool()` | 任务分析页的模型池数量 |
| `POST /api/executions` | `task_plans` + `predictions` → `{run_id,status}` | `js/services/execution-service.js` | 任务分析页「执行计划」 |
| `GET /api/executions/:run_id` | 查询步骤状态、实际 Token、规划 LLM usage 等 | 同上 `getExecution()` | 任务分析页「刷新状态」 |
| `POST /api/reports/generate`（原有） | 聊天消息 + `analysisContext`（上下文，仅供服务端校验）→ `{report}` | `js/services/report-service.js` | 聊天页、任务分析页、报告详情 |
| `GET /api/executions/:id/records.csv`（未来建议） | **仅后台管理员**获取经核验的真实日志 | 尚未实现 | 管理后台，不建议普通客户页 |

上述 URL 已写入 `js/config.js`。项目内的 `../../llm/server/index.js` 提供预留的服务端网关。**如果没有为对应服务配置 URL，网关会明确返回 HTTP 501**，不会假装有真实 ML/DL 服务。

## 三、建议的前后端数据结构

### A. 前端 → ML（我们建议的请求）

```json
{
  "prompt_id": "P001",
  "original_prompt": "2024年销售额100，2025年120。计算增长率并用中文解释。",
  "input_refs": [
    {
      "ref_id": "user-inline-material",
      "content": "用户提供的相关资料原文",
      "source": "frontend_text"
    }
  ]
}
```

`input_refs` 是可选字段；当前页面允许手工粘贴资料原文。真实文件上传要有后端文件存储与读取服务，不能只在前端传文件名。

### B. ML → 前端 / DL（原始文件协议，不要改名）

见 `samples/task_plans.json` 与 `docs/ML_DL_接口约定.md`。核心字段必须保留：

```json
{
  "schema_version": "1.0",
  "plans": [{
    "prompt_id": "P001",
    "original_prompt": "2024年销售额100，2025年120。计算增长率并用中文解释。",
    "planning_method": "rules_ml",
    "subtasks": [
      {
        "step_id": "T1",
        "order": 1,
        "prompt_template": "根据2024年销售额100、2025年120，计算增长率。给出公式和数值结果。",
        "dimensions": ["math", "reasoning"],
        "depends_on": [],
        "context_from": []
      },
      {
        "step_id": "T2",
        "order": 2,
        "prompt_template": "根据计算结果 {{T1.output}}，用中文简要解释销售额变化，并引用计算结果。",
        "dimensions": ["reasoning","multilingual","instruction_following"],
        "depends_on": ["T1"],
        "context_from": [{"step_id":"T1","mode":"full_output"}]
      }
    ]
  }]
}
```

前端在 `js/core/workflow-validation.js` 中会检查必填字段、八维范围、步骤编号、依赖引用、上游顺序、`context_from` 模式及占位符引用。校验只是协助联调，ML 和 Executor 仍须在后端校验完整性。

### C. DL → 前端（**建议，不在原始约定里**）

```json
{
  "schema_version": "frontend-1.0",
  "prompt_id": "P001",
  "source": "dl_service",
  "estimates": [
    {
      "step_id": "T1",
      "model_id": "candidate-model-A",
      "predicted_output_tokens": 60,
      "estimated_input_tokens": 45,
      "phase": "pre_execution",
      "tokenizer_model_id": "candidate-model-A",
      "generation_settings": {"max_output_tokens": 256},
      "estimated_cost": null,
      "currency": "USD",
      "is_provisional": false
    },
    {
      "step_id": "T2",
      "model_id": "candidate-model-B",
      "predicted_output_tokens": 82,
      "estimated_input_tokens": 120,
      "phase": "pre_execution",
      "tokenizer_model_id": "candidate-model-B",
      "generation_settings": {"max_output_tokens": 256},
      "estimated_cost": null,
      "currency": "USD",
      "is_provisional": true
    }
  ]
}
```

数值为**示例**，非真实 DL 模型输出。真实 DL 同学可以返回其实际格式，然后只改 `js/services/dl-prediction-service.js` 做字段适配，不需要改页面布局。

在有上下文依赖的子任务上，`pre_execution` 的 `estimated_input_tokens` 应标为近似值。执行上游后，`phase` 可以变成 `post_dependency`，并用下游模型 Tokenizer 的真实输入重算；两阶段结果应能追溯。

### D. Executor → 前端（**建议，不在原始约定里**）

`POST /api/executions` → `{ "run_id": "run-001", "status": "queued" }`

`GET /api/executions/run-001` → 示例：

```json
{
  "run_id": "run-001",
  "prompt_id": "P001",
  "source": "backend",
  "status": "completed",
  "steps": [
    {
      "step_id": "T1",
      "model_id": "candidate-model-A",
      "status": "completed",
      "actual_input_tokens": 53,
      "actual_output_tokens": 48
    }
  ],
  "planning_usage": {
    "model_id": "planner-model",
    "input_tokens": 0,
    "output_tokens": 0,
    "cost": null
  }
}
```

建议执行器在上游任务完成后，通过 `GET /api/executions/:run_id` 可选返回 `updated_predictions`，结构与 DL 的预测 envelope 一致，将下游步骤标记为 `phase: "post_dependency"`。前端已预留自动替换并刷新预测表格的逻辑；重算工作必须在后端用下游模型的 Tokenizer 完成。

上面 53/48 **也是示例字段值**，不代表执行已发生。真实值必须由执行器记录。若 `planning_method=rules_ml` 且没有调用外部规划 LLM，`planning_usage` 可以为 `null`；如果是 `llm_assisted`，应保存规划调用的真实 usage 和成本。训练用原始日志应由后端维护，见 `samples/execution_records.required_columns.csv`（仅列名，无伪造数据）。

### E. 报告生成（现有接口扩展）

```json
{
  "sessionId": "chat-xxx",
  "messages": [{"role":"user","content":"..."}],
  "analysisContext": {
    "task_plans": {"schema_version":"1.0","plans":[]},
    "predictions": null,
    "run_id": null
  }
}
```

`analysisContext` **只是前端保存的快照线索，不是可信计费数据**。后端必须用 session/run ID 查自己的可信记录，再输出真实 `metrics`。本项目在 Demo 模式会把计划和候选预测作为报告的附录，**不会把预测值灌入实际 token KPI**。

## 四、定位表：该修改哪些文件？

| 角色 | 位置 | 用途 |
| --- | --- | --- |
| 入口 HTML | `pipeline.html` | 全新「任务与 Token 分析」页面 |
| 左侧导航 | `js/components/shell.js` | 在「对话工作台」和「报告中心」之间增加入口 |
| 聊天入口 | `js/pages/chat-page.js` | 顶部按钮、回复下方按钮跳转任务分析 |
| 核心联调页面 | `js/pages/pipeline-page.js` | 原始 Prompt、ML 子任务、DL 预测、执行状态 |
| 页面样式 | `css/pipeline.css` | 专属于新页面，避免影响已有页面 |
| 端点配置 | `js/config.js` | 统一管理各个建议 URL 和 Demo 开关 |
| 数据验证 | `js/core/workflow-validation.js` | 检查 `task_plans.json` 约定、预测结构 |
| ML 适配 | `js/services/ml-plan-service.js` | 同学提供 JSON/API 后在这里接入 |
| DL 适配 | `js/services/dl-prediction-service.js` | 同学输出模型预测后在这里接入 |
| Executor 适配 | `js/services/execution-service.js` | 任务启动与实际 usage 状态回传 |
| 本地分析草稿 | `js/core/store.js` | 以 sessionId 关联计划、预测和执行状态 |
| 报告联动 | `js/services/report-service.js` | 把分析快照作为报告上下文/附录 |
| 报告展示 | `js/pages/report-detail-page.js` | 展示 ML/DL 分析附录 |
| MD 导出 | `js/services/markdown-export.js` | 导出 ML/DL 分析附录 |
| 服务端网关 | `../../llm/server/index.js` | 转发到真正 ML/DL 服务，无密钥暴露 |

## 五、无需后端先联调的方式

1. `npm start` 运行项目，打开 `/pipeline.html`。
2. 点击 **载入协议示例**，看到 P001 的 `T1`、`T2`、`{{T1.output}}` 和依赖关系。
3. 点击 **下载 JSON**，拿到完整 `task_plans.json`。也可以点击 **导入 task_plans.json** 导入同学交付文件。
4. 点击 **载入预测示例**，看到按 `step_id × model_id` 组织的估算数据和 T2「执行前近似」提示；也可以导入 DL 同学自定义预测 JSON（需符合建议的前端格式）。
5. 当前 `DEMO_MODE=true` 保留 ML/DL 演示；`EXECUTION_DEMO_MODE=false` 时，只要有有效任务计划，就可使用本地 Qwen3 执行并查看真实 usage。正式 ML/DL API 接好后，再关闭 `DEMO_MODE` 并设置相应服务地址。

若原有报告页下载 MD/PDF，功能仍然保留。新的关联报告还会显示 ML/DL 附录。请注意：前端 PDF 导出是图片化分页 PDF，文字不支持全文检索；正式交付可改为后端生成可搜索 PDF。

## 六、服务端环境变量（建议网关）

```bash
export ML_PLAN_SERVICE_URL="http://127.0.0.1:8101/plans"
export DL_TOKEN_SERVICE_URL="http://127.0.0.1:8102/token-predictions"
export DL_MODEL_POOL_SERVICE_URL="http://127.0.0.1:8102/models"
export EXECUTION_START_SERVICE_URL="http://127.0.0.1:8103/executions"
export EXECUTION_STATUS_SERVICE_URL_TEMPLATE="http://127.0.0.1:8103/executions/{run_id}"

# 如果服务端需要单独密钥，可额外设置：
# ML_SERVICE_API_KEY=...
# DL_SERVICE_API_KEY=...
# EXECUTION_SERVICE_API_KEY=...
```

这些端口和路径是示范值，不代表你们同学的真实部署位置。务必先协商接口地址、认证方式和错误格式。

## 七、交付边界与上线前待办

- ✅ 前端保留完整输入 → 计划 JSON → DL 预测 → 执行查询 → 报告的接入位置。
- ✅ 适配同学当前「先交付 JSON 文件」的协作方式。
- ✅ 校验计划 ID、顺序、维度、依赖、占位符。
- ✅ 与聊天会话及报告数据关联；未接入 DL 时保持真实数值为空。
- ⏳ 需同学提供实际 ML/DL/Executor 服务地址、响应结构和身份验证方式。
- ⏳ 需后端提供可信真实 usage、规划 LLM 用量、实验对照和质量评估。
- ⏳ 需生产后端替代当前 localStorage，增加企业用户登录、权限、租户隔离、数据治理和速率限制。

**最重要的接口原则：** `task_plans.json` 是执行前的计划，DL 预测是估计，`execution_records.csv` 才包含实际监督数据。SmartSpace 前端不应该把三者混淆。
