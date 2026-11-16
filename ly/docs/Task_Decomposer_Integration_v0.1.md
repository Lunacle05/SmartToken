# Task Decomposer 集成说明 v0.1

更新时间：2026-11-04

## 1. 已完成

1. LY 代码已合并到 `SmartToken-main/ly/`
2. 新增 `TaskPlan v1.7 -> LLC task_plans.json` 适配器
3. 新增 LY HTTP 服务
4. LLC 前端已切到真实 ML 服务模式
5. 5 条 LLC -> LY 端到端 Mock 全部通过
6. 30 条回归已跑通

## 2. 接口边界

### LY 内部

```text
POST /task-plan
```

返回 v1.7 `TaskPlan`，给 YJR / SYH 使用。

### LLC 前端

```text
POST /plans
```

返回 LLC 旧版 `task_plans.json`。

LLC Node 服务已默认指向 `http://127.0.0.1:8101/plans`。

## 3. 默认 ML 策略

默认使用 `ml`。

`should_split` 使用结构特征 + Logistic Regression；boundary 使用 TF-IDF + Logistic Regression。两者都是 ML 模型。

这不是 rule 兜底，两个判断都来自 ML 模型。

## 4. 材料支持

当前版本不支持 `input_refs.content`。

原因：

1. v1.7 `RunRequest` 还没有定义材料字段
2. 只传文件名会丢内容
3. 把材料拼进 Prompt 会改变原始 Prompt 语义

因此服务直接返回 `400 MATERIAL_NOT_SUPPORTED`。

## 5. 验收结果

| 项目 | 结果 |
|---|---:|
| 单元测试 | 22 / 22 |
| 5 条端到端 | 5 / 5 |
| 30 条回归 rule | 100% |
| 30 条回归 ML | 100% |
| TaskPlan 合法率 | 100% |
| legacy 合法率 | 100% |

## 6. Data B 600 条版

| 指标 | 数值 |
|---|---:|
| 总样本 | 600 |
| Direct | 300 |
| Split | 300 |
| 中文 Split | 20 |
| train / valid / test | 420 / 90 / 90 |
| 候选边界行 | 501 |
| 重复 Prompt | 0 |
| train∩test 精确重叠 | 0 |

`should_split` 使用结构特征 + Logistic Regression：

| split | accuracy | F1 |
|---|---:|---:|
| train | 99.76% | 99.76% |
| valid | 100% | 100% |
| test | 100% | 100% |

## 6. 后续

1. 扩充 Data B 到 500-1000 条
2. 引入多语言 Sentence Transformer
3. 重训 should_split 与八维分类器
4. 与 YJR / SYH 做真实联调
5. 在 LLC 前端补 DAG 图形化
