# SmartToken LY — 冻结八维分类器 + TaskDecomposer / TaskPlan + 团队接入

**交付类型：只修改仓库 `ly/` 目录的源码、模型资产及说明。** 本版本在团队上传的 `SmartToken-main (3).zip` 同级架构下构建；不会提交 LLC/YJR/SYH/WYP 的任何代码修改。

## 一句话结论

- **当前正式默认**：官方 V5（冻结，历史八维 Macro-F1=0.6726）。
- **当前可保留的主要研发基线**：Candidate C（冻结，旧191 VALID八维 Macro-F1=0.7491；之前48条研究 Test 的 Macro-F1=0.7455）。
- **研究候选**：Best8、Hybrid-H1。后者固定为 C 的 Coding/Reasoning + Best8 六维；**未证明超过 C**。
- **最新修复**：V14 五维已使用历史重建 SentencePiece 128 tokens、prompt-only 384维 normalized Embedding；V5 三维仍走独立 FastTokenizer 512 tokens；阈值、模型文件均不变。
- **目标仍是可信独立 Gold 上八维正类 Macro-F1≥0.85，挑战0.90**。没有证据宣称当前已经达标。

## 首先阅读

1. [GitHub 交付范围 / 启动 / 验收](docs/README_GitHub交付与启动.md)
2. [全部模型权重、Encoder 及 Git LFS](docs/README_权重与Encoder.md)
3. [八维真实指标与指标口径](docs/README_八维评估结果.md)
4. [LLC / YJR / SYH 对接契约](docs/README_团队接口联调.md)
5. [v0.5.1 八维标注完整规范](docs/SmartToken_LY_八维标注完整规范_v0.5.1.md)
6. [V14 最终输入路径证据](reviews/v14_original_input_path_confirmation/v14_original_input_path_confirmation.md)

## 核心目录

```text
ly/
├── src/task_decomposer/   # 唯一正式 TaskDecomposer、TaskPlan、规则/ML split、DAG 校验、冻结分类后端
├── scripts/               # LY 服务、离线评估、权重校验和训练历史脚本
├── integration/           # LY 侧的 LLC / SYH / YJR 适配入口；不修改其他成员源码
├── models/v5/             # 原始 V5 joblib
├── experiments/shadow_candidates_v3/  # Candidate C + Candidate B 冻结原件
├── experiments/best8_v14_v5/           # V14 Head Bank、SPM、V5 Bundle、研究协议与 OOF
├── data/models/task_classifier/.../embedding_model/  # Tokenizer/模型配置；需本地补 model.safetensors
├── evaluation/            # 修复前历史预测的可追溯聚合指标，不包含私有 Test Gold
├── reviews/               # V14 原始训练输入来源证据
├── tests/                 # 定向回归与数据流测试
├── docs/                  # 交付/权重/评估/团队联调说明及历史文档
├── requirements.txt
├── .gitattributes          # 巨型 safetensors 的 Git LFS 规则
└── .gitignore
```

## 特别提醒

当前 ZIP **包含五份原始冻结 joblib 与原始 SPM / Tokenizer**，但**不包含体积过大的原始 `model.safetensors`**。它是真实新文本推理的硬依赖，必须由本地原件补齐并校验 SHA256。没有它不能宣称整套四模型可运行或生产验收通过。项目中不会用公共 E5 下载替代。

历史文件如 `README_LEGACY_SNAPSHOT.md` 属旧版交付说明，不能覆盖本 README 所列最新结论。
