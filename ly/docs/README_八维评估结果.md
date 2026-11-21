# 八维能力评估：哪些数字是真实测量，哪些尚未测量？

**最新工程修复：** V14 五个研究头已切换到历史记录指向的重建 SentencePiece，prompt-only、128 tokens。没有改权重、阈值或融合映射。对应证据见 `../reviews/v14_original_input_path_confirmation/`。

**重要：下表是最后一次 V14 SPM 修复之前保存的预测数据独立重算的 F1。不是最终修复版 Best8 / Hybrid-H1 的新成绩。** 这些数字不能作为发布依据。

## A. 历史研发参考

- 官方 V5：八维正类 Macro-F1 **0.6726**，历史记录；正式默认模型。
- Candidate C：八维正类 Macro-F1 **0.7491**，旧 191 VALID，反复用于研发；冻结基线。
- V14 历史 OOF：八维正类 Macro-F1 **0.7453**，独立协议，不可直接与上述两者比较。
- Best8 历史逐维拼接均值约 **0.8205**，**没有**在一个统一集上实测；不是当前成绩。
- Hybrid-H1 选头历史均值约 **0.8454**，**只是算术拼接，不是模型实测成绩**。

## B. 同协议研究集（v0.5.1 AI 初审，修复前预测）

| 冻结模型 | 48 条 Validation Macro-F1 | 48 条 Research Test Macro-F1 |
|---|---:|---:|
| V5 | 0.6127 | 0.6304 |
| Candidate C | 0.7185 | **0.7455** |
| Best8（旧 V14 Fast 路径） | **0.7468** | 0.7246 |
| Hybrid-H1（旧 V14 Fast 路径） | 0.7397 | 0.7194 |

**普通准确率与最终 Macro-F1 不是同一个指标。** Research Test 的平均逐维 Accuracy：V5 **78.39%**、Candidate C **82.55%**、Best8 **81.25%**、Hybrid-H1 **81.77%**；八维全部标签完全匹配率分别为 **8.33%**、**10.42%**、**16.67%**、**20.83%**。这些仍是修复前的48条研究预测，不是发布分数。

48 条 Research Test 的逐维正类 F1：

| 维度 | Candidate C | Best8 | Hybrid-H1 | Gold 正例数 |
|---|---:|---:|---:|---:|
| coding | 0.8571 | 0.9333 | 0.8571 | 7 |
| math | 0.8718 | 0.8293 | 0.8293 | 17 |
| reasoning | 0.6667 | 0.6316 | 0.6667 | 18 |
| knowledge | 0.8372 | 0.7407 | 0.7407 | 20 |
| multimodal | 0.9565 | 0.8800 | 0.8800 | 11 |
| multilingual | 1.0000 | 0.8571 | 0.8571 | 4 |
| agents | 0.6667 | 0.5714 | 0.5714 | 2 |
| instruction_following | 0.1081 | 0.3529 | 0.3529 | 6 |

这些 48 条的 Agents 正例只有 2 条，Multilingual 正例只有 4 条，指标方差非常大。研究 Test 标签已经在先前研发中被查看过，**不得再作为新融合路由或阈值的独立模型选择依据**。与历史训练池全部重叠隔离也未经完整证实。上述结果只是当前诊断。

**当前最稳妥的选型：** Candidate C 作为历史研发基线；官方 V5 保持正式默认；Best8、Hybrid-H1 作为研究后端。修复后的 Best8 / Hybrid-H1 还没有一个同协议新 Gold 成绩，因此不存在可确认的最终胜者。

## C. 为什么工程修复不能算 F1 提升

- 模型阈值、分类头及权重没有改变。
- V14 修复的是输入 Tokenizer 路径：旧 FastTokenzier → 历史重建 SentencePiece。
- 原始历史缓存名为 `embeddings_original_weights_reconstructed_json.npy`，原始生成脚本不齐全；代码路径得到确认，但未独立复现其最初生成过程。
- 特殊 token 文本可导致概率显著变化；不能假定全部新文本与旧预测同分。
- 没有大文件 `model.safetensors`，当前交付容器无法做修复后的完整新文本推理。

## D. 本地冻结四模型重跑命令（缺大权重时不要执行）

先运行 `python ly/scripts/preflight_delivery.py --strict-runtime`。必须验证 `model.safetensors` 及 Tokenizer/原始分类头哈希。

对未含标签的同一批开发输入进行预测，**不要直接把 Test Gold 交给模型选择程序**：

```bash
python ly/scripts/evaluate_frozen_backends.py --inputs local_inputs.csv --outdir ly/runs/final_eval --models v5 candidate_c best8 hybrid_h1 --research-allow-unverified-encoder
```

注：命令历史参数名 `--research-allow-unverified-encoder` 是显式研究模式授权；当前已确认 V14 的 SPM 历史输入路线，不表示自动通过独立 Gold 检验。

评分时必须记录：八维正类 P/R/F1、TP/FP/FN/TN、正负支持、Mean Per-dimension Accuracy、Exact Match 和跨来源表现；用从未参与模型训练/选择的独立 Gold 做晋级判断。

## E. 已复算的证据

`../evaluation/metrics_pre_spm_fix_recomputed.json` 及 `../evaluation/{validation,research_test}_pre_spm_fix_full_metrics.json` 从已保存预测重新对齐原 v0.5.1 48 条 Validation + 48 条 Research Test Gold 计算。**只交付聚合指标，不上传私有逐行 Test Gold 到 GitHub。**
