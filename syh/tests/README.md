# SYH 自动化测试

从仓库根目录、安装依赖后执行 `python -m syh.verify`；结果默认保存到 syh/logs/verification.json 和 .txt。
完整验收（包括本地 HTTP、性能核对）运行 `python -m syh.acceptance`。

- `test_solver*`、`test_optimizer_oracle.py`：费用、约束、精确解、剪枝与输入顺序/预算/价格性质。
- `test_runner.py`、`test_preflight.py`：依赖执行、预算、Planner、异常响应和用量。
- `test_reliability.py`、`test_journal.py`：防重、SQLite 重启、并发冲突、日志和费用一致性。
- `test_handoff.py`：上游文件格式与 6 份合成包。
- `test_api.py`：FastAPI 请求与响应。
- `test_budget_stress.py`：135 组模拟用量偏差、预算与失败组合，独立核算调用顺序和账本。
- `test_storage_faults.py`：瞬时写入失败、真实 SQLite 锁、导出失败与最终提交确认丢失。
- `test_adversarial_solver.py`：有非零转移费用的大量同价方案，核对下界、精确性和搜索节点。
- `test_walkthrough.py`：手算演示与独立全枚举核对。
- `test_llc_handoff.py`：LLC 已提交预测证据到冻结优化接口的适配、输入计数和复核门槛。
- `test_server.py`：部署检查、CLI 账本复用、重复请求冲突和配置错误输出。

测试使用 Mock 和临时存储，不主动调用真实模型。历史第五批在 Python 3.11/3.14 各通过 83 项测试；以后以实际运行报告为准。
新增回归测试应对应真实边界或可复现故障，不修改原始 fixtures 来迁就实现。
# 11/20 新增覆盖

test_objectives.py 覆盖三种偏好的预算约束、零费用/零质量、来源不匹配及 60 个随机 DAG × 三种目标的独立前三名穷举。test_offline.py 验证零网络调用、离线入口不能执行、测试得分不影响选择、推荐重合及失败结果。全量现为 116 项。
