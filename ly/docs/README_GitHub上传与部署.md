# SmartToken LY：GitHub 仅更新 `ly/`、模型部署与缺失权重检查

> 2026-11-16 交付说明。配套 `README_四模型_ML拆分与LLC接口.md`、`README_逐项数据集来源与用途.md`。  
> **本次用户上传的“完整集成 ZIP”不应直接整体解压覆盖团队仓库。** 它包含 `llc/` 的4处改动、根目录 README 和 Streamlit app 新文件，均应由对应负责人决定是否合并。LY 自己的 GitHub 提交只能修改 `ly/`。

## 1. 哪些 ZIP 各自干什么？

| ZIP | 性质 | GitHub 上传策略 |
|---|---|---|
| `SmartToken_LY_V051_数据标注与四模型架构完整集成_20261116 (1).zip` | 最新 LY 源码 + 冻结小模型 + Data A 与 v0.5.1 研究素材 + 部分其他成员修改；**原始大 Encoder 不在文件内** | **只取其中 `SmartToken-main/ly/`**；若公开仓库，逐项排除未经许可的原文数据 |
| `SmartToken_LY_v051_READY_TO_TRAIN_320 (1).zip` | v0.5.1 224 Train、48 VALID、48 Research TEST 输入及独立 TEST 标签 | **仅留内部数据/评估仓**，不得覆盖 LY 源码 |
| `frozen_eight_model_eval.zip` | 旧48+48四模型逐样本研究预测与评估指标（最终 SPM 修复前） | **仅评测存档**，不要用于源码覆盖、正式晋级或 Token 训练 |
| `LY_Research_Datasets_For_LLC_INTERNAL_20261116.zip` | V14 4,000、分组清单和 v0.5.1 Train/Validation 的内部数据子集 | **按需组内授权分享**；不是完整历史训练复现包 |

**LLC 只使用 LY：不需要上传任何训练集。** 对方要独立部署，给她工程源码与模型运行资产；要完全从头复训，则必须明确指出对应阶段缺失的原始训练表及版本信息。

## 2. 实际需要从本地补齐的不是 Tokenizer

| 路径（相对于 `ly/`） | 当前 ZIP 是否存在 | 说明 |
|---|---|---|
| `data/models/task_classifier/sentence_transformer_active_learning_targeted_v1/embedding_model/tokenizer.json` | **存在，已验 SHA256** | V5 FastTokenizer |
| `experiments/best8_v14_v5/tokenizer_from_json_research.model` | **存在，已验 SHA256** | V14/V12 重建 SentencePiece |
| `data/models/task_classifier/sentence_transformer_active_learning_targeted_v1/embedding_model/modules.json` | 存在 | Transformer → Pooling → Normalize |
| `data/models/task_classifier/sentence_transformer_active_learning_targeted_v1/embedding_model/1_Pooling/config.json` | 存在 | Mean pooling |
| `data/models/task_classifier/sentence_transformer_active_learning_targeted_v1/embedding_model/2_Normalize/config.json` | 存在 | L2 normalize |
| `data/models/task_classifier/sentence_transformer_active_learning_targeted_v1/embedding_model/model.safetensors` | **缺失** | 原始大 Encoder 权重，四后端真实文本推理必需 |

**缺失文件原始大小**：470,637,416 bytes  
**预期 SHA256**：`7a77d5da5ee721c7c740e4082447d3026b6521d3eac5edb93edb6aa88f03b7d7`

如果本地有此原始文件，将它**原样复制**到该相对路径后：

```powershell
Get-FileHash .\ly\data\models\task_classifier\sentence_transformer_active_learning_targeted_v1\embedding_model\model.safetensors -Algorithm SHA256
python ly/scripts/preflight_delivery.py --strict-runtime
```

**不要用另一个 E5/SentenceTransformer 模型代替**；不要因为 `tokenizer.json` 能加载，就宣称编码器已恢复。

## 3. 上传大型权重到 GitHub：必须用 Git LFS 或独立分发

当前 `ly/.gitattributes` 已为该 `model.safetensors` 设置了 LFS filter。若仓库许可证允许且团队 LFS 配额充足：

```bash
git lfs install
git add ly/.gitattributes
git add ly/data/models/task_classifier/sentence_transformer_active_learning_targeted_v1/embedding_model/model.safetensors
git lfs ls-files
```

上传后由另一名组员从 Git LFS 拉取，重新校验 SHA256 并跑真实推理。若没有 LFS 配额或原始模型分发权限，**不要普通 Git 推送大文件**；改用团队许可的独立文件分发方式并保留 SHA256。

**GitHub 上的两个 Tokenizer 已经齐全，不需要再重复提交一份别名叫 `tokenizer.model` 的文件。**

## 4. 这次预检的真实结果

本轮在所上传 ZIP 中核验了：
- V5、Candidate C、Candidate B Vectorizer、Best8 Head Bank、V5 Bundle：各自 SHA256 正确。
- 原始 V5 FastTokenizer 和 V14 SPM：各自 SHA256 正确。
- Data B 正式 should_split / boundary 双模型：各自 SHA256 正确。
- `preflight_delivery.py`：`artifact_gate=PASS`，`splitter_models_present_and_hash_verified=true`；由于 `model.safetensors` 缺失、当前运行环境未安装 `sentence_transformers` 且 scikit-learn 版本不符合仓库约束，`run_ready=false`。

因此：**真实模型权重备份已找到且完整，ML 拆分模型文件齐全，但该 ZIP 本身还不是插上就能跑四模型的完整离线发行版。**

源码旧 README 曾称“这次包含原始大 Encoder”，这是对应某次**本地恢复时的状态**，与当前 68MB ZIP 里是否真的包含它不同。**以实际文件检查、SHA256 和预检为准，不以旧文档一句话为准。**

## 5. 建议的 GitHub 目录

```text
SmartToken-main/
├── llc/                    # 其他成员所有权：本次 LY 提交不得修改
├── yjr/                    # 同上
├── syh/                    # 同上
├── wyp/                    # 同上
└── ly/
    ├── README.md
    ├── docs/
    │   ├── README_四模型_ML拆分与LLC接口.md
    │   ├── README_逐项数据集来源与用途.md
    │   └── README_GitHub上传与部署.md
    ├── src/task_decomposer/             # 冻结四模型、Data B 拆分、TaskPlan、DAG
    ├── integration/                     # HTTP / LLC / SYH Bridge
    ├── scripts/                         # serve、preflight、训练及研究脚本
    ├── models/v5/model_bundle.joblib
    ├── experiments/
    │   ├── shadow_candidates_v3/        # C + B 原始 joblib
    │   └── best8_v14_v5/               # Best8 Head Bank、V5、SPM 与研究配置
    ├── data/models/
    │   ├── dataB_600/                  # ML 是否拆分 + 边界双模型
    │   └── task_classifier/.../embedding_model/
    │       ├── tokenizer.json         # 已包含
    │       ├── config.json / modules.json / 1_Pooling / 2_Normalize
    │       └── model.safetensors       # 从本地补齐，可走 Git LFS
    ├── data/annotations/               # 研究训练数据，建议独立私有数据资产管理
    ├── evaluation/                     # 仅公开聚合指标；Gold/逐样本预测内部管理
    └── tests/
```

## 6. 实际提交流程（不破坏其他成员）

1. 在现有团队仓库新建分支；保留原 `ly/` 备份及 Git 历史。
2. **只复制**交付 ZIP 内的 `ly/`，不复制 `SmartToken-main/llc/`, `yjr/`, `syh/`, `wyp/`, `app/` 或根目录文件。不要嵌套出 `ly/ly/`。
3. 如使用“GitHub 代码与模型版 ZIP”，它会主动排除需授权的原始数据和逐样本 Gold；复训使用内部数据归档恢复，不意味着这些训练数据被删除。
4. 提交前运行：

```bash
git status --short
git diff --name-only
git diff --cached --name-only
git ls-files ly/data/eval/gold_independent
```

**所有待提交文件必须只在 `ly/` 下**，否则停止。数据若已经被 Git 跟踪，`.gitignore` 不会让它自动取消跟踪，必须单独处理公开权限与历史。

## 7. 本地验收

```bash
# 推荐 Python 3.11，安装正式项目约束依赖
python -m pip install -r ly/requirements.txt

# 严格校验所有训练过的模型 + 原始 Encoder
python ly/scripts/preflight_delivery.py --strict-runtime

# 项目测试（不替代真实 F1）
python -m pytest -q ly/tests

# 真实 V5 分类 + Data B ML 拆分
python ly/scripts/serve.py --backend v5 --splitter ml --port 8101

# 第二个终端发送真实 RunRequest
curl -X POST http://127.0.0.1:8101/task-plan \
  -H "Content-Type: application/json" \
  --data-binary @ly/fixtures/RunRequest.json
```

研究后端额外使用 `--allow-research-backend`，Best8/Hybrid 额外使用 `--acknowledge-research`；详见 `README_四模型_ML拆分与LLC接口.md`。

验收通过也只代表**LY 服务可推理与规划**；不能据此宣称全组 Token Predictor / Provider / SYH 真实执行已完成，更不能宣称八维正类 Macro-F1 ≥0.85。

## 8. 合作与公开边界

- LLC 要“使用 LY”：**接口最重要**；不用拿训练 Gold。
- LLC 要“复现冻结推理”：权重、Tokenizer、Encoder、Data B 双模型、对应源码和版本最重要；不要求 3,954 / 4,000 / 600 原始训练表。
- LLC 要“复训或做论文级逐样本对照”：每个实验阶段必须使用**对应版本的原始训练输入、Gold、分组、阈值协议**；本次 ZIP 不具备全部历史精确训练数据。
- LLC 要“训练 Token Predictor”：必须自行通过真实 Provider / SYH 收集使用回执。
- Data A 原文/对话上下文、v0.5.1 测试 Gold、数据来源许可与用户隐私应由组内负责人审核，**默认不公开**。
