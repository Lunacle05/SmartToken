# Data B 人工复核指南（80 条）

## 1. 你要复核什么

你要判断一条 Prompt 是否应该拆成多个子任务，以及如果拆，边界在哪里。

只需要填这 6 列：

1. `reviewer_should_split`
2. `reviewer_task_count`
3. `reviewer_boundaries`
4. `reviewer_dependency_mode`
5. `reviewer_global_constraints`
6. `reviewer_comment`

另外把：

- `review_decision` 改成 `confirm` 或 `change`
- `review_status` 改成 `gold`

## 2. 字段规则

### `reviewer_should_split`

只能填：

- `0`：不拆，Direct
- `1`：拆，Split

### `reviewer_task_count`

- Direct 填 `1`
- Split 填 `2`、`3` 或 `4`

不允许填 `0`，也不允许填大于 `4`。

### `reviewer_boundaries`

填触发拆分的连接词。

多个边界用 `|` 分隔。

示例：

```text
然后
然后|最后
第二步|第三步
```

如果 `reviewer_should_split=0`，这里留空。

### `reviewer_dependency_mode`

只能填：

- `none`：Direct
- `sequential`：顺序依赖
- `parallel`：并行独立

### `reviewer_global_constraints`

填影响整个 Prompt 的约束，不单独成为子任务。

常见值：

```text
用中文回答
不超过200字
两条建议
Markdown格式
``+

如果没有，留空。

### `reviewer_comment`

如果你改了标签，写一句原因。

示例：

```text
“然后”是解释对象，不是任务边界
```

## 3. 判断规则

### 应该拆

满足任一条件：

1. 有多个独立目标
2. 有明确顺序连接词
3. 后一步需要前一步结果
4. 有并行任务

示例：

```text
先解释机器学习，然后给出两个例子。
```

应拆成 2 步。

```text
首先分析数据，然后生成图表，最后总结结论。
```

应拆成 3 步。

### 不应该拆

满足任一条件：

1. 只有一个目标
2. 连接词只是被解释的对象
3. 全局约束不是子任务
4. 拆开会改变原意或丢信息

示例：

```text
解释中文连接词“然后”的用法。
```

不拆。

```text
用中文回答，不超过200字。
```

不拆，`中文` 和 `200字` 是全局约束。

## 4. 复核流程

1. 打开 `ly/data/annotations/dataB_gold_review_80.csv`
2. 逐行看 `prompt`
3. 判断是否应该拆
4. 填 `reviewer_*` 字段
5. 改 `review_decision`
6. 全部确认后，把 `review_status` 改成 `gold`

## 5. 什么时候算完成

- 80 行全部填写
- `review_status` 全部为 `gold`
- `reviewer_should_split` 与 `reviewer_task_count` 一致
- `reviewer_boundaries` 与 `reviewer_task_count` 一致
- 没有 `0` 个子任务的 Split
- 没有 `2-4` 个子任务的 Direct
