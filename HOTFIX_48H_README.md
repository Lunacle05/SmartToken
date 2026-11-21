> **V3 交付更新：** `HOTFIX_IF_REASONING_V3.md` 记录 IF 辅助路由与 Reasoning 可选校准；默认保留原八维预测，理由与成绩均可追溯。

# V2 重要纠正：四后端逐维选优（替代 V1 的固定 V5）

上一版把 LY 的分类后端写死为 V5，这是不合理的发布决策。本版默认执行
`best_per_dimension`：在**现有冻结 Validation 指标**上比较四个后端各维 F1，
为八个标签分别选出一个头。**不是在每次新 Prompt 中比较不同模型未校准的置信度**。

- 选头清单：`ly/configs/best_per_dimension_selection_v1.json`。
- 读取四模型验证结果：`ly/src/task_decomposer/head_selector.py`。
- 真正分类器：`BestPerDimensionClassifier`；仍保持八维 `TaskPlan V1.0`。
- 运行：`bash llc/scripts/start-ly-ml.sh`（此脚本现在默认选优后端，仍强制 `--splitter ml`）。
- 验证：`curl http://127.0.0.1:8101/health` 的 `backend=best_per_dimension`、
  `dimension_head_mapping` 显示八头选择、`splitter_model_loaded=true`。
- 来源解释：`/plans` 返回 `planning_diagnostics.dimension_head_sources`。
- 对照：`python ly/scripts/report_best_per_dimension.py`；
  `python -m pytest -q ly/tests/test_best_per_dimension_selection.py`。
- 同一验证集选头所得 Macro-F1 = **0.756458**，是选头集上的分数，不能说是全新独立测试成绩。
- 另外的既有 48 条 AI 辅助 Research Test 冻结预测重组 Macro-F1 ≈ **0.773583**；
  冻结预测目录标记 **PRE_SPM_FIX**。运行时 Best8 V14 tokenizer parity **未独立验证**，
  因此不能把研究快照分数保证为当前部署模型的真实成绩。
- Agents Validation 正例仅 2，Instruction Following 正例仅 5。保留两维但坦诚局限。

以下继续保留 V1 中修复的零维 Direct、DAG、预算、Rule/ML 消融和集成说明。

---

# SmartToken 交付前 48 小时修订说明（原始 ZIP 上增量修改）

**定位：** 不重训分类器，不增加训练样本，不覆盖既有权重和冻结数据。八维 V1.0 Schema 不变，`agents` 与 `instruction_following` 均保留。修改目标是让 **LY 的四后端逐维选优八头分类 + Data B ML 拆分**真正进入网页主路径，修复空标签 Direct、DAG 误拦截、请求预算丢失，并提供有边界的实验依据。

## 1. 部署：三个终端，区分 LY 8101 与 LLC 8100

从仓库根目录运行（各终端需要同一个 `SMARTTOKEN_API_KEY`）：

```bash
export SMARTTOKEN_API_KEY='请使用你们自己的服务密钥'
export SMARTSPACE_ACCESS_PASSWORD='请使用独立网页密码'
# 终端 1：**必须先部署你们本地真实的 V5/E5 encoder（Candidate C/Best8 也复用此 encoder）**（本 ZIP 只有原来的 LFS 指针），随后启动 LY 正式规划
bash llc/scripts/start-ly-ml.sh
# 终端 2：LLC Token Predictor / Provider：
cd llc && bash scripts/start-api.sh
# 终端 3：LLC Web Gateway：
cd llc && bash scripts/start-web.sh
```

启动顺序不强制，但三服务必须都运行。网页访问 `http://127.0.0.1:6006/pipeline.html`。

**地址切分：** `ML_PLAN_SERVICE_URL` 默认为 `http://127.0.0.1:8101/plans`（LY），`DL_TOKEN_SERVICE_URL` 和 `DL_MODEL_POOL_SERVICE_URL` 仍为 8100（LLC）。`llc/scripts/start-web.sh` 现在保留外部环境中的 URL 覆盖，不再强制设回旧规划器 8100。**不要把整个 LLC 服务或 DL Predictor 迁到 8101。**

`ly/scripts/serve.py` 的 `--splitter ml` 是强制 ML 模式：Data B 模型不存在就报错，不能伪装成真 ML；`--backend best_per_dimension` 会读取冻结选头清单、加载 Candidate C 与 Best8 的选中分类头，并对其来源与阈值分别记录。Candidate C / Best8 仍需要你们本地完整 V5/E5 encoder；模型权重未上传只影响本环境的真实推理验收，代码和模型签名不会被改动。生产部署须保持项目声明的 Python/scikit-learn/sentence-transformers 版本。

验证 ML 后端（返回 `backend=best_per_dimension`、`dimension_head_mapping` 八项、`splitter=ml`、`splitter_model_loaded=true`、`demo_only=false`）：

```bash
curl -s http://127.0.0.1:8101/health
curl -s http://127.0.0.1:8101/plans \
  -H "Authorization: Bearer $SMARTTOKEN_API_KEY" \
  -H 'Content-Type: application/json' \
  -d '{"prompt_id":"icecream-001","original_prompt":"我要吃三种口味的冰淇淋","constraints":{"budget_usd":0.05,"quality_priority":"balanced","max_subtasks":4,"allow_split":true},"generation":{"temperature":0.2,"max_output_tokens":1024}}'
```

成功时 `/plans` 返回一个 `T1` 的 Direct 兼容方案，`canonical_task_plan.subtasks=[]`、`canonical_task_plan.direct_task` 保留完整原文。若八头组合预测空维度，数组应当是 `[]`，**绝不能私自添加 `instruction_following`/`knowledge`**。如果真实八头组合对这条 Prompt 有非空维度，也不能强制改成零维。

## 2. 策略：ML first，规则保障可执行 DAG

- Data B `should_split` + `boundary` **先预测候选拆分**，保留已有训练阈值，不靠硬规则直接替代 ML。
- 结果为 2–4 个子任务且无明显断句时，采用 ML 候选。普通顺序/并行依赖仍由解释性规则构图；ML **没有训练依赖边预测器**，不能自称纯 ML 生成 DAG。
- 对验证过的明确“先…然后同时…和…最后…”以及“同时总结 A 和 B，分别输出…”结构，严格语法保障叉形/并行的边；如果 ML 未找到边界，明确记录 `rule_fallback_explicit_*`。
- 对不确定的“混合并行 + 顺序”仍保守 Direct，不编造一个貌似合法但语义可能错误的单链。
- 当 ML 没有候选拆分，仅对明确两个阶段的“先…，然后…”句式尝试 **高精度规则兜底**；不因单独的“再、并且、和”拆闲聊。
- 对完全空的多标签预测，用户 Prompt 仍是合法 **Direct/general-text**。`General / Chit-chat` 仅是 UI 文案，不是第九个训练维度；未知质量必须标“未评分”。
- `planning_diagnostics` 是兼容格式额外 sidecar，记录 `splitter_backend / strategy / fallback_reason`；旧 `planning_method=rules_ml` 保持不变。

## 3. 已修复 DAG 误拦截

- `_INCOMPLETE_TAIL_RE` 原本把“计算 1 到 100 **的和**”当成没写完的连词，错误 Direct；现在区分“的和/之和”和句尾裸“和”。
- 原本的英文尾 `or` 正则会误匹配 `for` 中的后两个字母，导致句尾 `cared for` 错误 Direct；现在有英文词边界。
- 明确叉形示例：`先识别收据，然后同时翻译内容和计算税额，最后汇总成中文表格。` => `[] / [T1] / [T1] / [T2,T3]`，引用匹配。
- 已知局限：普通“先介绍 Python，再介绍 Java”等用户顺序要求不一定构成真实数据依赖，当前简化 DAG 仍可能把先后顺序当成前序输出依赖；不应声称依赖边的语义精度已达到 100%。

## 4. 零维度全链路与预算

- `ly/src/task_decomposer/adapter.py` 与 LLC 副本：`dimensions=[]` 保留真实零预测、允许兼容旧执行协议，不伪造标签。
- `llc/frontend/js/core/workflow-validation.js`：空标签通过；非法八维或重复标签仍拒绝。
- `syh/src/contracts.py`：无维度任务合法，仍要求真实模型的可调用性、模态、上下文、预算等约束。
- `syh/src/optimizer/routes.py`：无维度展示 `quality_unscored=true`、`quality_evidence_status=incomplete`；若启用基于维度的质量排名，跨 Direct/Split 因存在零标签而缺失可比证据时退回 **费用排名**，并说明质量偏好并未得到数值证明。
- 前端读取路线工作台的可见预算、质量偏好和输出上限发送给 LY。**旧 `/plans` 调用没有提供 budget 时默认 $1（兼容默认值而非用户确认预算）**；正式网页现在明确发送用户所见设置，不再默默变 $0。需要不使用该预算的特殊流程必须在调用方显式传入自己的值。

## 5. 已有数据对照（不能伪装为新的盲测）

运行：

```bash
python ly/scripts/release_ablation.py --out-dir ly/release_evidence
python ly/scripts/release_existing_dimensions.py --out-dir ly/release_evidence
python -m pytest -q ly/tests/test_release_hotfix.py syh/tests/test_unclassified_direct.py
```

**100 条历史人工复核 Data B：** 30 Direct + 70 Split。分别对 Rule-only、ML-only (安全 DAG 规则共用，无兜底)、ML-first+safe fallback，得到以下 **本地回归**：

| 算法 | 有效 TaskPlan | 是否拆分正确 | 子任务数正确 | DAG 模式匹配 |
|---|---:|---:|---:|---:|
| Rule only | 100/100 | 100/100 | 100/100 | 100/100 |
| ML only + shared safety DAG | 100/100 | 100/100 | 100/100 | 100/100 |
| ML first + selective rule fallback | 100/100 | 100/100 | 100/100 | 100/100 |

注意：这个数据集**曾被历史开发和错误修复使用，结果不是新独立盲测**；DAG 仅按 none/sequential/parallel/mixed **模式**而不是逐边语义来比较，不能据此说 ML 优于规则或 DAG 语义完美。当前 100 条上兜底没有被触发，因此策略差异无法在该数据上显出额外提升。对照属于项目课程 Baseline 与消融说明，而不是证明 ML 必胜。

八维研究集（48 条、已有冻结预测、AI 辅助标注）只是辅助观察，**不替换官方提交指标**：

| 模型 | 八维 Macro-F1 | 去掉 agents + IF 的六维子集 Macro-F1 |
|---|---:|---:|
| V5 | 0.630369 | 0.802031 |
| Candidate C | 0.745514 | 0.864889 |
| Best8 | 0.724554 | 0.812011 |
| Hybrid H1 | 0.719416 | 0.805160 |

这是对**同一预测结果改变指标平均范围**，不是模型训练性能提升。Best8/Hybrid 及新版逐维选优均保留 tokenizer parity 研究限制；V2 是明确选择并标注风险的运行方案，不宣称已获得独立生产级验证。Agents 只有 2 个正例；IF 假阳性很严重。**不要删除字段、不要通过人工标签填充掩盖错误。** 用历史阶段对照（TF-IDF LR → E5 LR）说明 ML 表征的价值，比把八维改名六维有理有据。

`ly/release_evidence/split_ablation_per_case.csv` 保留逐例预测，`split_ablation.json` 和 `eight_vs_six_existing_research.json` 带来源哈希和量化结果。评估仅使用既有 CSV、模型，不新增任何样本。

## 6. 本地已验证与依赖风险

- 本次修改相关 pytest 运行 **81 passed**（见本次修改验证，实际测试记录由执行环境生成）。浏览器 JS 验证器的空标签 JSON 已经通过 Node 测试。
- 本地测试环境的 sklearn 版本与封存模型的训练版本（1.9.1）有警告，交付环境应当安装 `ly/requirements.txt` 中的固定版本，重新跑对照核对。
- Candidate C / Best8 共用的 V5/E5 编码器大权重不在上传 ZIP 内，**由你们在自己的设备安装**；本次没有训练/改动/篡改其文件，也不把分类器固定 Mock 结果当真实 ML。
- **不是全仓全部通过的声明**：仓库原有 LY 数据来源哈希检查、YJR 质量快照哈希检查及 LLC 某测试的模块导入环境仍需要成员自行核实。这些属于冻结数据/来源一致性风险，不能通过擅改哈希清单来消除。
- Token 预测 API、LLM Provider、SYH Runner 和完整真账单还需在你们持有本地权重与 API 凭证的环境下完成真实端到端检查；本 ZIP 的 81 项是单元/接口层回归，**不等同于 10 条真实 Provider 端到端验收**。

## 7. 最后两天的明确优先级

1. **LY + LLC**：装好你们已有权重，跑 LY 8101 与 LLC 8100，浏览器提交“我要吃三种口味的冰淇淋”，确认全链路 Direct 且不改写维度；查看 `planning_diagnostics`。
2. **SYH + YJR**：确认真实模型 Catalog 可用，未知质量且零标签不会造成伪造的质量分数；预算、上下文、工具要求必须被检查。
3. **LY**：复现 100 条现有数据的 Rule/ML 三组表，讲清“ML 负责拆分决策、规则构图和修复、Direct 兜底”。
4. **WYP**：保留八维完整指标，同时提供六维子集作附加分析。讲明 Agents/IF 的局限和评估样本支持量；不要宣称 ML 全面胜过规则。
5. **全组**：使用真实 Provider 走一条 Direct、一个串行、一个混合 DAG；核查 Trace、Token、预算、使用量和无效计划回退。
