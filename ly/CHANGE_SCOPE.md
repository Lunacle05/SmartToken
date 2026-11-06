# Change Scope

## 1. 本包范围

本 zip 只包含 LY 自己的交付内容：

1. `ly/` 代码、测试、文档、fixtures
2. LY 的小体积评估证据
3. LY 阶段报告与运维文档
4. LY 维护的跨组接口 `integration/llc_interfaces.py`
5. LY 维护的内部集成 runner

不包含：

- YJR 源代码
- LLC 源代码
- SYH 源代码
- WYP 源代码
- 模型权重
- 原始大数据

---

## 2. 是否修改过其他组员代码

在当前工作区中，确实有过跨组修改：

1. 合并了 YJR 提供的真实 Catalog 更新。
2. 在 LLC 前端新增了 DAG 和请求历史。
3. 新增了跨组 integration runner。

这些修改发生在完整 `SmartToken-main` 工作区中。

---

## 3. 本 zip 是否包含这些修改

不包含。

本 zip 有意只打包 LY 交付内容。

因此：

- 不包含 YJR 源代码
- 不包含 LLC 前端源代码
- 不包含 SYH 源代码

---

## 4. LY 适配器影响

LY 的 adapter 位于：

```text
ly/src/task_decomposer/adapter.py
```

它只负责：

1. `TaskPlan v1.7 -> LLC task_plans.json`
2. `LLC request -> RunRequest`

不会覆盖其他组员的原始文件。

---

## 5. 结论

如果你只需要 LY 交付物，使用本 zip。

如果你需要完整联调工程，使用完整 `SmartToken-main` 工作区。

