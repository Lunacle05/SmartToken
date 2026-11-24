# SmartToken main (7) 四人真实联通 + Demo 双路径交付说明

> 这是**真实代码修改**，不是仅供参考的接口草案。以本次 `SmartToken-main (7).zip` 为原始基线，
> 保留 LLC 最新独立参考预测、SYH 模拟会话和 LY/YJR/SYH 正式模块。
> 未上传大模型权重与本地 Ollama 服务，因此尚不能保证在你的本机无配置地执行真实模型。

## 一、最终模式和技术负责

| 模式 | 入口 | 实际做什么 |
|---|---|---|
| **LLC Reference Forecast** | `http://127.0.0.1:6006/recommendations.html` | LLC 新的 plan-only ML/DL 研究参考预测；不执行生成模型 |
| **SYH Demo** | 集成网页 `http://127.0.0.1:6007/index.html`，SYH API `8200` | 保留三类偏好 Top-3，模拟分任务路线，Actual 永远 `null` |
| **四人 Real** | 集成网页 `http://127.0.0.1:6007/real.html`，SYH API `8201` | LY TaskPlan → YJR Catalog → LLC Token Predictor → SYH Runner → Provider Usage |

**唯一 Real 正式路径**

1. LY `:8101/task-plan`，必须使用 `backend=best_per_dimension`、`splitter=ml`。保持八维（含 IF）、`dimensions=[]` Direct 和合法 DAG。Reasoning 0.80 校准仍需显式打开（默认 off）。
2. SYH 新 `syh/src/ly_client.py`：校验完整 `RunRequest`、本地 LY `/health` 八头/ML 状态、Bearer Key、ID、TaskPlan/DAG。LY 失败则 Real 失败，绝不静默回退 LLC 旧 Planner 或模拟器。
3. YJR 正式根目录 `yjr/src/model_catalog/catalog.py:Catalog.filter_candidates` 与 `yjr/src/optimizer/constraints.py:is_feasible`。不使用 `llc/yjr` 的内嵌副本作为真实 Catalog。IF 在历史质量分层非阻断，原始格式要求仍传给执行模型。
4. LLC `TokenPredictorV3` 为每个合法 `(subtask_id, model_id)` 提供预计输出 Token；对应 Ollama Adapter 用实际目标 tokenizer 计数输入。当前实际适配器**仅支持 `qwen3-8b`**；Ollama 部署名是 `qwen3:8b`，二者不要混淆。真实 Usage 必须源于 Adapter。
5. SYH 原 `RunService`、`assign_models`、DAG Runner、预算及 SQLite 账本保持不变；仅 Real 注入线更改。`/api/v1/routes` 仅预览，`/api/v1/run` 自动重新选 Top-1 执行；没有凭前端强制选择候选二/三。
6. SYH `/api/v1/runs/{request_id}/view` 新增只读**本次实际执行版**审计视图，包含按 `(subtask_id,model_id)` 对齐的预计/实际 Token、依赖、model_id、Usage 来源与实际费用。不把另一轮预览的预测充当本次执行预测，不公开完整 SQLite 日志。
7. LLC `real.html` 可预览、执行和下载真实执行记录，`index.html` 保留原 SYH Demo，`recommendations.html` 保留新 LLC 独立预测。三页可互相跳转，LLC 默认 `start-web.sh` plan-only **未改变**。

## 二、准备环境（从仓库根目录操作）

Python 按各模块 `requirements` 安装；Node >=20。模型权重需按你们已有本地路径解压/拉取 Git LFS。

```bash
cd SmartToken-main
# 以下是占位说明，**不要将真实密钥上传 GitHub**
export SMARTTOKEN_API_KEY='LOCAL_RANDOM_KEY'
export SMARTTOKEN_LY_API_KEY="$SMARTTOKEN_API_KEY"
export SMARTSPACE_ACCESS_PASSWORD='LOCAL_ONLY_WEB_PASSWORD'

# LLC Encoder 与真实 Qwen tokenizer
export SMARTTOKEN_ENCODER_PATH='/absolute/path/to/LLC/compatible/encoder'
export SMARTTOKEN_QWEN_TOKENIZER='/absolute/path/to/verified/qwen3-tokenizer'
export SMARTTOKEN_OLLAMA_URL='http://127.0.0.1:11434'
export LLM_MODEL='qwen3:8b'

# 只有本地 Qwen，无已验证历史质量证据；显式允许“质量未知”才能对有标签任务运行。
# 开启后 UI 必须如实显示未知，**不等于质量达标**。
export SMARTTOKEN_INTEGRATION_ALLOW_UNKNOWN_QUALITY=1
```

启动五个独立终端（同一环境变量）：

```bash
# 终端 1：LY 八头 ML + Data B Splitter
bash scripts/start-ly-eight-head.sh

# 终端 2：SYH 原 Top-3 Demo
bash scripts/start-syh-demo.sh

# 终端 3：SYH Real（独立于 Demo）
bash scripts/start-syh-real.sh

# 终端 4：完整集成 Node 网页
bash llc/scripts/start-integrated-web.sh

# 终端 5：可选，LLC 新的独立参考预测（维持原版 plan-only）
cd llc
python scripts/run.py api
# 另一个终端 cd llc && python scripts/run.py web
```

健康与接口检查：

```bash
curl -s http://127.0.0.1:8101/health
# 必须看到 backend=best_per_dimension、splitter=ml、
# splitter_model_loaded=true、dimension_head_mapping 八个来源。
curl -s -u "smartspace:$SMARTSPACE_ACCESS_PASSWORD" http://127.0.0.1:6007/api/integration/status
# 预期 mode=integrated、real_configured=true、demo_configured=true

# 不依赖超大权重和 Provider，真实 Node HTTP + FastAPI mock 的隔离连通测试
python scripts/smoke-integrated-gateway.py

python -m pytest -q syh/tests/test_four_team_integrated.py syh/tests/test_ly_client_http.py
cd llc/frontend && npm test
```

### 重要的实际能力边界

- **完整真实多模型比较尚未完成**：当前只有本地 `qwen3-8b` 一款实际可调用模型。YJR 的 LMSpeed 理论七模型和 LLC 的离线参考五模型不可直接冒充 callable=true。当前可以验证四人接口，但不能声称真实调用了五个候选模型。
- **本地 Qwen API 单价=0 USD** 仅代表没有第三方按 Token 计费，**没有**包含本地 GPU、电费、机器租赁与维护。因为单模型且同价，SYH 常选择 Direct；LY 即使生成 Split DAG，也不保证优化器最终一定选 Split。带非零单价的 Mock 联调已证明 DAG Runner 能正确执行拆分并传递上游输出，但不是实际模型成本实验。
- **Reasoning F1 和八头选择**均沿用既有研究证据；未重训、未修改 Label Gold、未增加新样本。
- **真实附件**尚无 V1.0 上传协议；LLC 新 Reference Forecast 支持附件解析，Real 则只允许完整纯文本 Prompt。不能在 Real 偷偷丢弃附件。
- `SMARTTOKEN_INTEGRATION_ALLOW_UNKNOWN_QUALITY=1` 是明确实验开关，不提供质量保证。开启时只能“成本/可行性排序”，不宣称满足 Quality First 的历史质量阈值。
- 本地 LY、SYH Real 和 Demo 端口绑定 `127.0.0.1`；Node 仅使用本地密码，不等于公网多租户安全部署。
- LY 完整 Encoder、LLC Encoder、Qwen tokenizer、Ollama `qwen3:8b` 运行、GPU 环境与真实 Provider Usage 需要在你们电脑最终验收。
- **原始 main(7) 现存的 13 项 Python 测试失败没有被偷改**：11 项是 YJR LMSpeed 质量快照来源哈希不一致；2 项是 LY Encoder 原始哈希/LFS 与 v0.5.1 rare3 标注源快照。这里不直接修改哈希掩盖证据。
- LLC 的内嵌 `llc/syh`、`llc/yjr` 只服务独立 Reference Forecast，未强行替换其内部质量约束逻辑；与官方团队 Real 的 IF 非阻断质量规则可能不同，展示必须明确两套口径。
- 删除了最新 ZIP 中已验证的 `syh/src/src` 和 `syh/src/tests` 两组共 46 个重复文件，**保留**根目录 SYH 正式 `src/` 与 `tests/`。

## 三、按负责人交接的修改文件

| 负责人 | 具体路径 | 责任 |
|---|---|---|
| **LY** | `ly/scripts/serve.py`（**不改现有**） | 启动 `best_per_dimension + Data B ML`、提供 `/health`、`/task-plan`，确认本地 encoder |
| **SYH + LY** | `syh/src/ly_client.py`（新增）；`syh/team_integration.py`（修改） | 完整 RunRequest、健康状态校验、LY HTTP TaskPlan、失败阻断，不再调用 LLC旧 Planner |
| **YJR + SYH** | `yjr/src/model_catalog/catalog.py`（复用不改）；`yjr/src/optimizer/constraints.py`（复用不改） | 单一正式 CandidateMatrix；核对 callable、工具/模态、质量未知状态 |
| **LLC + SYH** | `syh/team_integration.py`（修改） | `qwen3-8b` 模型 ID、真实 tokenizer、Token Predictor 估计和 Adapter Provider Usage |
| **SYH** | `syh/src/service.py`（修改）、`syh/src/execution_view.py`（新增）、`syh/app/api.py`（修改） | 保存本次执行矩阵与生成审计视图；保护 Runner 和幂等账本 |
| **LLC** | `llc/llm/server/index.js`（修改）、`llc/frontend/real.html`（新增）、`llc/frontend/js/pages/real-page.js`（新增） | Real HTTP 转发与展示 |
| **LLC** | `llc/frontend/js/pages/chat-page.js`、`recommendation-page.js`（轻量修改） | 增加 Real 页面导航，保留最新独立 LLC 与 SYH Demo |
| **全组** | `scripts/start-*.sh`、`llc/scripts/start-integrated-web.sh`、`scripts/smoke-integrated-gateway.py` | 四人稳定启动与 HTTP Mock 联通测试 |
| **SYH** | 删除 `syh/src/src`、`syh/src/tests` | 清理经原始 ZIP 哈希确认的两个重复目录 |
| **测试** | `syh/tests/test_four_team_integrated.py`、`syh/tests/test_ly_client_http.py` | Direct、DAG、HTTP fail-closed、IF、Usage、幂等 |

### 需要小心的两个坑

1. 运行 Real 必须**从仓库根目录**启动，否则 `llc/syh` 的内嵌包可能遮蔽正式根目录 `syh`。
2. SYH Real 的 `/run` 会重新选择最优路线，因此 UI 预览不能代替本次真正执行的预测；只有 `/runs/{id}/view` 才可用于本次执行预计/实际数据对照。

## 四、测试范围与未能做出的保证

- **Mock 完整链路**：LY 规范 TaskPlan（测试类）、YJR 真 Catalog、LLC Predictor/Adapter 测试双桩、SYH 真优化器/DAG/账本，9+ 项专项测试通过；增添的拆分 DAG 强制样例验证按 T1→T2 注入上游输出（假的 Provider 响应）。
- **HTTP 本地网关**：真实 Node 网关 + 真实 FastAPI SYH，但 `--mock` 替代 Planner/Adapter；验证 Demo、Routes、Run、RunView 四类接口互不冲突。
- **原仓四模块完整回归**：当前曾运行 313 passed、13 failed、4 skipped，失败列表与 main(7) 原版逐项一致；新增 DAG 测试再运行后以最终 QA 为准。
- **无法在本环境验证**：完整 encoder 加载、实际 Ollama Provider 调用、真实多模型 Token 与完整生产费用、用户电脑端口/依赖/权限条件。不能声称 100% 已完成真实 E2E。

## 五、组员 Git 交付方式

建议各人各自评审本模块，**只在最新 main(7) 的 Git 分支应用增量补丁**；不要用旧 V3 覆盖新 LLC。完整包用于演示参考。任何本地 `.env`、API Key、下载的私有权重、运行 SQLite 日志不要提交。课前至少跑一次真实冰淇淋 Direct 和 `GET /runs/{id}/view`，另外核对 ML `splitter=ml`、八头来源。

