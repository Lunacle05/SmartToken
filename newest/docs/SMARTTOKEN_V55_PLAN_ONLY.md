# SmartToken V5.5 — 任务规划与模型分配（不执行子任务）

## 交付定位

本版本**只生成规划**：用户 Prompt → LY 八头分类、Data B ML/规则安全兜底、DAG → 对每个子任务再次进行 LY 维度分类 → YJR 候选能力/质量筛选 → LLC 单一参考模型 Token 基准预测 → SYH 预算内的三种方案 → 规划报告。**不调用任何 Claude、DeepSeek、百炼 Qwen 等候选 Provider API，也不生成子任务答案**。

本版本直接以 `SmartToken_Real_MultiModel_Integration.zip` 的代码为基础修改，并非完整四人仓库或模型资产包。原始执行服务仍保留在代码中，但默认的课程启动模式改为 `plan_only`，在此模式下 `/api/v1/run` 返回 HTTP 409 `PLANNING_ONLY_NO_EXECUTION`。不要通过更改页面文案把该规划结果称为真实执行。

## YJR：规划候选筛选

- `yjr/src/model_catalog/planning_catalog.py` 新增：规划筛选与执行是否可调用分离；严格检查文本/多模态输入、Agents 工具要求、上下文窗口及已核验历史质量门槛。
- 三种质量状态：`qualified`（所需硬质量维度都有同口径、经校验分数且达标）、`provisional`（维度质量缺失/不完整）、`excluded`（明确能力不符、上下文不足或已核验的分数低于阈值）。无相关硬维度时为 `unscored`。
- `instruction_following` 在冻结八维协议中保留，但现有路由策略中为非阻断维度；不代表忽略用户文字格式约束。
- `yjr/src/model_catalog/real_catalog.py`：修复历史质量快照仅因 LF/CRLF 换行转换造成的哈希不一致。只有把 LF 精确恢复成 CRLF 后 SHA256 **完全等于已有冻结哈希**才算通过；任何改变分数/文本的数据仍会被拒绝。不修改质量数值、不修改冻结哈希。
- `syh/src/reference_model_pool.py`：同样的严格重建校验，保证 SYH 导入 YJR 时的校验结果一致。

## SYH：真实规划（非执行）

- `syh/src/planning_allocator.py` 新增：读取 LY 的 Direct 与 Split 计划和 YJR 七模型目录，在同一批模型中按能力与质量证据筛选，计算每个子任务与 DAG 上游传递上下文的历史单价费用，并在 `budget_usd` 内选择省钱/均衡/质量三种配置。
- 对缺失质量的模型，不冒充达标；只允许进入标记为 **待核验** 的规划，不能作为有质量保证的正式结论。真实数据缺失时三种偏好可能产生相同分配，不伪造差异。
- 成本优先：优先满足可验证的能力/质量要求，然后在合格候选中选择低费用；缺失质量的步骤明确以待核验方式规划。
- 均衡：拆分任务按 LY DAG 保留；有可比较历史质量分数时，参考质量/成本；不足时如实退回成本比较和待核验状态。
- 质量优先：在同一质量来源、预算约束下偏向已核验质量更高的模型；对缺失维度不能计算整体最优质量。
- `syh/src/subtask_classification.py` 新增：对于每个 Split 子任务，使用 LY `/task-plan`（`allow_split=false`）进行独立的八维分类；不从任务关键词伪造标签；如果失败保留空标签并记录待核验。
- `syh/src/service.py`、`syh/team_integration.py`、`syh/course_factory.py`：正式 `/api/v1/routes` 切到规划分配；不再用“Qwen 是唯一执行模型”限制模型池；原来的 Qwen 仅用于 LLC Token 基准测算。
- `syh/app/api.py`、`syh/server.py`：规划模式禁止 `/api/v1/run`；检查结果明确输出 `workflow_mode=plan_only`。其它历史执行逻辑不删除。

## LLC：Token 估算与界面

- 使用现有 LLC 模型对所有任务生成 **Qwen3-8B 基准 Token**，再将同一基准应用到当前 YJR 候选模型单价，作为跨模型的**代理报价**。这是模型分配算法的保守近似，不是已完成七个模型各自 Tokenizer/预测器的推理。详情和报告都标记 `llc_qwen_reference_proxy`。
- `llc/frontend/js/pages/chat-page.js`：在 `planning_only=true` 的情况下只展示策略选择与“查看规划报告”，没有“开始执行”按钮。选择策略会写入同一任务报告。
- `llc/frontend/js/core/formal-routes.js`：三种策略卡片展示规划模型数量、每个子任务模型、DAG、预测 Token 和历史单价估算；不再同时叠加一个重复的 YJR 参考报价板块。
- `llc/frontend/js/services/smarttoken-report.js`：规划报告保留模型分配和预测，`executed:false`，不写实际 Provider Usage。
- `llc/llm/server/index.js`：版本标识 `unified-v5.5-plan`，状态中增加 `workflow_mode` 以检查是否启动了规划服务。

## 本地安装与验收（Windows）

1. **先备份**当前 `C:\Users\Lucinda\SmartToken_Course_Run` 项目。切勿把本文件夹或「完整代码参考包」当成大权重项目整体覆盖。
2. 仅把 `SmartToken_V55_PlanningOnly_PATCH.zip` 解压到该项目根目录，按原相对路径覆盖。勿删除 `.git`、模型权重、数据库与虚拟环境。
3. 当前 `scripts/start_course_mock.ps1` 已设置 `$env:SMARTTOKEN_WORKFLOW_MODE = "plan_only"`，其余历史 `execute_mock` 模式需显式配置。
4. 用你先前已验证的 PowerShell 临时执行策略（如果系统允许），从正确目录停止并启动：
   ```powershell
   cd "$env:USERPROFILE\SmartToken_Course_Run"
   .\scripts\stop_services.ps1
   .\scripts\start_course_mock.ps1
   ```
5. 在浏览器地址栏打开 `http://127.0.0.1:6007/api/integration/status`，应包含 `"gateway_build":"unified-v5.5-plan"`、`"workflow_mode":"plan_only"`。
6. 新建工作台对话，用“先整理订单数据，再分别计算各类商品的增长率、分析用户反馈，最后综合这些结果生成报告。”测试。应展示 LY DAG、按子任务重新分类后的能力维度、YJR 七模型规划候选、三种方案的模型与费用，并可保存规划报告。不同路线**是否相异**取决于已核验维度分数和预算；缺少质量证据的候选显示待核验。
7. 不调用 `/api/v1/run`；若误调用会返回 409。用户不必上传或配置其他厂商的 API Key。

## 已知局限，报告时必须保留

- YJR 目录截至 2026-11-05 的七个历史模型里，八维成绩只有 **7/56 个维度-模型组合有有效评级记录**，其它评分为空。恢复哈希并不产生新评分；不能声称所有模型的八维质量已验证。
- 目前只有 Qwen3-8B 的 LLC Token 基准预测；跨模型估算不是各模型精确 Tokenizer/上下文预测，实际 API 费率也可能已变动。
- 费用按当前配置的子任务输入/输出及 DAG 传递估算，不含外部 Provider 实时定价、缓存阶梯费、额外工具/重试费用或尚未单独配置的规划开销。
- 如需把**多个阿里云百炼 Qwen 型号**也放入规划目录，需要额外提供每个型号的准确标识、历史价格、上下文和可比质量证据；**仍不需要 API Key**。不能把 Qwen3-8B 的评分直接复制到 Qwen-Plus/Max 等型号。
- 本环境没有大权重，未进行 Windows 上的 LY+LLC 全流程模型推理。单元/接口/前端测试通过不等于本机已实际端到端验证。

## 逐文件归属（建议 GitHub 审核）

| 审核人 | 文件组 |
|---|---|
| YJR | `yjr/src/model_catalog/planning_catalog.py`、`yjr/src/model_catalog/real_catalog.py`、`yjr/tests/test_planning_catalog.py` |
| SYH | `syh/src/planning_allocator.py`、`syh/src/subtask_classification.py`、`syh/src/reference_model_pool.py`、`syh/src/service.py`、`syh/team_integration.py`、`syh/course_factory.py`、`syh/app/api.py`、`syh/server.py`、`syh/tests/` 中新/修正回归测试 |
| LLC | `llc/frontend/js/pages/chat-page.js`、`llc/frontend/js/core/formal-routes.js`、`llc/frontend/js/services/smarttoken-report.js`、`llc/llm/server/index.js`、`llc/frontend/tests/`、`llc/frontend/package.json` |
| 全组集成 | `scripts/start_course_mock.ps1`、本说明文档 |

> 本文件负责记录修改来源与用途，不代表四位组员已经亲自审查、同意或提交了这些修改。
