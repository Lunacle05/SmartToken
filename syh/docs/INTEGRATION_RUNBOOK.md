# SYH 本地联调操作说明

当前为可运行的 Mock 验收版本，最终 DDL 2026-11-25。所有 JSON V1.0 核心字段沿用冻结规范。

## 等待上游期间可直接做

1. 安装 syh/requirements.lock.txt；运行 `python -m syh.verify`。结果写入 syh/logs/verification.json 和 .txt。
2. 运行 `python -m syh.handoff validate 交付目录`，检查原 8 份文件。
3. 使用 `python -m syh.handoff run 交付目录 --mock --output-dir syh/logs/交付测试` 回放。
4. 用 `python -m uvicorn syh.app.mock_api:app --host 127.0.0.1 --port 8000` 供前端本机联调。
5. 用 `python -m syh.verify_http` 自动测试本地 HTTP、重启防重、无效/零预算请求与持久化账本。
   使用随机本地端口和临时数据库，测试完成后自行关闭服务；只有 Mock 模型调用。
6. 用 `python -m syh.benchmark` 检查不同候选池规模的求解效果；所有输入为固定种子合成数据。

完整验收可统一运行 `python -m syh.acceptance`，查看 syh/logs/acceptance/acceptance.json。
该命令依次执行测试、HTTP、性能核对、预算压力模拟和手算演示，失败立即停止并返回非零；具体错误见同目录 *.console.txt。
更换输出目录：`python -m syh.acceptance --output-dir syh/logs/my-check`。不需要队友模块或 API 密钥。

测试包含独立成本穷举、2–4 步 DAG、Direct、6 份不同交付、失败/缺失 Usage、并发重复请求、重启结果复用、规划费用及账本核对。
这些测试证明本地代码的行为，不作为真实模型质量或节省率结论。

## 上游代码交付后

创建自己的集成模块，导出 `create_service()`，返回 RunService 实例。
工厂把 LY.analyze、YJR.filter_candidates / is_feasible / models.json、LLC.predict_tokens / Adapter /
消息构建及 Token 计数函数传给 RunService。按实际交付模块路径 import，不猜测队友文件位置。
CostPolicy 使用经 YJR 确认的质量门槛；真实运行不启用 Mock 的未知质量放行。
可选规划调用通过 planner_receipts(request) 读取原始 Usage；未使用规划/汇总时相应 policy 项为 None。
Planner 的 ExtraCall 配置还用于 analyze 前的预算和窗口预检；LLC/LY 必须保证配置的输入预留与实际输出上限。
这些参数没有进入冻结 JSON，仍由内部集成工厂配置。无法保证时先使用无 Planner 的链路。

例如集成文件为 syh/team_integration.py，导出 create_service，则启动：

```powershell
$env:SMARTTOKEN_SERVICE_FACTORY = 'syh.team_integration:create_service'
$env:SMARTTOKEN_RUN_DB = 'syh/logs/real_runs.sqlite3'
python -m uvicorn syh.app.runtime_api:create_application --factory --host 127.0.0.1 --port 8000
```

team_integration.py 需按实际接口完成后再启动；仓库不会自动用 Mock 替代真实上游。
此工厂入口由服务管理员配置，不允许 HTTP 请求选择任意 Python 模块。
LLC 在本机安全配置密钥，SYH 不保存供应商令牌，也不维护另一套 SDK。

## 请求与重复提交

同一 request_id 对应一次完整请求。完全相同的重复提交返回已保存结果，不再次调用模型。
同 ID 改 Prompt、预算或生成参数返回 409 REQUEST_ID_CONFLICT；新任务需新 ID。
运行中的重复请求返回 409 RUN_IN_PROGRESS。
成功或失败结果都缓存，避免客户端网络重试造成再次收费。

run_store 默认 MemoryRunStore 仅保证当前服务进程；两个提供的 API 启动入口采用 SQLite，支持重启后防重。
同一机器的多个进程需要指向同一个本地数据库。不同机器/不同数据库之间没有共享防重能力。
RunService.last_decision 仅为单进程调试便利；并发场景按 request_id 读取运行库中的 decision 事件。

## 中断、未知用量与账本排查

```powershell
python -m syh.runs demo-001 --database syh/logs/mock_runs.sqlite3
python -m syh.runs demo-001 --database syh/logs/mock_runs.sqlite3 --reconcile
```

检查 state、catalog_snapshot、call_started、execution/overhead 和 result。
call_started 已持久化但无对应调用结果时，模型可能已收费；先向 LLC/供应商核查，不自动重新执行。
本版不会自动清除中断 claim 或续跑。核对费用和已完成步骤后，才能制定下一次执行方案。
磁盘/数据库写入失败时可能返回 HTTP 500；已占用的 request_id 保留，客户端重试不会再次调用。
即使写入故障是短暂的，任一审计记录写入失败后也不会把本次请求登记为 finished。
SQLite 已写入、但 JSONL 导出失败时也停止；已保存的 SQLite 回执可用于核查。
若最终数据库提交已成功，仅响应/确认丢失，重试可以复用已保存结果。不要自动清除 running 记录来强制重跑。

reconcile 以本次价格快照重算每次输入/输出费用、overhead 和总额，容差为 1e-12 USD，覆盖 JSON 浮点序列化误差。
CLI 同时核对调用开始、回执和最终结果是否一一对应。退出码 0 表示检查通过，1 表示未找到请求，2 表示账本不一致或运行未完成。
`journal_consistent=true` 表示日志与结果一致；它不能证明供应商没有隐藏重试，也不能补回缺失用量。
旧版没有 Planner call_started 的历史记录可能无法通过严格核对，应人工结合 LLC 日志确认，不回填假日志。
accounting_consistent=true 只表示账目自洽；complete_actual_usage=false 表示仍有缺失/估算用量，总额应为 null。
Mock 账目也可自洽，不能由这个字段推断是真实 API 数据。

## 后续验收边界

10/25：主责确认接口、质量规则和费用口径。
10/30：至少一个真实模型通过 LLC Adapter 调用，逐项核对真实 Token/费用。
11/10：真实 ML/DL 与唯一优化器联调；校准后续上下文预测。
11/17：至少 10 条真实端到端，包含 Direct/Split 与失败路径。
11/21：向 WYP 提供可追溯真实记录，支撑统一 30 条 Prompt 的 A/B/C 实验。

自动重选模型依赖质量/回退规则的最终确认；当前支持预算允许的同模型显式重试，以及清楚地停止并保留费用。
端到端答案验证（代码、数值、格式）需按任务提供可靠校验器；目前 quality_check_passed 保持 null。
这些真实能力尚未验收，不能提前标记 SYH 全部完成。
