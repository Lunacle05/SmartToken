# 离线取舍评估结果

evaluation.json 为已实际执行的 32 道固定测试题、三种策略的历史选路评估，共 96 条策略记录。质量参考只来自训练部分；得分与历史费用在选路后查询。不含新 API 调用，也没有新的 Split 答案质量。

模拟场景和部署检查会单独保存，不能与历史题结果混记。数据来源与运行方式见 [离线策略说明](../OFFLINE_TRADEOFF.md)。

deployment-check.json：AutoDL 实际网关验收通过，5 模型、32 历史题、1 模拟场景、三种策略，未观察问题拒绝为 422、未登录为 401，零 LLM API 调用且真实运行账本不变。

simulation-preview.json / history-preview.json：线上返回的完整视图。python-tests.txt / llc-tests.txt / frontend-tests.txt：服务器 116 项 SYH、25 项 LLC 及前端五组通过记录。服务器代码备份和完整结果保存在 outputs/offline-routing-20261120/。
