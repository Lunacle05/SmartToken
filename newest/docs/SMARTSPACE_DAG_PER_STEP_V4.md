# SmartSpace V4：真实 DAG、逐子任务模型/Token 与统一工作台

更新日期：2026-11-23  
适用基线：上一版 `SmartToken_UI_Unified_Latest.zip`（统一任务工作台）  
实施方式：只覆盖 `SmartToken_Course_Run` 相同相对路径；不改训练模型、权重、原始数据、四人 V1.0 合约，也不改服务端口。

## 1. 为什么之前看不到 DAG 和每步模型/Token？

旧的 DAG UI 只是按顺序/层级展示任务，没有逐条画 `depends_on` 有向边；在并行/汇合任务中，无法区分真实依赖与排版位置。用户看见 `T1、T2、T3`，却看不见 `T1 → (T2, T3) → T4`。

旧的 SYH 优化器返回的路径对象已经有 `steps`：每步包含 `subtask_id`、`model_id`、`input_tokens_est`、`output_tokens_est` 和 `depends_on`。但旧 UI 将逐任务明细主要放在二级折叠里，只露出总费用和模型集合，难以比较三种偏好。

更重要的是：**LY 负责产生 TaskPlan 逻辑图，SYH/YJR/LLC 负责给具体执行路径分配模型与 Token 估算；这两个图不一定相同**。LY 可能拆成四步，而优化器最终决定 Direct。不能为了展示四步模型而把 Direct 强行说成已经采用 Split。

## 2. 修改后的一个任务完整流程

```text
SmartSpace / index.html
  │
  ├─ 用户输入完整 Prompt + 预算 + 输出上限
  │
  ├─ LY 原始 TaskPlan：显示 DIRECT 或真实 depends_on DAG（模型尚待分配）
  │           T1 ──► T2 ─┐
  │             └──► T3 ─┴──► T4
  │
  ├─ YJR + LLC + SYH：生成真正可行的分配方案
  │     ├─ 省钱优先（每个子任务的模型、预测输入/输出、依赖）
  │     ├─ 均衡优先（同上）
  │     └─ 质量优先（同上）
  │
  ├─ 选择偏好 → 同页展示该偏好的执行 DAG + 完整任务表
  │
  ├─ 正式 /run → 展示实际执行任务、模型、状态、预测和可核验 Actual
  │                 └─ 全部重试和规划/合并开销不会丢失
  │
  └─ 自动保存与同一次会话/request_id 关联的报告
       └─ LY DAG + 所选分配 DAG + 执行 DAG + 每步 Token 记录
```

**关于三方案**：三个卡片始终存在，它们是三种不同优化偏好；只有真实返回不同 `plan_type + step/model assignment` 时才代表不同物理路线。当前后端只有一个可执行模型或质量证据不足时，三种偏好可能选出同一条路线；新版 UI 明确标识，不捏造质量分数或模型。

## 3. DAG 显示规则与 Token 数据口径

| 场景 | 正确展示 | 不允许做的事 |
|---|---|---|
| LY 返回 `DIRECT` | 单节点，无任务间依赖边；`dimensions` 可为空 | 为了画图强行拆成三条 |
| LY 返回 `SPLIT` | 严格按照 `depends_on` 绘制箭头，明确上下文引用 | 按列表顺序画不存在的 T1→T2 |
| LY 返回 Split，SYH 选择 Direct | 原始 LY 拆分图与最终 Direct 分配图分别显示 | 用候选 DAG 冒充已执行步骤 |
| SYH 返回不同可行路线 | 三偏好与不同物理路线的逐任务 `model_id`、Token 预测可对比 | 固定写入特定模型名称或假数值 |
| 同一物理路线被多个偏好选中 | 在各策略卡片显示实际同一分配并标注重复 | 伪造三组差异来充数 |
| 真正 `provider` 用量回执 | `actual_input_tokens`、`actual_output_tokens` 和 `usage_source` 配合展示 | 将预测值写为实际用量 |
| `course_mock` / 缺回执 | Actual 显示未知；可独立显示预测 | 冒充真实执行或者真实成本 |
| DAG 环 / 缺少引用节点 | 明确报错，不画虚假边 | 悄悄自动修改依赖 |

说明：LY 原始 TaskPlan 不自带已分配模型。**模型与 Token 是所选 `route.steps` 的属性**，对应关系由 `subtask_id` 建立。运行时只允许来自真实服务响应的值。

## 4. 实际修改的文件和对应负责模块

| 路径 | 模块 | 变更内容 |
|---|---|---|
| `llc/frontend/js/core/dag.js` | LLC（界面集成）/ LY（数据解释） | 全新真实依赖有向图、循环/缺依赖校验、逐步模型 Token 表与只读文字视图 |
| `llc/frontend/js/core/route-choice.js` | LLC / SYH | 重试时按子任务最终模型对照预览，不把重复尝试误判为路线不一致；完整尝试依然保留 |
| `llc/frontend/js/core/formal-routes.js` | LLC / SYH / YJR | 原始 LY TaskPlan + 三偏好卡片逐步明细 + 所选路径完整 DAG/表格 + 全部可行物理分配的展开明细 |
| `llc/frontend/js/pages/chat-page.js` | LLC / SYH | 执行回执页面内联真实 DAG、每任务模型/预测/Actual、尝试与额外开销；没有单独审计页 |
| `llc/frontend/js/pages/pipeline-page.js` | LLC | 只读分析沿用同一任务数据；报告按钮直接打开已保存报告，不再重复造报告 |
| `llc/frontend/js/pages/report-detail-page.js` | LLC | 报告展示 LY 源图、选定策略图及执行任务图，附逐任务 Token/依赖信息 |
| `llc/frontend/js/services/smarttoken-report.js` | LLC | 报告包含 TaskPlan 原始快照、路线具体分配、每步尝试、真实回执来源与 DAG 文本 |
| `llc/frontend/js/components/shell.js` | LLC | 导航移除「SYH Demo 情景模拟」，保留统一工作台、记录及可选研究入口 |
| `llc/frontend/js/app.js` | LLC | 不再注册独立的 Demo 页 |
| `llc/frontend/demo.html` | LLC | 历史书签跳转统一首页，不删除旧数据 |
| `llc/frontend/css/chat.css` | LLC | DAG SVG、逐步模型/Token 卡片与表格、窄屏滚动样式 |
| `syh/src/optimizer/routes.py` | SYH | 在返回 `routing_view_version: 1.0` 的**前端视图**中增加只读 `task_plan` 快照，原始 V1.0 TaskPlan、SYH 优化器及 `/run` 合约不变 |
| `llc/frontend/package.json` | LLC | 接入专项 DAG/Token 前端回归测试 |
| `llc/frontend/tests/smartspace-workbench.mjs` | LLC | 更新“SYH Demo 入口应删除”的回归断言 |
| `llc/frontend/tests/dag-subtask-display.mjs` | LLC | 新增真实边、分支汇合、单节点、XSS 文本转义、模型 Token、报告、重试测试 |
| `syh/tests/test_ui_taskplan_projection.py` | SYH | 新增原始 DAG 保留、无可行路线时仍可显示 LY 分析的专项测试 |
| `docs/COURSE_DEMO_RUNBOOK.md` | 全组 | 更新入口、页面职责、DAG/Token 查看与使用说明 |
| `docs/SMARTSPACE_DAG_PER_STEP_V4.md` | 全组 | 本文件，便于 GitHub 分工审核与交付说明 |

补充：`llc/frontend/js/pages/demo-page.js` 的历史实现仍保留作为旧研究代码，**不再是可导航的工作页面**。保留它不会影响正式流程。SYH 真正算法与 Mock/Real 后端服务没有被删除。

## 5. 运行与验证

### 5.1 放到正确的 Windows 工作区

先备份 `C:\Users\Lucinda\SmartToken_Course_Run`，将 **V4 delta patch** 的内容按原相对路径解压到该根目录，不要解压到 `llc/frontend` 子目录；不要使用旧 `SmartToken_Course_Integrated` 工作区，也不要用 UI-only ZIP 替换整个仓库。补丁不包含 `.venv`、正式模型权重、训练数据或 Git 历史。

启动命令仍为：

```powershell
cd "$env:USERPROFILE\SmartToken_Course_Run"
.\scripts\stop_services.ps1
.\scripts\start_course_mock.ps1
```

只在检查相关端口和启动日志后重新启动；不要关闭不属于 SmartToken 的其他进程。用当前脚本输出的密码打开 `http://127.0.0.1:6007/index.html`，`Ctrl+Shift+R` 刷新并**新建会话**。如果刷新后仍是旧 UI，应核对 6007 的服务脚本路径，而不是只清浏览器缓存。

### 5.2 用一条包含依赖的 Prompt 验收

```text
先整理订单数据，再分别计算各类商品的增长率、分析用户反馈，最后综合这些结果生成一份报告。
```

请检查：① 若 LY 实际产生四节点 Split，则图中必须能看到分叉与汇合箭头；② 三偏好卡片分别列明 T1–T4 的模型和预测 Token；③ 切换偏好时，选中 DAG/表格也同步变化；④ 若 SYH 优化为 Direct，界面说明 LY 分析图与最后分配图的区别；⑤ 执行后报告仍显示同一任务的模型、Token、依赖和模式。

再试一个 Direct：`我想吃三种口味的冰淇淋，给我建议`。单节点无依赖箭头是正确结果。

可参考接口响应中的 `task_plan.subtasks[].depends_on`，以及 `routes[].steps[].{subtask_id,model_id,input_tokens_est,output_tokens_est,depends_on}`；如后端确实未返回这些字段，UI 将显示「待分配 / 未知」或数据缺失，不会制造模型结果。

## 6. 测试范围和没有验证的事项

在该补丁制作环境中：

- `cd llc/frontend && npm test`：通过（含 DAG 专项、端到端接口模拟、上次统一工作台测试）。
- `PYTHONPATH=. python -m unittest -v syh.tests.test_ui_taskplan_projection`：2 项通过。
- `python -m compileall -q syh/src`：通过。
- `node --check`（修改过的 JavaScript 模块）：通过。
- Playwright `page.set_content` 离线 UI 排版：四节点/四条真实 DAG 边、三个策略卡片、逐任务明细显示正常；截图 **使用测试数据**。

**尚未验证**：在用户本机启动四个真实服务后，从实际 LY 权重推理一路执行到 Qwen Provider 的完整实时集成；当前自动化浏览器无法直接打开本地 `127.0.0.1` 应用页面。不要将静态布局截图或 Mock 断言称为真实完整 Model/Provider 验收。

## 7. 交付范围与兼容性

- 只改 UI 展示和 SYH 返回的附加只读 TaskPlan 投影，不修改八维 Head 选优、IF 非硬约束、Reasoning 阈值策略、Data B ML 拆分器或 YJR 质量证据。
- `routing_view_version` 仍为 `1.0`；附加字段为可选只读数据，不改变传入四人模型协议，也不强制前端消费该字段。
- 报告当前保存在浏览器 `localStorage`；清除站点数据或换浏览器后记录可能丢失，当前不是后端持久化审计数据库。
- 只覆盖文件不代表启动进程已经加载新版；请核实从正确工作区重启。
- GitHub 建议采用独立 PR，让 LLC、SYH 审核归属代码，并确保 `.env`、密钥、权重及本地运行日志没有进入提交。
