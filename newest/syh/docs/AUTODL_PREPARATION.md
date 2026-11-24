# AutoDL 联调准备

2026-11-18。服务器启动入口为 `python -m syh.server`。在仓库根目录执行命令。

## 1. 环境与源码

先确认 LLC 正在使用的项目目录及 Python 解释器。优先复用服务器已经加载过模型的环境，在该环境检查以下命令。

```bash
python --version
python -m pip show fastapi uvicorn httpx
python -m syh.server check --mock
```

缺 SYH Web 依赖时，在选定环境执行 `python -m pip install -r syh/requirements.txt`。ML/DL 的依赖与 Encoder 按 LLC 已验证环境准备。若需同步 Git，先检查工作区，再取 main 的新提交。LLC 的服务器私有配置及模型文件需保留。

## 2. 先验收 Mock 部署

```bash
python -m syh.verify_http --server-cli
python -m syh.server run --mock --request syh/fixtures/01_run_request.json
python -m syh.server serve --mock --port 8000
```

第一条命令会启动临时服务，验证请求、防重、重启及账本，结束后自行关闭。第二条保存单条结果至 syh/logs/server-mock.sqlite3，重复提交复用结果。第三条启动交互联调服务，保持终端运行。打开服务器本机 `http://127.0.0.1:8000/docs`，通过 POST /api/v1/run 提交原始 RunRequest。

笔记本访问可建立 SSH 转发，将 HOST、PORT、USER 替换成获得的服务器连接信息。

```bash
ssh -L 8000:127.0.0.1:8000 -p PORT USER@HOST
```

随后在笔记本打开 `http://127.0.0.1:8000/docs`。Mock 模式使用独立默认数据库，报告中的 Token/费用来自测试回执。

## 3. 配置真实组件

配置参考在 syh/server.env.example。命令从当前 shell 读取环境变量。

```bash
export SMARTTOKEN_SERVICE_FACTORY='已接好的模块:create_service'
export SMARTTOKEN_RUN_DB='syh/logs/server-real.sqlite3'
python -m syh.server check
```

这个模块需要在拿到服务器实际导出路径后完成装配。create_service() 返回现有 RunService，绑定以下组件。

- LY/LLC 的 analyze(request) 和完整 predict_tokens(plan, candidates, generation)。
- YJR 的 models、filter_candidates 和 is_feasible，以及匹配的 CostPolicy。
- LLC 的 adapter.call_llm、build_messages、count_input_tokens。参数及回执结构沿用现有服务。

工厂初始化负责装配，模型调用发生在 run 或 HTTP 请求阶段。check 验证工厂导入、回调、价格配置、Web 包版本和临时 SQLite 写入。它不会发起 analyze 或 call_llm，报告中的 model_calls_verified 保持 false。

先运行一条有明确非零预算、唯一 request_id 的真实 RunRequest。

```bash
python -m syh.server run --request 真实请求文件.json
python -m syh.runs 请求ID --database syh/logs/server-real.sqlite3 --reconcile
python -m syh.server serve --port 8000
```

run 输出结果和账本核对，成功退出 0，配置失败退出 1，任务失败或请求冲突退出 2。SQLite 保存 Catalog 快照、决策、调用起点、回执和结果。同一请求重试复用结果，新请求用新 ID。

## 4. 账号到位后的接入顺序

1. 确认 SSH 主机/端口/用户名或 AutoDL 终端入口、项目绝对路径和实际 Python 环境。密码与私钥由用户通过安全登录配置。
2. 核对 LLC 模型服务地址、部署 ID 与预测 ID、消息构造及 Token 计数方式。配置精确匹配的价格、质量及可用性。
3. 配置实际组件工厂，先执行 check，再跑一条真实 Direct 请求并核对 Token/费用。
4. 对齐依赖步骤预测时序及规划回执，再验证真实 Split。记录预算拒绝、调用失败和未知 Usage。
5. 完成至少 10 条真实端到端，保存同 ID 的账本。使用一条 Direct 和一条 Split 做 Demo，并保留实操视频。

## 5. 当前证据

Windows Python 3.11 已通过部署 CLI 的真实本地 HTTP 验证，见 server-http-2026-11-18.json，覆盖重启防重、请求冲突、零预算和自动对账。服务器上的 Linux 环境及真实模型调用将在连接后验证。

新增部署回归后全量 99 项测试通过，记录见 server-verification-2026-11-18.json。五项统一验收均通过。

目前 LLC 原生预测适配已存在，完整真实组件工厂仍依赖服务器实际模型接口。独立优化器与 Runner 使用现有实现。
