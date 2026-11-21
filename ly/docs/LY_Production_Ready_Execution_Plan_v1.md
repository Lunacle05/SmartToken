# LY Production-Ready 执行方案 v1

生成日期：2026-11-05  
目标版本：`ly-v1.0.0`  
目标状态：从 **demo-ready** 推进到 **production-ready**

---

## 1. 目标与非目标

### 1.1 目标

本方案按既有审查清单和推荐顺序，把 LY 主链路补齐到可交付、可复现、可验收的生产版本：

1. 建立真正独立的 gold 测试集，避免用训练来源样本评估泛化。
2. 打通 `LY -> YJR -> LLC -> SYH -> WYP` 的真实调用链。
3. 在 LLC 前端完成 DAG 图形化和请求历史。
4. 引入多语言 Sentence Transformer，并重训核心模型。
5. 完成 100-200 条真实用户流量 Prompt 审查和主动学习迭代。
6. 补齐认证、限流、日志、监控、部署和 artifact 管理。
7. 做版本冻结、可追溯发布和最终审查。

### 1.2 非目标

以下事项不纳入本轮必须完成范围，避免范围失控：

- 不做完整多租户 SaaS 化。
- 不引入在线训练或自动重训。
- 不在本轮直接重写 `TaskPlan v1.7` 为不可控的新 schema。
- 不把 `input_refs.content` 的支持混入当前版本 silently 扩展。
- 不承诺在无真实质量证据时输出“质量提升”结论。

---

## 2. 当前基线

### 2.1 已完成

- `RunRequest -> TaskPlan v1.7` 主链路可用。
- LLC `task_plans.json` 适配器可用。
- `GET /health`、`POST /task-plan`、`POST /plans` 可用。
- 5 条 LLC -> LY 端到端 Mock 通过。
- 30 条回归通过。
- Data A 已有 1,061 条人工复核和 900 条外部补充数据。
- Data B 已有 600 条 silver 和 80 条 gold。
- 八维分类器、should_split、boundary 模型已训练。

### 2.2 主要缺口

| 类别 | 缺口 |
|---|---|
| 数据 | 独立 gold test set 未建立；真实用户流量 Prompt 不足 |
| 模型 | Sentence Transformer 未接入；中文、agents、multilingual、IF 偏弱 |
| 链路 | YJR / LLC / SYH 尚未真实全链路联调 |
| 前端 | LLC 只有任务列表，没有真正 DAG 图 |
| 工程 | 认证、限流、日志、监控、部署、artifact 管理未完成 |
| 版本 | 未完成 Git 冻结和可追溯发布 |

---

## 3. 总体执行顺序

推荐顺序如下，前面的阶段是后面的门槛：

```text
Phase 0  基线冻结与工作区整理
   ↓
Phase 1  独立 gold 测试集
   ↓
Phase 2  YJR / LLC / SYH 真实全链路
   ↓
Phase 3  LLC 前端 DAG 图形化
   ↓
Phase 4  Sentence Transformer 模型升级
   ↓
Phase 5  真实 Prompt 审查与主动学习
   ↓
Phase 6  生产化加固
   ↓
Phase 7  版本冻结与最终发布
```

### 3.1 里程碑

| 里程碑 | 建议日期 | 完成定义 |
|---|---:|---|
| M0 | 2026-11-05 | 基线、分支、任务清单和证据目录确定 |
| M1 | 2026-11-07 | 独立 gold test set 冻结，首轮评估完成 |
| M2 | 2026-11-10 | 5 条 Mock + 10 条真实端到端通过 |
| M3 | 2026-11-13 | LLC DAG 图形化和基础历史记录完成 |
| M4 | 2026-11-17 | Sentence Transformer 对照实验完成 |
| M5 | 2026-11-21 | 真实 Prompt 审查、主动学习和 30 条统一测试完成 |
| M6 | 2026-11-25 | 生产化加固、版本冻结和最终审查完成 |

---

## 4. Phase 0：基线冻结与工作区整理

### 4.1 目标

在改动前先建立可回退、可对比、可审计的基线。这个阶段不引入新功能，只做版本和工作区治理。

### 4.2 任务

1. 确认代码根目录：
   - `SmartToken-main/`
2. 建立或确认 Git 仓库边界。
3. 创建发布分支：
   - `codex/ly-production-ready-v1`
4. 建立以下目录：
   - `SmartToken-main/integration/`
   - `SmartToken-main/integration/fixtures/`
   - `SmartToken-main/integration/reports/`
   - `SmartToken-main/ly/data/eval/`
   - `SmartToken-main/ly/experiments/gold_test_v1/`
   - `SmartToken-main/ly/experiments/sentence_transformer_v1/`
   - `SmartToken-main/ly/experiments/real_prompt_audit_v1/`
5. 明确不进入 Git 的内容：
   - 大模型权重
   - 原始敏感数据
   - 本地数据库
   - 运行日志
   - 临时缓存
6. 建立基线记录文件，记录当前测试结果、模型版本、数据版本和环境。

### 4.3 对应文件

| 操作 | 文件 |
|---|---|
| 新增 | `SmartToken-main/.gitignore` |
| 新增 | `SmartToken-main/docs/EXECUTION_BASELINE.md` |
| 新增 | `SmartToken-main/docs/ARTIFACT_MANIFEST.md` |
| 新增 | `SmartToken-main/integration/README.md` |
| 修改 | `SmartToken-main/README_SmartToken.md` |

### 4.4 验收标准

- [ ] Git 分支已创建并可回退。
- [ ] 基线测试结果已记录。
- [ ] 大文件和敏感数据已排除。
- [ ] 后续所有实验都有固定证据目录。

---

## 5. Phase 1：独立 gold 测试集

### 5.1 目标

建立真正独立、未参与训练调参的 gold test set，用它重新评估：

- should_split
- boundary
- 八维分类器

### 5.2 数据策略

1. 从现有 80 条 gold 中拆分：
   - 62 条来自 train 的样本只能作为 calibration set。
   - 来自 valid/test 的样本可以作为独立测试集种子。
2. 新增真实 Prompt：
   - 目标总量不少于 100 条。
   - 新增真实样本不少于 82 条。
3. 覆盖要求：
   - Direct：不少于 30 条。
   - Split：不少于 50 条。
   - 中文复杂 Prompt：不少于 50 条。
   - hard negative：不少于 50 条。
   - 多语言 Prompt：20-30 条。
   - 隐式依赖 Prompt：不少于 20 条。
4. 所有样本必须包含：
   - `prompt_id`
   - `source`
   - `language`
   - `primary_label`
   - `coverage_tags`
   - `split_decision`
   - `boundary_label`
   - `dimension_labels`
   - `review_status`
   - `annotator`
   - `adjudication_status`
5. 使用原始问题组或语义近重复组做 group split，避免改写泄漏。

### 5.3 标注流程

1. 第一标注人独立标注。
2. 第二标注人复标至少 20% 样本，优先覆盖难例。
3. 计算 kappa 或一致率。
4. 分歧样本进入仲裁。
5. 仲裁后锁定 `review_status=gold`。
6. 测试集冻结后禁止用于调参。

### 5.4 评估指标

| 模型 | 必须输出 |
|---|---|
| should_split | accuracy、macro-F1、precision、recall、混淆矩阵、ECE、Brier score |
| boundary | exact match、near-boundary match、off-by-one 分析 |
| 八维分类器 | micro-F1、macro-F1、逐维 F1、逐维阈值、PR 曲线 |

同时输出分组报告：

- 中文 vs 英文
- Direct vs Split
- hard negative
- agents
- multilingual
- instruction_following
- implicit dependency

### 5.5 对应文件

| 操作 | 文件 |
|---|---|
| 新增 | `SmartToken-main/ly/docs/Independent_Gold_Test_Spec.md` |
| 新增 | `SmartToken-main/ly/scripts/build_gold_test_set.py` |
| 新增 | `SmartToken-main/ly/scripts/finalize_gold_test_set.py` |
| 新增 | `SmartToken-main/ly/scripts/evaluate_gold_test.py` |
| 新增 | `SmartToken-main/ly/scripts/train_boundary_gold_independent.py` |
| 新增 | `SmartToken-main/ly/data/eval/gold_independent/cases.jsonl` |
| 新增 | `SmartToken-main/ly/data/eval/gold_independent/labels.csv` |
| 新增 | `SmartToken-main/ly/data/eval/gold_independent/manifest.json` |
| 新增 | `SmartToken-main/ly/experiments/gold_test_v1/` |
| 修改 | `SmartToken-main/ly/scripts/evaluate_task_decomposer.py` |

### 5.6 验收标准

- [x] 独立测试集不少于 100 条。
- [x] 测试集中没有任何来自 train 的样本。
- [x] 标注一致率或 kappa 已记录。
- [x] 三个模型均有独立测试报告。
- [x] 错误分析报告已生成。
- [x] 测试集版本号和 SHA256 已记录。

---

## 6. Phase 2：YJR / LLC / SYH 真实全链路

### 6.1 目标

把当前合同级 Mock 链路升级为真实调用链：

```text
LY /task-plan
→ YJR filter_candidates
→ YJR CandidateMatrix
→ LLC predict_tokens
→ LLC PredictionMatrix
→ SYH OptimizationDecision
→ SYH Runner
→ SYH RunResult
→ WYP Dashboard / Experiment
```

### 6.2 执行步骤

1. 冻结统一 `request_id` 贯穿全链路。
2. 建立统一集成入口，禁止各模块私下拼接临时数据。
3. 先跑合同校验。
4. 再跑 5 条 Mock。
5. 再跑 10 条真实端到端。
6. 最后跑 30 条统一测试集。
7. 每条请求落盘完整 trace。

### 6.3 必测路径

| 路径 | 说明 |
|---|---|
| Direct | 不拆分，直接生成 TaskPlan 和执行结果 |
| Split 2 步 | 最小可验证 DAG |
| Split 3 步 | 串联依赖 |
| Split 4 步 | 复杂依赖和并行可能性 |
| 无候选 | YJR 输出空 CandidateMatrix，链路应明确失败 |
| 超预算 | SYH 输出 infeasible，不进入执行 |
| LLM 失败 | LLC 返回错误，SYH 保留状态和费用证据 |
| Token 不一致 | 预测和实际用量差异必须记录 |
| 重复 request_id | 不允许重复计费或重复执行 |

### 6.4 对应文件

| 模块 | 操作 | 文件 |
|---|---|---|
| 集成 | 新增 | `SmartToken-main/integration/team_e2e.py` |
| 集成 | 新增 | `SmartToken-main/integration/contracts.py` |
| 集成 | 新增 | `SmartToken-main/integration/run_cases.py` |
| 集成 | 新增 | `SmartToken-main/integration/fixtures/unified_30/` |
| LY | 修改 | `SmartToken-main/ly/scripts/serve.py` |
| LY | 修改 | `SmartToken-main/ly/src/task_decomposer/decomposer.py` |
| YJR | 修改 | `SmartToken-main/yjr/src/model_catalog/catalog.py` |
| YJR | 修改 | `SmartToken-main/yjr/src/optimizer/constraints.py` |
| YJR | 新增 | `SmartToken-main/yjr/src/team_service.py` |
| LLC | 新增 | `SmartToken-main/llc/ml/predictor.py` |
| LLC | 新增 | `SmartToken-main/llc/ml/prediction_matrix.py` |
| LLC | 修改 | `SmartToken-main/llc/llm/server/index.js` |
| LLC | 修改 | `SmartToken-main/llc/frontend/js/services/ml-plan-service.js` |
| SYH | 新增 | `SmartToken-main/syh/team_integration.py` |
| SYH | 修改 | `SmartToken-main/syh/src/workflow_runner/runner.py` |
| SYH | 修改 | `SmartToken-main/syh/app/runtime_api.py` |

### 6.5 命令入口

```powershell
# LY 单元测试
python -X utf8 -m unittest discover -s ly/tests -v

# LY 端到端 Mock
python -X utf8 ly/scripts/e2e_mock.py

# 团队合同校验
python -X utf8 integration/team_e2e.py --mode contract

# 团队 Mock 5 条
python -X utf8 integration/team_e2e.py --mode mock

# 团队真实 10 条
python -X utf8 integration/team_e2e.py --mode real --cases integration/fixtures/real_10

# 统一 30 条
python -X utf8 integration/team_e2e.py --mode real --cases integration/fixtures/unified_30

# SYH 验收
python -X utf8 -m syh.acceptance
```

### 6.6 验收标准

- [ ] 5 条 Mock 全部通过。
- [ ] 10 条真实端到端全部通过。
- [ ] 30 条统一测试集通过或失败原因可解释。
- [ ] Direct 和 Split 均有真实 RunResult。
- [ ] CandidateMatrix、PredictionMatrix、OptimizationDecision、RunResult 均可追溯同一 `request_id`。
- [ ] 真实 Token、费用、延迟和错误状态完整记录。
- [ ] 失败路径不会静默 fallback。
- [ ] 重复 `request_id` 不重复计费。

---

## 7. Phase 3：LLC 前端 DAG 图形化

### 7.1 目标

在 LLC 前端把任务列表升级为真正的 DAG 可视化，并能承载后续模型比较和执行状态。

### 7.2 交互要求

1. Direct 显示为单节点。
2. Split 显示 2-4 个节点。
3. 边必须来自 `depends_on`。
4. 节点显示：
   - `subtask_id`
   - `instruction`
   - `dimensions`
   - `dimension_confidence`
   - `input_refs`
   - 执行状态
5. 支持节点点击查看详情。
6. 支持缩放、拖拽和自适应布局。
7. 支持错误状态高亮。
8. 支持桌面和移动端。
9. 保留请求历史，可按 `request_id` 回看。

### 7.3 技术建议

- 优先使用成熟的 DAG 布局库，如 `dagre` 或 `elkjs`。
- 不手写复杂图布局算法。
- 图形渲染使用 SVG 或 Canvas。
- 所有图数据来自统一 `TaskPlan`，不复制第二份状态。

### 7.4 对应文件

| 操作 | 文件 |
|---|---|
| 新增 | `SmartToken-main/llc/frontend/js/components/dag-view.js` |
| 新增 | `SmartToken-main/llc/frontend/js/services/history-service.js` |
| 修改 | `SmartToken-main/llc/frontend/js/pages/pipeline-page.js` |
| 修改 | `SmartToken-main/llc/frontend/css/pipeline.css` |
| 修改 | `SmartToken-main/llc/frontend/package.json` |
| 新增 | `SmartToken-main/llc/frontend/tests/dag-view.mjs` |
| 新增 | `SmartToken-main/llc/frontend/samples/task_plans.dag.json` |
| 新增 | `SmartToken-main/llc/frontend/docs/DAG_UI_SPEC.md` |

### 7.5 验收标准

- [ ] Direct、2 步、3 步、4 步 DAG 均正确渲染。
- [ ] 边和 `depends_on` 完全一致。
- [ ] 节点字段完整显示。
- [ ] 错误状态可视化。
- [ ] 桌面和移动端截图验证通过。
- [ ] 历史请求可回看。
- [ ] 前端测试通过。

---

## 8. Phase 4：Sentence Transformer 模型升级

### 8.1 目标

用多语言语义向量替代偏模板化的结构特征，提升 should_split、boundary 和八维分类器在真实 Prompt 上的泛化能力。

### 8.2 模型选择

优先级如下：

1. `intfloat/multilingual-e5-small`
2. `paraphrase-multilingual-MiniLM-L12-v2`

选择原则：

- 中文效果优先。
- 推理延迟可接受。
- 模型体积可控。
- 可离线加载。

### 8.3 训练策略

1. 先保留现有结构特征模型作为 baseline。
2. 新增 Sentence Transformer 特征。
3. 分别训练：
   - structural only
   - embedding only
   - structural + embedding
4. 使用同一独立 gold test set 评估。
5. 不允许用测试集调参。
6. 固定随机种子、模型版本和预处理版本。
7. 保存 embedding 缓存，避免重复推理。

### 8.4 对应文件

| 操作 | 文件 |
|---|---|
| 新增 | `SmartToken-main/ly/src/task_decomposer/embeddings.py` |
| 新增 | `SmartToken-main/ly/scripts/train_sentence_transformer_models.py` |
| 新增 | `SmartToken-main/ly/scripts/evaluate_sentence_transformer_models.py` |
| 新增 | `SmartToken-main/ly/docs/Sentence_Transformer_Upgrade.md` |
| 修改 | `SmartToken-main/ly/requirements.txt` |
| 修改 | `SmartToken-main/ly/src/task_decomposer/ml_splitter.py` |
| 修改 | `SmartToken-main/ly/src/task_decomposer/classifier.py` |
| 新增 | `SmartToken-main/ly/experiments/sentence_transformer_v1/` |

### 8.5 验收标准

- [ ] Sentence Transformer 已接入。
- [ ] 三组对照实验完成。
- [ ] 独立 gold test set 上结果不劣于 baseline。
- [ ] 中文、agents、multilingual、IF 有分组提升或明确解释。
- [ ] 推理延迟满足服务要求。
- [ ] 模型 artifact 有版本号和 SHA256。
- [ ] 训练脚本可复现。

---

## 9. Phase 5：真实用户流量 Prompt 审查与主动学习

### 9.1 目标

用真实用户流量分布补充合成、模板和 benchmark 数据，完成模型质量审查和主动学习闭环。

这里必须区分两类“真实”：

| 类别 | 含义 | 本项目现状 |
|---|---|---|
| **benchmark-real** | 来自公开数据集的真实文本 Prompt | Data A 的 1,061 条属于这一类 |
| **user-traffic** | 来自产品或真实用户请求日志的 Prompt | 目前还没有成体系的 100-200 条审查集 |

因此，Phase 5 不是否定 Data A 的真实性，而是补一个更接近部署分布的 **user-traffic audit set**。

### 9.2 数据要求

| 类别 | 数量 |
|---|---:|
| 真实用户流量 Prompt | 100-200 条 |
| hard negative | 不少于 50 条 |
| 中文复杂 Prompt | 不少于 50 条 |
| 多语言 Prompt | 20-30 条 |
| 隐式依赖 Prompt | 不少于 20 条 |

### 9.3 执行步骤

1. 采集真实用户流量 Prompt，脱敏并去重。
2. 建立原始问题组，防止语义近重复泄漏。
3. 标注 split、boundary、八维标签。
4. 双标至少 20% 样本。
5. 计算一致率。
6. 用当前模型推理。
7. 筛选低置信、高分歧、高错误率样本进入 active learning。
8. 人工复核后加入训练池。
9. 重新训练并只使用独立 gold test set 验收。

### 9.4 对应文件

| 操作 | 文件 |
|---|---|
| 新增 | `SmartToken-main/ly/docs/Real_Prompt_Audit_Protocol.md` |
| 新增 | `SmartToken-main/ly/scripts/collect_real_prompts.py` |
| 新增 | `SmartToken-main/ly/scripts/active_learning.py` |
| 新增 | `SmartToken-main/ly/data/real_prompts/` |
| 新增 | `SmartToken-main/ly/experiments/real_prompt_audit_v1/` |
| 修改 | `SmartToken-main/ly/scripts/build_dataB.py` |

### 9.5 验收标准

- [ ] 100-200 条真实用户流量 Prompt 审查完成。
- [ ] 覆盖 hard negative、中文、多语言和隐式依赖。
- [ ] 双标一致性已记录。
- [ ] 错误分析报告完成。
- [ ] active learning 迭代记录完成。
- [ ] 最终模型只在独立 gold test set 上验收。

---

## 10. Phase 6：生产化加固

### 10.1 目标

把本机开发服务升级为可部署、可观测、可恢复的服务。

### 10.2 服务要求

| 项目 | 要求 |
|---|---|
| 认证 | API key、OAuth 或等价方案；不使用共享密码作为生产方案 |
| 授权 | 按角色限制访问 |
| 限流 | 按用户、IP 和模型维度限流 |
| 超时 | 上游调用必须有超时 |
| 重试 | 只允许幂等重试，禁止盲目重复计费 |
| 日志 | 结构化 JSON，包含 request_id，不泄露敏感 Prompt |
| 监控 | 延迟、错误率、Token 用量、费用、模型调用成功率 |
| 告警 | 错误率、预算超限、服务不可用 |
| 部署 | 提供生产部署文档和环境变量说明 |
| 回滚 | 明确回滚步骤和上一版本 artifact |

### 10.3 `input_refs.content` 设计

当前 v1.7 不支持 `input_refs.content`。本轮不允许静默扩展，必须单独设计：

1. 明确是 v1.8 字段还是 sidecar 材料 contract。
2. 定义材料 ID、长度、类型、校验和传递方式。
3. 定义上下文窗口预留策略。
4. 定义长材料截断和失败策略。
5. 定义安全、隐私和保留策略。

### 10.4 对应文件

| 操作 | 文件 |
|---|---|
| 修改 | `SmartToken-main/ly/scripts/serve.py` |
| 修改 | `SmartToken-main/llc/llm/server/index.js` |
| 修改 | `SmartToken-main/syh/app/runtime_api.py` |
| 新增 | `SmartToken-main/docs/DEPLOYMENT.md` |
| 新增 | `SmartToken-main/docs/OPERATIONS.md` |
| 新增 | `SmartToken-main/docs/SECURITY.md` |
| 新增 | `SmartToken-main/docs/InputRefs_Content_Design.md` |
| 新增 | `SmartToken-main/ly/docs/Service_Runbook.md` |

### 10.5 验收标准

- [ ] 服务认证方案落地。
- [ ] 限流可用。
- [ ] 请求日志包含 request_id 和关键状态。
- [ ] 超时和重试策略明确。
- [ ] 监控指标可采集。
- [ ] 部署文档完成。
- [ ] 回滚方案完成。
- [ ] `input_refs.content` 支持方案确定。

---

## 11. Phase 7：版本冻结与最终发布

### 11.1 目标

形成可追溯、可复现、可回滚的正式版本。

### 11.2 任务

1. 停止功能性改动。
2. 只允许 bugfix。
3. 运行全部测试。
4. 生成 artifact manifest。
5. 生成 release notes。
6. 提交 Git。
7. 打 tag：
   - `ly-v1.0.0`
8. 保存模型、数据和代码的版本对应关系。
9. 完成最终审查清单。

### 11.3 对应文件

| 操作 | 文件 |
|---|---|
| 新增 | `SmartToken-main/docs/RELEASE_NOTES_v1.md` |
| 新增 | `SmartToken-main/docs/REPRODUCIBILITY.md` |
| 修改 | `SmartToken-main/docs/ARTIFACT_MANIFEST.md` |
| 新增 | `SmartToken-main/docs/LY_Production_Ready_Review_Checklist_v1.md` |

### 11.4 验收标准

- [ ] 全部测试通过。
- [ ] 30 条统一测试集结果归档。
- [ ] 模型 artifact 版本和 SHA256 记录完成。
- [ ] 数据集版本和 SHA256 记录完成。
- [ ] Git commit 和 tag 完成。
- [ ] release notes 完成。
- [ ] 最终审查清单全部通过。

---

## 12. 交叉工程规范

### 12.1 可追溯性

所有请求必须贯穿：

```text
request_id
```

所有落盘文件必须包含：

- `schema_version`
- `request_id`
- `created_at`
- `source_module`

### 12.2 测试分层

| 层级 | 内容 |
|---|---|
| 单元测试 | schema、validator、splitter、adapter、catalog、solver |
| 合同测试 | JSON 字段、枚举、必填项、错误码 |
| 回归测试 | 30 条固定 Prompt |
| 集成测试 | 5 Mock + 10 real + 30 unified |
| UI 测试 | DAG、历史、错误状态、响应式 |
| 生产验收 | 认证、限流、日志、监控、部署 |

### 12.3 证据落盘

建议统一保存：

```text
integration/runs/{request_id}/
  01_run_request.json
  02_task_plan.json
  03_models.json
  04_candidate_matrix.json
  05_prediction_matrix.json
  06_call_llm_input.json
  07_llm_call_result.json
  08_optimization_decision.json
  09_run_result.json
  10_trace.json
```

### 12.4 回滚策略

1. 保留上一版本模型 artifact。
2. 保留上一版本数据 manifest。
3. 保留上一版本配置。
4. 服务异常时回滚代码和模型，不回滚已产生费用记录。
5. 回滚后必须重新运行 30 条回归。

---

## 13. 最终文件清单

### 13.1 必须新增

```text
SmartToken-main/.gitignore
SmartToken-main/docs/EXECUTION_BASELINE.md
SmartToken-main/docs/ARTIFACT_MANIFEST.md
SmartToken-main/docs/DEPLOYMENT.md
SmartToken-main/docs/OPERATIONS.md
SmartToken-main/docs/SECURITY.md
SmartToken-main/docs/InputRefs_Content_Design.md
SmartToken-main/docs/RELEASE_NOTES_v1.md
SmartToken-main/docs/REPRODUCIBILITY.md
SmartToken-main/docs/LY_Production_Ready_Review_Checklist_v1.md
SmartToken-main/integration/README.md
SmartToken-main/integration/team_e2e.py
SmartToken-main/integration/contracts.py
SmartToken-main/integration/run_cases.py
SmartToken-main/ly/docs/Independent_Gold_Test_Spec.md
SmartToken-main/ly/docs/Sentence_Transformer_Upgrade.md
SmartToken-main/ly/docs/Real_Prompt_Audit_Protocol.md
SmartToken-main/ly/docs/Service_Runbook.md
SmartToken-main/ly/scripts/build_gold_test_set.py
SmartToken-main/ly/scripts/evaluate_gold_test.py
SmartToken-main/ly/scripts/train_sentence_transformer_models.py
SmartToken-main/ly/scripts/evaluate_sentence_transformer_models.py
SmartToken-main/ly/scripts/collect_real_prompts.py
SmartToken-main/ly/scripts/active_learning.py
SmartToken-main/ly/src/task_decomposer/embeddings.py
SmartToken-main/yjr/src/team_service.py
SmartToken-main/llc/ml/predictor.py
SmartToken-main/llc/ml/prediction_matrix.py
SmartToken-main/llc/frontend/js/components/dag-view.js
SmartToken-main/llc/frontend/js/services/history-service.js
SmartToken-main/llc/frontend/tests/dag-view.mjs
SmartToken-main/syh/team_integration.py
```

### 13.2 必须修改

```text
SmartToken-main/README_SmartToken.md
SmartToken-main/ly/scripts/serve.py
SmartToken-main/ly/scripts/evaluate_task_decomposer.py
SmartToken-main/ly/scripts/build_dataB.py
SmartToken-main/ly/src/task_decomposer/decomposer.py
SmartToken-main/ly/src/task_decomposer/ml_splitter.py
SmartToken-main/ly/src/task_decomposer/classifier.py
SmartToken-main/ly/requirements.txt
SmartToken-main/yjr/src/model_catalog/catalog.py
SmartToken-main/yjr/src/optimizer/constraints.py
SmartToken-main/llc/llm/server/index.js
SmartToken-main/llc/frontend/js/services/ml-plan-service.js
SmartToken-main/llc/frontend/js/pages/pipeline-page.js
SmartToken-main/llc/frontend/css/pipeline.css
SmartToken-main/llc/frontend/package.json
SmartToken-main/syh/src/workflow_runner/runner.py
SmartToken-main/syh/app/runtime_api.py
```

---

## 14. 一句话结论

当前 LY 已经有可演示主链路；要变成 production-ready，关键不是继续扩功能，而是按顺序补齐 **独立评估、真实链路、DAG 可视化、模型升级、真实数据审查、工程加固和版本冻结**。完成这七步后，才可标记为正式 v1。

