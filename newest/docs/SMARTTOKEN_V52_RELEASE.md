# SmartToken V5.2 · 报告跳转、成本展示、品牌与课堂展示清理

2026-11-23 · 本补丁基于已安装的 V5.1 网关/任务记录代码。范围仅限此前用户上传的 UI/API 源码切片；不包含完整 YJR 目录、LLC `pipeline.py`、Provider Adapter、正式模型权重。

## 先看结论（不要将部分修复误报为完整集成）

1. **已修改：本次任务打开本次报告。** 原聊天页在初始化时固定了一个会话报告链接，更新任务时链接不刷新。现在每条消息的工作流中，选择当前策略对应的 `runs[pref].reportId`；如果只分析过，则使用同一任务的 `reportId`。报告链接参数为 `report.html?id=<report-id>`，不从旧会话的固定书签获取。
2. **已修改：零 API 单价不再宣称总成本 $0。** 课程 Mock 或本地 Ollama 若目录单价都为 0，当前路线标记 `cost_basis=local_compute_unpriced`，UI 显示「未核算」。优化器内部保留已有的标价成本数字，用于现有规则比较；不能把它解释为硬件/电力/租用总费用为零。配置了合法的外部/真实报价模型仍以数字显示其 token 费用。
3. **新增：YJR 历史参考模型价格可选展示。** 当后端环境变量 `SMARTTOKEN_YJR_REFERENCE_CATALOG` 指向一份**经用户校核**的参考价格 JSON 时，路线页单列模型单价/日期，明确「参考价格，不代表该模型已接入本次执行」。参考项全部 `callable=false`，不会混入正式 SYH 模型分配。没有配置时不显示假数据。
4. **已修改：产品展示名 SmartToken。** 侧栏 logo 文案、页标题、面包屑、工作台、导出文件和 PDF 顶部改为 SmartToken。PDF 旧 SmartSpace 位图字标不再使用，只沿用不含旧品牌文字的图标。为兼容已有登录、历史记录，**不更换**既有 `smartspace` 基础认证用户名、存储键及旧图片文件名。
5. **已修改：课堂展示简洁。** 工作台不显示 `[COURSE_MOCK]` 合成最终回答；执行结果仅以短标签「模拟执行」表明属性。报告详情、列表、Markdown/PDF 导出不展示多余的内部 `request_id`、旧品牌字标或模拟回答长提醒。内部 JSON 中仍保留执行模式、ID、原始合成内容以供审计，**未伪装为真实 Provider 回答**。

## 特别重要：真实多模型池尚未接通

用户期望的系统是「LY 任务拆分 → YJR 多模型质量/价格候选 → LLC 按模型 Token 预测 → SYH 排序 → 各模型 Provider 执行」。目前课程脚本 `scripts/start_course_mock.ps1` 固定使用 `syh.course_factory:create_service`。实际 `syh/course_factory.py` 只注册 `qwen3-8b` 课程 Mock Adapter 和 `0 / 0 USD per 1M Token` 的占位价格；`syh/team_integration.py` 的默认单模型 Ollama 工厂也只注册 Qwen。

所以：**看见只有一个 Qwen，是当前执行工厂真正只有一个模型，不是 YJR 的其他模型被 SYH 比过后落选。** 报告显示「未核算」解决的是错误金额表达，不会增加候选模型，也不会让模型自动变得可调用。

要落实真正多模型执行，必须在完整项目中审核并连接以下三个部分：

- YJR 正式模型 Catalog 的来源、有效日期、输入/输出单价和质量门槛；严禁把历史研究评分伪装为独立质量保障。
- LLC 针对每个候选模型的 tokenizer / context / 输入输出 Token 预测，以及模型 ID 映射；必须有完备的预算检查。
- SYH 中每个模型经验证的 Provider Adapter、凭据配置、任务执行、失败/重试和 Usage 回执；`callable=true` 只授予真的可执行的模型。

目前上传的 UI/API 切片缺少上述目录与模块的完整实现，**本修订没有声称完成多模型真实执行**。只有历史价格表不能代替调用模型的 API、权重和真实 Usage。

## YJR 参考价格接入（仅显示，不会启用模型执行）

将已核对来源的价格导出为独立 JSON，包含一个 `models` 数组。每条必须含 `model_id`、`pricing.input_usd_per_1m`、`pricing.output_usd_per_1m`；建议另附 `provider`、`price_date`。价格数值必须为当时经核验的 USD/每百万 Token，不能随意填零。未配置则忽略。

在启动前的同一 PowerShell 会话中设置（路径替换成实际存在、审过的文件）：

```powershell
$env:SMARTTOKEN_YJR_REFERENCE_CATALOG = 'C:\path\to\verified_yjr_prices.json'
```

之后按正常项目启动脚本启动。若没有对应的可信价格文件，**不要设置这个变量**。显示出的参考价格不参与实际排名，也不是本次实际付费。

## 建议安装步骤

### 当前电脑已经安装 V5.1

1. 备份 `C:\Users\Lucinda\SmartToken_Course_Run`（至少备份补丁将覆盖的文件），保留本地 `.venv`、模型、数据库、`.git` 和原始实验数据。
2. 将 **`SmartToken_V52_UI_PATCH_FROM_V51.zip`** 解压到 `SmartToken_Course_Run` 根目录，确认原有目录层级和 ZIP 内一致，然后只覆盖有相同相对路径的文件。**不要把补丁解压成额外的项目子目录。**
3. 在 PowerShell 中从项目根目录执行 `./scripts/stop_services.ps1` 和 `./scripts/start_course_mock.ps1`。如果 PowerShell 签名策略拒绝执行，可在确认脚本来源可信后，仅对当前进程设临时策略：`Set-ExecutionPolicy -Scope Process Bypass -Force`。若受组织的 MachinePolicy/UserPolicy 限制，不要绕过组织政策。
4. 用相同站点登录地址打开 `http://127.0.0.1:6007/api/integration/status`，核对 `gateway_build` 返回 `unified-v5.2` 且 `task_record_journal_api` 为 `v1`。新版脚本若发现旧进程占用端口会停下，而不是冒用旧版本服务。
5. 用 `Ctrl+Shift+R` 刷新网页。**不要清空网站缓存/站点数据**，避免未同步的本地报告被删除。

### 仅持有从前面下载的完整 V5 包

先安装 V5，再安装 V5.1 的 405 热修补丁，再安装此 V5.2 增量补丁。或者使用本次一并提供的 **`SmartToken_UI_V52_COMPLETE_SLICE.zip`**，覆盖对应的 UI/API 源码文件。此 ZIP **不是四人项目完整仓库**，切勿替换整个项目文件夹或权重。

## 验收步骤（不用 F12 粘贴代码）

1. 登录新网关；侧栏、头部、PDF 导出字标应显示 `SmartToken`，不出现旧 `SmartSpace` 字样。
2. **在同一会话连续提交两个不同任务。** 第二个分析/执行完成，点它自身的「查看本次报告」，确认 URL 的 `id` 对应第二个任务，而不是上一个；在报告列表查看报告时间与内容，刷新后仍一致。
3. 用原来的订单分析例子，对比路线。当前课程工厂下模型池可能只有 Qwen；此时费用应是「未核算」，不是不真实的 $0。若输入了真实 YJR 历史报价 JSON，应显示单独参考表，不会擅自增加可执行路线。
4. 运行 Mock：页面可以有一个简短的「模拟执行」标识，但不能出现 `[COURSE_MOCK]` 生成的内部解释段落，也不能把模拟文本当成真实回答；应显示任务 DAG、模型和 Token 预测（真实 Token 无可信回执时仍未知）。
5. 打开报告详情及导出 MD/PDF：页面不应出现技术用的 `request_id`，报告标题和字标都是 SmartToken。

## 验证记录（在本次隔离环境执行）

- `llc/frontend` 中运行 `npm test`：**通过**，包含新增的 V5.2 专项测试（最新报告、价格展示、品牌、清理技术字串）。
- `PYTHONPATH=<项目根目录> python -m unittest -v syh.tests.test_reference_model_pool`：**3 项通过**，覆盖参考价格校验与不可调用模型不会混入路线。
- `python -m compileall -q syh/src`：**通过**。
- ZIP 内部 CRC 与原文件保留：打包时单独核验。
- 本环境 Chromium 访问 localhost 返回 `ERR_BLOCKED_BY_ADMINISTRATOR`，无法做本机真实浏览器截图验收。
- **没有**完整 YJR/LLC 多模型工厂、Windows、真实 Provider 的端到端验收；不能把单元测试视作可交付的完整多模型集成。

## 改动文件与审核归属

本包根目录 `SMARTTOKEN_V52_MANIFEST.json` 逐条列出变更的相对路径、文件 SHA256 及验证状态。主要是：

- **LLC 前端 / Node（LLC 审核）**：`llc/frontend/js/pages/chat-page.js`、`report-detail-page.js`、`pipeline-page.js`、`reports-page.js`、`js/components/shell.js`、`js/core/report-navigation.js`、`js/core/cost-display.js`、`js/core/formal-routes.js`、`js/services/markdown-export.js`、`pdf-export.js`、`smarttoken-report.js`、相关 CSS/HTML/前端测试、`llc/llm/server/index.js`。
- **SYH（SYH 审核）**：`syh/src/optimizer/routes.py`（成本来源标识）；`syh/src/reference_model_pool.py`、`syh/src/service.py`、`syh/course_factory.py`、`syh/team_integration.py`（参考价格只读投影）；`syh/tests/test_reference_model_pool.py`（回归测试）。
- **部署与集成（四人协同）**：`scripts/start_course_mock.ps1`（V5.2 网关确认）；这份 `docs/SMARTTOKEN_V52_RELEASE.md`。

没有修改 LY 分类权重、Data B 拆分算法、YJR 原始价格文件/质量证据，亦没有凭空增加 Provider Adapter。
