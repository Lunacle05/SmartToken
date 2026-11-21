# SmartToken — LY V0.5.1 Data A 稀缺标签与整体架构集成交接

**版本：2026-11-16 · 交付性质：工程可复现的数据增强 / 研究评测集成。尚不是四模型独立 Gold 评级或团队端到端验收。**

## 一、这次实际接入了什么

用户确认的语义：**中英文、中英互译本身不触发 multilingual**；需要理解、生成、翻译到/从西班牙语、法语、日语、德语、俄语等**非中英语种**，才根据任务要求标 `multilingual=1`。简单提及国家/语言文化不自动触发。这是 V0.5.1 的语义约定，不修改冻结 TaskPlan Schema V1.0。

输入：`ly/data/annotations/dataA_pooled_with_external.parquet` 18,448 行、`dataA_reviewed.parquet` 1,061 行、`ly/data/annotations/v051/rare3/{01,02,03}_*ALL_pool_review_candidates.csv`、以及研究用 124 条诊断输入与参考标签。用户已认可我们对稀缺三维的政策审核建议；因还没有 LY/YJR 的双人独立签收，数据保留 `USER_ACCEPTED_PROVISIONAL...NOT_GOLD` 状态。原始 Data A Parquet、已有人工标签及冻结模型没有改写。

实际扫描：**2,927 个样本×维度提案，2,924 个不同 Prompt**，全部在原始 18,448 行池里，sample_id、文本、context、source_config 和 origin_split 精确一致。三维审查候选数：**Multilingual 646、Multimodal 1,865、Agents 416**。

已有三个标签**单独监督**的 Shadow 训练文件：

| 目标 head | 正例 | 负例 | 总行数 | 来源/风险 |
|---|---:|---:|---:|---|
| multilingual | 613 | 1,226 | 1,839 | 部分来自外部法语 XNLI，负类含旧弱标签 |
| multimodal | 1,484 | 2,499 | 3,983 | 正类多为模拟视觉描述，无实际图像/视频输入 |
| agents | 178 | 356 | 534 | BFCL 旧 `agents=1` 不能照单全收，部分被修为 0；负类含弱标签 |
| **按 head 合计** | **2,275** | **4,081** | **6,356** | **不是 6,356 个不同 Prompt，也不是 Gold** |

## 二、数据怎么进入 LY 模型架构

```text
旧 Data A 18,448 + 原人工复核 1,061 + 本轮三维 V0.5.1 建议
                         │
                         ▼
  v051_annotation_pipeline.py：核实原文/分组、补充 targeted labels
             ├─ 源文件及人工 Gold 原样保留
             ├─ valid/test、相同 group / exact Prompt 不进训练
             ├─ uncertain、空 proposed label 不进训练
             └─ 只监督对应一个维度，另外七维**保持 UNKNOWN**
                         │
            ├────────────┴─────────────────────┐
            ▼                                  ▼
  三维 Shadow 研究训练                   四模型同集比较（冻结）
  agents / multilingual / multimodal          V5 / Candidate C / Best8 / Hybrid H1
  不覆盖正式模型头                            124 条历史候选仅诊断
            └────────────┬─────────────────────┘
                         ▼
     需独立 Gold/研究验证后才决定是否晋级/重训研究模型
                         ▼
  现有 build_classifier(backend) + Data B ML Splitter + TaskDecomposer
                         ▼
     LY TaskPlan V1.0 → YJR CandidateMatrix → LLC PredictionMatrix
                         ▼
          SYH 优化/Runner → WYP 实验展示
```

**为何采用 target-only 标签遮罩？** BFCL 中「计算三角形面积」旧 `agents=1`，我们提议改成 `agents=0`，并不意味着此行 `math=0`；如果把不相关维度自动写 0，会严重污染原八维模型。这次没有生成误导性的八维“已审核 Gold”。

## 三、关键新增文件

- `ly/src/task_decomposer/v051_annotation_pipeline.py`：对原始数据逐字段核对、训练来源过滤、三维有掩码 Shadow 训练文件生成、审计记录。
- `ly/scripts/prepare_v051_integrated_data.py`：在正式 Python 3.11 + pandas/pyarrow 环境重新构建全部输出。
- `ly/scripts/check_v051_integration.py`：免模型/免网络的数据资产与训练防泄漏核验。
- `ly/scripts/train_v051_shadow_heads.py`：**可选** TF-IDF/Logistic Regression 三维研究头，绝不修改四个冻结后端。
- `ly/scripts/evaluate_v051_four_backends.py`：V5、Candidate C、Best8、Hybrid 的统一评测入口；需显式同意使用暂定标签才能计算研究性质 F1；没有独立 Gold 不允许自动晋级。
- `ly/tests/test_v051_annotation_integration.py`：来源篡改、跨组泄漏、未确认标签排除、非目标维度不写 0、四后端诊断数据门禁。
- `ly/data/annotations/v051/rare3/`：用户上传的三个稀缺维度 CSV、优先审核集、Excel 工作簿；**原始数据和原有审核列保持不变**。
- `ly/data/annotations/v051/diagnostic/`：124 条输入和 124 条暂定标签（Agents 正例为 0，**不能凭它评八维冠军**）。
- `ly/data/annotations/v051/exports/`：2,927 条 staged、467 条待复核/非训练来源提案、三维 Shadow 训练文件、完整 hash/audit manifest。

## 四、可直接运行的命令

从 `SmartToken-main/` 根目录执行。下面“准备数据”指真正重跑；`exports` 已经附有我们本轮运行后的实际输出。

```bash
# 1. 无需模型、不接入 API 的数据链路验收
python ly/scripts/check_v051_integration.py
python -m pytest -q ly/tests

# 2. 正式环境重跑数据整合（Python 3.11 + requirements 中 pyarrow）
python ly/scripts/prepare_v051_integrated_data.py

# 3. 若 LY 希望用暂定数据开展新实验，可训练独立 Shadow 头（不覆盖四模型）
python ly/scripts/train_v051_shadow_heads.py

# 4. 在合适依赖和完整原始 Encoder 的机器上：四冻结模型，先仅做预测
python ly/scripts/evaluate_v051_four_backends.py \
  --models v5 candidate_c best8 hybrid_h1 --acknowledge-v14-research

# 5. 如确认暂定标签仅供研究诊断，也可输出研究 F1，禁止凭它晋级
python ly/scripts/evaluate_v051_four_backends.py \
  --models v5 candidate_c best8 hybrid_h1 \
  --acknowledge-v14-research --acknowledge-provisional-labels

# 6. 接到完整 V5 Encoder 后，在原有 LY 服务上以 Candidate C + DataB 做团队研究联调
python ly/scripts/install_uploaded_model.py --model-zip ../model.zip
python ly/scripts/serve.py --backend candidate_c \
  --allow-research-backend --splitter ml --port 8101

# 7. SYH 调用 PlannerBridge 时无需改 TaskPlan：通过环境变量选择研究候选
SMARTTOKEN_LY_BACKEND=candidate_c SMARTTOKEN_ALLOW_RESEARCH=1 \
SMARTTOKEN_LY_SPLITTER=ml python -m pytest -q ly/tests/test_merged_bridge.py
```

Best8、Hybrid 还要求 `--acknowledge-research` 或 `SMARTTOKEN_ACCEPT_UNVERIFIED_ENCODER=1`，用于提醒其 V14 重建 Tokenizer 的来源与独立复现限制。**不建议在没有独立 Gold 前把 Candidate C 强行升级为生产默认。**

## 五、测试证据和真正尚未完成的事情

- **实际执行**：LY 回归测试 **79 passed**；包含新增 6 条 V0.5.1 资产/标签/分组测试，现有原始 Data B ML 拆分器可运行；数据审计 `PASS_DATA_STAGING_ONLY`。
- **可运行的 Shadow 训练脚本**：在检查环境跑通三维训练，得到内部开发留组指标，**仅用于证明代码可训练**，不代表在独立 Gold 的准确率，更不能从中挑出“最佳四后端”。当时 Python 3.13 / sklearn 1.8.0，不打包该环境产生的 joblib；请在规范的 Python3.11/sklearn1.9.1 中重新训练。
- **四个冻结后端的新同集评测**：本轮**未执行**（本运行环境缺少 `sentence_transformers` 和匹配的 Python/依赖，且 124 条诊断集 Agents 正例为 0）。没有新 Macro-F1 或胜出模型结论。
- **正式类别评估**：至少补足新且独立人工确认的 Gold，尤其 Agents 正例、Multimodal 真正视觉任务（文本代理不等于模型见过图片），以及多语言非中英例子；完成真实推理、每维 F1/support 和泄漏核查。
- **LY 前端／团队联调**：本次只新增数据层，不变动 LY `TaskPlan` 公共 JSON、YJR Catalog、LLC Adapter、SYH Runner、WYP Dashboard；真实 Provider Usage、最终费用、SYH/YJR RealCatalog 既有问题仍需要相应负责人继续验收。

**交付状态建议**：`V051_DATA_LAYER_ACCEPTED_FOR_SHADOW_DEVELOPMENT`；整个 LY `READY_FOR_REVIEW`，不是全组 `ACCEPTED`。
