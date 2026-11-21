# Mock 与合成数据

- models.mock.json：逐字复制 syh/fixtures/03_models_YJR.json；所有价格虚拟、模型 provider=mock，callable 仅指 Mock Adapter。
- TaskPlan.mock.json：逐字复制 syh/fixtures/02_task_plan_LY.json，保持冻结字段。
- CandidateMatrix.mock.json：用 Catalog 在显式 allow_unknown_quality=True 下生成，DIRECT 可以包含两个演示模型，不复制原 fixture 中无规则依据的单模型限制。字段完全一致。
- task_labels.synthetic.json：72 条模板合成分类记录，40/16/16，只有执行 smoke 用途。模板跨集合复用，不适合评价泛化。

仓库根执行 `python -B -m yjr.prepare_mock` 重建；没有真实价格、质量或模型调用证据。
