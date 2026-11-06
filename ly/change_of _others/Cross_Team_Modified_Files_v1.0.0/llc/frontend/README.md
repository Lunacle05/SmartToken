# SmartSpace 前端 1.0 + 本地 Qwen3 接入

以回答质量为前提，优化 LLM Token 消耗，并将对话整理为可实施的客户报告。

**本仓库是可编辑的前端项目 + Node.js API 服务。**
聊天、报告和任务执行默认请求服务端的本地 Qwen3 模型；ML/DL 计划与预测仍使用演示数据。报告可以下载为 `.md` 和**真正的多页 `.pdf` 文件**。

## 1. 快速启动

建议安装 Node.js 20 或更新版本，并按第 6 节启动 Ollama 与 Qwen3，然后在本仓库的 `llc/frontend` 目录执行：

```bash
npm start
```

浏览器访问 <http://127.0.0.1:3000/>。只想查看离线演示时，可暂时把 `js/config.js` 中的 `LLM_DEMO_MODE` 改为 `true`。

**不想使用 Node？** 也可在项目根目录执行：

```bash
python -m http.server 8000
```

浏览器打开 <http://127.0.0.1:8000/>。这种静态方式需要把 `LLM_DEMO_MODE` 改为 `true`；否则聊天和报告会请求不存在的后端。ML 任务计划导入和预测示例仍可使用。

如需检查接口结构与模块互通，运行：

```bash
npm test
```

测试涵盖 `task_plans.json` 校验、依赖与维度错误检测、DL 前端适配格式以及报告附录。

> 不建议直接双击打开 `index.html`。ES Modules 和部分浏览器的 `localStorage` 在 `file://` 环境有安全限制，推荐使用本地 HTTP 服务器。

## 2. 项目结构

```text
frontend/
├── index.html                  # 对话工作台
├── reports.html                # 报告中心（报告列表）
├── report.html                 # 报告详情与下载
├── pipeline.html               # ML 任务拆分 / DL Token 预测 / 执行对接
├── package.json               # npm start，无 npm 依赖
├── examples/
│   ├── SmartSpace-Sample-Report.md
│   └── SmartSpace-Sample-Report.pdf
├── assets/
│   ├── smartspace-wordmark.png # 横向 Logo
│   └── smartspace-mark.png     # 方形 Logo
├── css/
│   ├── tokens.css              # 品牌颜色、排版、圆角等
│   ├── base.css                # CSS Reset 和基础元素
│   ├── layout.css              # 共用侧栏、顶部导航
│   ├── components.css          # 通用按钮、卡片、KPI
│   ├── chat.css                # 聊天页面样式
│   ├── reports.css             # 报告中心 / 详情样式
│   ├── pipeline.css            # ML / DL 任务分析页面
│   └── responsive.css          # 响应式 / 移动端
├── js/
│   ├── app.js                  # 页面入口和路由分发
│   ├── config.js               # DEMO_MODE / API_BASE_URL
│   ├── core/
│   │   ├── store.js            # 会话、报告本地存储
│   │   ├── utils.js
│   │   ├── workflow-validation.js # ML→DL 约定校验
│   │   ├── markdown.js         # 安全基础 Markdown 行内格式
│   │   └── icons.js
│   ├── data/
│   │   └── fixtures.js         # 内置示例会话与示例报告
│   ├── components/
│   │   ├── shell.js            # 共用布局 / 侧栏 / Toast
│   │   └── report-actions.js   # MD/PDF 导出按钮
│   ├── pages/
│   │   ├── chat-page.js        # 对话工作台交互
│   │   ├── reports-page.js     # 报告列表交互
│   │   ├── report-detail-page.js
│   │   └── pipeline-page.js    # ML / DL 接口 UI
│   └── services/
│       ├── chat-service.js     # 对话服务（模拟 / 后台）
│       ├── report-service.js   # 报告服务（模拟 / 后台）
│       ├── ml-plan-service.js  # 任务计划请求 / 示例
│       ├── dl-prediction-service.js # 输出 Token 预测适配
│       ├── execution-service.js # 执行状态与真实 Usage 查询
│       ├── markdown-export.js  # Markdown 文件生成
│       ├── pdf-export.js       # 浏览器本地生成 PDF
│       └── download.js        # Blob 下载
├── samples/
│   ├── task_plans.json         # 同学协议原样示例
│   ├── token_predictions.frontend_example.json # 提议的 DL 格式（样例）
│   ├── execution_status.frontend_example.json
│   └── execution_records.required_columns.csv # 只有表头，无假训练数据
└── docs/
    ├── ML_DL_接口约定.md       # 原始上传文档
    ├── FRONTEND_ML_DL_INTEGRATION.md # 本次对接设计
    └── API_CONTRACT.md         # 前后端接口字段约定
```

Node API 与 Ollama 接入代码位于同级目录 `../llm/server/`；部署时 `frontend/` 和 `llm/` 必须一起保留。

## 3. 现在可以体验的功能

- **聊天工作台**：新建会话、保存历史、发送消息、展示演示回复、停止生成。
- **生成报告**：聊天后点击顶部 **生成优化报告** 或回复下方的入口，跳到报告详情。
- **报告中心**：查看全部报告、搜索、打开详情、基于当前会话生成新报告。
- **报告详情**：执行摘要、关键指标、发现、优先级建议、实施动作、阶段计划及数据说明。
- **下载**：
  - `.md`：UTF-8 Markdown，适合二次编辑；
  - `.pdf`：浏览器通过 Canvas 生成真实 A4 多页 PDF 文件，直接下载，无 CDN。
- **品牌**：使用最新 SmartSpace Logo；移动端也有侧边栏抽屉。
- **数据存储**：演示数据存在当前浏览器的 `localStorage`，不会传到外部服务。

## 4. ML / DL 接口对接工作台（新增）

浏览器访问 <http://127.0.0.1:3000/pipeline.html>，左侧导航也已增加 **任务与 Token 分析**。

页面包括：

1. **完整原始 Prompt**：可从当前会话自动填入，也可编辑；长资料可直接传入 `input_refs.content`。
2. **ML 任务计划**：调用建议的 `POST /api/plans`，或直接导入同学提供的 `task_plans.json`。自动校验 v1.0、ID、八维标签、依赖关系和占位符。
   - **DAG 可视化**：Direct、2-4 步任务、依赖边、节点详情、缩放、拖拽、请求历史和移动端横向滚动。
3. **DL Token 预测**：建议的 `POST /api/token-predictions` 返回模型 × 子任务输出估计。也可导入模拟预测 JSON，显示执行前的依赖近似提示。
4. **实际执行回传**：预留 `POST /api/executions`、`GET /api/executions/:run_id`，只展示后端返回的真实 usage。
5. **生成客户报告**：把计划 / 预测作为附录，现有 MD/PDF 报告功能保持兼容。

⚠️ **重要**：上传的文件定义的是 ML → DL 的 JSON 文件协议，并没有规定 HTTP URL。当前项目所用 URL、DL 返回字段和执行状态字段是前端提出的**待协商方案**。没有联通真实后台时不会捏造实际 Token 统计。

建议先阅读 **[docs/FRONTEND_ML_DL_INTEGRATION.md](docs/FRONTEND_ML_DL_INTEGRATION.md)**。这份文档详细列出了同学明确需要的字段、前端建议接口、每个代码位置和联调步骤。

## 5. 请务必区分“演示数值”和“实际测量”

初始自带一份 **客服助手 Token 优化报告**，其中的 18,420 → 12,960 Tokens、4.6 → 4.5 质量评分和 120 个评估样本都**只是用于 UI 演示的虚构数据**。

由新的聊天内容生成的报告会有实际可执行的建议结构，但 **baselineTokens、optimizedTokens、质量评分、样本量会保持空值**，直到接入你们的模型用量记录与评测系统。

真实的 token 节省率应按相同实验口径计算：

```text
saving = (baselineTokens - optimizedTokens) / baselineTokens * 100%
```

并在质量门槛（满意度、准确率、任务解决率等）达标后，才将其视为有效优化。

## 6. 连接本地 Ollama + Qwen3 8B

在 Linux 实例上安装 [Ollama](https://docs.ollama.com/linux)，从 `llc/frontend/` 把模型放在同级的 `llm/` 目录，并启动只监听本机的服务：

```bash
mkdir -p ../llm/models/ollama
OLLAMA_MODELS="$(cd .. && pwd)/llm/models/ollama" OLLAMA_HOST=127.0.0.1:11434 OLLAMA_NO_CLOUD=1 ollama serve
```

在另一个终端拉取模型。也可以从[千问官方魔塔仓库](https://modelscope.cn/models/Qwen/Qwen3-8B-GGUF/summary)下载 `Qwen3-8B-Q4_K_M.gguf`，创建内容为 `FROM /模型文件绝对路径` 的 Modelfile，再运行 `ollama create qwen3:8b -f Modelfile` 导入。

```bash
OLLAMA_HOST=127.0.0.1:11434 ollama pull qwen3:8b
```

然后启动 SmartSpace。Ollama 的本地兼容接口不需要 API Key；浏览器只请求 SmartSpace 的聊天、报告和执行 API，不直接连接 Ollama。

```bash
export HOST=127.0.0.1 PORT=6006
export LLM_API_URL=http://127.0.0.1:11434/v1/chat/completions
export LLM_MODEL=qwen3:8b
read -rsp 'SmartSpace 访问密码: ' SMARTSPACE_ACCESS_PASSWORD; export SMARTSPACE_ACCESS_PASSWORD; echo
npm start
```

网页和 API 均使用 HTTP Basic 认证，用户名固定为 `smartspace`，密码通过服务端环境变量提供。配置模型却未设置密码时，服务会拒绝启动；仅本机测试可以显式设置 `SMARTSPACE_ALLOW_UNAUTHENTICATED=1`。`js/config.js` 的 `LLM_DEMO_MODE=false` 控制聊天与报告，`EXECUTION_DEMO_MODE=false` 控制计划执行，`DEMO_MODE=true` 继续保留 ML/DL 的演示数据。执行不依赖 DL 预测；每个子任务都使用本地 Qwen3，实际 Token 只从 Ollama 的 `usage` 读取。执行记录暂存在 Node 进程内，服务重启后会清空。若改接远程 OpenAI 兼容服务，还需在服务端设置 `LLM_API_KEY`；不要把密钥写进前端文件。正式对外使用前仍需按实际场景补齐限流和更完整的账户管理。

### 调整模型参数和提示词

在启动 `npm start` **之前**设置服务端环境变量，修改后重启 Node：

| 变量 | 默认值 | 用途 |
| --- | ---: | --- |
| `LLM_TEMPERATURE` | `0.25` | 生成随机性，允许 `0` 到 `2`；更低通常更稳定 |
| `LLM_CHAT_MAX_TOKENS` | `2048` | 聊天最多生成的 Token |
| `LLM_REPORT_MAX_TOKENS` | `4096` | 报告最多生成的 Token；太小可能截断 JSON |
| `LLM_EXECUTION_MAX_TOKENS` | `2048` | 每个执行子任务最多生成的 Token |

三个上限均允许 `1` 到 `8192` 的整数；服务启动时会检查数值。例：Linux 运行 `export LLM_TEMPERATURE=0.1 LLM_CHAT_MAX_TOKENS=1024`，PowerShell 运行 `$env:LLM_TEMPERATURE='0.1'; $env:LLM_CHAT_MAX_TOKENS='1024'`。这些参数由 Node 发送到 Ollama 的 `/v1/chat/completions`；上下文长度则在 Ollama 的 Modelfile 中用 `PARAMETER num_ctx 8192` 设置，修改后用 `ollama create` 重新生成模型标签。不要把输出上限误当成上下文长度。

聊天、报告和执行的系统提示词集中在 [`../llm/server/prompts.js`](../llm/server/prompts.js)。修改文字后重启 Node 即可。报告提示词中的 JSON 字段名必须与 `../llm/server/index.js` 的报告解析逻辑保持一致；执行提示词只规定子任务的回答方式，具体任务文本仍来自已验证的 `task_plans.json`。本地 Qwen3 当前使用 `reasoning_effort: none` 来减少等待和推理 Token，位置在 `../llm/server/index.js` 的模型请求体中。调整这些选项后运行 `npm test` 并实际生成一份报告检查 JSON 完整性。

原有会话/报告前后端字段见 `docs/API_CONTRACT.md`，ML/DL 新接口请见 `docs/FRONTEND_ML_DL_INTEGRATION.md`。

ML/DL 服务的预留网关可以通过环境变量 `ML_PLAN_SERVICE_URL`、`DL_TOKEN_SERVICE_URL` 和 `DL_MODEL_POOL_SERVICE_URL` 配置；未设置的 ML/DL 服务返回 501。执行默认走本地 Qwen3；设置 `EXECUTION_START_SERVICE_URL` 与 `EXECUTION_STATUS_SERVICE_URL_TEMPLATE` 时可改接外部执行器。

## 7. 常见修改位置

| 想修改的内容 | 文件 |
| --- | --- |
| Logo / 品牌标识 | `assets/` 和 `js/components/shell.js` |
| 品牌颜色、圆角、主字体 | `css/tokens.css` |
| 左侧菜单、顶部布局 | `css/layout.css`, `js/components/shell.js` |
| ML/DL 对接页面 | `pipeline.html`, `js/pages/pipeline-page.js`, `css/pipeline.css` |
| ML/DL 字段适配 | `js/services/ml-plan-service.js`, `js/services/dl-prediction-service.js` |
| 聊天欢迎页、快捷提问 | `js/pages/chat-page.js`, `css/chat.css` |
| 报告列表 | `js/pages/reports-page.js` |
| 报告详情排版 | `js/pages/report-detail-page.js`, `css/reports.css` |
| 报告分析内容 / 后端接口 | `js/services/report-service.js` |
| 导出的 Markdown 结构 | `js/services/markdown-export.js` |
| 导出的 PDF 结构 | `js/services/pdf-export.js` |
| 模型接口及参数 | `../llm/server/index.js` |
| 聊天、报告、执行提示词 | `../llm/server/prompts.js` |

## 8. 后续扩展建议

可以沿用 `js/pages/` + `css/` 的方式继续新增 `projects.html`、`datasets.html`、`analytics.html` 等页面，在 `js/app.js` 中注册初始化函数，并在 `js/components/shell.js` 增加菜单即可。

建议正式版将聊天与报告数据改为服务端持久化，并将优化建议拆成“数据采集 → 模型诊断 → 策略生成 → 实验验证 → 报告交付”的完整流程。

### PDF 的技术限制

当前前端 PDF 使用 Canvas 分页再压入 PDF，因此**文字可阅读但不支持文本选择和全文搜索**。它适合离线原型、演示和验证下载行为。正式版如需要可检索内容、企业字体和可访问性标签，建议将 PDF 渲染放到后端（例如 Playwright 打印 HTML、pdf-lib + 内嵌 CJK 字体等）。
