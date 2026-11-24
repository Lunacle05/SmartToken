# SmartSpace V5：统一任务流、显式 DAG 兜底、自动运行记录

> 发布基线：上一轮交付的 `SmartToken_UI_Unified_V4_DAG_FULL.zip`。此交付是 **UI 与部分 SYH/LLC 接口代码**，不是四人全仓库，不包含 LY/YJR 的全部源码和大模型权重。

## 1. 改动目标与已经实装的行为

- **一个入口**：正式部署侧边栏只显示「任务工作台」和「运行记录与报告」。`real.html`、`pipeline.html` 和 `recommendations.html` 的正式部署链接由 Node 服务 302 重定向回 `index.html`，不再作为并列的正式产品工作台。`SMARTTOKEN_PLAN_ONLY=1` 时保留独立的 LLC 预测工具，避免破坏课程中 LLC 的独立实验证据。
- **ML-first + 狭窄规则兜底**：在 `syh/team_integration.py` 中，**先调用 LY** (`ly_client.analyze`)；如果 LY 输出 Direct，而输入明确满足“先 A，再分别 B、C，最后 D”或“先 A，然后 B，最后 C”，则在不超过 `max_subtasks` 且用户允许拆分时产生 3–4 个合法子任务。对该兜底来源返回 `planning_diagnostics.rule_fallback_applied=true`；不会把规则产出的空维度标成八头 ML 预测。
- **用户示例的依赖**：对于“先整理订单数据，再分别计算各类商品的增长率、分析用户反馈，最后综合这些结果生成报告。”，兜底形状为 `T1 → (T2,T3) → T4`，依赖分别为 `[]`、`[T1]`、`[T1]`、`[T2,T3]`，下游通过已有的 YJR 候选检查、LLC Token Predictor 和 SYH 执行路径使用此任务计划。
- **避免“可拆却一律选 Direct”**：在无法得到可比较质量分数、且显式结构已验证的条件下，**均衡／质量偏好优先选择可行的 Split**；省钱偏好继续按真实预计总费用选优，可能选择 Direct。预览 `rank_routes()` 与执行 `choose_execution_plan()` 使用相同的选路键。没有足够质量证据时，不声称 Split 实测质量更高。
- **真实记录而不是固定样例**：发送任务立即写入 `analysis_preview` 记录，预览成功/失败/取消更新同一 ID；点击执行建立 `smarttoken_run` 记录，完成或失败后更新。Node 提供经已有 Basic Auth 保护的 `GET /api/task-records` 和 `PUT /api/task-records`，默认保存在 `llc/frontend/.smartspace-data/task-records.json`；报告页通过同步、focus 和每 3 秒轮询刷新，重新打开能恢复记录。
- **去冗余 UI**：删掉工作台重复的小字说明与复制控件，三策略并排显示，选中策略展示一个 DAG、子任务分配和 Token；报告详情以任务、DAG、策略与执行证据为主，不再展示静态客户服务报告作默认内容。报告导出保留 MD / PDF。

## 2. 注意真实与预测界限

- `input_tokens_est`、`output_tokens_est` 是 LLC 的预测；`actual_input_tokens`、`actual_output_tokens` 仅在后端执行日志拥有可信来源时才可标为 Actual。
- **课程 Mock 无法当作真实回答**。课程模式中若只有一个 Qwen 可执行模型，T1..T4 可能都分配给它；这不代表四个不同后端模型都已能调用。
- 浏览器上传的报告 JSON 是**界面任务快照**，并非经 Provider 核验的财务/计费审计记录。正式执行仍以 `/api/v1/runs/{request_id}/view` 为准。此本地 JSON 记录方案仅适用于课程演示 / 单用户，不具备多用户隔离、数据库事务与跨主机同步。
- 普通闲聊、“我想吃三种口味的冰淇淋”等任务 **仍应走 Direct**。本版没有将所有含“再／最后”的自然语言都强制拆分。
- 本包只含上次上传的 UI 代码切片，无法在这里加载本机的 LY 八头 Encoder、LLC 完整 Predictor 和 YJR 模型目录；**没有做四服务真实权重 Provider E2E 验收，也没有取得本机 6007 页面浏览器截图**。

## 3. 部署（Windows PowerShell）

1. **先备份当前工程和已有数据**：`C:\Users\Lucinda\SmartToken_Course_Run`，特别是 `llc\frontend\.smartspace-data`（如果已经有本次新格式的记录）。
2. 如果本地**已经安装 V4**：将 `SmartToken_V5_Unified_Workflow_PATCH_FROM_V4.zip` 解压到 `C:\Users\Lucinda\SmartToken_Course_Run` 项目根目录，按相同相对路径覆盖。
3. 如果本地仍是最初上传的 UI：使用 `SmartToken_UI_V5_COMPLETE.zip`，同样**只合并入项目根目录**。绝不要用这个 400 KB 级别的 UI ZIP 替换掉完整 SmartToken 全仓库。
4. 在正确根目录运行项目原有的停服脚本和启动脚本：

   ```powershell
   cd "$env:USERPROFILE\SmartToken_Course_Run"
   .\scripts\stop_services.ps1
   .\scripts\start_course_mock.ps1
   ```

   启动前检查端口未被旧 `SmartToken_Course_Integrated` 实例占用。不要盲目结束所有 Node/Python 进程。
5. 使用本次启动提供的密码，在浏览器打开 `http://127.0.0.1:6007/index.html` 并按 `Ctrl+Shift+R`；浏览器“查看源代码”中检索 `smartspace-build`，应该包含 `unified-v5`。如果没有，**说明 6007 仍提供旧文件**，应先检查旧进程 / 静态目录，不要再次修改 UI。
6. 以 **均衡优先、允许拆分、最多 4 子任务** 发送：

   `先整理订单数据，再分别计算各类商品的增长率、分析用户反馈，最后综合这些结果生成报告。`

   检查 DAG 的四个节点及 4 条依赖边、每步模型与预测 Token。随后点击“开始执行”，打开“运行记录与报告”确认先有分析记录，再有独立执行记录，状态随执行更新。用无痕/新窗口打开同一站点测试从服务端恢复记录（需同一访问密码）。
7. 如果结果仍是 Direct，先看服务端的 `planning_diagnostics` 和前端 `task_plan`；确认用户选择“允许拆分”、最大 4、输入未改写、8101/8200/6007 等服务端启动的是新代码。**不要仅凭页面样式判断 SYH 已加载新 Python 实例。**

## 4. 文件归属及测试入口

| 模块 | 主要文件及作用 |
|---|---|
| SYH | `syh/src/planning_policy.py`（显式结构兜底）；`syh/team_integration.py`（LY-first 组合）；`syh/src/optimizer/selection_policy.py`、`plan_selector.py`、`routes.py`（预览/执行同规则）；`syh/src/service.py`（计划与诊断进审计） |
| LLC Node | `llc/llm/server/task-record-journal.js`、`llc/llm/server/index.js`（有验证的本地记录 API） |
| LLC Frontend | `llc/frontend/js/pages/chat-page.js`、`reports-page.js`、`report-detail-page.js`、`js/core/store.js`、`js/core/formal-routes.js`、`js/components/shell.js`、`js/app.js`、CSS 与 HTML（主界面、历史与简化） |
| 联调测试 | `syh/tests/test_explicit_ml_fallback.py`、`llc/frontend/tests/task-journal.mjs`、更新现有 `smartspace-workbench.mjs`、`dag-subtask-display.mjs` |

已执行：

```bash
# 从项目根目录（含全仓中 syh）
python -m unittest -v syh.tests.test_explicit_ml_fallback syh.tests.test_ui_taskplan_projection
# 从 llc/frontend
npm test
```

通过：Python 6 个专项用例；Node 完整 `npm test`（含真实 Node HTTP 记录 API、重开读取、错误/旧状态保护、三策略选择、DAG、Mock vs Actual 分离）。这是**接口/逻辑回归**，不是本机四服务真实模型、浏览器截图的端到端验收。

## 5. GitHub 与回滚

- 提交本包的**变更源码和测试**，不要提交 `.smartspace-data`、`.env`、API 密钥、私有 Prompt、模型大权重或本地实际运行记录。
- 只需要 **V4 → V5 补丁** 或 **V5 累计 UI 源码** 二选一；不要重复覆盖。
- 升级失败可用备份还原到 V4，同时保留 `.smartspace-data` 作为本地演示记录副本。
- 全部变化及 SHA256 收录在 ZIP 根目录 `SMARTSPACE_V5_MANIFEST.json`。旧 V4 文档只作为历史记录。
