# SmartToken LY 原始 Data B 模型恢复与全组接口验收（2026-11-16）

> **范围**：基于用户此前提供的 SmartToken 五人完整工程预览及 11/16 修复版；本轮新上传 4 份 joblib 和 1 份 Parquet。**这轮没有另外上传一个更晚的全组完整仓库**，因此不能保证覆盖别人尚未提供的新改动。

## 1. 本次确实补齐了什么

| 资产 | 当前存放位置 | SHA256/鉴定 | 正式地位 |
|---|---|---|---|
| `structural_should_split_bundle.joblib` | `ly/data/models/dataB_600/` | `6cd2859302d7045dbfd8fa16f47b1f987425ee963b2f83f6c647d61efe13918f`，与 11/05 ARTIFACT_MANIFEST 完全相同 | 原始正式 ML 是否拆分模型 |
| `boundary_gold_independent_bundle.joblib` | `ly/data/models/dataB_600/` | `f239e94222f4402ef32f146953c440ba107e58ee71828b3927c3ae5ec146ae8e`，与 11/05 ARTIFACT_MANIFEST 完全相同 | 原始正式 ML 边界模型 |
| `should_split_bundle.joblib` | `ly/data/models/dataB_600/` | 可加载；不等同上方正式结构模型的历史哈希 | 额外文本版研究模型，**非生产默认** |
| `boundary_bundle.joblib` | `ly/data/models/dataB_600/` | 可加载；不等同历史清单中 Legacy Boundary 登记哈希 | 额外文本版研究模型，**非生产默认** |
| `test_predictions.parquet` | `ly/data/eval/uploaded_test_predictions_dataB.parquet` | Parquet metadata 90 行；7 列；SHA256 见 RESTORED_ASSETS JSON | Data B 预测记录，**不能据此声称独立人工 Gold 结果** |

原始 V5 Encoder 的 `model.safetensors` 已经在**本地恢复并匹配历史 SHA256**，但为控制下载大小，本次工程 ZIP 仍不内置其 470,637,416 字节的原始文件。用户应从此前的 `model.zip` 安装。

## 2. 已修复/恢复的 LY 工作

1. `MlSplitter` 可用：原始 Data B 二阶段模型加载成功，`--splitter auto` 默认使用正式 ML 模型而非规则；`--splitter ml` 可强制使用。只有缺模型时 `auto` 才按约定明确回退规则。
2. `MlSplitter` 校验标准版路径的原始 SHA256 后才反序列化，并检查模型字段、阈值；非官方模型不冒充经过验证的原始模型。**joblib 是 pickle 格式，切勿加载不可信来源文件**。
3. `DecomposerService()`、命令行 `serve.py` 和 `PlannerBridge` 的默认 Data B 模型路径保持一致；`/health` 区分分类器模型与拆分器模型是否真正加载。
4. 任务拆分质量修复：保留显式双对象并行、四任务分叉汇合 DAG；从首个子任务中移除开头的“先”；当边界截断在“并在/并且/and”等不完整连接词或无法确认独立并行对象时保守 Direct。
5. 之前修复的 V1.0 Request/TaskPlan、预算/质量/生成参数保留、LLC sidecar 保留 Direct、Streamlit 输入/DAG 演示继续保留。
6. 已恢复 `test_predictions.parquet` 的副本，保留来源状态，不覆盖旧 Gold 或 V5 正式测试记录。
7. `ly/scripts/smoke_repaired_interfaces.py` 修复了直接运行时的 `ly` 导入问题，并区分 **真实训练 Data B 拆分器 + Demo Rule 标签** 与完整真实系统。

## 3. 本地执行的结果和严格限制

| 检查 | 结果 | 说明 |
|---|---|---|
| 两份正式 Data B 原件 SHA256 | **PASS** | 历史 manifest 完全一致 |
| 两个模型加载/概率推理/TaskPlan V1.0 | **PASS** | 本次审查环境 Python 3.13 / scikit-learn 1.8.0；反序列化时有版本警告，正式部署必须换 3.11 / 1.9.1 复核 |
| `python -m pytest -q ly/tests` | **73 passed** | 使用 Demo 分类器隔离验证 Data B 推理和接口；不是 V5 真推理 |
| `python ly/scripts/smoke_repaired_interfaces.py` | **10/10 TaskPlan** | 训练过的 Data B Splitter + Mock 八维标签，真实 LLM 调用为 **0** |
| `pytest -q syh/tests yjr/tests --ignore=yjr/tests/test_real_catalog.py` | **112 passed, 2 skipped** | 另有 1419 subtests；YJR `RealCatalog` 已知哈希冲突仍存在 |
| LLC Node `npm test` | **4 组流程 PASS** | 涉及 Mock/本地网关，不能代替真实 Provider Trace |
| `preflight_delivery.py` | **artifact_gate PASS, run_ready False（此环境）** | 正式原件齐，但缺 `sentence_transformers`、当前 scikit-learn 为 1.8.0；尚未实测真实 V5 |
| WYP A/B/C 与真实费用 | **未验收** | 原始真实 LLM Usage / 质量/成本实验没有在此轮补充 |

**不要引用历史 Gold should_split F1=1.0、boundary Exact=0.99 为已重新复现实测**；它们是原仓库的历史报告，可能偏向模板或固定样本，仍需实际独立数据检验。原始 `dataB_600.parquet` 和 `dataB_candidates_600.parquet` 训练输入仍未提供，**旧模型可推理，不等于能原样复训**。

## 4. 完整环境部署和验证

建议 Python 3.11。正式模型使用 scikit-learn==1.9.1（由上传 joblib 记录，现已在 `ly/requirements.txt` 固定）。

```bash
# 解压本次 SmartToken 完整工程，以及此前用户上传的 model.zip
cd SmartToken-main
python ly/scripts/install_uploaded_model.py --model-zip ../model.zip
pip install -r ly/requirements.txt
python ly/scripts/preflight_delivery.py --strict-runtime
python -m pytest -q ly/tests

# 正式：V5 真实八维分类 + 原始训练 Data B 拆分
python ly/scripts/generate_task_plan.py --backend v5 --splitter ml \
  --request ly/fixtures/RunRequest.json --out ly/TaskPlan.json
python ly/scripts/serve.py --backend v5 --splitter ml --port 8101

# 不依赖 SentenceTransformer 的隔离验收：
# 真实训练 Data B 拆分模型 + 明确 MOCK 八维标签
python ly/scripts/generate_task_plan.py --backend demo_mock --allow-demo-mock \
  --splitter ml --request ly/fixtures/RunRequest.json --out ly/TaskPlan.demo.json
python ly/scripts/smoke_repaired_interfaces.py
```

`TaskPlan.demo.json` 不是正式预测结果。正式 `TaskPlan.json` 由 V5 推理产生，不是 Mock。

## 5. 仍须做的验收，不应全由 LY 承担

- **LY + YJR**：在 Python 3.11+sklearn 1.9.1 跑 V5 真实推理；提供固定且未参与调参的人工 Gold prompt/八维标签/DAG 评分，报告 Macro/Micro-F1、依赖正确率和可执行性，至少标注有效支持数。英文复杂 Prompt 和隐式跨任务依赖仍是质量弱项。
- **LY（若要求原样复训 Data B）**：补交原版 `ly/data/annotations/dataB_600.parquet` 与 `dataB_candidates_600.parquet`；当前历史模型已恢复，**正式推理不需要它们**。
- **LLC**：统一 LLM Adapter、真实 usage、Token Predictor/PredictionMatrix；本次恢复的 Data B 模型不负责这些。
- **YJR**：独立修复 `RealCatalog` 原始质量快照 SHA256 与 policy 不一致问题。不得简单改哈希来掩盖未经验证的数据。
- **SYH**：验证优化/Runner 真正读取 TaskPlan，Direct/Split、预算和完整 Trace 一致；仅 Mock 调用必须清楚标注。
- **WYP**：A/B/C 真实或经课程允许的 synthetic 图表，清晰区分。项目规定的真实节省率不能由示例 Mock 直接推断。

**最终判定：LY 的“缺失原始 Data B 模型，导致 ML 拆分无法启动”已经解决；但“完整 V1.7 真实质量验收”和“全组真实端到端”尚未通过。** 所有跨负责人代码改动仍需对应负责人审查并合并。
