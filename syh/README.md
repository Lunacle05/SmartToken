# SmartToken · SYH 模块

11/23：按新分工准备 [全组演讲稿与内容大纲](docs/presentation-2026-11-23/演讲稿与内容大纲.md)；SYH仅讲整体架构1.5分钟，WYP引入、LY/LLC技术、YJR商业价值与影响。

11/22：新增五类课堂任务、具体交付产物、30组独立穷举对比与45次选路证据，以及可切换五场景的离线分享页。见 [课堂展示包](docs/classroom-2026-11-22/README.md) 与 [更新记录](UPDATE_2026-11-22.md)。

最终 DDL：**2026-11-25**。当前交付目标：**在原 SmartToken 前端展示 IDEA、算法与商业价值的交互 Demo，真实 API 执行预留**。

11/21 更新：原网页支持自由输入、三类各最多三条路径、选择任一备选后模拟完成、节省依据、费用对照图和数据下载。新增主体代码在本目录，详见 [本次 UPDATE](UPDATE_2026-11-21.md)。

11/20 后续：已实现省钱、质量/完整费用、质量优先三种目标，并提供五模型零 API 离线选路及明确标记的 Split 模拟。网页默认离线评估，三张策略卡片显示模型功能、质量代理、费用和重合提示。说明与真实数据结果见 [离线取舍策略](docs/OFFLINE_TRADEOFF.md)。

11/20 新增前三条可行模型路径的精确排名和前端展示，每步包含具体模型、功能、能力标签、依赖与费用。入口为网页“任务与 Token 分析”中的“查看最优模型路径”；当前真实可调用模型数量限制仍适用。详见 [三条路径与优化边界](docs/TOP_THREE_ROUTES.md)。以下带日期的记录按当时状态保留。

已实现优化器、Direct/Split 选择、Workflow Runner、依赖注入和 FastAPI 入口。
规范和原始 Mock 来自本机 V1.7 文件及原交付 ZIP，不从旧对话占位引用推测字段。
已通过终端克隆真实仓库，并将本地验证的代码整合到 `syh/` 目录。
根目录 README_SmartToken.md 已核对；V1.7 规范与此前开发依据逐字节一致。
README 中早期的简化接口示例以 V1.7 的冻结 JSON V1.0 为准，例如使用 subtask_id 而非 id。
SYH 代码集中在本目录，根目录规范及其他组员目录由各主责维护。使用 Git 提交和推送同步，不再依赖手工上传 ZIP。

## 目录导航

- [app](app/README.md)：HTTP 入口、Mock 启动和真实服务工厂。
- [src](src/README.md)：核心数据流、接口校验、账本与模块职责。
- [optimizer](src/optimizer/README.md)：完整费用、精确求解和方案选择。
- [workflow_runner](src/workflow_runner/README.md)：依赖执行、预算、重试与 Usage。
- [fixtures](fixtures/README.md)：原始上游 Mock 与验收方法。
- [examples](examples/README.md)：合成输入包和历史回放结果。
- [tests](tests/README.md)：测试范围与验证命令。
- [docs](docs/README.md)：规范、数学说明、进度、联调手册与报告索引。

源码、样例和历史报告的各级目录均提供 README.md；本机生成的日志、虚拟环境和缓存不属于交付目录。

## 2026-10-30 接入状态

LLC 已提交前端和 Qwen3 单模型 Node 服务；该服务尚未与本目录的冻结 V1.0 Runner 接通。
当前 SYH 验证结果仍为 Mock。下一步需对齐单次调用、生成参数、输入计数、Usage 和 Catalog，
再完成首次真实端到端调用。LLC 网页可调用模型不等于 SYH 全链路已经验收。

## 环境与运行

计划目标 Python 3.11；最新验证记录见 docs/STATUS.md 和对应阶段报告。
费用与方案选择另用 150 组独立穷举核对，覆盖 2–4 步、质量门槛、上下文、额外调用与预算边界。
另外通过真实本地 HTTP 服务测试：重复请求、服务重启后缓存、冲突请求 409，以及费用核对。

从仓库根目录（同时能看到 syh、llc、ly 等文件夹的位置）执行：

```powershell
python -m venv syh/.venv
syh/.venv/Scripts/python.exe -m pip install -r syh/requirements.lock.txt
syh/.venv/Scripts/python.exe -m unittest discover -s syh/tests -t . -v
syh/.venv/Scripts/python.exe -m syh.verify
syh/.venv/Scripts/python.exe -m syh.verify_http
syh/.venv/Scripts/python.exe -m syh.benchmark
syh/.venv/Scripts/python.exe -m syh.acceptance
syh/.venv/Scripts/python.exe syh/fixtures/validate_handoff.py
syh/.venv/Scripts/python.exe -m syh.demo
syh/.venv/Scripts/python.exe -m uvicorn syh.app.mock_api:app --host 127.0.0.1 --port 8000
```

调用 POST `/api/v1/run`，请求内容见 `syh/fixtures/01_run_request.json`。交互文档位于本地 `/docs`。
Mock API 默认将运行账本存入 `syh/logs/mock_runs.sqlite3`，相同 request_id 和请求内容会返回已有结果。
不同请求（包括调整预算/参数）必须生成新的 request_id；相同 ID 改内容返回 HTTP 409。
若只验证优化/执行核心，标准库即可：`python -m unittest syh.tests.test_solver syh.tests.test_runner -v`。
`examples/` 所有 JSON 均为 Mock 执行证据，不是实测模型或实验成果。
开发依赖及版本见 requirements.lock.txt；可用 requirements.txt 在其他 Python 环境重新解析。

## 文件与接入

- `src/contracts.py`：V1.0 结构、DAG、预测覆盖及 LLC 结果校验。
- `src/llc_handoff.py`：LLC 原生预测结果经 YJR Catalog 和完整输入计数适配后，调用现有优化器。[11/18 接入记录](docs/LLC_HANDOFF_2026_11_18.md)。
- `server.py`：服务器环境检查、API 启动及单条请求执行和对账。[AutoDL 准备说明](docs/AUTODL_PREPARATION.md)。
- `team_integration.py`：服务器真实 ML/DL、LLC Adapter 与 YJR/SYH 的装配。[服务器合并记录](docs/SERVER_INTEGRATION_2026_11_18.md)。
- `src/optimizer/`：完整美元成本、约束、唯一精确求解器（可分离求解/分支定界）及最终选择。
- `src/workflow_runner/runner.py`：拓扑执行、上下文传递、预算预检、显式重试及账本。
- `src/service.py`：LY → YJR → LLC → SYH 主链路和 JSONL。
- `src/mocks.py`：显式测试替身，不是上游真实算法。
- `app/api.py`：真实服务工厂；未注入真实上游时明确 503。
- `app/mock_api.py`：明确启用 Mock 的开发入口。
- `docs/optimizer_spec.md`：约束、完整成本和待评审语义。
- `docs/STATUS.md`：阶段状态、证据和下一节点。
- `src/run_store.py`：单机 SQLite 运行账本与重复请求防重，记录中断前已发起的调用。
- `src/reconcile.py`、`runs.py`：依据运行时价格快照核对逐步费用和总额，交叉检查调用、回执与最终账本。
- `verify_http.py`：自动启动本机 Mock 服务，验证 HTTP、防重、重启和账本；结束后关闭服务并清理临时数据库。
- `benchmark.py`：合成候选池性能验证，与独立全枚举核对最优费用和分配，不调用真实模型。
- `acceptance.py`：统一运行测试、HTTP、性能、预算压力和手算验收，报告默认写入 syh/logs/acceptance；任一失败返回非零。
- `stress.py`：135 组独立预算压力模拟，覆盖预测偏差、已计费失败重试和未知用量。
- `walkthrough.py`：四个手算场景与求解器核对；说明见 [算法演示](docs/ALGORITHM_WALKTHROUGH.md)。
- `docs/SOLVER_DESIGN.md`：优化模型、精确性依据、剪枝规则、复杂度和局限。
- `app/runtime_api.py`：通过本机配置加载上游集成工厂，并启用持久化防重。
- `docs/INTEGRATION_RUNBOOK.md`：真实模块交付后的启动、异常排查与验收步骤。
- `src/handoff.py`、`handoff.py`：按原交付清单读取 8 份文件，严格验收并导出优化/执行结果。
- `examples/handoffs/`：5 个不同复杂任务与 1 个 Direct 的独立 Mock 交付包。

## 上游暂未交代码时的联调

从仓库根目录执行，以下命令只依赖 Python 标准库：

```powershell
python -m syh.handoff validate syh/fixtures
python -m syh.handoff optimize syh/fixtures --mock
python -m syh.handoff run syh/fixtures --mock --output-dir syh/logs/handoff-demo
```

把 `syh/fixtures` 替换成 LY/LLC/YJR 的交付文件夹，即可检查真实交付文件，核心 JSON 字段无需变更。
`validate` 只验收，不调用模型。`optimize` 不加 `--mock` 时仍使用保守质量策略。
`run --mock` 只回放该文件夹的成功/失败响应样例，不是真实 API 调用。
真实执行需在 Python 中用 `Handoff.service(adapter=..., build_messages=..., count_input_tokens=...)`
注入 LLC 组件；该文件回放入口只接受交付包内完全相同的 RunRequest，不能冒充自由输入的 ML/DL 推理服务。
真实任意 Prompt 的系统入口仍使用 RunService 注入 LY.analyze 与 LLC.predict_tokens。
上游具体交付项见 `docs/UPSTREAM_NEXT.md`。

真实接入时构造 RunService，传入 LY.analyze、YJR.filter_candidates / is_feasible、
LLC.predict_tokens / adapter / build_messages / count_input_tokens、YJR models.json。
LLC Merge 按规范签名提供；启用时补充内部 build_merge_messages 供调用前计数。
这些内部消息/计数回调不改变 V1.0 JSON，具体导出方式待 LLC 对接。
使用 `from syh.app.api import create_app` 导出团队应用，核心入口为 `syh.src.service.RunService`。
所有导入均在 syh 命名空间下，不占用其他组员可能使用的顶层 src 或 app 包名。
无供应商 SDK 或第二套真实 Adapter。
API 密钥由 LLC 在本机环境变量或安全凭据系统配置，不粘贴聊天、不提交仓库。

## 可复核数值

原 Mock：Direct 预计 0.0041 USD；Split 预计 0.0019325 USD，默认选择 Split。
这是使用原 Catalog 及全预测矩阵计算的结果，并非复制主规范里的示意费用。
Mock Adapter 两次返回 110 输入 / 250 输出，均用模型 a，合计模拟费用 0.00111 USD。
这些数值只证明算术和链路，不能证明真实节省或答案质量。
