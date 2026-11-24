# SmartSpace 统一工作台修订说明（2026-11-23）

**适用目录：** `C:\Users\Lucinda\SmartToken_Course_Run`。本次用户上传的 `SmartToken_UI_Latest.zip` 是 UI 与部分接口子集（原包 101 个文件），不是含权重的完整仓库。**优先使用 Overlay 补丁，不要以 UI 完整 ZIP 覆盖整个 SmartToken 项目。**

## 一、主流程（四人共同出现在同一次任务里）

`index.html` 输入任务与预算 → `/api/v1/routes` 展示 LY 分类与 DAG、YJR 候选、LLC Token 预测、SYH 路线 → 同屏比较省钱、均衡、质量三种偏好 → 选一种执行 → `/api/v1/run` + `/runs/{request_id}/view` → 自动生成报告并更新任务记录。

* 用户选择将写入冻结 JSON V1.0 请求中的 `constraints.quality_priority`。执行前使用**同一 request_id 与约束**重新预览并对比，如路线发生变化则停止执行、要求用户复核。后端 `/run` 仍有权重新求解 Top-1，不能冒称前端冻结了某一物理分配。
* UI 永远展示三个**策略目标**，但若只有一个可调用模型或质量证据不足，这三种策略可能都选中同一条实际路线。页面会明确显示相同，不会虚构质量差异、模型或节省比例。
* `real.html` 已移出导航，原地址仅保留跳转兼容；真实审计信息放在对应任务的执行详情及报告中。
* `reports.html` 从用户提交任务自动形成「已分析」「已执行 / 执行异常」记录。不再默认出现固定客服演示报告。每条报告保存关联会话、任务、选择偏好、request_id、预测和可核验回执；PDF 与 MD 直接导出当前记录。
* 支持真实执行返回的文本与课程 Mock 文本。**Mock 不能作为真实回答或实际 Provider Usage；没有完整回执则 Actual Token / 成本未知。**

## 二、文件归属及变更重点

| 归属 | 文件 | 作用 |
|---|---|---|
| LLC UI | `llc/frontend/js/pages/chat-page.js`、`js/core/route-choice.js`（新增）、`js/core/formal-routes.js` | 单次任务的三偏好比较与真实选路请求 |
| LLC UI | `llc/frontend/js/core/store.js`、`js/services/smarttoken-report.js`、`js/pages/reports-page.js`、`js/pages/report-detail-page.js` | 用户任务与运行报告关联，去掉硬编码演示样例 |
| LLC UI | `llc/frontend/js/services/markdown-export.js`、`pdf-export.js` | 从当前任务记录导出，不伪造实际计费 |
| LLC UI | `llc/frontend/js/components/shell.js`、`js/pages/pipeline-page.js`、`js/pages/recommendation-page.js`、`real.html` | 移除独立 Real 审计入口，分析详情只读 |
| LLC UI | `llc/frontend/css/chat.css`、`reports.css` | 三方案并排、执行步骤与报告视图统一样式 |
| LLC API | `llc/frontend/js/services/formal-integration-service.js` | 保留上游错误详情 |
| SYH 优化器 | `syh/src/optimizer/routes.py` | 质量不可区分时仍返回三偏好分组，但明确共用费用排序 |
| 测试 | `llc/frontend/tests/`、`llc/frontend/package.json` | 新增策略与记录连续性回归 |
| 文档 | `docs/COURSE_DEMO_RUNBOOK.md`、本文 | 更新主入口与部署核验 |

没有修改 LY 或 YJR 模型权重、训练结果、八维预测协议；保留现有 IF/Reasoning 策略，不更改课程 Mock/真实执行界限。

## 三、覆盖安装（Windows）

1. 先备份项目中即将改动的文件，或者在 Git 仓库中创建工作分支，确保没有未提交的同名改动被覆盖。
2. 将 `SmartToken_UI_Unified_Overlay.zip` 解压，**按原相对路径**将内部 `llc/`、`syh/`、`docs/` 覆盖到 `C:\Users\Lucinda\SmartToken_Course_Run`。切勿放进 `...\SmartToken_Course_Run\llc\frontend\` 作为 ZIP 根目录，也不要覆盖旧的 `SmartToken_Course_Integrated`。
3. 依项目手册重启本项目的服务，确保 6007 正在提供**新的** `SmartToken_Course_Run\llc\frontend`；否则即使本地文件改好，浏览器仍会显示旧 JS。
4. 用 `http://127.0.0.1:6007/index.html` 打开，强刷 `Ctrl + Shift + R`。测试冰淇淋普通 Direct、带依赖 DAG 的 Prompt、三策略切换、至少一次执行以及报告更新。
5. 点击「运行记录与报告」，应看到本次任务产生的分析记录；发起执行后还应有执行记录。通过 `request_id` 核对预览与执行。浏览器 localStorage 仅用于本机演示，清空站点数据会丢失 UI 历史，**不是服务端持久化审计系统**。

旧的 `llc/frontend/smartspace-formal-workbench.patch` 是历史补丁文件，不要重新应用它，否则可能重新引入旧的 `real.html` 导航。

## 四、验证范围与局限

已完成：Node 现有 `npm test`、新增同一任务连续性回归、四人页面数据结构断言、网关 Stub 请求身份/鉴权测试、SYH Python 语法检查。没有重训模型，也没有凭空提供本机的 LY、LLC、YJR、SYH 四服务或大模型权重。`npm run test:browser` 需要 Node 版 Playwright，目前测试容器中未安装；尝试用 Python Playwright 访问本地网页时被自动化浏览器环境拒绝，因此**不宣称已完成真实浏览器点击验收或你电脑上的四后端端到端验证**。

如果实机三策略仍完全相同，先看 `/api/v1/routes` 的 `quality_priority_differentiated`、`callable_model_count`、`recommendations` 和 `routes`；只有上游返回了不同的真实路线，UI 才能显示不同方案。这是数据/候选约束，不应由前端伪造。
