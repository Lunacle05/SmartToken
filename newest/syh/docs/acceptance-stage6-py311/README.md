# 第六批本地验收记录

2026-10-31 保存。全部为合成数据和 Mock，真实模型调用为零。

从仓库根目录用 Python 3.11 运行 `python -m syh.acceptance --output-dir syh/logs/acceptance` 可重新验证，避免覆盖历史记录。

- acceptance.json：五项验收汇总，全部通过。
- tests.json / tests.txt：91 项测试、150 组独立穷举核对；包含真实本机 SQLite 锁及故障回归。
- http.json：本机 HTTP、重复请求、重启及账本验证。
- benchmark.json：合成候选池性能与独立最优值核对；耗时仅代表本机本次运行。
- stress.json：135 组预算压力模拟，包括人为注入超过输出上限的异常回执。
- walkthrough.json：四个手算场景各五种分配的独立核对。
- *.console.txt：相应命令的输出。

另一版 Python 的证据在上级 verification-stage6-py314.json 和对应文本中。
这些记录验证 SYH 逻辑，不代表真实 ML/DL 质量、模型费用节省或团队签收。
