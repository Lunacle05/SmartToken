# SmartToken LY：四模型结构、ML 拆分和 LLC 真实接口（2026-11-16）

> **面向 LLC / YJR / SYH 组员的正式交接说明。** 基于本次上传的 `SmartToken_LY_V051_数据标注与四模型架构完整集成_20261116 (1).zip` 中的实际 `ly/` 代码与模型资产核对；本说明优先于包中描述旧版本状态的 README。  
> **模型能力 ≠ 任务拆分质量 ≠ Token 预测准确度 ≠ Runner 真实执行能力。** 四者必须分开验收。

## 1. 一分钟了解 LY 做什么

LY 接收用户任务，通过冻结的八维多标签模型识别需求，再依据 Data B 两阶段 ML Splitter 与有限的显式语法规则生成 Direct / Split TaskPlan 和 DAG。

八个维度固定为：`coding`, `math`, `reasoning`, `knowledge`, `multimodal`, `multilingual`, `agents`, `instruction_following`。

```
LLC 用户请求
   ↓
LLC Node 网关 POST /api/plans
   ↓  ML_PLAN_SERVICE_URL
LY POST /plans （兼容 LLC 旧格式）或 POST /task-plan（原生 V1.0）
   ↓
TaskDecomposer:
   ① V5 / Candidate C / Best8 / Hybrid-H1 冻结八维分类器
   ② 显式并行 / 混合语法保护（窄范围规则）
   ③ Data B 双模型 ML Splitter（应否拆分、边界），或显式 Rule
   ④ TaskPlan / DAG / input_refs / direct_task
   ↓
LLC：Token Predictor、PredictionMatrix、模型真实 Usage 采集
YJR：模型 Catalog / 候选筛选
SYH：优化与 Runner 真正执行、成本/Token 回执
```

**LY 不负责预测真实 Token 消耗或美元费用，不负责让下游模型自动可调用。** LY 产出的 `dimension_confidence` 是八维任务能力分类分数，不是 Token 数、模型质量预测或执行成功概率。

## 2. 一个正式后端 + 三条研究路线

| 后端参数 | 定位 | 原文处理 / Encoder | 冻结预测头 |
|---|---|---|---|
| `v5` | 唯一正式默认 | 原始 V5 FastTokenizer / 512 tokens / 384维；`context + "\nUSER:\n" + text` | `ly/models/v5/model_bundle.joblib` 的八头和阈值 |
| `candidate_c` | 主要研发基线 | 与 V5 相同的原始上下文拼接；384维 Encoder | Coding、Reasoning、IF 用纯384维；Math、Knowledge、Multimodal、Multilingual、Agents 另拼接20,000维 char TF-IDF（20,384维），冻结八头与阈值 |
| `best8` | 研究后端 | 五个 V14 头：研究重建 SentencePiece、prompt-only、BOS+最多126文本 tokens+EOS、128长、mean pooling+normalize；三个 V5 头：FastTokenizer、prompt-only、512长 | V14：Coding、Knowledge、Multilingual、Agents、IF；V5：Math、Reasoning、Multimodal |
| `hybrid_h1` | 固定融合研究后端 | 各维严格复用上述原生输入预处理；不统一或平均 Embedding | Candidate C：Coding、Reasoning；Best8：其余六维 |

**注意**：Best8 里 V14 五头的 SentencePiece 在历史代码里是 `tokenizer_from_json_research.model`；它不是 V5 的 `tokenizer.json`。当前源码 `research_backends.py` 已采用 SPM 路径，原始历史独立缓存生成脚本缺失的限制仍需保留。研究模式必须显式授权，不能因为历史分数较高就自动晋级。

### 已核对的模型文件

| 文件（相对于 `ly/`） | 作用 | SHA256 |
|---|---|---|
| `models/v5/model_bundle.joblib` | 官方 V5 | `e044c01f98a796ea6a1c0fee3f0ddfdacc57ebd336b4d90b8526a143129b23e7` |
| `experiments/shadow_candidates_v3/candidate_c_selective_ab.joblib` | Candidate C | `ad75434baac6922657bbf58f3c0a495e88d2b7e1042dc79e6d26faee675d4733` |
| `experiments/shadow_candidates_v3/candidate_b_e5_char_tfidf.joblib` | C 所需 char TF-IDF Vectorizer | `72cb3104ecc16d1c51fe7838469d2eefd97fdcf004eeb66eb4ec5af0ce57ec8c` |
| `experiments/best8_v14_v5/research_head_bank_RESEARCH_ONLY.joblib` | V14 五个头 | `fd6fd5fb5299a1e2610747512cc8846dba09da7d74239501fddc4260dd69f7cf` |
| `experiments/best8_v14_v5/v5_model_bundle.joblib` | Best8 的 V5 三头 | 与官方 V5 相同哈希 |
| `experiments/best8_v14_v5/tokenizer_from_json_research.model` | V14 SPM | `9104bbc7a7761d39b75d18f646ed28359e94d5fa1513000659e874bbb2d79c92` |
| `data/models/task_classifier/sentence_transformer_active_learning_targeted_v1/embedding_model/tokenizer.json` | 原始 FastTokenizer | `6040ba36e3e2f7b2fa6ae076b69d024a08666bea4c345105a32e542900fcc7e7` |

上述哈希在本次上传的 ZIP 内逐一计算通过。**V14 SPM 和 FastTokenizer 已在包里；并不缺 Tokenizer。**

## 3. ML Splitter 是另一条独立模型路线

`ly/src/task_decomposer/ml_splitter.py` 使用两份 Data B 冻结权重：

| 文件 | 作用 | SHA256 |
|---|---|---|
| `data/models/dataB_600/structural_should_split_bundle.joblib` | ML 应否拆分 | `6cd2859302d7045dbfd8fa16f47b1f987425ee963b2f83f6c647d61efe13918f` |
| `data/models/dataB_600/boundary_gold_independent_bundle.joblib` | ML 有效连接词 / 拆分边界 | `f239e94222f4402ef32f146953c440ba107e58ee71828b3927c3ae5ec146ae8e` |

在最新版 `serve.py` / `integration/bridge.py` 中：
- `--splitter auto` 为默认：上述两份权重都在时选择 `ml`；否则回退 `rule` 并显示实际策略。
- `--splitter ml`：显式要求 ML；缺模型则失败，不能伪装为 Rule。
- `--splitter rule`：手动使用规则拆分。
- 显式并行双对象、明确四步 fork/join 等窄规则在 ML/Rule 常规边界识别之前执行；因此 **`splitter=ml` 不代表每个请求都由纯 ML 决定 DAG**。
- Budget / `quality_priority` 保留在 RunRequest 中供下游优化，LY 不用它们代替拆分任务语义。`allow_split` 与 `max_subtasks` 则确实影响是否拆分及任务上限。

## 4. LLC 必须调用的端点

推荐用现有 **`ly/scripts/serve.py`**（标准库 HTTP，无需额外 FastAPI 框架）。

| 调用 | 用途 | 请求 | 返回 |
|---|---|---|---|
| `GET /health` | 读取当前 backend、splitter、模型加载状态 | 无 | 健康及模式字段；**不是 F1 或真实 Provider 验收** |
| `POST /plans` | LLC Node 旧接口 | `prompt_id`, `original_prompt`, `input_refs: []`, 可选 `constraints`, `generation` | `plans[].subtasks[]`，附只读 `canonical_task_plan`、`run_request_v1` |
| `POST /task-plan` | **正式 RunRequest / TaskPlan V1.0**，YJR/SYH 推荐 | `schema_version`, `request_id`, `original_prompt`, `constraints`, `generation` | `schema_version`, `request_id`, `subtasks`, `direct_task` |

### 4.1 正式 RunRequest 请求实例（来源为仓库 fixture）

```json
{
  "schema_version": "1.0",
  "request_id": "demo-001",
  "original_prompt": "先写Python计算Q1销售额100和Q2销售额120的增长率，然后用中文解释结果，最后给出两条建议。",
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

原生 `TaskPlan` 中，Direct 策略的 `subtasks` 为空数组但保留 `direct_task`。Split 策略则保留 `subtasks` **和 Direct 备选**；每个任务包含 `subtask_id`, `instruction`, `dimensions`, `dimension_confidence`, `depends_on`, `input_refs`, `output_type`。当前 `output_type` 只能为 `text`，不能把文件/媒体支持当成已经完成。

### 4.2 LLC 旧格式请求

```json
{
  "prompt_id": "P001",
  "original_prompt": "先计算销售增长率，再总结结论。",
  "input_refs": [],
  "constraints": {
    "budget_usd": 0.1,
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

LY `task_plan_to_task_plans()` 转成旧 `plans[]`，字段包含 `step_id`, `order`, `prompt_template`, `dimensions`, `dimension_confidence`, `depends_on`, `context_from`。**下游旧执行器通常只消费 `plans[]`；新增的 `canonical_task_plan` sidecar 只是帮助保留完整原生结构，不能擅自假设 LLC 已在使用它。**

LLC Node 配置：`ML_PLAN_SERVICE_URL=http://127.0.0.1:8101/plans`，其自身向外提供 `POST /api/plans`。如开启 LY 鉴权，LLC 还需设置对应 Token 转发；本地验证需 LLC 负责人关闭 Mock/Demo 模式并检查真实响应。

### 4.3 重要接口限制

- **请求不能用 JSON 临时切换模型**；启动 LY 进程时用 `--backend` 固定实例，或通过明确配置的研究服务路由不同端口。
- `/plans` 和 `/task-plan` **不会返回八维完整 score 向量**；`dimension_confidence` 仅包含被预测为正类的维度。LLC 若需要完整八维分数用于 DL 特征，必须另行协商一个经批准的新只读协议，不要把“没返回”视为分数 0。
- `input_refs` 非空素材：旧 `/plans` 适配直接返回 `MATERIAL_NOT_SUPPORTED`，不会假装已经加载附件。
- 八维全零可能合法，旧 LLC 契约要求非空维度时 LY 返回 `CLASSIFICATION_EMPTY_OR_UNKNOWN`，**不会将全零伪造成 IF=1**；LLC/YJR/SYH 需联合签收新协议。
- `/task-plan` 原生字段严格，不等于 RunRequest 已具备真实 `available_tools`、附件 MIME、URL fetch status 等运行时事实。
- 成功返回 TaskPlan **不表示** YJR 可调用 Provider、LLC 的 Token Predictor 已训练或 SYH 已真实执行。

## 5. 本地启动（以 SmartToken-main 为工作目录）

**首先从本地安装缺失的大 Encoder 权重。** 原始 `model.safetensors` 应放在：

`ly/data/models/task_classifier/sentence_transformer_active_learning_targeted_v1/embedding_model/model.safetensors`

预期 SHA256：`7a77d5da5ee721c7c740e4082447d3026b6521d3eac5edb93edb6aa88f03b7d7`，原始大小 **470,637,416 bytes**。

```bash
# 建议部署使用 Python 3.11，与历史 scikit-learn 1.9.1 配套
python -m pip install -r ly/requirements.txt
python -m pip install -r ly/requirements-team.txt

# 必须通过：run_ready=true
python ly/scripts/preflight_delivery.py --strict-runtime

# 默认正式 V5 + 已恢复的 ML 拆分
python ly/scripts/serve.py --backend v5 --splitter ml --host 127.0.0.1 --port 8101

# 另开进程：Candidate C，研究用途
python ly/scripts/serve.py --backend candidate_c --allow-research-backend --splitter ml --port 8102

# Best8 / Hybrid-H1，需明确承认研究用途
python ly/scripts/serve.py --backend best8 --allow-research-backend --acknowledge-research --splitter ml --port 8103
python ly/scripts/serve.py --backend hybrid_h1 --allow-research-backend --acknowledge-research --splitter ml --port 8104
```

以上端口用于示例；多个命令须分别在不同终端/进程启动。不需要四个服务一起启动才可供 LLC 正式调用。**LLC 正式默认连接 8101，研究对照则另接选定端口。**

```bash
curl http://127.0.0.1:8101/health
curl -X POST http://127.0.0.1:8101/task-plan \
  -H "Content-Type: application/json" \
  --data-binary @ly/fixtures/RunRequest.json
```

也可用可选 FastAPI 入口 `uvicorn ly.integration.ml_api:app --host 127.0.0.1 --port 8123`，其中通过 `SMARTTOKEN_LY_BACKEND`, `SMARTTOKEN_ALLOW_RESEARCH`, `SMARTTOKEN_ACCEPT_UNVERIFIED_ENCODER`, `SMARTTOKEN_LY_SPLITTER` 配置模型及拆分。**不要同时假设两个服务入口共用请求级动态模型切换。**

## 6. LLC 如果想复现 LY，究竟要什么？

| LLC 目标 | 需要 | 不需要 |
|---|---|---|
| **仅调用 LY** | 可访问的 `POST /plans` / `/task-plan`；请求/响应契约；LY 服务端已安装的权重、依赖 | LY 的原始 Data A / Data B 训练表、私有 Test Gold |
| **在 LLC 电脑独立部署冻结四模型** | `ly/src`, `ly/integration`, `ly/scripts`, `ly/models`, `ly/experiments` 中冻结 joblib、两个 Tokenizer、完整原始 Encoder 权重、兼容 Python 依赖、Data B 两模型 | 历史训练集（仅推理无需重新训练） |
| **完全从头复训 Candidate C** | 精确原始 3,954 条训练记录、3,621 分组账本、历史脚本/配置/Gold、模型与随机种子 | 只拿 V14 4,000 条 CSV **不够** |
| **完全复训 V14 / Best8** | V14 4,000 研究数据及 3,831 分组记录、原始研究训练代码、缓存或严格可复算的 128-token SPM Embedding、冻结选择记录 | 不等于已完成新的独立八维 Gold 证明 |
| **完全复训 Data B ML 拆分** | 原始 `dataB_600.parquet` / `dataB_candidates_600.parquet`、划分和生成记录、训练脚本 | 当前已恢复的两个 joblib **足以推理**，但不等于有原始数据可复训 |
| **训练 LLC DL Token Predictor** | 实际多模型执行产生的 Usage/Token 标签，及 `model_id`, task features, RunRequest, `input_refs`, generation、运行成功状态 | LY 八维 Gold **不能充当**实际 Token 训练标签 |

LLC 的 Token Predictor 推荐训练行：`request_id, subtask_id, model_id, subtask_instruction, predicted_dimensions, dependency_context, generation, actual_input_tokens, actual_output_tokens, provider_usage_source, status, actual_cost_usd`。实际 Token 必须取自可验证 Provider/Runner 回执；没有就标记 `MISSING`，不要填模拟数字当 Gold。

SYH 真实 Runner 使用 `ly.integration.service_factory:create_service`，要求实际的 `SMARTTOKEN_TOKEN_PREDICTOR`、`SMARTTOKEN_EXECUTION_ADAPTER`、`SMARTTOKEN_BUILD_MESSAGES`、`SMARTTOKEN_COUNT_INPUT_TOKENS` 回调；YJR 真实模型目录当前仍有外部证据门槛，不能由 LY 单方面宣布全链路成功。

## 7. 能力结果：不要把历史最佳展示和当前实测混淆

| 冻结后端 | 历史基线（不同评测协议） | v0.5.1 VALID 48（旧预测） | v0.5.1 Research TEST 48（旧预测） |
|---|---|---:|---:|
| V5 | 历史 0.6726 | 0.6127 | 0.6304 |
| Candidate C | 旧191 VALID：**0.7491** | 0.7185 | **0.7455** |
| Best8 | 0.8205 是**不同历史逐维结果的算术平均，并非统一实测** | **0.7468** | 0.7246 |
| Hybrid-H1 | 0.8454 是**跨历史协议算术组合，并非统一实测** | 0.7397 | 0.7194 |

48+48 是 AI 初审 v0.5.1 研究数据，非人工独立盲测；Research TEST 已参与诊断，Agents 等正例极少。**上表的 Best8/Hybrid 是最终 SPM 输入修复前的保存预测，不能代表修复后新模型的八维 F1**。本次交接没有新增新文本推理/独立盲测结果，不宣称 Macro-F1 已达到0.85。

最终指标仍为**八维正类 Macro-F1 ≥ 0.85，挑战0.90**。需新的独立人工 Gold、按来源与正负支持报告。

## 8. LLC 接收验收清单

- [ ] 真实 V5 服务进程启动，`GET /health` 显示 `backend=v5`、`splitter=ml`、不是 `demo_mock`。
- [ ] `preflight_delivery.py --strict-runtime` 通过，原始 Encoder 哈希正确。
- [ ] `POST /plans` 真正从 LLC Node 转发到 LY，并查看错误及耗时日志。
- [ ] 原生 `POST /task-plan` 的 Direct / Split、DAG、预算、生成参数不丢失。
- [ ] 分别测一条 Direct、两步拆分、并行任务、fork/join 和全零维度异常。
- [ ] LLC 明确哪些 TaskPlan 字段进入 Token Predictor 特征，绝不把未返回的置信度当零。
- [ ] 真实 Provider Usage 由 LLC/SYH 采集，跑通 YJR 选择和 SYH 执行后才宣布端到端。
- [ ] 研究后端没有被配置为生产默认；最新四模型八维 F1 不冒用历史结果。
