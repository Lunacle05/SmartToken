# SmartToken LY - 完整原始数据交接包（组内 GitHub 用）

**这是带真实数据文件的交付包，不是源码覆盖包。** 所有收录的原始数据文件按字节保留，并在 `ly/data/datasets/catalog/dataset_file_manifest.csv` 记录原上传名称、原始内部路径、SHA256、大小、行数与用途。缺少的历史精确训练表明确标为 NOT_FOUND，不做补造。

## A. 怎么放到团队 GitHub？

将本 ZIP **按文件合并**到现有 `SmartToken-main/`，ZIP 第一层就是 `ly/`。已有 `ly/src/`、`ly/models/`、`ly/integration/`、`llc/`、`yjr/`、`syh/` 都**不要删除或整体替换**。这个数据包只增加/恢复数据资产和数据说明，不修改任何冻结模型权重或推理代码。

**不能解压后套一层 `ly/ly/`。** 请从 `SmartToken-main` 仓库根目录展开。 本包还附带 `ly/.gitignore`，只取消之前对 Data B 历史评估材料和 V14 4,000 条研究表的两条忽略规则，方便组内 Git 跟踪这些原始数据；不会更改其他成员目录或模型推理代码。

特别是：
- 原始 Data A 放 `ly/data/annotations/`（与现有 LY 数据构建脚本路径相同）；
- V14 Gold 研究记录在 `ly/experiments/best8_v14_v5/`（与原实验协议一致）；
- Data B 历史测试 Gold 在 `ly/data/eval/gold_independent/`；
- 新研究集/历史工作表/上游 xRouteBench 在 `ly/data/datasets/`；
- 目录总说明在 `ly/docs/README_LY_DATASETS_组内交接.md`，每个真实文件都能通过 `catalog` 查到。

## B. 各个数据集（不要相加）

| 源数据 | 具体目录/文件 | 数量 | 用途、标签级别 |
| --- | --- | ---: | --- |
| Data A 原池 | `ly/data/annotations/dataA_pooled.parquet` | 17,548 | 历史八维能力数据池：14,033 弱标签、3,515 待复核（见 build_stats）；不能直接视为人工 Gold |
| Data A 扩展池 | `ly/data/annotations/dataA_pooled_with_external.parquet` | 18,448 | 上一数据池 +900 外部来源（XNLI-FR 500、BFCL 400）；**不能把17,548与18,448相加** |
| Data A Reviewed | `ly/data/annotations/dataA_reviewed.parquet` | 1,061 | 历史复核；IF/Agents/Multimodal 标签随时期存在口径分歧，仍需统一 v0.5.1 |
| 人工工作表原始四部分 | `ly/data/datasets/historical_review/worklist/` | 266+266+266+263=1,061 | 中文工作表原始 CSV，W0001–W1061；不与 Reviewed 重复计数 |
| 旧标注冲突/候选 | `ly/data/datasets/historical_review/audits/` | 多个原始文件 | IF、Agents、Multilingual 候选、版本冲突、旧规范；**审核材料，不是新增训练样本** |
| V14 Active Learning | `ly/experiments/best8_v14_v5/active_learning_gold_v4_4000.csv` | 4,000 | V14 五个研究分类头用的历史研究样本与 reviewer 标签；不等于 Candidate C 训练集 |
| V14 分组 | `ly/experiments/best8_v14_v5/research_split_manifest.csv` | 3,831 | 分组/划分信息，不是新增样本 |
| V14 研究 OOF | `ly/experiments/best8_v14_v5/exp0102_oof_predictions.csv.gz` | 见原始协议 | 历史预测和选头实验复核，不是新盲测 |
| Data B 历史复核 Gold | `ly/data/eval/gold_independent/` | 100条主要复核记录 | 检查 should_split / boundary，不是八维标签，也不是全新盲测 |
| Data B 历史预测 | `ly/data/eval/uploaded_test_predictions_dataB.parquet` | 90 | 拆分历史结果，不是原始 Data B600 训练表 |
| v0.5.1 320 | `ly/data/datasets/v051_320/` | 224 TRAIN +48 VALID +48 TEST | ChatGPT 依据 v0.5.1 的 AI 初审数据，**不是双人独立人工 Gold** |
| TEST Gold | `ly/data/datasets/v051_320/TEST_GOLD_PRIVATE/test_labels.csv` | 48 | 与 test_inputs 分离，供组内评分人调用；不得进入模型训练或阈值选择 |
| 冻结四模型旧预测 | `ly/data/datasets/v051_320/frozen_four_backend_eval_PRE_SPM_FIX/` | VALID/TEST 各 1,536 维度级预测 | **V14 修复前**预测，不能当新修复后的分数 |
| 三维稀缺数据审核 | `ly/data/annotations/v051/rare3/` | 2,927 个样本×维度提案 | Agents、Multilingual、Multimodal 研究审核材料；非八维 Gold |
| 三维 Shadow 定向数据 | `ly/data/annotations/v051/exports/` | 1,839/3,983/534，合计 6,356 按维记录 | 每个文件只对目标维度给出训练标签，其余七维 UNKNOWN，不能全部转 0 |
| 124条诊断 | `ly/data/annotations/v051/diagnostic/` | 124 | 临时参考标签 NOT_GOLD；不能测正式八维 F1 |
| v0.5.1 草稿/QA记录 | `ly/data/datasets/v051_annotation_history/` | 历史 | 用于追踪标签迭代，**不覆盖最终320 Train/VALID/TEST** |
| xRouteBench 原始上游 | `ly/data/datasets/upstream/xRouteBench_original_uploaded.zip` | 历史整理约16,907原始任务 | 原始各 benchmark Parquet，含大量重复/执行记录；不是16,907个独立八维 Gold |

## C. 成员要拿哪套数据？

**1. LLC 只是调用 LY 分类和任务拆分：不需要训练数据。** 她需要真实的 `POST /plans` 或 `POST /task-plan`，以及服务端安装好的模型、Encoder、Tokenizer、ML Splitter 两个 joblib。

**2. LLC 要在自己机器独立运行 LY：** 给她当前 `ly/` 代码/冻结小权重 ZIP，并配置本地原始 `model.safetensors` 和依赖；这个数据包不是必须的，除非也要看研究训练流程。

**3. LLC 要检查我的训练数据或复现历史实验：** 可以使用本包，但 Candidate C 精确 3,954 行训练表、Data B 600 原始训练 Parquet 没找到，不能声称已实现逐样本完整复训。

**4. LLC 的 Deep Learning Token Predictor：** 八维 0/1 Gold 是输入特征，不是目标 Token 用量。她需要真实 Provider/SYH 的 `model_id`, `subtask_id`, `actual_input_tokens`, `actual_output_tokens`, `usage_source`, `status`。这些不在 LY 当前数据中。

## D. v0.5.1 的 VALID 和 TEST 精确在哪里？

```
ly/data/datasets/v051_320/train.csv                     # 224 训练候选
ly/data/datasets/v051_320/validation.csv                # 48 VALID（含八维参考标签）
ly/data/datasets/v051_320/test_inputs.csv               # 48 Research TEST 输入
ly/data/datasets/v051_320/TEST_GOLD_PRIVATE/test_labels.csv # 48 TEST 八维标签（仅评分）
ly/data/datasets/v051_320/manifest.json                 # 冻结样本 / 版本 / 类别分布
ly/data/datasets/v051_320/annotation_qa_fixes.csv       # 标签修订轨迹
ly/data/datasets/v051_320/frozen_four_backend_eval_PRE_SPM_FIX/validation_predictions.csv
ly/data/datasets/v051_320/frozen_four_backend_eval_PRE_SPM_FIX/research_test_predictions.csv
```

旧48+48保存预测的研究 Macro-F1（**V14最终 SPM 修复前**）：V5 0.6127/0.6304，Candidate C 0.7185/0.7455，Best8 0.7468/0.7246，Hybrid-H1 0.7397/0.7194（VALID/TEST）。**不是本次新训练，也不是独立人工盲测。**

## E. 这次仍然缺的训练源

见 `ly/data/datasets/catalog/missing_exact_datasets.csv`：
- Candidate C：完整冻结训练输入的 **3,954 行精确版本与纳入/排除账本**；
- Data B：**`dataB_600.parquet` + `dataB_candidates_600.parquet`**，虽有正确 joblib 可以推理，但不够从头复训；
- 真正新的人工独立 Gold 及真实 Token Usage 记录尚无。

## F. 文件完整性检查

每个文件都在 `ly/data/datasets/catalog/dataset_file_manifest.csv` 记录：
- 原始上传文件或原始 ZIP 名称与内部路径；
- GitHub 相对存放路径；
- 文件字节数、SHA256、CSV/JSONL 行数或 Parquet 源 manifest 数量；
- 训练/验证/测试/审核角色与标签质量。

用 `python ly/data/datasets/catalog/verify_data_release.py` 可验证单个目录中所有文件 SHA256，不需要外部 Python 包。

**提醒：组内仓库可以共用，但 TEST Gold 即使上传，也应与训练流程物理隔离，不能被训练/模型选择脚本误读。**
