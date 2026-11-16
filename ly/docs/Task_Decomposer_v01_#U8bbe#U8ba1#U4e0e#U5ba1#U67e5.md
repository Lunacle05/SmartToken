# Task Decomposer v0.1 设计与审查

更新时间：2026-11-04

## 1. 设计目标

LY 本模块只负责：

```text
RunRequest
→ request 校验
→ 保守拆分候选
→ DAG 构建
→ 八维能力分类
→ TaskPlan 严格校验
→ TaskPlan
```

不负责模型选择、成本优化、Token 预测、LLM 调用和最终 Direct/Split 选择。

## 2. 核心原则

1. **保守优先**：没有明确顺序/并行标记时，不拆分。
2. **规则优先**：第一版不用生成式模型写子任务，只做确定性的边界候选。
3. **不丢目标**：候选超过 `max_subtasks` 时合并相邻任务，不删除任务。
4. **Direct 永远保留**：无论是否拆分，`direct_task` 都保存原始 Prompt。
5. **预算不参与拆分决策**：`budget_usd` 只被校验，不被 LY 用来决定拆不拆。
6. **置信度必须是模型输出**：不手写 0.9 之类的装饰性数字。
7. **输出前强制校验**：schema、ID、DAG、引用、置信度全部通过才返回。
8. **候选失败回退 Direct**：任何候选计划校验失败，不输出半成品。

## 3. 模块结构

```text
src/task_decomposer/
  schema.py       # JSON V1.0 常量
  validator.py    # RunRequest / TaskPlan 校验
  splitter.py    # 保守规则拆分
  dag_builder.py  # 顺序/并行依赖
  classifier.py   # 八维模型推理
  decomposer.py   # analyze() 主入口
```

## 4. 拆分规则

- 支持中文标记：`首先`、`然后`、`接着`、`再`、`其次`、`最后`、`第一步` 到 `第四步`。
- 支持并行标记：`同时`、`分别`、`另外`、`此外`。
- 每个候选段必须至少有两个字符，避免把连接词后的短碎片当任务。
- 候选数量少于 2 时回退 Direct。
- 候选数量超过上限时合并相邻候选，不删除目标。
- 语言、格式、数量约束只追加为全局约束，不单独成为子任务。

## 5. DAG 规则

- 顺序任务：`T1 -> T2 -> T3`，下游引用 `original_prompt` 和上游 `.output`。
- 并行任务：所有子任务 `depends_on=[]`，均只引用 `original_prompt`。
- `input_refs` 只允许 `original_prompt` 或已声明的 `Tn.output`。
- 引用 `Tn.output` 时，`Tn` 必须出现在 `depends_on`。
- 任何环、未知 ID、自指、越界引用都会被拒绝。

## 6. TaskPlan 结构

顶层字段固定为：

```text
schema_version
request_id
subtasks
direct_task
```

任务字段固定为：

```text
subtask_id
instruction
dimensions
dimension_confidence
depends_on
input_refs
output_type
```

`subtasks` 为空表示 Direct；复杂任务为 2-4 个。不允许输出恰好 1 个子任务。

## 7. v0.1 审查清单

- [x] `RunRequest` 严格校验
- [x] `TaskPlan` 严格校验
- [x] Direct 保留
- [x] 2-4 子任务约束
- [x] DAG 无环
- [x] `input_refs` 有效
- [x] 八维枚举合法
- [x] 置信度范围合法
- [x] 未知模型输出不伪装为 0
- [x] 全局约束不拆成子任务
- [x] 超上限任务合并不删除
- [x] 单元测试通过

## 8. 已验证命令

依赖见 `requirements-task-decomposer.txt`。

```powershell
python -X utf8 -m compileall -q src scripts tests
python -X utf8 -m unittest discover -s tests -v
python -X utf8 scripts/train_weak_baseline.py --save-model
python -X utf8 scripts/generate_task_plan.py `
  --request examples/RunRequest.json `
  --model data/baselines/weak_tfidf_logreg/model_bundle.joblib `
  --out TaskPlan.json
```

当前单元测试结果：17 / 17 通过。

## 9. 已知限制

1. 当前八维分类器是 TF-IDF + Logistic Regression 管道验收基线，不是最终生产模型。
2. 训练数据以英文 benchmark 为主，中文 Prompt 可能出现维度漏标；`TaskPlan.json` 中的空 `dimensions` 是模型真实输出，不是校验失败。
3. 拆分器只覆盖显式中文/英文顺序与并行标记，未覆盖隐式复合任务。
4. 阈值当前默认 0.5，尚未按维度在验证集上单独调优。
5. Data B 拆分标注集尚未建立，因此当前拆分质量没有离线准确率指标。

## 10. 后续任务

1. 保存当前 TF-IDF 模型并生成真实 `TaskPlan.json` 示例。
2. 人工构造 150-200 条 Data B 拆分标注样本。
3. 训练 `should_split` 与边界分类器，与规则版对比。
4. 引入 Sentence Transformer + Logistic Regression / MLP 正式分类基线。
5. 为每个维度在验证集上单独调阈值。
6. 接入 Streamlit Prompt 输入与 DAG 展示页。
7. 输出拆分边界、任务数量、DAG 正确率和 TaskPlan 可执行率报告。
