# 当前未解决交付（2026-11-16 更新）

上一版“LY 核心工作已完全完成”的措辞不准确。本次已补回原始 V5 Safetensors 和 Data A 三份 Parquet，并修复任务语义、预算、前端/接口问题，**但是否通过实际 Python 3.11 的 V5 新文本推理和真实端到端验收仍待成员验证**。

## LY 仍缺原始文件

1. `ly/data/models/dataB_600/structural_should_split_bundle.joblib`。
2. `ly/data/models/dataB_600/boundary_gold_independent_bundle.joblib`。
3. 若要完整复现旧 DataB 训练结果，还缺原始 `dataB_600.parquet` 和 `dataB_candidates_600.parquet`；可用本包上传 Data A 跑 `python ly/scripts/rebuild_data_b_600.py` 重新生成 **Silver 替代数据和训练模型**，但不可当成原始冻结模型。
4. 与 V5 训练数据严格隔离的新 Gold 分类/拆分人工评估集（以独立 F1、覆盖率和依赖正确率为目标）。

## 其他成员缺口（非 LY 唯一责任）

- LLC：真实 Token Predictor、完整 `PredictionMatrix`、真实统一 Adapter / Usage / 价格证据。
- YJR：质量快照原件与 `quality_policy.json` 登记 SHA256 不匹配；可调用模型证据尚缺。
- SYH：使用真实 Provider 的最终 Runner/OptimizationDecision/RunResult/Trace 联调。
- WYP：正式可追溯的 A/B/C 实验与 Dashboard。

**模拟数据准则：** 课堂 Demo 可以显式使用 `demo_mock` 与 Silver 重建数据，但凡实际模型调用、F1、费用和节省率，不得用模拟数值冒充真实值。详细清单见 `docs/REPAIR_20261116.md`。
