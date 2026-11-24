# SmartToken V5.4 — YJR 能力优先 / 质量证据优先的参考模型筛选

日期：2026-11-23。代码基线：用户上传的 `SmartToken_ModelPool_Pricing_Source.zip` + 已交付的 `SmartToken_V53_ModelPool_Integrated_Source.zip`。

## 一、问题根源（已由上传源码证实）

1. `syh/course_factory.py::create_service()` 将可执行模型硬编码成 `qwen3-8b` 一项，Provider 为 `course_mock`，Token 单价为 0。SYH 优化器不会从没有注入的模型池中“猜出”其他可执行模型。
2. `yjr/configs/models.json` 的 7 个历史候选全部为 `callable:false`；**七个参考模型都不能直接执行**。它们的报价不是本机实测用量。
3. 原 V5.3 `syh/src/reference_quotes.py` 的 `cheapest_unverified_allocation` 只从满足模态 / 上下文 / 工具基础条件的候选中选择最低**价格**，没有对每个任务的八维质量进行审核。DeepSeek Flash 的全部八维 `quality_scores` 为 `null`，所以全部选择 DeepSeek 只代表低价，不代表能力适配。
4. YJR 质量快照 `lmspeed.snapshot.json` 的实际 SHA256 是 `425ef909...`，但 `quality_policy.json` 仍要求 `ef9e4f56...`。当前七个模型缺少完整可比较的评分，不能在不修改证据的前提下宣称真实质量最优。**切勿通过覆盖 SHA 或制造分数让结果变绿。**

## 二、正确的架构及代码落实

应当是 **LY 生成子任务及能力标签 → YJR 筛基础能力 / 质量证据 → LLC 为每个可调用模型预测 Token → SYH 在预算内按不同偏好排序 → 已配置的 Provider Adapter 执行**。

- `syh/src/reference_model_pool.py`：除了价格，同时读取并验证 `quality_scores`、YJR `minimum_quality`、质量来源 ID、源数据快照 SHA256，以及 `model_sources.json` 中按维度记录的观察值和评分；不一致标为**未核验**，不直接放行。
- `syh/src/reference_quotes.py`：按子任务先检查文本/模态、工具、上下文；再按硬质量维度检查评分阈值和证据完整性；**最后才按价格选择**。只有每步均存在有证据支撑的合格候选，才输出 `capability_first_cost_allocation`。若没有，返回明确 `unavailable` 而不把最低价冒充正式推荐。
- `instruction_following` 仍保留在八维 JSON 中，但按照现有 V3 策略不作为强制质量门槛；`agents` 的工具约束不能放宽。
- `llc/frontend/js/core/reference-quotes.js`、`llc/frontend/css/chat.css`：删除顶部突出显示的“按单步最低价格组合，全是 DeepSeek”结论，替换为 **T1–T4 逐任务能力与质量证据**。未核验的评分只在折叠明细展示；历史报价仍可查阅，但不能作为可执行路线。
- `llc/frontend/index.html`：`smarttoken-build=unified-v5.4-ui`；CSS / 主入口加版本参数，便于排查旧页面。

重要：**V5.4 没有把这些历史候选模型的 `callable` 改成 `true`，没有引入外部供应商 API Key，也没有改变正式 `/api/v1/run` 的模型集。** 此补丁修复的是“能力/质量筛选的参考分析与误导性价格展示”，不是已经完成多模型真实执行。主工作台上方的 Qwen 路线仍是当前正式唯一可执行的模型组合。

## 三、为什么现有 YJR 数据还不能得出 3 条不同模型的质量优化路线

- DeepSeek Flash 的 8 个质量分数全部缺失。
- DeepSeek V4 Pro 只有 agents=48.1、coding=46.2、reasoning=50.0 的历史评分记录；质量配置中参考阈值都是 50.0。
- Claude Opus 5.5 只有 reasoning=52.0 为已登记的正式评分类别；很多其他维度都是 null。
- 这些质量数据当前存在快照哈希不一致；不能作为已经核验的排序证据。
- LLC 外部模型的逐型号预测器 Artifact、Token ID 对照，以及对应 Provider 执行适配器还没有在可用源码切片中验证。

**预计报价 = (输入 Token × 该模型输入单价 + 输出 Token × 该模型输出单价) / 1,000,000**。当前参考报价仍使用 Qwen 路线 Token 作为统一估算基准，不能宣称这是 7 个模型独立的 Token 预测。

## 四、本地安装

1. 备份 `C:\Users\Lucinda\SmartToken_Course_Run`。
2. 将 `SmartToken_V54_Capability_First_PATCH_FROM_V53.zip` 解压到上述根目录，保留相对路径并覆盖对应文件。**先确认已安装 V5.3**；不能将此小补丁用于未经更新的原始项目。
3. 重启原来四个服务（在审阅可信脚本内容后，按你已验证的执行策略）；浏览器按 `Ctrl + Shift + R`。
4. 在页面源代码中查找 `smarttoken-build`，应看到 `unified-v5.4-ui`。网关 `/api/integration/status` 仍可能返回 `unified-v5.2`，因为没有更改网关 API，本次前端和后端标记不同属正常。
5. 使用订单拆分任务，选择 Split，检查下方新区域 **YJR · 按任务能力筛选模型**。每个 T1–T4 应给出维度、质量证据缺口与可展开的原始报价；不会再在顶部声称全部应交给 DeepSeek。

## 五、测试与验收边界

- Python `python -m unittest syh.tests.test_reference_quotes syh.tests.test_reference_model_pool syh.tests.test_reference_quote_pipeline syh.tests.test_reference_capability_first -v`：通过。
- Node `cd llc/frontend && npm test`：通过，包含新增的参考能力筛选 UI 测试。
- 代码静态检查：`python -m compileall -q syh/src`、`node --check`：通过。
- **未在用户 Windows 本机运行 Provider 全链路；未验证 7 个外部模型可调用；未修复 YJR SHA。**

## 六、如果要“省钱 / 均衡 / 质量”真正比较不同可执行模型，还需要

1. YJR 复核质量快照原始证据、统一模型版本及可比量表，给任务常见的 coding、math、knowledge、reasoning 等维度提供非空质量分与可信阈值，并重新验证来源一致性。
2. LLC 确认每个候选 `model_id` 是否有正确 Tokenizer、逐模型预测器 Artifact 与具体覆盖范围；没有的模型必须标记 `prediction_unavailable`。
3. SYH/LLC 增加至少两个实际可调用模型的 Provider Adapter、实际 model ID 和用量回执；**API 密钥仅保留在本机环境变量里，不要上传**。
4. 把通过 YJR 筛选的、真实可调用的候选连同逐模型预测结果传给 `compose_service()`；跑预算、质量、上下文检查与实际执行回执的端到端测试。否则不能把“理论上可用”称为“已执行”。

## 七、修改归属

- `syh/src/reference_model_pool.py`、`syh/src/reference_quotes.py`、`syh/tests/test_reference_capability_first.py`：SYH/YJR 联审。
- `llc/frontend/js/core/reference-quotes.js`、`llc/frontend/js/core/formal-routes.js`、`llc/frontend/css/chat.css`、`llc/frontend/index.html`、相关测试：LLC 联审。
- 不修改 LY 分类或 Data B 拆分，不修改原始 YJR 模型数据，不修改课程 Mock 的执行结果。
