# SmartToken V5.6 · 八维官网原始能力证据与研究报告修复

> 2026-11-23 官方资料核验工作底稿。只对既有七模型历史目录补充官方证据；原有 YJR 质量评分与门槛保持不变。

## 研究判定

- SmartToken 是**规划系统**，并不调用七个候选模型执行子任务，报价也是估算。
- 当前 `yjr/configs/models.json` 有 **7 个模型 × 8 个能力维度 = 56 个记录**。原有同口径可用历史质量分仅 **7 项**，不能冒充成 56 项。
- 本包新增 **29 个模型×维度记录含官方原始量化 benchmark**；其余 27 项标注缺失/定性/旧版本/不支持。**原始指标不直接参与 SYH 评分与质量门槛**。
- 这些官方评测的版本、工具调用、子集、得分单位（百分比或积分）及推理 effort 未经统一控制，不得把不同 benchmark 直接加权或说某模型八维得分为 80/100。
- YJR 历史 LMSpeed V3 0–100 的 lower-80 评分来源，与官网原始基准的单位和方法不同；严格保留原数据和完整性校验。
- 规划合格 `qualified`、证据不全 `provisional`、不可行 `excluded` 必须明确区分；官方有基准≠满足质量门槛。

## 七模型八维核验矩阵

图例：● 官方原始量化指标；◇ 官方声明支持但无同口径分数；— 未找到同版本可用基准；旧 仅旧版本有数据；× 官方明确不支持。

| 模型 | Agents | Coding | Reasoning | Knowledge | Math | Multilingual | Multimodal | Instruction Following |
|---|---|---|---|---|---|---|---|---|
| claude-opus-5-5 | ● | ● | ● | ● | — | ◇ | ● | ◇ |
| claude-sonnet-5-5 | ● | ● | ● | ● | — | ◇ | ● | ◇ |
| claude-haiku-5-5 | ● | ● | ● | ● | — | ◇ | ● | ◇ |
| claude-haiku-4-5-20251001 | ● | ● | ● | ● | — | — | ● | — |
| claude-sonnet-4-5-20250929 | ● | ● | ◇ | ◇ | ◇ | — | — | — |
| deepseek-flash | ● | ● | ● | — | 旧 | — | ● | — |
| deepseek-v4-pro | ● | ● | ● | — | — | — | × | — |

**注意：** ● 不代表可比较的数值质量分；— 不代表 0 分，× 不代表八维品质零分。

## 官方一手来源（逐项数据中保留原始 URL）

### claude-opus-5-5 — Claude Opus 5.5
- [型号与发布日期](https://www.anthropic.com/claude-opus-5-5)
- **agents**：AutomationBench 40.0%。 [官网](https://www.anthropic.com/claude-opus-5-5)；测试条件：Business workflows; Zapier independent run, exact protocol in original source。
- **coding**：Terminal-Bench 4.0 66.4%；FrontierCode v1.1 (Main) 54.4%。 [官网](https://www.anthropic.com/claude-opus-5-5)；测试条件：Agentic coding; xhigh effort, Claude Code harness。
- **reasoning**：Humanity's Last Exam (with tools) 67.7%。 [官网](https://www.anthropic.com/claude-opus-5-5)；测试条件：Multidisciplinary reasoning with tools; not pure reasoning ability。
- **knowledge**：GDPval-AA v2.1 1846 分。 [官网](https://www.anthropic.com/claude-opus-5-5)；测试条件：Real professional knowledge work; benchmark points, NOT an accuracy percentage。
- **math**：同版本暂无量化分。
- **multilingual**：官方声明/未量化。[官网说明](https://platform.claude.com/docs/en/models/overview)
- **multimodal**：Chartography (with tools) 89.0%。 [官网](https://www.anthropic.com/claude-opus-5-5)；测试条件：Visual chart recognition with tools。
- **instruction_following**：官方声明/未量化。[官网说明](https://platform.claude.com/docs/en/models/overview)

### claude-sonnet-5-5 — Claude Sonnet 5.5
- [型号与发布日期](https://www.anthropic.com/claude-sonnet-5-5)
- **agents**：OSWorld 2.1 80.1%。 [官网](https://www.anthropic.com/claude-sonnet-5-5)；测试条件：Computer-use agent; partial subset。
- **coding**：Terminal-Bench 4.0 70.6%。 [官网](https://www.anthropic.com/claude-sonnet-5-5)；测试条件：Agentic terminal coding; differs in setup from other organizations。
- **reasoning**：Humanity's Last Exam (with tools) 64.5%。 [官网](https://www.anthropic.com/claude-sonnet-5-5)；测试条件：Multidisciplinary reasoning with tools。
- **knowledge**：GDPval-AA v2.1 1844 分。 [官网](https://www.anthropic.com/claude-sonnet-5-5)；测试条件：Professional work; not direct factual knowledge accuracy。
- **math**：同版本暂无量化分。
- **multilingual**：官方声明/未量化。[官网说明](https://platform.claude.com/docs/en/models/overview)
- **multimodal**：Chartography (no tools) 61.6%。 [官网](https://www.anthropic.com/claude-sonnet-5-5)；测试条件：Visual chart recognition without tools。
- **instruction_following**：官方声明/未量化。[官网说明](https://platform.claude.com/docs/en/models/overview)

### claude-haiku-5-5 — Claude Haiku 5.5
- [型号与发布日期](https://www.anthropic.com/claude-haiku-5-5)
- **agents**：OSWorld 2.1 (offline subset) 72.4%。 [官网](https://www.anthropic.com/claude-haiku-5-5)；测试条件：Computer-use agent; offline subset, do not mix with full OSWorld。
- **coding**：Terminal-Bench 4.0 39.2%。 [官网](https://www.anthropic.com/claude-haiku-5-5)；测试条件：Agentic terminal coding。
- **reasoning**：Humanity's Last Exam (no tools) 45.9%。 [官网](https://www.anthropic.com/claude-haiku-5-5)；测试条件：Expert academic knowledge and reasoning without tools。
- **knowledge**：GDPval-AA v2.1 1620 分。 [官网](https://www.anthropic.com/claude-haiku-5-5)；测试条件：Professional work; benchmark score is not an accuracy percentage。
- **math**：同版本暂无量化分。
- **multilingual**：官方声明/未量化。[官网说明](https://platform.claude.com/docs/en/models/overview)
- **multimodal**：Chartography (no tools) 46.4%。 [官网](https://www.anthropic.com/claude-haiku-5-5)；测试条件：Visual reasoning without tools。
- **instruction_following**：官方声明/未量化。[官网说明](https://platform.claude.com/docs/en/models/overview)

### claude-haiku-4-5-20251001 — Claude Haiku 4.5
- [型号与发布日期](https://www.anthropic.com/news/claude-haiku-4-5)
- **agents**：OSWorld 2.1 (offline subset) 15.7%。 [官网](https://www.anthropic.com/claude-haiku-5-5)；测试条件：Comparison table from Haiku 5.5 release; older model on same subset。
- **coding**：SWE-bench Verified 73.3%。 [官网](https://www.anthropic.com/news/claude-haiku-4-5)；测试条件：Anthropic October 2025 result; specific harness, repeated runs and prompt variant。
- **reasoning**：Humanity's Last Exam (no tools) 10.2%。 [官网](https://www.anthropic.com/claude-haiku-5-5)；测试条件：Comparison table from Haiku 5.5 announcement。
- **knowledge**：GDPval-AA v2.1 735 分。 [官网](https://www.anthropic.com/claude-haiku-5-5)；测试条件：Comparison table from Haiku 5.5 announcement。
- **math**：同版本暂无量化分。
- **multilingual**：同版本暂无量化分。
- **multimodal**：Chartography (no tools) 6.4%。 [官网](https://www.anthropic.com/claude-haiku-5-5)；测试条件：Comparison table from Haiku 5.5 announcement。
- **instruction_following**：同版本暂无量化分。

### claude-sonnet-4-5-20250929 — Claude Sonnet 4.5
- [型号与发布日期](https://www.anthropic.com/news/claude-sonnet-4-5)
- **agents**：OSWorld 61.4%。 [官网](https://www.anthropic.com/news/claude-sonnet-4-5)；测试条件：Computer use; released September 2025, this benchmark differs from OSWorld 2.1。
- **coding**：SWE-bench Verified 77.2%。 [官网](https://www.anthropic.com/news/claude-sonnet-4-5)；测试条件：Full 500 problems, original model benchmark under stated harness。
- **reasoning**：官方声明/未量化。[官网说明](https://www.anthropic.com/news/claude-sonnet-4-5)
- **knowledge**：官方声明/未量化。[官网说明](https://www.anthropic.com/news/claude-sonnet-4-5)
- **math**：官方声明/未量化。[官网说明](https://www.anthropic.com/news/claude-sonnet-4-5)
- **multilingual**：同版本暂无量化分。
- **multimodal**：同版本暂无量化分。
- **instruction_following**：同版本暂无量化分。
- **生命周期提示**：`{'state': 'deprecated_on_2026-09-30', 'tentative_retirement': '2026-11-30', 'source_url': 'https://platform.claude.com/docs/en/about-claude/model-deprecations', 'comment': 'Plan-only historical reference; verify current availability before an actual deployment.'}`

### deepseek-flash — DeepSeek-V4.1-Flash-1017
- [型号与发布日期](https://api-docs.deepseek.com/updates/)
- **agents**：Automation-Bench v1.0.6 60.5%。 [官网](https://api-docs.deepseek.com/updates/)；测试条件：Reported for DeepSeek-V4.1-Flash-1017 on 2026-10-17。
- **coding**：DeepSWE v1.1 77.0%。 [官网](https://api-docs.deepseek.com/updates/)；测试条件：Reported for DeepSeek-V4.1-Flash-1017; Mini-SWE-V2 harness。
- **reasoning**：Humanity's Last Exam (no tools) 42.6%。 [官网](https://api-docs.deepseek.com/updates/)；测试条件：HLE pure-text subset only; current DeepSeek-V4.1-Flash-1017。
- **knowledge**：同版本暂无量化分。
- **math**：旧版成绩不可移用。[官网说明](https://api-docs.deepseek.com/updates/)
- **multilingual**：同版本暂无量化分。
- **multimodal**：Chartography (with tools) 83.0%。 [官网](https://api-docs.deepseek.com/updates/)；测试条件：Visual chart reasoning, with tools; current 1017 release。
- **instruction_following**：同版本暂无量化分。
- **生命周期提示**：`{'state': 'rolling_alias', 'source_url': 'https://api-docs.deepseek.com/updates/', 'comment': 'deepseek-flash currently resolves to DeepSeek-V4.1-Flash-1017 per provider change log; recheck on refresh.'}`

### deepseek-v4-pro — DeepSeek-V4-Pro-0813
- [型号与发布日期](https://api-docs.deepseek.com/updates/)
- **agents**：Toolathlon-Verified 74.1%；AutomationBench (Public) 31.8%。 [官网](https://api-docs.deepseek.com/updates/)；测试条件：Official V4-Pro GA 2026-08-13; tool-use agent evaluation。
- **coding**：DeepSWE 62.7%。 [官网](https://api-docs.deepseek.com/updates/)；测试条件：Official V4-Pro GA; benchmark revision distinct from DeepSWE v1.1。
- **reasoning**：Humanity's Last Exam (no tools) 42.7%。 [官网](https://api-docs.deepseek.com/updates/)；测试条件：Official V4-Pro GA; do not compare with HLE with tools。
- **knowledge**：同版本暂无量化分。
- **math**：同版本暂无量化分。
- **multilingual**：同版本暂无量化分。
- **multimodal**：官方不支持。[官网说明](https://api-docs.deepseek.com/quick_start/pricing/)
- **instruction_following**：同版本暂无量化分。

## 阿里云 Qwen 研究候选（尚未纳入七模型正式评分池）

- [阿里云百炼 qwen3-8b 官方模型页](https://help.aliyun.com/zh/model-studio/qwen3-8b)：文本输入与输出；北京区域支持 Function Calling，其他区域可能不支持；上下文 131072；北京非思考输入/输出价格分别为 0.5/2.0 **人民币/百万 Token**，思考输出价格另计。
- Qwen 属于用户未来可考虑的规划候选，但当前七模型目录没有这项评分，也没有确认各维度统一的评测协议。**本包不将 Qwen 的人民币价格当成美元与 Claude/DeepSeek 混排**。正式接入需指定版本、地域、币种与汇率、模式和评测来源。

## 模型价格使用约束

- 原始 YJR 模型目录价格为有日期的历史配置，**非当前可保证的最终账单**。DeepSeek Flash 的 0.3/1.2 USD 每百万输入/输出是峰值、未缓存上界报价；非峰期/缓存时需另算。
- 官方 Claude Haiku 5.5 根据单次 prompt 长度分档：不超过 100,000 tokens 为 **$0.10/$0.50**（输入/输出每百万），超过 100,000 tokens 为 **$0.50/$2.50**。本次 SYH 根据现有 YJR 官方分档数据计算，不再把上档价格应用于短 prompt。
- LLC 仍采用 Qwen 基础预测代理，**不是对七个模型分别 tokenizer 推断**；不应误称实际 Token 或真实精确费用。

## 本包修复范围

1. `yjr/data/catalog/official_eight_dimension_evidence.json`：七模型八维全部显式记录原始证据/缺失/版本/条件/官网链接。
2. `yjr/data/catalog/official_eight_dimension_coverage.csv`：56 个模型×维度记录、共 58 行原始指标明细（少量维度有多项基准），便于研究展示和人工核对。
3. `yjr/src/model_catalog/official_evidence.py`：完整性和官网来源域名校验、禁止原始基准伪装为 YJR 的 0–100 质量分。
4. `syh/src/reference_model_pool.py` 与 `yjr/src/model_catalog/planning_catalog.py`：规划候选附上官方证据，但不突破原质量门槛。
5. `syh/src/planning_allocator.py`：逐候选保留八维官网证据、历史质量缺口、费用、价格区间，在导出 JSON 的分析上下文可追溯。
6. 前端路线分析：逐任务展开所有七模型质量缺口、官网原始基准、版本与费用。
7. 报告页面、Markdown、PDF：保留所选方案逐任务七模型比较。Markdown 中提供每条官网引用；PDF 概览打印主要基准，完整链接见 Markdown。

## Windows 安装（先备份）

假设补丁 ZIP 已下载到 `C:\Users\Lucinda\Downloads`，把下面命令中 `$Patch` 改成实际 ZIP 路径。

```powershell
cd "$env:USERPROFILE\SmartToken_Course_Run"
.\scripts\stop_services.ps1
$Root = (Get-Location).Path
$Patch = "$env:USERPROFILE\Downloads\SmartToken_V56_Official_8D_Evidence_PATCH.zip"
$Backup = "$env:USERPROFILE\SmartToken_V55_backup_$(Get-Date -Format yyyyMMdd_HHmmss)"
New-Item -ItemType Directory -Path $Backup | Out-Null
$Changes = @("syh/src/reference_model_pool.py", "syh/src/planning_allocator.py", "yjr/src/model_catalog/planning_catalog.py", "llc/frontend/js/core/formal-routes.js", "llc/frontend/js/services/smarttoken-report.js", "llc/frontend/js/services/markdown-export.js", "llc/frontend/js/services/pdf-export.js", "llc/frontend/js/pages/report-detail-page.js", "llc/frontend/css/reports.css")
foreach ($File in $Changes) {
  $Source = Join-Path $Root $File
  if (Test-Path $Source) {
    $Dest = Join-Path $Backup $File
    New-Item -ItemType Directory -Force -Path (Split-Path $Dest) | Out-Null
    Copy-Item -LiteralPath $Source -Destination $Dest -Force
  }
}
Expand-Archive -LiteralPath $Patch -DestinationPath $Root -Force
.\scripts\start_course_mock.ps1
```
注意：补丁覆盖后如果路由一直沿用旧响应，请强制刷新浏览器（Ctrl+F5），重新提交任务；旧会话与旧报告不能自动变成含新证据的报告。

## 本包可执行专项测试

```powershell
cd "$env:USERPROFILE\SmartToken_Course_Run"
.\.venv\Scripts\python.exe -m pytest -q yjr/tests/test_official_eight_dim_evidence.py yjr/tests/test_planning_catalog.py syh/tests/test_planning_only_routing.py syh/tests/test_reference_model_pool.py syh/tests/test_planning_official_price_tiers.py
cd llc\frontend
npm test
```
Linux 构建端定向 Python 测试 24 项通过；前端 `npm test` 通过；全量 Python 测试未完成，旧版 Node vm 对 ESM fixture 的加载故障会导致早期失败。Windows 全链路运行需在用户电脑进一步核验。

## 未解决的研究限制

- 官网没有每款模型在统一、严格控制协议下的八维 0–100 评分。此补丁**不能证明八维能力已经量化补满**；要取得同口径评分必须自建评测或引入有原始测量可复核的统一排行榜、固定版本与统一测试。
- SYH 现有质量偏好机制在多维评分稀缺时可能出现不同策略相同模型；不能保证每个子任务自动分配不同模型，也不会强制造假。
- 只有参考报价和规划级 Token 估算时不能声称执行结果正确率、真实供应商账单或响应时延。
- 检测到 `claude-sonnet-4-5-20250929` 已进入官网弃用流程；正式候选需二次核验是否仍能被服务商调用。但规划功能不要求可调用。
