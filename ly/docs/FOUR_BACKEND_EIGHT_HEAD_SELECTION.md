# SmartToken — 八个分类头从四个已训练后端逐维选优（交付纠正版）

## 为什么不固定 V5？

四个现成后端为 V5、Candidate C、Best8、Hybrid H1。V5 是原发布默认值而非验证
F1 最优值。此前把网页强制连到 LY 8101 的 **V5** 只是解决了入口重复，并没有正确
解决八维分类头选择。本修订将网页入口仍保持 LY 8101，但分类后端改成
`best_per_dimension`，由已有验证结果做每维模型选择。

## 规则：四个候选，每维选一个头

选择只在冻结 Validation 上执行一次，比较每维 F1，遇到 F1 相同采用固定顺序
Candidate C → Best8 → Hybrid H1 → V5（能避免在打平时无故启用额外研究路径）。
来源 `ly/data/datasets/v051_320/frozen_four_backend_eval_PRE_SPM_FIX/metrics_validation.json`，
原始文件 SHA256 被记录在冻结选头 JSON 中。严禁使用 Research Test 的 F1 去反选，
也不允许依据不同模型的概率大小对单条 Prompt 临时换头，因为概率尺度不一致。

| Dimension | Selected backend | Val F1 | Val positive support |
|---|---|---:|---:|
| Coding | Best8 | 1.000 | 6 |
| Math | Candidate C | 0.811 | 15 |
| Reasoning | Candidate C | 0.615 | 17 |
| Knowledge | Best8 | 0.741 | 21 |
| Multimodal | Candidate C | 0.960 | 13 |
| Multilingual | Candidate C | 1.000 | 4 |
| Agents | Candidate C | 0.667 | 2 |
| Instruction Following | Best8 | 0.258 | 5 |

四候选 validation Macro-F1：V5 0.612687；Candidate C 0.718506；
Best8 0.746846；Hybrid H1 0.739678。逐头选优的 Validation Macro-F1
是 **0.756458**。这是同一个验证集上“选最佳”的结果，不可作为独立证明。

在另一份已有 48 条 AI 辅助 Research Test（冻结 PRE_SPM_FIX 预测）上，
按上述固定映射拼接的 Macro-F1 **0.773583**、Exact Match **0.229167**。
其中 Agents 仅有 2 个正例，Instruction Following 有 6 个正例。
数据不是新 Gold 盲测，Best8 V14 tokenizer 未完成一致性证明，
所以这些数字是**对冻结预测的研究复算**，不等于本地新启动服务实测的 F1。

## 实际部署和可解释性

1. 在本地恢复完整 V5/E5 encoder；Candidate C 和 Best8 **内部都要使用**它，
   选头时没有用 V5 作为独立分类后端，并不代表底层不再用该 encoder。
2. 启动 `bash llc/scripts/start-ly-ml.sh`：默认 `best_per_dimension`，
   既有 Data B trained ML splitter 仍为 `--splitter ml`。
3. 确认 `/health` 的 `backend`、`dimension_head_mapping`、`splitter_model_loaded`。
4. 对 `/plans` 查看 `planning_diagnostics.dimension_head_sources`；
   标准 `TaskPlan` JSON V1.0 与八维字段完全不变。
5. 保留用户零维度 Direct：如“我要吃三种口味的冰淇淋”，没分类标签时
   `dimensions=[]` 合法；不强行加 Knowledge 或 Instruction Following。
6. RunRequest 仍要通过 LL C/SYH 真实服务验证，不能把研究快照当真推理。

### 为什么不直接改旧 Hybrid H1？

Hybrid H1 自带固定 `HYBRID_H1_SOURCE`，它只用 C 与 Best8，而且历史映射
并非当前验证集逐维最优。我们保留旧 Hybrid H1 不修改其权重、阈值和标签逻辑，
创建独立 `best_per_dimension` 类，保留四模型比较与每维来源以便验收。
未来若证据集更可靠，可生成新版本选择清单，但不能临提交更改测试标签凑分。

### 运行验证（不用训练/不用新标注）

```bash
python ly/scripts/report_best_per_dimension.py
python -m pytest -q ly/tests/test_best_per_dimension_selection.py

export SMARTTOKEN_API_KEY='你们自己的本地密钥'
bash llc/scripts/start-ly-ml.sh

curl -s http://127.0.0.1:8101/health
```

注意：`serve.py` 中 Candidate C / Best8 / 混合后端的 research gate 未被移除。
启动脚本明确传入 `--allow-research-backend --acknowledge-research`，而 `/health`
保留 `research_only=true`，说明 Best8 tokenizer parity 有未验证的限制。
如需切换回某个单一后端对照，可以在启动前设置
`SMARTTOKEN_LY_BACKEND=v5|candidate_c|best8|hybrid_h1`。

**严禁：** 用 Research Test 选择头再声称它是独立测试；混用不同模型未经校准的
置信度作为 prompt-specific winner；把空标签改成错误；从八维删除弱类；
将 V14 reconstructed tokenizer 的研究估计标注为已验证生产成绩。
