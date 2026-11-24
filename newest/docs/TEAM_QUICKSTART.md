# SmartToken 团队启动与前端开发指南

> 适用于当前本地 Windows 课程/规划版本。此文档基于仓库已有脚本检查；全新机器的权重和 Python 依赖兼容性仍需团队复验。

## 1. 运行模式与必要环境

- Windows 10/11、PowerShell，Python 3.12，Node.js 20+；推荐 Node 24.x 与当前团队本机环境一致。
- 仓库根目录必须有 `ly/`、`yjr/`、`llc/`、`syh/`、`scripts/`。
- `start_course_mock.ps1` 默认使用 `\.venv\Scripts\python.exe`，也支持环境变量 `SMARTTOKEN_PYTHON` 指向其他解释器。
- 需要 `llc/artifacts/encoder`、`llc/artifacts/qwen-tokenizer`、`llc/artifacts/token_predictor`、LY 分类器权重和 SYH Demo Bundle。权重**不应上传 GitHub**，请向负责人获取合规分发方式及校验值。
- 本模式设置 `SMARTTOKEN_WORKFLOW_MODE=plan_only`。页面对比 Direct / Split，不会实际运行候选 LLM。

## 2. 安装步骤

```powershell
# 从自己的克隆仓库根目录运行
py -3.12 --version
node --version
py -3.12 -m venv .venv

# 先完成核心依赖，真实部署依赖已存在团队工作环境，但尚未做 clean-room 安装测试
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r llc\requirements-recommendation.txt -r ly\requirements.txt -r syh\requirements.txt "pytest>=8,<9"

# 可选：需要 YJR Streamlit 研究 UI 时再装
# .\.venv\Scripts\python.exe -m pip install -r yjr\requirements-ui.txt

.\scripts\check_environment.ps1
```

`check_environment.ps1` 只报告所需运行资产是否存在，不会自动下载全部权重。若提示缺模型，不要修改冻结 hash 使其“通过”。请依仓库的 `llc/scripts/download_encoder.py`、`download_qwen_tokenizer.py`，以及团队 LY 权重交付说明，合规获取并校验文件。

## 3. 启动四个本地服务

在仓库根目录运行：

```powershell
.\scripts\start_course_mock.ps1
```

| 服务 | 端口 | 作用 |
|---|---:|---|
| LLC Node 网页/网关 | **6007** | 唯一正式工作台入口，API 转发与报告 |
| LY | **8101** | `/health`、任务拆分与 DAG |
| SYH Demo API | **8200** | 兼容/参考接口 |
| SYH 规划服务 | **8202** | `/api/v1/routes`、`/api/v1/run` 相关规划接口 |

**使用步骤**：访问 `http://127.0.0.1:6007/`，使用 `smartspace` 和启动终端打印的 `Local access password` 登录。页面「任务工作台」提交任务；页面右上角 `中文 / EN` 切换语言；在报告中选择最终方案 / 三策略对比并导出。

**模型调用边界**：`start_course_mock.ps1` 是课程规划模式，日志 `Model execution was NOT invoked` 是正常说明，不是故障。

## 4. 停止、重启与端口被占用

```powershell
.\scripts\stop_services.ps1
```

脚本依赖启动时保存在 `syh/logs/course_mock_pids.json` 的 PID 和可执行路径身份，防止误杀未知进程。如果它无法结束所有旧服务，先检查：

```powershell
Get-NetTCPConnection -LocalPort 6007,8101,8200,8202 -State Listen -ErrorAction SilentlyContinue |
  Select-Object LocalPort,OwningProcess
```

然后使用 `Get-CimInstance Win32_Process -Filter "ProcessId=<具体PID>"` 检查对应命令行，**不要用 `taskkill /IM python.exe /F` 关闭所有 Python**。所有端口释放后再重新运行启动脚本。浏览器按 `Ctrl + Shift + R` 强制刷新。

## 5. 验证方式

```powershell
cd llc\frontend
npm test
cd ..\..
.\scripts\verify_planning_v58.ps1
```

测试通过只说明源码级契约符合预期；还需要登录本机网页人工检查策略卡、手动 Direct/Split、DAG/Token、报告链接、中英文 MD/PDF。模型答案质量不能从这组测试推断。

## 6. 前端的真正入口（不要改错目录）

| 修改目标 | 文件/位置 |
|---|---|
| 前端入口、路由初始化 | `llc/frontend/index.html`, `llc/frontend/js/app.js` |
| 顶部导航与语言开关 | `llc/frontend/js/components/shell.js`, `js/core/i18n.js` |
| 主任务工作台 | `llc/frontend/js/pages/chat-page.js` |
| 三策略与 Direct/Split 卡片 | `llc/frontend/js/core/formal-routes.js`, `js/core/route-choice.js` |
| 当前 DAG | `llc/frontend/js/core/dag.js` |
| 最终方案与对比报告 | `llc/frontend/js/services/smarttoken-report.js` |
| MD / PDF 导出 | `llc/frontend/js/services/markdown-export.js`, `pdf-export.js` |
| 视觉样式 | `llc/frontend/css/chat.css`, `layout.css`, `reports.css` |
| Node 网关（后端） | `llc/llm/server/index.js` |
| 相关测试 | `llc/frontend/tests/*.mjs` |

**切勿直接打开本地 HTML 文件当运行版**。修改需要重启或刷新旧服务时，优先先确认 6007 进程使用的工作目录和源码版本。历史 `real.html`、`demo.html` 是兼容跳转，不是额外的工作台。

## 7. 四模块接口（规划，不是模型生成）

```text
Browser 6007
  -> Node gateway -> SYH /api/v1/routes (8202)
                       -> LY TaskPlan/DAG (8101)
                       -> YJR quality and price evidence
                       -> LLC Token proxy
                       -> SYH Direct/Split × cost/balanced/quality
  <- planning routes, evidence, tokens
  -> reports and MD/PDF export (no LLM inference in plan_only)
```

原始 LY DAG、所选路线 DAG 与实际运行 DAG 是不同的概念。最终方案报告应只对应**当前实际手动选择或策略推荐的规划路线**，不得把未选备选当作“已采用”。

## 8. 常见问题

- **四个端口已占用**：大概率旧服务在运行；先打开网页确认，或用已记录 PID 的停止脚本。
- **缺 `pytest`**：仅安装到项目 `.venv`，不要在系统 Python 随意升级。
- **缺 Encoder 或 Tokenizer**：请团队负责人提供受许可约束且 hash 匹配的运行资产；不要把权重提交到 GitHub。
- **三策略同路**：质量证据不足或某条路径同时成本低、能力可行，属于可能的真实输出；不要伪造差异。使用 `examples/three_strategy_demo.py` 展示算法在合成数据下的区分能力。
- **导出语言未变化**：切换 `中文 / EN` 后重新进入最终报告并导出，核对已选路线和报告类型；保持原始任务、模型 ID 和来源数据不翻译。
