# LY Task Decomposer

## 1. 定位

LY 负责把 `RunRequest` 转成合法的 SmartToken `TaskPlan v1.7`，并提供给 LLC 前端使用的旧版 `task_plans.json` 适配输出。

当前默认策略：

- 默认 splitter：`ml`
- 不做隐藏 rule 兜底
- ML 判断失败时保守回退 Direct
- `input_refs.content` 暂不支持

## 2. 目录

```text
ly/
  src/task_decomposer/
    schema.py
    validator.py
    splitter.py
    ml_splitter.py
    dag_builder.py
    classifier.py
    decomposer.py
    adapter.py
  scripts/
    build_dataB.py
    train_dataB_models.py
    train_task_classifier.py
    train_sentence_transformer_classifier.py
    build_remediation_dataset.py
    add_external_agents_data.py
    fine_tune_agents_estimator.py
    select_active_learning_samples.py
    generate_task_plan.py
    evaluate_task_decomposer.py
    serve.py
    e2e_mock.py
  tests/
    test_task_decomposer.py
    test_adapter.py
  experiments/
    task_decomposer_regression.csv
```

## 3. 启动服务

```powershell
python -X utf8 ly/scripts/serve.py --host 127.0.0.1 --port 8101
```

默认加载：

```text
ly/data/models/task_classifier/sentence_transformer_active_learning_targeted_v1/model_bundle.joblib
ly/data/models/dataB_600/structural_should_split_bundle.joblib
ly/data/models/dataB_600/boundary_gold_independent_bundle.joblib
```

## 4. 接口

### `GET /health`

返回服务状态和当前 splitter。

### `POST /task-plan`

输入：SmartToken `RunRequest v1.7`

输出：SmartToken `TaskPlan v1.7`

### `POST /plans`

输入：LLC 前端请求

```json
{
  "prompt_id": "P001",
  "original_prompt": "先解释机器学习，然后给出两个例子。",
  "input_refs": []
}
```

输出：LLC 兼容的 `task_plans.json`

如果 `input_refs` 非空，返回：

```json
{
  "error": "MATERIAL_NOT_SUPPORTED",
  "message": "input_refs content is not supported in Task Decomposer v0.1"
}
```

## 5. LLC 联调

LLC Node 服务默认已指向：

```text
http://127.0.0.1:8101/plans
```

如需覆盖，可设置环境变量 `ML_PLAN_SERVICE_URL`。

前端访问：

```text
http://127.0.0.1:3000/pipeline.html
```

## 6. 测试

```powershell
python -X utf8 -m unittest discover -s ly/tests -v
python -X utf8 ly/scripts/e2e_mock.py
python -X utf8 ly/scripts/evaluate_task_decomposer.py
```

当前结果：

- 单元测试：22 / 22 通过
- 5 条 LLC -> LY 端到端：全部通过
- 30 条回归：
  - rule：100%
  - ML：100%

## 7. Data B 600

当前 Data B 已扩到 600 条：

- Direct：300
- Split：300
- train / valid / test：420 / 90 / 90
- 重复 Prompt：0
- train∩test 精确重叠：0

`should_split` 使用结构特征 + Logistic Regression，test accuracy 和 F1 均为 100%。
