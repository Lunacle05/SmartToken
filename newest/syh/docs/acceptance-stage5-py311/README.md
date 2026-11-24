# 第五批验收记录 · Python 3.11

本目录为历史验收快照，使用 Mock/合成输入，没有真实 LLM 调用。

- `acceptance.json`：三项检查的总结果。
- `tests.json`、`tests.txt`：83 项测试、150 组独立成本核对。
- `http.json`：本地 HTTP、重复提交、重启及账本核对。
- `benchmark.json`：6 组独立穷举比较及 1 组全同价解析核对。
- `*.console.txt`：各命令的控制台记录。

重新验收请在仓库根目录运行 `python -m syh.acceptance --output-dir syh/logs/acceptance`，保留本目录历史记录。
本机耗时不代表供应商延迟或真实费用节省；目录名表示测试环境，不表示所有版本自动通过。
