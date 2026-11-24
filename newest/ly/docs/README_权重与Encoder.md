> **2026-11-16 修复确认：** 本次交付已恢复原始权重，SHA256 匹配；如运行环境缺 `sentence_transformers`，严格运行预检仍可能报依赖缺失。以 `docs/REPAIR_20261116.md` 为最新验收说明。

# 冻结模型、Tokenizer 与大权重交付说明

## 1. 本包已包含的可验证权重

| 资产 | 当前相对路径 | 说明 |
|---|---|---|
| 官方 V5 | `models/v5/model_bundle.joblib` | 正式默认，禁止覆盖 |
| Candidate C | `experiments/shadow_candidates_v3/candidate_c_selective_ab.joblib` | 八维研发基线，禁止重训练/覆盖 |
| Candidate B TF-IDF | `experiments/shadow_candidates_v3/candidate_b_e5_char_tfidf.joblib` | C 的原始词表；C 的部分维度依赖 |
| V14 Head Bank | `experiments/best8_v14_v5/research_head_bank_RESEARCH_ONLY.joblib` | Best8 五维研究头 |
| Best8 V5 Bundle | `experiments/best8_v14_v5/v5_model_bundle.joblib` | Best8 另三个维度 |
| V14 重建 SentencePiece | `experiments/best8_v14_v5/tokenizer_from_json_research.model` | 历史 V14 输入；128 tokens |
| V5 原始 FastTokenizer | `data/models/task_classifier/sentence_transformer_active_learning_targeted_v1/embedding_model/tokenizer.json` | 历史 FastTokenizer；512 tokens |

所有上述资产都有原始 SHA256 校验。用 `python ly/scripts/preflight_delivery.py` 检查，详情输出为 JSON。仓库中没有任何重新保存后的 joblib。

## 2. **2026-11-16 已补齐的大型权重（本段历史说明保留）**

将你电脑上的原始文件原样复制到：

`ly/data/models/task_classifier/sentence_transformer_active_learning_targeted_v1/embedding_model/model.safetensors`

**预期 SHA256**：`7a77d5da5ee721c7c740e4082447d3026b6521d3eac5edb93edb6aa88f03b7d7`

不能代用公共 `intfloat/multilingual-e5-small`、不能从网络自动下载、不能用空文件占位。此包已经包含该目录里的 `modules.json`、`config.json`、`config_sentence_transformers.json`、`sentence_bert_config.json`、`1_Pooling/config.json`、`2_Normalize/config.json`、`tokenizer.json`、`tokenizer_config.json`，现**包含**经本次上传 SHA256 验证的大权重。此前 `model.safetensors` 缺少时，V5/C/Best8/Hybrid 的**真实新文本推理不具备可运行条件**，但静态哈希、TaskPlan 和接口测试可运行。

Windows PowerShell 校验：

```powershell
Get-FileHash .\ly\data\models\task_classifier\sentence_transformer_active_learning_targeted_v1\embedding_model\model.safetensors -Algorithm SHA256
python -X utf8 ly/scripts/preflight_delivery.py --strict-runtime
```

## 3. 如何给其他成员交付大模型权重？

你要求 GitHub **只改 `ly/`**，因此我把 Git LFS attribute 放在 `ly/.gitattributes`，路径只覆盖上述大型权重。若团队启用 Git LFS：

```bash
git lfs install
git add ly/.gitattributes
git add ly/data/models/task_classifier/sentence_transformer_active_learning_targeted_v1/embedding_model/model.safetensors
git add ly/
git status --short
```

推送前确认 `git lfs` 工作正常、GitHub LFS 配额符合文件大小。**如果你不能使用 Git LFS**，不要把巨大文件作为普通 Git blob 推送（通常会被 GitHub 文件大小限制拒绝）；用团队认可的安全文件分发渠道交付同一文件，成员按上方路径放好，并校验 SHA256。

## 4. 原始四模型输入方法

- V5：历史 `context + "\nUSER:\n" + text`，FastTokenizer 512，384维。
- Candidate C：同一完整输入模板；Coding/Reasoning/IF 使用纯 384维 E5，其余五维用 384维 E5+20,000维 char TF-IDF，总 20,384维；阈值来自冻结文件。
- Best8：Coding/Knowledge/Multilingual/Agents/IF 用 **重建 SentencePiece**，prompt-only，128 token（BOS+126+EOS），mean pooling + normalize，按原研究 `2.0*Embedding` 与词/字 TF-IDF 映射；Math/Reasoning/Multimodal 用冻结 V5 的 FastTokenizer，prompt-only，512 token。
- Hybrid-H1：Coding/Reasoning 取 Candidate C，其他六维取 Best8；各自原生得分与阈值判定，绝不平均分数、拼模型权重或重新选头。

原 V14 研究训练缓存是后期重建的 `embeddings_original_weights_reconstructed_json.npy`，已保留 SHA256 和代码来源证明；**历史原始缓存生成脚本未找到**。这一限制必须在研究报告中保留。
