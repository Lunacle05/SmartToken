# SmartToken LY｜三条研究路线的八维能力、模型选择与 LLC 对接 README

> **适用文件**：`SmartToken_LY_GITHUB_ONLY_20261116.zip` 中的原始 `ly/` 交付代码。
> **文档口径**：仅基于这个交付 ZIP 的已保存评估 JSON、冻结推理后端、`serve.py`、`adapter.py`、LLC Node 网关源码。本文不宣称运行了缺少的原始大型 Encoder。
> **给 LLC 成员的核心结论**：在正式环境只调用 **V5**；研究阶段可显式连接 **Candidate C、Best8、Hybrid-H1** 三条路线。所有接口均返回 TaskPlan，不直接代表模型执行质量或 Token 预测结果。

## 1. 先区分“四个服务后端”与“三条研究路线”

| `--backend` 值 | 角色 | 主要预测来源 | 当前是否可作为正式默认 |
|---|---|---|---|
| `v5` | 正式基准 | 官方 V5 原始八维模型 | **是，唯一默认** |
| `candidate_c` | 研究路线 1 | Candidate C 冻结八维模型，部分维度使用配套 Char TF-IDF | **否，显式启用研究模式** |
| `best8` | 研究路线 2 | 5 个 V14 研究头 + 3 个 V5 冻结头 | **否，显式启用研究模式** |
| `hybrid_h1` | 研究路线 3 | C 的 Coding/Reasoning + Best8 其余六维 | **否，显式启用研究模式** |

V5 是生产回退/基准，不是上述三条研究路线中的第三条。**TaskDecomposer 只有一套**，不同后端只改变八维任务能力预测；它们不会自动更换任务规划器，也不应直接改变 LLC 的 DL 模型质量分数。

### 1.1 八维名称（固定语义，不等于执行能力）

- `coding`：需要编写、理解或修改程序代码；
- `math`：需要数学运算或数学能力；
- `reasoning`：需要多步逻辑推导或问题分析；
- `knowledge`：需要知识事实、领域知识或知识检索；
- `multimodal`：请求涉及图像、视频、音频等非纯文本模态能力；
- `multilingual`：依据 v0.5.1 规范判断的跨语言能力需求；
- `agents`：任务要求真实工具、环境或外部资源操作等代理能力；
- `instruction_following`：任务包含标注规范定义的额外输出/行为约束。

严格以 `ly/docs/SmartToken_LY_八维标注完整规范_v0.5.1.md` 为准；例如纯中文/纯英文**不能仅因语言不同**而标 Multilingual；工具不可用与任务是否需要 Agents 是不同概念。

## 2. 目前到底测到了什么？

**最重要的证据边界**：交付包中的 `evaluation/*pre_spm_fix*` 是 V14 SentencePiece 最后修复**之前**保存的预测重新计分，不是修复后四模型真实端到端推理的新成绩。两组各 48 条且由 v0.5.1 AI 初审，属于**已参与研发的研究集**，不能作为独立盲测晋级结果。

### 2.1 相同研究输入下四后端的整体结果

| 模型 | 48 Validation · Macro-F1 | 48 Research Test · Macro-F1 | Research Test 平均逐维 Accuracy | Research Test 8维完全匹配 |
| --- | ---: | ---: | ---: | ---: |
| 官方 V5 | 0.6127 | 0.6304 | 78.39% | 8.33% |
| Candidate C | 0.7185 | 0.7455 | 82.55% | 10.42% |
| Best8 | 0.7468 | 0.7246 | 81.25% | 16.67% |
| Hybrid-H1 | 0.7397 | 0.7194 | 81.77% | 20.83% |

**解读**：Research Test 上 Candidate C 的正类 Macro-F1 最高（0.7455），Validation 上 Best8 最高（0.7468）。两组量小且来源不一定代表真实业务分布；Agents 正例各只有 2 条，无法证明在正式业务中谁更强。**最新修复后的 Best8 / Hybrid-H1 八维 F1 仍是 NOT_MEASURED，不可使用旧值替代**。

**正类 Macro-F1** 是最终研究指标；平均逐维 Accuracy、八维 Exact Match 均不是同一指标。尤其正例稀少时 Accuracy 看起来可能很高而正类 F1 很低。最终目标为**全新独立 Gold 上八维正类 Macro-F1 ≥0.85，挑战0.90**，当前任何后端都没有达到这个发布证据门槛。

### 2.2 八个维度的正类 F1（Research Test，48 条，修复前）

| 维度 | Gold 正例数 | V5 F1 | Candidate C F1 | Best8 F1 | Hybrid-H1 F1 |
| --- | ---: | ---: | ---: | ---: | ---: |
| coding | 7 | 0.8333 | 0.8571 | 0.9333 | 0.8571 |
| math | 17 | 0.9189 | 0.8718 | 0.8293 | 0.8293 |
| reasoning | 18 | 0.6545 | 0.6667 | 0.6316 | 0.6667 |
| knowledge | 20 | 0.6316 | 0.8372 | 0.7407 | 0.7407 |
| multimodal | 11 | 0.9167 | 0.9565 | 0.8800 | 0.8800 |
| multilingual | 4 | 0.8571 | 1.0000 | 0.8571 | 0.8571 |
| agents | 2 | 0.0000 | 0.6667 | 0.5714 | 0.5714 |
| instruction_following | 6 | 0.2308 | 0.1081 | 0.3529 | 0.3529 |

### 2.3 八个维度的正类 F1（Validation，48 条，修复前）

| 维度 | Gold 正例数 | V5 F1 | Candidate C F1 | Best8 F1 | Hybrid-H1 F1 |
| --- | ---: | ---: | ---: | ---: | ---: |
| coding | 6 | 0.8000 | 0.9091 | 1.0000 | 0.9091 |
| math | 15 | 0.7778 | 0.8108 | 0.8108 | 0.8108 |
| reasoning | 17 | 0.6154 | 0.6154 | 0.5818 | 0.6154 |
| knowledge | 21 | 0.6667 | 0.7273 | 0.7407 | 0.7407 |
| multimodal | 13 | 0.9167 | 0.9600 | 0.9167 | 0.9167 |
| multilingual | 4 | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| agents | 2 | 0.0000 | 0.6667 | 0.6667 | 0.6667 |
| instruction_following | 5 | 0.1250 | 0.0588 | 0.2581 | 0.2581 |

**注意**：以上 F1 是与同批 v0.5.1 AI 初审 Gold 比对后的结果，**不是每个新用户请求会有的“正确率”**。模型服务不会直接返回这些测试指标；它只返回对当前请求或子任务的能力预测。

## 3. 三条研究路线各自的八维 Precision / Recall / F1 / Accuracy（48 条 Research Test，修复前）

下面按真实保存的 `tp/fp/fn/tn` 交叉校验了 F1，全部以**正类**为正例。表内的各维 Accuracy 是该维 48 条上的分类准确率；样本支持数不可忽略。

### 3.1 Candidate C：目前较稳妥的研究基线

- 源权重：`ly/experiments/shadow_candidates_v3/candidate_c_selective_ab.joblib`
- 配套词表：`ly/experiments/shadow_candidates_v3/candidate_b_e5_char_tfidf.joblib`
- 输入：`context + "\nUSER:\n" + text`，384 维 E5；部分维度再拼接 20,000 维字符 TF-IDF。
- 分类头/阈值**原样保留**。Research Test 上知识、多模态、多语言能力分数较高，但 IF 极差，不能因此认为所有业务来源中它都最佳。

| 维度 | Precision+ | Recall+ | F1+ | Accuracy | TP / FP / FN / TN | Gold + / − |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| coding | 0.8571 | 0.8571 | 0.8571 | 95.83% | 6 / 1 / 1 / 40 | 7 / 41 |
| math | 0.7727 | 1.0000 | 0.8718 | 89.58% | 17 / 5 / 0 / 26 | 17 / 31 |
| reasoning | 0.5000 | 1.0000 | 0.6667 | 62.50% | 18 / 18 / 0 / 12 | 18 / 30 |
| knowledge | 0.7826 | 0.9000 | 0.8372 | 85.42% | 18 / 5 / 2 / 23 | 20 / 28 |
| multimodal | 0.9167 | 1.0000 | 0.9565 | 97.92% | 11 / 1 / 0 / 36 | 11 / 37 |
| multilingual | 1.0000 | 1.0000 | 1.0000 | 100.00% | 4 / 0 / 0 / 44 | 4 / 44 |
| agents | 1.0000 | 0.5000 | 0.6667 | 97.92% | 1 / 0 / 1 / 46 | 2 / 46 |
| instruction_following | 0.0645 | 0.3333 | 0.1081 | 31.25% | 2 / 29 / 4 / 13 | 6 / 42 |
| **总体** | 0.7367 | 0.8238 | **0.7455** | 82.55% | — | 48样本×8维 |

### 3.2 Best8：五个 V14 头 + 三个 V5 头

- `V14` 来源：`coding`、`knowledge`、`multilingual`、`agents`、`instruction_following`。历史路径为**重建 SentencePiece / prompt-only / BOS+EOS / 总长128 / 384维 mean pooling + normalize**，再按原研究头要求接词/字 TF-IDF。
- `V5` 来源：`math`、`reasoning`、`multimodal`，使用原始冻结 V5 Bundle 与**FastTokenizer / prompt-only / 最长512**。
- 原始 Head Bank、V5 Bundle、SPM 与阈值都在交付 ZIP 中；但**大 Encoder `model.safetensors` 不在 ZIP 中**。
- 这一表使用的是 SPM 修复前保存的预测，反映该研究集上的历史观测，不反映修复后的最终 Best8。

| 维度 | Precision+ | Recall+ | F1+ | Accuracy | TP / FP / FN / TN | Gold + / − |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| coding | 0.8750 | 1.0000 | 0.9333 | 97.92% | 7 / 1 / 0 / 40 | 7 / 41 |
| math | 0.7083 | 1.0000 | 0.8293 | 85.42% | 17 / 7 / 0 / 24 | 17 / 31 |
| reasoning | 0.4615 | 1.0000 | 0.6316 | 56.25% | 18 / 21 / 0 / 9 | 18 / 30 |
| knowledge | 0.5882 | 1.0000 | 0.7407 | 70.83% | 20 / 14 / 0 / 14 | 20 / 28 |
| multimodal | 0.7857 | 1.0000 | 0.8800 | 93.75% | 11 / 3 / 0 / 34 | 11 / 37 |
| multilingual | 1.0000 | 0.7500 | 0.8571 | 97.92% | 3 / 0 / 1 / 44 | 4 / 44 |
| agents | 0.4000 | 1.0000 | 0.5714 | 93.75% | 2 / 3 / 0 / 43 | 2 / 46 |
| instruction_following | 0.2143 | 1.0000 | 0.3529 | 54.17% | 6 / 22 / 0 / 20 | 6 / 42 |
| **总体** | 0.6291 | 0.9688 | **0.7246** | 81.25% | — | 48样本×8维 |

### 3.3 Hybrid-H1：固定按维度选择原模型

- `coding`、`reasoning` **从 Candidate C 获取**；其余六维从 **Best8 获取**。
- 各维保留原分数、各自冻结阈值和编码路径；**不平均概率、不合并权重、不在48条 Test 上重新选头**。
- 现有 0.7194 不优于 C 的 0.7455；因此只能维持研究后端，不应把 H1 的历史示意平均 0.8454 当实测 F1。

| 维度 | Precision+ | Recall+ | F1+ | Accuracy | TP / FP / FN / TN | Gold + / − |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| coding | 0.8571 | 0.8571 | 0.8571 | 95.83% | 6 / 1 / 1 / 40 | 7 / 41 |
| math | 0.7083 | 1.0000 | 0.8293 | 85.42% | 17 / 7 / 0 / 24 | 17 / 31 |
| reasoning | 0.5000 | 1.0000 | 0.6667 | 62.50% | 18 / 18 / 0 / 12 | 18 / 30 |
| knowledge | 0.5882 | 1.0000 | 0.7407 | 70.83% | 20 / 14 / 0 / 14 | 20 / 28 |
| multimodal | 0.7857 | 1.0000 | 0.8800 | 93.75% | 11 / 3 / 0 / 34 | 11 / 37 |
| multilingual | 1.0000 | 0.7500 | 0.8571 | 97.92% | 3 / 0 / 1 / 44 | 4 / 44 |
| agents | 0.4000 | 1.0000 | 0.5714 | 93.75% | 2 / 3 / 0 / 43 | 2 / 46 |
| instruction_following | 0.2143 | 1.0000 | 0.3529 | 54.17% | 6 / 22 / 0 / 20 | 6 / 42 |
| **总体** | 0.6317 | 0.9509 | **0.7194** | 81.77% | — | 48样本×8维 |

### 3.4 官方 V5（正式默认，补充对照）

| 维度 | Precision+ | Recall+ | F1+ | Accuracy | TP / FP / FN / TN | Gold + / − |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| coding | 1.0000 | 0.7143 | 0.8333 | 95.83% | 5 / 0 / 2 / 41 | 7 / 41 |
| math | 0.8500 | 1.0000 | 0.9189 | 93.75% | 17 / 3 / 0 / 28 | 17 / 31 |
| reasoning | 0.4865 | 1.0000 | 0.6545 | 60.42% | 18 / 19 / 0 / 11 | 18 / 30 |
| knowledge | 0.6667 | 0.6000 | 0.6316 | 70.83% | 12 / 6 / 8 / 22 | 20 / 28 |
| multimodal | 0.8462 | 1.0000 | 0.9167 | 95.83% | 11 / 2 / 0 / 35 | 11 / 37 |
| multilingual | 1.0000 | 0.7500 | 0.8571 | 97.92% | 3 / 0 / 1 / 44 | 4 / 44 |
| agents | 0.0000 | 0.0000 | 0.0000 | 95.83% | 0 / 0 / 2 / 46 | 2 / 46 |
| instruction_following | 0.1304 | 1.0000 | 0.2308 | 16.67% | 6 / 40 / 0 / 2 | 6 / 42 |
| **总体** | 0.6225 | 0.7580 | **0.6304** | 78.39% | — | 48样本×8维 |

### 3.5 这些数据与图中“历史最佳值”的关系

你之前看到的 Candidate C vs Best8 逐维表，属于**不同实验、不同划分下的历史指标**，仅用于提出选头假设：

| 维度 | Candidate C · 旧191 VALID | Best8 · 历史报告（混合协议） | 固定 H1 来源 |
| --- | ---: | ---: | --- |
| coding | 0.9714 | 0.8296 | Candidate C |
| math | 0.7733 | 0.8158 | Best8 |
| reasoning | 0.8498 | 0.7917 | Candidate C |
| knowledge | 0.7679 | 0.8421 | Best8 |
| multimodal | 0.6667 | 0.8571 | Best8 |
| multilingual | 0.8814 | 0.9205 | Best8 |
| agents | 0.4000 | 0.7531 | Best8 |
| instruction_following | 0.6826 | 0.7537 | Best8 |

- Candidate C 的 **0.7491** 是反复参与研发的**旧 191 VALID** 八维 Macro-F1；是历史基线，不是最新独立盲测。
- Best8 图上各维“较高值”分别来自 V14 OOF 与 V5 旧测试报告，不能算成一个统一测得的 Best8 结果。
- “0.8454” 是按历史表选头的**算术平均**，**不是 Hybrid-H1 曾真实达到的成绩**。
- `ly/evaluation/research_test_pre_spm_fix_full_metrics.json`、`validation_pre_spm_fix_full_metrics.json` 保存当前文档的逐维混淆矩阵、P/R/F1/Accuracy；`ly/docs/README_八维评估结果.md` 描述原评估口径。
- V14 最近核实的 SPM 原始输入路径已经进入 `research_backends.py`，**但修复后四后端在新任务上的 Macro-F1 仍需要本地大 Encoder 进行真实复测**。绝对不要拿本段历史数字冒充重测结果。

## 4. 模型与规划器：谁负责什么？

```text
LLC 浏览器（用户原始请求）
  └── LLC Node  POST /api/plans
       └── LY HTTP  POST /plans  （单个已配置的模型后端）
            ├── 冻结八维分类器：v5 / candidate_c / best8 / hybrid_h1
            └── 唯一 TaskDecomposer：Direct / Split、depends_on、input_refs、DAG
                 └── task_plans.json v1.0 → LLC 的 DL / YJR / SYH 流程
```

- **八维分类器**：决定“这个子任务需要哪些能力”，不直接生成最终回答、不预测 Token 成本、也不代表某个 LLM 对任务的真实成功率。
- **TaskDecomposer**：按同一套规划逻辑构造 Direct / Split TaskPlan；更换八维后端**不会更换整套规划器**。
- **LLC DL**：消费 `dimensions`、原始指令、依赖与输出上下文，再结合自己的执行模型质量/Token 成本预测，不应把 LY 的历史 F1 当作待选大模型的质量评分。
- **YJR**：基于可用候选模型和约束过滤，`supports_tools` 不可用作 LY Agents Gold。
- **SYH**：优化并执行 DAG；真实 Provider、Token 回调和质量证据仍需额外配置。

## 5. LLC 应调用的接口：**`POST /api/plans`（前端到 Node）→ LY `POST /plans`（Node 到 Python）**

### 5.1 先补齐本地大 Encoder 并验证

从仓库根目录执行：

```bash
pip install -r ly/requirements.txt
python ly/scripts/preflight_delivery.py --strict-runtime
```

必需的本地原件：

```text
ly/data/models/task_classifier/sentence_transformer_active_learning_targeted_v1/embedding_model/model.safetensors
```

预期 SHA256 为 `7a77d5da5ee721c7c740e4082447d3026b6521d3eac5edb93edb6aa88f03b7d7`。若缺失或哈希不符，**不要运行假模型、不要下载别的 Encoder 代替**。其余原始模型文件和 Tokenizer 在 ZIP 中已保留。

### 5.2 每个后端是独立启动实例，启动参数即路由

以下为**四个独立进程的命令**，可按需要选择启动，注意资源占用。模型后端由**启动参数**选择，当前 `/plans` 请求体**没有** `backend` 字段；不要擅自给请求体添加该字段。

```bash
# 正式默认，建议 LLC 正式调这个端口
python ly/scripts/serve.py --backend v5 --splitter rule --host 127.0.0.1 --port 8101

# 研究路线 1：Candidate C
python ly/scripts/serve.py --backend candidate_c --allow-research-backend --splitter rule --port 8102

# 研究路线 2：Best8（V14 SPM 路径）
python ly/scripts/serve.py --backend best8 --allow-research-backend --acknowledge-research --splitter rule --port 8103

# 研究路线 3：Hybrid-H1
python ly/scripts/serve.py --backend hybrid_h1 --allow-research-backend --acknowledge-research --splitter rule --port 8104
```

- 可选 `--enable-explicit-parallel`、`--enable-explicit-mixed` 仅是**规划规则开关**，不改模型权重；当前默认关闭。
- `--splitter rule` 不依赖旧 DataB 拆分模型。`--splitter ml` 需要**额外原始拆分模型资产**，不能因分类权重齐全就认为可用。
- 研究路线失败**不会自动切回 V5 并伪装为成功**。若想在 LLC 侧做故障回退，必须明确记录后端变更并由团队实现；不要静默切换导致实验不可追溯。
- 当前不是单次请求四模型自动 Shadow；想研究对照，请对**同一个请求**分别调用三个研究端口并保存各自响应，不要把它们当一条生产链路。

### 5.3 LLC Node 网关环境变量

LLC 组已经有 `llc/llm/server/index.js` 的 `POST /api/plans` 路由。建议配置：

```bash
# LLC Node 进程；正式默认指向官方 V5 LY 实例
ML_PLAN_SERVICE_URL=http://127.0.0.1:8101/plans
# 如果 LY 服务启用了 LY_API_KEY，下项必须设成相同值
ML_SERVICE_API_KEY=YOUR_LY_API_KEY
```

LY 端设置 `LY_API_KEY` 后，Node 会把 `ML_SERVICE_API_KEY` 作为 `Authorization: Bearer ...` 转发。以上仅是本地环境变量示意，**不要把真实密钥写入前端 JS、README 或 Git**。

**关键注意**：LLC 当前 `llc/frontend/js/config.js` 中 `DEMO_MODE: true`，这意味着浏览器可能继续生成演示计划、不会请求 `/api/plans`。请 LLC 组在完成真实 LY 测试后**明确切换 Demo 配置**；这一步属于 LLC 组代码，不在本次仅修改 `ly/` 的提交范围中。

### 5.4 LLC → LY 的请求（真实接口字段）

LLC 浏览器/Node 请求 `POST /api/plans`，Node 透传到 LY `POST /plans`：

```json
{
  "prompt_id": "P0001",
  "original_prompt": "先计算增长率，再根据结果用中文写三条建议。",
  "input_refs": []
}
```

**必须保留完整 `original_prompt`，不能只发送八维标签或关键字。** `prompt_id` 必须是非空字符串。空 `input_refs` 允许，**非空 `input_refs` 当前会被 LY 拒绝 `MATERIAL_NOT_SUPPORTED`**，因为现有契约未解决附件内容传递，不是模型忽略了附件。

服务就绪后可测试：

```bash
curl -sS http://127.0.0.1:8101/health
curl -sS -X POST http://127.0.0.1:8101/plans \
  -H 'Content-Type: application/json' \
  -d '{"prompt_id":"P0001","original_prompt":"解释机器学习的基本概念。","input_refs":[]}'
```

如 LY 已启用 `LY_API_KEY`，对应请求需额外带 `Authorization: Bearer ...`。LLC Node 入口则是 `POST http://127.0.0.1:3000/api/plans`（以其真实监听端口为准）。

### 5.5 LY `/plans` 的响应结构（**示意结构，不是本次实际模型预测**）

```json
{
  "schema_version": "1.0",
  "plans": [{
    "prompt_id": "P0001",
    "original_prompt": "解释机器学习的基本概念。",
    "planning_method": "rules_ml",
    "subtasks": [{
      "step_id": "T1",
      "order": 1,
      "prompt_template": "解释机器学习的基本概念。",
      "dimensions": ["knowledge"],
      "dimension_confidence": {"knowledge": 0.90},
      "depends_on": [],
      "context_from": []
    }]
  }]
}
```

**该 JSON 仅展示字段形状，`knowledge:0.90` 是示例值，绝不代表真实模型本次给出的分数。** 实际 `subtasks[]`、维度及分数由冻结模型和 TaskDecomposer 计算。

字段意义：

| 字段 | LLC/DL 用途与规则 |
|---|---|
| `plans[].original_prompt` | 必须保留用户原文，交给任务执行器，而不是只保留标签 |
| `step_id` / `order` | 唯一子任务 ID 与显示顺序 |
| `prompt_template` | 真正要执行的子任务指令；可能包含 `{{T1.output}}` 等上游占位符 |
| `dimensions` | 仅列出**当前子任务预测为正**的能力维度，是能力需求，非模型质量等级 |
| `dimension_confidence` | **仅包含已选中正类维度**的模型分数，跨后端未统一校准，**不能当成模型候选质量分** |
| `depends_on` | 依赖的上游任务 ID |
| `context_from` | 依赖的上游输出引用和消费方式 |
| `planning_method` | 当前适配器提供的 `rules_ml` 标识，**不能仅凭它推断实际已使用 ML Splitter** |

当前 `/plans` **不返回八维全部 `score`、`threshold` 和负类分数**。若 LLC 的 DL 需要这类可审计的完整向量，应走经团队约定的独立诊断/评估导出，而不是擅自把 `dimension_confidence` 缺失键当 0 或修改冻结 schema。

### 5.6 SYH / 其他团队需要原始 TaskPlan 时

LLC 兼容接口是 `POST /plans`。需要 **RunRequest V1.0 → TaskPlan V1.0** 的内部组员可调用同一服务的 `POST /task-plan`：

```json
{
  "schema_version": "1.0",
  "request_id": "R0001",
  "original_prompt": "先计算增长率，再给出建议。",
  "constraints": {
    "budget_usd": 0.0,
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

这一路返回原生 `TaskPlan`，保留 `direct_task`、`subtasks`、`depends_on`、`input_refs`、`output_type`。**规划用的 `constraints`（预算、优先级等）不能误当成用户的 IF Gold 约束**。`TaskPlan V1.0` 的 `output_type` 当前仅支持 `text`。

### 5.7 必须显式处理的阻塞与安全边界

| 现象 | 正确处理 |
|---|---|
| `model.safetensors` 缺失 | 服务不得使用公共 Encoder 代替。补齐原始权重，通过 preflight 后再启动 |
| `MATERIAL_NOT_SUPPORTED` | 当前 `/plans` 不支持非空 `input_refs`；不能静默抛弃用户附件 |
| `CLASSIFICATION_EMPTY_OR_UNKNOWN` | 当前 LLC Adapter 无法区分并承接合法全零/未知执行；不得为了通过契约给它补 IF=1。按错误返回并推动 Sidecar 签收 |
| YJR 全部模型不可调用或证据哈希不符 | 不得虚构可调用模型、不得给出假执行结果 |
| 外部 LLC/SYH Provider 未联通 | 本地 LY TaskPlan 成功不等于整条执行链成功 |
| 研究后端不加载 / 推理失败 | 不得伪装为 V5 成功；只报告真实错误与后端 ID |
| 需要按每个请求动态切换 backend | 当前未实现；启动不同服务实例并由网关明确指向其中一个 |

## 6. 权重、模型身份与复现校验（部署前必查）

| 原始冻结资产 | 文件路径 | SHA256（必须匹配） |
|---|---|---|
| 官方 V5 | `ly/models/v5/model_bundle.joblib` | `e044c01f98a796ea6a1c0fee3f0ddfdacc57ebd336b4d90b8526a143129b23e7` |
| Candidate C | `ly/experiments/shadow_candidates_v3/candidate_c_selective_ab.joblib` | `ad75434baac6922657bbf58f3c0a495e88d2b7e1042dc79e6d26faee675d4733` |
| Candidate B TF-IDF 配套 | `ly/experiments/shadow_candidates_v3/candidate_b_e5_char_tfidf.joblib` | `72cb3104ecc16d1c51fe7838469d2eefd97fdcf004eeb66eb4ec5af0ce57ec8c` |
| Best8 V14 Head Bank | `ly/experiments/best8_v14_v5/research_head_bank_RESEARCH_ONLY.joblib` | `fd6fd5fb5299a1e2610747512cc8846dba09da7d74239501fddc4260dd69f7cf` |
| V14 重建 SPM | `ly/experiments/best8_v14_v5/tokenizer_from_json_research.model` | `9104bbc7a7761d39b75d18f646ed28359e94d5fa1513000659e874bbb2d79c92` |
| 原始 FastTokenizer | `ly/data/models/task_classifier/sentence_transformer_active_learning_targeted_v1/embedding_model/tokenizer.json` | `6040ba36e3e2f7b2fa6ae076b69d024a08666bea4c345105a32e542900fcc7e7` |
| **原始大 Encoder（本 ZIP 不含）** | `ly/data/models/task_classifier/sentence_transformer_active_learning_targeted_v1/embedding_model/model.safetensors` | `7a77d5da5ee721c7c740e4082447d3026b6521d3eac5edb93edb6aa88f03b7d7` |

当前提交只应修改 `ly/`；不要为了这份 README 修改 LLC/YJR/SYH 文件。大 Encoder 建议以受控 Git LFS / 内部资产渠道分发；任何公开 GitHub 操作之前，确认历史 Gold 与敏感请求记录不被纳入版本控制。

## 7. 下一步真正可以提高八维能力的工作（不是继续堆接口）

当前**谁是最强、谁能上线**只能分层回答：

1. **研发历史基线**：Candidate C 的旧191 VALID 八维 Macro-F1 = 0.7491；Research Test（修复前路径）= 0.7455。
2. **最新 Best8/Hybrid 的实际 F1**：**尚未测得**。SPM 修复可能影响分数，不能用旧表自动更新。
3. **正式默认**：官方 V5，不能因为某个研究集最高值替换。
4. **发布目标**：在**全新、按组隔离、统一 v0.5.1 并经独立裁决**的八维 Gold 上达到 Macro-F1 ≥0.85（挑战0.90）。48条且已被查看的 Research Test 不够。

对 LLC 组最直接的交付建议：**先接正式 V5 `/plans` 验收真实请求与完整 TaskPlan**；如需对比研究模型，在独立端口使用 Candidate C / Best8 / Hybrid-H1，保留真实 `backend + request_id + model_sha256 + 预处理版本` 日志，不将研究结果混入生产请求。研究运行需要本地原始大 Encoder、冻结权重以及正确的输入格式。

---

**本 README 的数据来源**：`ly/evaluation/{validation,research_test}_pre_spm_fix_full_metrics.json`（同协议研究集聚合指标）；`ly/src/task_decomposer/research_backends.py`（真实分类头/Tokenizer 映射）；`ly/scripts/serve.py`（真实 HTTP 入口及启动开关）；`ly/src/task_decomposer/adapter.py`（LLC schema、全零/附件处理）；`ly/integration/bridge.py`、`ly/integration/service_factory.py`（团队注入及阻塞）；`llc/llm/server/index.js` 与 `llc/frontend/js/config.js`（原始团队网关与 Demo 开关，仅供文档核对）。
