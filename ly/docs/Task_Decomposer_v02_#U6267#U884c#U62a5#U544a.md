# Task Decomposer v0.2 执行报告

更新时间：2026-11-04

## 1. 本轮完成内容

1. **Data B 种子集**：构建 200 条任务拆分样本。
2. **should_split 模型**：训练并保存 prompt 级二分类模型。
3. **boundary 模型**：训练并保存候选边界二分类模型。
4. **八维分类器**：训练 Logistic Regression 与 MLP 两个版本，并逐维调阈值。
5. **ML Splitter 接入**：`TaskDecomposer` 支持规则版与 ML 版两条路径。
6. **30 条端到端回归集**：覆盖 Direct、2-4 子任务、顺序依赖、并行依赖和全局约束。
7. **本地前端**：实现可打开的 Task Decomposer Web UI。
8. **审计文档**：固化指标、命令、已知限制和后续任务。

## 2. Data B 数据状态

| 指标 | 数值 |
|---|---:|
| 总样本 | 200 |
| Direct 样本 | 100 |
| Split 样本 | 100 |
| 硬负例 | 20 |
| 候选边界行 | 201 |
| 正边界 | 176 |
| 负边界 | 25 |
| train / valid / test | 140 / 30 / 30 |
| 重复 Prompt | 0 |
| train∩test 精确重叠 | 0 |

数据来源：

- 60 条英文 Direct 来自 Data A reviewed。
- 20 条硬负例把 `然后`、`同时` 等词作为解释对象。
- 20 条中文 Direct 人工构造。
- 80 条英文 Split 由 2-4 条 reviewed Prompt 组合。
- 20 条中文 Split 人工构造。

## 3. Data B 模型结果

| 模型 | 指标 | 数值 |
|---|---|---:|
| should_split | test accuracy | 0.767 |
| should_split | test F1 | 0.811 |
| should_split | ROC AUC | 0.844 |
| boundary | test accuracy | 0.968 |
| boundary | test F1 | 0.982 |
| boundary | ROC AUC | 0.988 |
| ML 任务数 | exact match | 0.967 |
| 规则任务数 | exact match | 0.967 |

结论：**boundary 模型有效，should_split 模型目前不如规则版稳定**。规则版在独立回归集上仍应作为默认路径。

## 4. 八维分类器结果

| 模型 | test micro-F1 | test macro-F1 | 结论 |
|---|---:|---:|---|
| Logistic Regression + 逐维阈值 | 0.946 | 0.911 | 当前首选 |
| MLP + SVD | 0.826 | 0.765 | 不采用 |

逐维阈值来自验证集，测试集只评估一次。

当前首选模型：

```text
data/models/task_classifier/logreg/model_bundle.joblib
```

## 5. 30 条端到端回归结果

| 指标 | 规则版 | ML 版 |
|---|---:|---:|
| TaskPlan 合法率 | 1.000 | 1.000 |
| should_split 准确率 | 1.000 | 0.867 |
| 任务数量 exact match | 1.000 | 0.867 |
| 任务数量 MAE | 0.000 | 0.367 |
| 依赖模式准确率 | 1.000 | 0.867 |
| 约束保留率 | 1.000 | 1.000 |

结论：**规则版是当前生产默认路径**。ML 版保留为实验路径，等待更多真实标注后再比较。

## 6. 前端

本地页面：

```text
http://127.0.0.1:8501
```

启动命令：

```powershell
python -X utf8 app/task_decomposer_server.py --port 8501
```

页面功能：

- 输入原始 Prompt
- 选择规则版 / ML 版
- 设置 `max_subtasks`
- 开关 `allow_split`
- 展示 Direct 任务
- 展示子任务 DAG 关系
- 展示八维标签与置信度
- 展示完整 TaskPlan JSON

## 7. 已知限制

1. `sentence-transformers` 未安装，因此本轮没有使用 Sentence Transformer。
2. MLP 在当前数据上明显差于 Logistic Regression，不采用。
3. Data B 仍是种子集，不是全量人工 gold。
4. should_split 模型对部分中文复合 Prompt 仍会误判为 Direct。
5. 八维分类器对中文 Prompt 仍有漏标风险。
6. 当前 UI 是最小可用版本，不是最终产品级前端。

## 8. 审查清单

- [x] Data B 样本唯一
- [x] Data B train/test 无精确重叠
- [x] Direct 与 Split 分层切分
- [x] should_split 模型可复现
- [x] boundary 模型可复现
- [x] 八维分类器逐维调阈值
- [x] Logistic Regression 与 MLP 对照
- [x] TaskDecomposer 支持规则版
- [x] TaskDecomposer 支持 ML 版
- [x] 30 条端到端回归测试
- [x] TaskPlan 合法率 100%
- [x] Direct 始终保留
- [x] DAG 无环
- [x] `input_refs` 有效
- [x] 约束保留率 100%
- [x] 前端可打开并返回合法 TaskPlan

## 9. 后续任务

1. 引入 Sentence Transformer 或多语言 embedding，补中文能力。
2. 扩充 Data B 到 500-1000 条真实人工标注样本。
3. 为 should_split 增加更多中文复合 Prompt 和隐式依赖样本。
4. 将规则版与 ML 版做成自动模型选择策略。
5. 在真实用户 Prompt 上做 100-200 条人工审查。
6. 输出正式拆分边界、任务数量、DAG 正确率和 TaskPlan 可执行率报告。
7. 前端增加 DAG 可视化图形和历史请求记录。
8. 与 YJR / LLC / SYH 做接口联调。
