# 真实目录交付 · 2026-11-05

本轮严格依据总流程 MD 的八维标签、Model Catalog、质量未知值规则及 CandidateMatrix V1.0，只交付这四项。数据来自真实公开页面，不生成虚拟型号、价格、质量或调用回执。旧 Mock 只保留作既有回归测试。

## 1. 型号、版本、可用性、上下文与能力

正式入口为 configs/models.json（7 个真实型号，冻结裸数组）：

- `claude-opus-5-5`：公开版本 5.5，1M 上下文，文本/图片输入、工具调用；官方状态 Active。
- `claude-sonnet-5-5`：公开版本 5.5，1M，文本/图片输入、工具调用；Active。
- `claude-haiku-5-5`：公开版本 5.5，1M，文本/图片输入、工具调用；Active。
- `claude-haiku-4-5-20251001`：固定 snapshot 20251001，200K，文本/图片输入、工具调用；Active legacy。
- `claude-sonnet-4-5-20250929`：固定 snapshot 20250929，200K，文本/图片输入、工具调用；Deprecated，官方计划 2026-11-30 退役，保留供历史比较，不能作为新接入默认保证。
- `deepseek-flash`：官方当前解析版本 DeepSeek-V4.1-Flash-1017，1M，文本/图片输入、工具调用。
- `deepseek-v4-pro`：官方当前解析版本 DeepSeek-V4-Pro-0813，1M，文本输入、工具调用。

5.5 的 API ID 本身没有带日期的 snapshot 后缀，不编造固定权重版本。配置将官方 1M/200K 按十进制保守表示为 1,000,000/200,000；实际部署窗口仍由运行配置决定。工具/图片支持只是声明能力，不代表八维质量分数或当前 SYH 文本 Runner 已支持多模态执行。

按用户确认“先完成目录，调用保持未验证”，所有 `callable=false`；model_sources.json 中明确 `status=unverified`，没有成功调用时间。此 false 指尚未获准进入本项目可执行池，并不表示供应商模型不存在或一定不可访问。离线取分和质量筛选不需要 API 调用。没有编写另一套 LLC Adapter。

规格/版本/声明能力来源：

- [Opus 5.5 官方规格](https://platform.claude.com/docs/en/models/opus-5-5/overview)
- [Sonnet 5.5 官方规格](https://platform.claude.com/docs/en/models/sonnet-5-5/overview)
- [Haiku 5.5 官方规格](https://platform.claude.com/docs/en/models/haiku-5-5/overview)
- [Haiku 4.5 官方规格](https://platform.claude.com/docs/en/models/haiku-4-5/overview)
- [Sonnet 4.5 官方规格及生命周期](https://platform.claude.com/docs/en/models/sonnet-4-5/overview)
- [DeepSeek 官方当前型号/版本/模态/工具表](https://api-docs.deepseek.com/quick_start/pricing/)

## 2. 真实价格与日期口径

单位统一 USD / 1,000,000 Tokens，输入/输出分别计价，以下为第一方 API 公开价：

- Opus 5.5：4 / 20；Sonnet 5.5：2 / 10。
- Haiku 5.5：输入不超过 100,000 Tokens 时 0.10 / 0.50，超过时 0.50 / 2.50。
- Haiku 4.5：1 / 5；Sonnet 4.5：3 / 15。
- DeepSeek Flash：峰时 cache miss 0.30 / 1.20，谷时 0.15 / 0.60。
- DeepSeek V4 Pro：峰时 cache miss 1.32 / 3.96，谷时 0.66 / 1.98。

Claude 来源是各型号官方规格页及[官方价表](https://platform.claude.com/docs/en/about-claude/pricing)；DeepSeek 来源为[官方价表](https://api-docs.deepseek.com/quick_start/pricing/)。峰时为工作日 UTC 01–04 和 06–10（中国法定节假日除外）；[官方调整公告](https://api-docs.deepseek.com/news/news260813/)说明新峰谷价从 2026-08-16 16:00 UTC 生效。

`price_date=2026-11-05` 是本轮核对日期，**不是猜测供应商改价日期**。配套 pricing.verified_on / provider_effective_date 分别记录核对和明确可查的生效时间；未公布的生效时间用 null。

冻结 Catalog 只有一对数值，不能表达所有分档。Haiku 5.5 和 DeepSeek 在 models.json 保存公开价中的较高档，作为保守费用上界；完整分档存 model_sources.json。常规价格不含 cache write、batch 折扣、供应商服务端工具等额外计费，不能拿静态上界冒充精确账单。后续真实执行必须按实际费率档核对。本轮没有实际费用或节省率结论。

## 3. 八维质量来源、尺度、门槛与 unknown

采集源是用户指定 LMSpeed 的八维分类页，而不是把 model-performance 中的综合指数或任意原始 Benchmark 当作八维分。lmspeed.snapshot.json 保存所选型号每维的原始分类均值、80% 区间半宽、评级、评分日期、采集日期、来源 URL 与原 HTML SHA256。版本匹配由 model_sources.json 中的 benchmark_slug 明确指定；DeepSeek Pro 对齐 0813，不混用泛指 V4 Pro 的其他榜单行。

[LMSpeed V3 方法论](https://lmspeed.net/zh/methodology)把分类能力映射到 0–100；它是当次模型群的相对指标，不能解释为当前任务答对概率，也不能跨次运行比较或简单把八维相加。

本轮选用统一、保守的可复核参考规则：

1. 仅使用网页标为“正式评级”的分类分。估算、暂定、没有记录、没有区间或版本无法对齐的项一律为 unknown，V1.0 分数保存 null。
2. 质量参考值 = max(0, 分类均值 − 80% 区间半宽)，保留原 0–100 尺度。原始均值/区间仍完整保存在配套证据里。
3. 每个所需维度分别要求参考值 >= 50。50 来自 V3 映射的中性基准（50+15×μ），是本项目的**参考筛选政策**，不是来自真实业务测试的通过率门槛，也不声称最优或质量保证。
4. unknown 默认拒绝，不能拿高编程分抵消未知数学分；不把它补成 0/均值，不用模型家族或营销描述推断缺失分。不将估算分直接通过门槛。
5. source_id 绑定整个采集快照的 SHA256；加载时重核对原记录、评级和派生分，防止把不同尺度/版本冒充同源。RealCatalog.is_feasible 禁止 unknown 放行或门槛错配。

网页的历史缓存与本次直接 HTTP 采集可能不同。本交付以已存储的直接采集快照为准。未出现在本次页面中的模型只记“本次表格未出现”，不推断世界上没有其评测。分数只对当前评分日期/方法有效；没有声称 LMSpeed 提供了每条 Prompt×Model 的执行记录或完整八维真值。

## 4. CandidateMatrix 和 filter_candidates

```python
from yjr.src.model_catalog.real_catalog import RealCatalog, filter_candidates

matrix = filter_candidates(task_plan)  # 与 SYH 真实 unary 签名一致
catalog = RealCatalog()
# SYH 注入：filter_candidates=catalog.filter_candidates,
# models=catalog.models, is_feasible=catalog.is_feasible, policy=catalog.cost_policy()
offline = catalog.offline_quality_report(task_plan)
```

CandidateMatrix 严格只有 schema_version、request_id、eligible_models、rejected。每个排除条目为 subtask_id、model_id、reason_code。能力、模态/工具、窗口、可用性继续遵循现有契约和 SYH Runner。输入/依赖 Token 未提供时不假称窗口已精确验证。

本次输出 data/catalog/CandidateMatrix.json，输入为 data/catalog/TaskPlan.user_request.json：**本聊天用户实际任务原文**，人工整理为 DIRECT 和标签，无虚构 Prompt、预测、预算、置信度或模型输出；它不是 LY 训练模型的产物，不代表 LY 已联调。

这 7 个是已核对的模型目录条目，未宣称它们均有 LLC 已对齐的历史 Token 训练记录或同题回放数据。真正的逐模型预测及跨数据集对齐仍按总流程由 LLC 交付，不能把公开能力表当作 Token 数据集。

因为调用保持未验证，可执行 CandidateMatrix 正确给出空候选及 7 条 UNAVAILABLE。它不会把未验证的型号标为已能执行。独立 offline_quality_report.json 只核查公开质量证据，不要求 API，明确标记 not_for_execution；它不是发给 SYH 的 CandidateMatrix，也不冒充历史回放可比较池。真实按题回放还需同题模型记录。

复现（仓库根目录）：

```powershell
python -B -m yjr.build_real_catalog
python -B -m yjr.src.model_catalog.real_catalog --task-plan yjr/data/catalog/TaskPlan.user_request.json --output yjr/data/catalog
python -B -m unittest discover -s yjr/tests -v
python -B -m yjr.verify_real_catalog
```

显式联网更新（仅公开读取，不调用模型）：先安装现有 UI 依赖中的 requests，再运行 `python -B -m yjr.refresh_catalog_sources --as-of YYYY-MM-DD`。所有八个页面解析成功才覆盖快照。更新日期/规格需要一起复核，旧 build 脚本的日期锁会阻止未经复核混入新快照。旧 Mock 文件不会被自动替换为真实上游。

## 理论候选矩阵

`CandidateMatrix.theoretical.json` 按任务列出型号、所需维度的质量参考值、筛选理由、声明的上下文窗口和已核对的目录单价。每次生成都直接读取仓库内的目录和质量快照，模型调用次数为零。

- `qualified` 表示声明能力满足已明确的输入和工具条件，所需维度的参考值均达到现有门槛。
- `provisional` 表示证据不足，保留供理论比较。未知质量保留 `null`。仅有「多模态」标签时，支持非文本输入的型号仍需核对具体模态。
- `excluded` 表示有明确的能力限制或已知低于门槛的维度。即使另有未知维度，已知未达标仍优先排除。

随附结果使用现有 `TaskPlan.user_request.json`。知识、编程和指令遵循三个维度下，6 个型号待定，DeepSeek V4 Pro 因编程参考值 46.2 低于 50 被排除，0 个型号满足全部门槛。上下文和价格列分别提供目录窗口和单位费率，完成整单估价需要实际 Token 数量或预测。

理论输出用 `purpose=theoretical_candidate_analysis` 和 `tasks` 标识。SYH 执行流程使用 V1.0 `CandidateMatrix.json` 和 `filter_candidates()`。Python 中可用 `RealCatalog().theoretical_candidate_matrix(task_plan)` 读取理论结果。

```powershell
python -B -m yjr.src.model_catalog.real_catalog --theoretical --task-plan yjr/data/catalog/TaskPlan.user_request.json --output yjr/data/catalog
```
