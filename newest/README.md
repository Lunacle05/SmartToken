# SmartToken

**Quality First. Token Smart.**  一个面向复杂任务的**模型规划与 Token/费用预估**研究工作台。

> 当前团队入口：**统一工作台 / Planning Only（课程 Mock）**。系统可以为任务生成 Direct / Split 规划、三种策略比较、逐步模型与 Token 预估，并导出报告。**预览不是实际模型执行，也不保证答案质量。** 本项目不是生产级公网服务。

## 1. 项目由谁负责？

| 模块 | 职责 | 目录 |
|---|---|---|
| **LY** | 任务分类、Direct / Split 候选拆分、原始 DAG | [`ly/`](ly/) |
| **YJR** | 模型能力目录、证据来源、价格与质量覆盖 | [`yjr/`](yjr/) |
| **LLC** | Token 预测、统一前端与本地 Web 网关 | [`llc/`](llc/) |
| **SYH** | 预算与能力约束、三策略优化、选路与报告数据 | [`syh/`](syh/) |

**主要入口**：`llc/frontend/index.html`，由 `llc/llm/server/index.js` 在 `http://127.0.0.1:6007/` 提供。不要直接双击 HTML 文件，也不要把旧 `real.html` / `demo.html` 当作主入口。

## 2. 快速开始（Windows PowerShell）

**环境**：Python **3.12**、Node.js **20+**、PowerShell；需要对应的 LY 分类器、LLC Encoder/Tokenizer/Token Predictor 等**本地运行资产**。权重、密钥、日志不放在 GitHub。

在仓库根目录执行：

```powershell
# 首次创建 Python 环境（如果团队已提供可工作的 .venv，可跳过）
py -3.12 -m venv .venv

# 首次装依赖（本次 README 更新尚未在全新 Windows 机器上验证依赖解析）
.\.venv\Scripts\python.exe -m pip install -r llc\requirements-recommendation.txt -r ly\requirements.txt -r syh\requirements.txt "pytest>=8,<9"

# 查看本机缺少哪些运行资产
.\scripts\check_environment.ps1

# 由团队负责人提供/恢复必要的私有权重与运行资产后启动
.\scripts\start_course_mock.ps1
```

浏览器访问 **http://127.0.0.1:6007/**，账号为 `smartspace`，密码在启动终端输出的 `Local access password` 中。默认监听 `127.0.0.1`，不建议直接暴露到公网。

完成演示后关闭服务：

```powershell
.\scripts\stop_services.ps1
```

> 如果启动提示 `ports are already in use`：可能是旧服务还在运行。先确认是否已经能访问网页；需要重启时用 `stop_services.ps1` 停止**已记录的**服务。若仍占用，先识别 PID/命令行，**不要直接终止所有 python.exe/node.exe**。

完整安装说明、端口表、缺权重处理和前端修改指南见 **[docs/TEAM_QUICKSTART.md](docs/TEAM_QUICKSTART.md)**。

## 3. 新成员如何使用？

1. 在「任务工作台」输入任务及预算，发起**规划**；
2. 查看 **省钱优先 / 均衡推荐 / 质量优先**。不同目标可能选出同一路线，不能伪造三套结果；
3. 在 **Direct / Split 方案对比** 中按需要手动预览某一结构；
4. 查看当前路线的 DAG、各步骤模型、预测 Token 和费用、Top 3 候选；
5. 打开「最终方案报告」或「三策略对比报告」，根据中文/English 设置导出 MD/PDF。

**数据边界**：Token 是 LLC 的代理预测，费用来自 YJR 历史价格配置；缺少同尺度质量证据时，策略可能共用一条路线。`[COURSE_MOCK]` 不是真实模型回答，没有可信 Provider 回执就不能称为实际 Token/费用。

## 4. 三策略演示（保证可复现但不伪造数据）

**网页真实任务 Prompt**：[订单与反馈](examples/business_analysis_prompt_zh.txt)；[编程/数学/推理/指令遵循](examples/benchmark_friendly_prompt_zh.txt)。这些有助于展示不同任务维度，**但都不保证三种策略一定不同**。

如需给评审/同学演示“三种策略真的能选出三种结果”，请运行**离线合成测试**：

```powershell
.\.venv\Scripts\python.exe examples\three_strategy_demo.py
```

它直接调用真实 SYH 规划器，在**虚构的模型价格和同一尺度的合成质量分数**下验证：

- 省钱：`synthetic-economy`
- 均衡：`synthetic-middle`
- 质量：`synthetic-premium`

同时展示一个 **质量优先选 Split 专家模型** 的例子。所有值明确标为 `SYNTHETIC_TEST_ONLY`，不会修改 YJR 官方数据、调用模型 API 或冒充真实评测。详见 **[docs/DEMO_THREE_STRATEGIES.md](docs/DEMO_THREE_STRATEGIES.md)**。

## 5. 验证 / 开发

```powershell
cd llc\frontend
npm test
cd ..\..
.\scripts\verify_planning_v58.ps1
```

第二项是 YJR/SYH/LLC 源码回归检查，**不是** Windows 真实服务端到端证明，也不会调用模型生成答案。

前端目录：`llc/frontend/js/pages/`（页面）、`js/core/`（路由/DAG/i18n）、`js/services/`（API/报告）、`css/`（样式）。修改后请同步对应 `tests/*.mjs`，不要仅为通过断言删除核心验证。

## 6. GitHub 协作及安全

首次发布前**优先创建私有仓库**，检查数据、模型来源许可证及成员身份信息；**不要上传 `.env`、密钥、SQLite、用户记录、私有数据、权重或曾经在终端出现过的 API Key**。

- [架构与职责](docs/ARCHITECTURE.md)
- [团队安装和前端开发](docs/TEAM_QUICKSTART.md)
- [项目当前状态](docs/PROJECT_STATUS.md)
- [三策略演示与限制](docs/DEMO_THREE_STRATEGIES.md)
- [GitHub 发布审查清单](docs/GITHUB_RELEASE_CHECKLIST.md)
- [贡献约定](CONTRIBUTING.md)

此仓库暂未自动附加开源许可证。**请由项目负责人决定是否开源及采用何种许可证**；GitHub 公开不代表第三方数据和模型权重可以再分发。
