# SmartToken LY：数据集逐项用途、来源、标签可信度与 LLC 交付清单

> 更新时间：2026-11-16。依据本轮实际上传的完整集成 ZIP、`SmartToken_LY_v051_READY_TO_TRAIN_320 (1).zip`、`frozen_eight_model_eval.zip`、`LY_Research_Datasets_For_LLC_INTERNAL_20261116.zip`，并区分原始文件与历史报告。  
> **这不是一套可以全部合并训练的统一 Gold。** 同一真实任务可能在多个池、候选列表和不同阶段重复出现。

## 0. 首先区分四种“数据”

| 类型 | 问题 | 典型标签 | 负责模块 |
|---|---|---|---|
| Data A：能力分类 | 任务需要哪些能力？ | 八维 0/1、none_reason | LY 八维分类器 |
| Data B：任务规划 | 是否拆分、在哪里拆分、依赖如何连接？ | should_split、boundary、dependency | LY ML Splitter、TaskDecomposer |
| 研究评估 / Gold | 冻结模型的能力如何？ | 人工或 AI 标签、模型预测、TP/FP/FN/TN | LY 评估；与训练严格隔离 |
| 真实 Token Usage | 某模型执行某子任务实际消耗多少 Token？ | actual_input_tokens、actual_output_tokens、model_id、status | LLC Token Predictor、SYH Runner |

**LY 真实运行的分类/拆分服务不依赖原始训练 CSV/Parquet；从零复训才依赖。LLC Token Predictor 不能用 LY 的八维 0/1 标签当 Token Usage Gold。**

## A. 历史 Data A 能力分类数据

### A1. `ly/data/annotations/dataA_pooled.parquet` — 17,548 条

- **用途**：原始 Data A 大池，提供任务原文、上下文、来源、历史能力标签/候选标签，支持清洗和研究训练准备。
- **质量**：混有弱标签、待人工复核记录；历史构建统计提到约14,033条弱标签和3,515条待复核。
- **不是**：17,548 条独立人工确认 Gold；也不是 Candidate C 的精确训练表。
- **给 LLC**：仅当她要研究 LY 的训练数据分布或完整复训时，经授权内部提供；单纯调用 LY 不需要。

### A2. `ly/data/annotations/dataA_pooled_with_external.parquet` — 18,448 条

- **用途**：A1 基础上补充外部来源的数据池，增加覆盖与候选样本。
- **增量**：额外 900 条，历史记录为 `xnli_fr` 500 条与 `bfcl` 400 条。
- **质量**：不是独立人工盲测；外部法语、工具调用任务的来源特征可能很强，必须进行按来源及 Prompt Group 的泄漏控制。
- **不是**：比 A1 再增加 18,448 个新样本；这是 A1 的扩展版本，不能相加去重。
- **给 LLC**：内部来源分析可用；不作为 Token 预测的目标标签。

### A3. `ly/data/annotations/dataA_reviewed.parquet` — 1,061 条

- **用途**：历史复核过的基准任务/标注工作表；帮助审计维度边界与来源偏差。
- **质量**：`reviewed` 代表历史复核流程，并不自动代表统一 v0.5.1 双人盲审 Gold；历史 IF/Agents/Multimodal 标注口径存在冲突。
- **关系**：不能在不知道样本 ID 和分组重叠前，与 A1、A2 简单相加。
- **给 LLC**：可经授权分享给负责实验复现的人；不要当作未经争议的八维 Gold。

### A4. Candidate C 历史训练池 — **3,954 Train / 3,621 唯一 Prompt Group**

- **用途**：第三到第七轮 Candidate C 八维监督训练及源选择；根据历史 Round7 manifest，训练来源包括 Data A 的 3,241 条与 reviewed 的 713 条。
- **历史评估**：旧 191 VALID 的正类 Macro-F1=0.7491；旧170 TEST 和历史100 Agents holdout 已被历史研究使用，禁止继续无限调参。
- **现状**：精确的 3,954 行训练输入、标签版本、去重与纳入账本**并未完整包含在当前 ZIP**。已经包含 Candidate C 冻结 `joblib` 与配套 Vectorizer，所以**无需这 3,954 行也能做冻结推理**（前提是原始 Encoder 就绪）。
- **禁止**：用 V14 的 4,000 条或 A2 的18,448条替代该历史版本，然后宣称重训复现 C。

## B. V14 / Best8 八维研究数据

### B1. `ly/experiments/best8_v14_v5/active_learning_gold_v4_4000.csv` — 4,000 条

- **用途**：V14 的历史 Active Learning 研究输入、八维 `reviewer_*` 标签及模型预填/复核记录。
- **组成**：原历史记录描述包括 Personalized 3,600 条与 BFCL 400 条；这些是研究基准来源，不等于新的真实用户流量。
- **质量**：文件名含 `gold`，但实际历史标签版本和 reviewer/prefill 流程并不能自动证明 v0.5.1 独立双人 Gold。
- **给 LLC**：如果要从头研究 V14 分类头可以授权内部使用；若仅推理，完全不需要。**不建议公开 GitHub 原文和上下文。**

### B2. `ly/experiments/best8_v14_v5/research_split_manifest.csv` — 3,831 行

- **用途**：V14 按稳定 sample/group 记录训练/验证划分、Prompt SHA，防止重复 Prompt Group 泄漏。
- **不是**：独立训练数据，也不是额外 3,831 条新样本。
- **给 LLC**：只在研究重训/对照中需要。

### B3. `exp0102_oof_predictions.csv.gz` / `exp0102_oof_per_dimension.csv`

- **用途**：V14 历史分组 OOF 预测与聚合指标，可回算此前 3,037 条研究 OOF 的表现、检查选头逻辑。
- **限制**：这是历史 OOF，不是 Best8 全八维统一新盲测；Best8 有三头来自另一次 V5 旧评估。不同集上的历史逐维最高分算术平均 **0.8205** 不能称为实测 Best8 Macro-F1。
- **给 LLC**：用于研究报告复核；不应用作 Token Predictor 的监督标签。

## C. Data B：任务拆分数据

### C1. 原始 Data B 600 Silver — 600 条（历史 Train 420 / VALID 90 / TEST 90）

- **用途**：训练是否拆分和拆分边界两阶段模型，帮助 TaskDecomposer 输出 TaskPlan。
- **来源**：历史 `build_dataB_600.py` 说明由经筛选的 Data A 原始任务及显式连接词组合构建；**Silver，不是 600 条人工 Gold**。
- **原始训练文件预计路径**：`ly/data/annotations/dataB_600.parquet`、`dataB_candidates_600.parquet`；**本次最新集成 ZIP 未包含这两个精确原始训练文件**。
- **已经恢复的推理资产**：
  - `ly/data/models/dataB_600/structural_should_split_bundle.joblib`
  - `ly/data/models/dataB_600/boundary_gold_independent_bundle.joblib`
- **关键区别**：现在可以使用冻结的 ML Splitter 推理，但仅凭两份权重不能逐样本完全复训历史 Data B 600。
- **给 LLC**：调用 LY 不需 Data B 数据；若研究 ML 拆分训练再索取缺失的两份 Parquet。

### C2. `ly/data/eval/uploaded_test_predictions_dataB.parquet` — 90 行

- **用途**：历史 Data B 预测明细，用于核查拆分行为。
- **不是**：完整 Data B600 原始训练数据，也不是独立盲测 Gold。
- **给 LLC**：正常 API 调用不需要。

### C3. `ly/data/eval/gold_independent/` — 历史 100 条左右拆分复核材料

- **用途**：Data B 应否拆分、边界预测的历史人工审查，包含 `gold_independent_v1.csv` 等；其他历史材料还记录 80 条复核集。
- **限制**：所谓 `independent` 指当时设计的评估用途，历史已被使用，不应再次当全新独立盲测。不要将其与八维分类 TEST 混为一谈。
- **给 LLC**：除非她专门复核 ML 拆分，不需要；不应上传公开 GitHub。

## D. v0.5.1 统一标注研究数据

### D1. `SmartToken_LY_v051_READY_TO_TRAIN_320 (1).zip` — 总计 320 条

| 压缩包内文件 | 数量 | 字段及用途 | 共享规则 |
|---|---:|---|---|
| `train.csv` | 224 | `sample_id,text,context,group_id,source` 和八维 0/1；研究训练候选 | 授权内部研究可用 |
| `validation.csv` | 48 | 同样带八维参考标签；研发验证和旧四模型比较 | **不能加入训练** |
| `test_inputs.csv` | 48 | 不含八维参考标签的研究测试输入 | 可以给授权评测执行者 |
| `TEST_GOLD_PRIVATE/test_labels.csv` | 48 | 按 sample_id 存放八维参考标签 | **仅评测负责人保存；不上传公开仓库或供调参** |
| `manifest.json` | — | 样本数、正例支持、政策 SHA、数据限制 | 与数据一起保存 |
| `annotation_qa_fixes.csv` | 19项变更、涉及15行 | AI 初审标签的 QA 修订轨迹 | 审查用，不能随意覆盖历史 Gold |

- **来源**：xRouteBench 原始任务中筛选的 320 条，按组尽力隔离。
- **标注地位**：ChatGPT v0.5.1 AI 初审，**不是经过双人独立人工裁决的 Gold**。
- **不足**：VALID 与 TEST 各只有 Agents 正例2条、Multilingual 正例4条；没有充分证明与历史完整训练池无重叠。
- **历史研究 Test 已被用于分析**，不能再用于新模型选择后宣称未接触盲测。
- **文件位置**：48条 VALID / 48条 TEST 的输入及 Gold 在此独立 ZIP，**不是**最新 `ly/` 主工程目录中的 Data B `gold_independent_v1.csv`。

### D2. `frozen_eight_model_eval.zip` — 四模型保存的研究预测

- `validation_predictions.csv` = 1,536 行（48样本 × 8维 × V5/C/Best8/Hybrid 四模型）
- `research_test_predictions.csv` = 1,536 行
- `metrics_validation.json`, `metrics_research_test.json` = 聚合和逐维结果
- `run_manifest.json`, Encoder/Tokenizer/Head 映射核验记录 = 评测可追溯性
- **不是原始320条研究输入包**；指标来源要与 D1 配对。
- **版本警告**：这是 V14 SentencePiece 原始输入路径最终修复**之前**保存的 Best8 / Hybrid 预测。旧 Test 值：V5 **0.6304**、Candidate C **0.7455**、Best8 **0.7246**、Hybrid-H1 **0.7194**；修复后仍缺新的配对八维评估。

## E. 最新 v0.5.1 稀缺三维数据治理 / Shadow

### E1. `ly/data/annotations/v051/rare3/`

- **用途**：对 Multilingual、Multimodal、Agents 的候选原文、标签口径、误报难负例、任务与真实素材关系做审核。
- **候选维度对**：Multilingual 646、Multimodal 1,865、Agents 416，合计 **2,927 个“样本×维度”提案**，覆盖 **2,924 个不同 Prompt**。
- **限制**：并非 2,927 条全八维人工 Gold；某样本可能在多个维度重复出现。

### E2. `ly/data/annotations/v051/exports/` — target-only Shadow 训练文件

| 文件 | 行数 | 正例 | 负例 | 用途 |
|---|---:|---:|---:|---|
| `v051_shadow_train_multilingual.csv` | 1,839 | 613 | 1,226 | 只监督 Multilingual 研究头 |
| `v051_shadow_train_multimodal.csv` | 3,983 | 1,484 | 2,499 | 只监督 Multimodal 研究头 |
| `v051_shadow_train_agents.csv` | 534 | 178 | 356 | 只监督 Agents 研究头 |
| **按维合计** | **6,356** | **2,275** | **4,081** | **不是6,356个独立八维 Gold Prompt** |

- **关键设计**：其他七维保持 `UNKNOWN`，通过 label mask 忽略；禁止把 UNKNOWN 自动补 0。
- **质量**：暂定弱标签、部分模拟视觉文字、BFCL 来源偏差；用户认可仅供 Shadow 研究，尚无 LY/YJR 双人 Gold 签收。
- **模型影响**：没有替换官方 V5 / Candidate C / Best8 / Hybrid 的冻结头；不能拿 Shadow 内部留组分数冒充四模型新测试结果。

### E3. `ly/data/annotations/v051/diagnostic/` — 124 条

- **用途**：四后端输入/政策审核的诊断工作队列，带 `NOT_GOLD` 暂定参考标签。
- **限制**：诊断标签中 Agents 正例为0，不能在此声称稳定的八维 Macro-F1、独立泛化或选型优胜。

## F. xRouteBench 原始任务来源

- **规模**：此前整理约16,907个任务记录，涉及 GSM8K、MATH、MBPP、LongMemEval、LoCoMo、Geometry3K、MathVista、Video、Personalized 等来源。
- **作用**：原始任务与历史标注口径漂移排查、抽样统一重标。
- **限制**：大量任务与历史已有 Data A / 工作表重叠，部分多模态任务只有文字描述；不能把所有行直接算成新增独立 Gold。
- **现状**：原始完整 xRouteBench ZIP 是另一个资产，不是本次 68MB `ly/` 整合包的全部训练数据。

## G. `LY_Research_Datasets_For_LLC_INTERNAL_20261116.zip` 到底包含什么？

它只是先前整理的**内部子集交接包**，包括：

- V14 历史 4,000 行标注 CSV；
- V14 分组清单 3,831 行；
- v0.5.1 Train 224、Validation 48；
- V14 历史 OOF 聚合指标与数据目录清单。

**不包含**：
- Candidate C 精确 3,954 条原始训练输入；
- Data B 600 的原始训练 Parquet；
- v0.5.1 Research Test 的48条标签；
- 原始大 Encoder、全部模型权重或真实 Token Usage。

先前这份内部数据包的 README 提到“Data B 模型仍缺失”，那是较早交付状态；**最新 LY 工程已包含两份正式 Data B 推理模型**。因此本说明优先。

## H. 交给 LLC 的最终判断

| LLC 的实际工作 | 是否需上传 Data A / Data B 训练集？ | 应提供什么 |
|---|---|---|
| 使用 LY 现成模型和 TaskPlan | **不需要** | LY 可运行服务 / `/plans` 或 `/task-plan`、冻结模型与 Encoder 在 LY 服务端 |
| 在 LLC 本机部署 LY | **不需要训练集** | 当前 LY 源码、V5/C/Best8/Hybrid joblib、V14 SPM、V5 Tokenizer、原始 Encoder 和 Data B 两份 joblib |
| 复现 LY 历史实验指标 | **需要对应版本数据及预测** | 精确实验 split、OOF、Gold 版本、历史阈值与运行配置；缺失的数据不能用别的阶段替换 |
| 从头重训 V14、Candidate C 或 Data B | **需要** | 对应原始训练数据、完整分组、训练/阈值脚本及环境 |
| 训练 LLC Token Predictor | **LY 数据不是充分标签** | 真正模型执行回执：model_id、子任务输入、依赖上下文、实际 input/output tokens、success、generation、成本 |

## I. 发布与权限要求

1. 私有评估 Gold、历史 Context、带任务原文的研究 CSV/Parquet 必须由负责人确认隐私、授权和可再分发资格；不要默认上传公开 GitHub。
2. Repo 可包含运行源码、冻结小模型、两个 Tokenizer 和公开文档；是否公开原始大 Encoder 由版权及 Git LFS 配额共同决定。
3. **测试数据不是训练数据**。历史 VALID191、TEST170、Agents100、v0.5.1 VALID48 / Research TEST48 不得被继续反复用作新模型阈值选择和发布盲测。
4. 统一标注口径 v0.5.1，最终目标仍为可信独立八维正类 Macro-F1 ≥0.85，挑战0.90。
