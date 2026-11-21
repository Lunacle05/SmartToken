# 服务器合并验收证据

日期为 2026-11-18。LLC 原始发布版复现后，接入 SYH 真实组件及默认质量门槛。

- acceptance.json、tests.json 记录服务器 Python 3.12 下 99 项 SYH 测试和五项统一验收。
- llc-tests.txt 记录 241 项 LLC 回归，changed-tests.txt 记录 8 项变更专项回归。
- frontend-tests.txt 记录合并后的四组前端测试。
- configuration-check.json 记录工厂、依赖和临时 SQLite 检查。其检查数据库使用 CLI 默认位置，实际常驻 API 账本为项目 logs/syh-real.sqlite3。
- strict-deployment.json 记录实际 HTTP 网关、认证、防重和拒绝路径对账。
- strict-cases.json 记录十个 ML 输入与两个 Split 专项计划在默认质量模式下的拒绝结果。provider_calls 为零，尚无真实生成端到端通过案例。旧汇总中 input_count_matches=true 是空集合比较，计数一致性以三条校准证据为准。
- tokenizer-calibration.json 保存三个真实调用回执与完整输入计数，45/56/49 均一致。

结果与运行限制详见上级 SERVER_INTEGRATION_2026_11_18.md。
