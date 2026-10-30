# 历史 Mock 回放结果

每个目录保存 OptimizationDecision.json、RunResult.json、handoff_report.json 和 calls.mock.jsonl。
它们是历史执行快照，选择原因、日志结构或耗时可能与当前版本不同；不覆盖它们来伪装历史结果。

同名目录对应 [输入包](../handoffs/README.md)；unknown_usage_failure 使用 sales_2_steps 的失败回执演示未知用量。
输入文件的 source_sha256 可在 handoff_report.json 中追溯。全部属于 Mock，不代表真实 API 数据。
各子目录 README 给出当前版本的重新执行命令，输出写入 syh/logs。
