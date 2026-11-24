# SmartToken V5.8 · 八维证据、质量规划和回归验证修复说明

## 结论

**V5.8 是一个可安装的代码修复包，不是已通过全部模型质量认证的声明。**

- 研究模型：7 个；能力维度：8 个；共 **56 个模型×维度记录**。
- 找到**匹配具体型号、能追溯到公开原始资料**的量化记录：**48/56**（旧版 V5.7 为 37/56）。
- 还有 **8/56 没有相同版本的量化依据**，其中 **7 项未知、1 项官方不支持**。
- 这 48 项采用厂商原始分项、LiveBench v1 类别成绩、Epoch AI 公开成绩及 YJR 历史质量评分的**并集**；分母固定为 56，数值存在重叠，不能将各来源数量相加当作独立观测。
- **LiveBench v1 同协议可比较分项依然只有 16 项；YJR 已验证历史评分依然只有 7 项。** 48 ≠ 48 项经过同一协议统一标定的质量分数，也不能声称“56/56 全实测”。

### 各维度实际量化覆盖

| 维度 | 有某种精确型号量化依据 | 本版剩余需要核实 |
|---|---:|---|
| Agents | 7/7 | 0 |
| Coding | 7/7 | 0 |
| Reasoning | 7/7 | 0 |
| Knowledge | 7/7 | 0 |
| Math | 6/7 | 1 |
| Multilingual | 4/7 | 3 |
| Multimodal | 6/7 | 1（官方不支持） |
| Instruction Following | 4/7 | 3 |
| **合计** | **48/56** | **8/56** |

### 本次新增的 11 项量化维度记录

第一手官方资料新增 5 项：

- Claude Opus 5.5：Global-MMLU 简体中文成绩**相对同模型英语成绩的百分比 99.3%**。
- Claude Sonnet 5.5：同口径比例 **98.5%**。
- Claude Haiku 5.5：同口径比例 **97.7%**。
- Claude Sonnet 4.5：MMMLU **89.5%**、MMMU-Pro（无工具）**63.4%**。
- 官方多语言来源：https://platform.claude.com/docs/en/build-with-claude/multilingual-support
- Anthropic 系统卡（表 2.1.A）：https://assets.claude.com/78073f739564e986ff3e28522761a7a0b4484f84.pdf

Epoch AI 公开模型分数表新增 6 项：

- Claude Sonnet 4.5 20250929：GPQA Diamond **82%**、SimpleQA Verified **31%**、OTIS Mock AIME 2024–2025 **78%**。
- DeepSeek V4.1 Flash 1017：SimpleQA Verified **43%**、OTIS Mock AIME **99%**。
- DeepSeek V4 Pro 0813：SimpleQA Verified **53%**。
- 分数按公开模型页显示的**整数精度**记录；不同基准条件可能不同。属于研究性原始数值，**没有参与跨评测质量加权或质量硬门槛**。
- 来源：https://epoch.ai/models/claude-sonnet-4-5 、https://epoch.ai/models/deepseek-v4-1-flash-1017 、https://epoch.ai/models/deepseek-v4-pro-0813 。

### 8 个剩余位置

| 模型 | 缺少量化依据的维度 |
|---|---|
| claude-haiku-4-5-20251001 | Math、Multilingual、Instruction Following |
| claude-sonnet-4-5-20250929 | Instruction Following |
| deepseek-flash（V4.1 Flash 1017） | Multilingual、Instruction Following |
| deepseek-v4-pro（V4 Pro 0813） | Multilingual；Multimodal 属官方明确不支持 |

**重要型号风险：** `claude-haiku-4-5-20251001` 是旧目录的内部 ID，尾部日期早于 Anthropic 公开的 Haiku 4.5 发布日期 2025-10-15。为不破坏历史路由 ID，本包未擅自重命名，也没有把其他 Haiku 型号的评分写入这个 ID。需要在 YJR 原始型号台账中核验别名。

## SYH 逻辑修复

1. 对 Direct 和 Split 按**每一步的已核验质量占比和同版研究性证据覆盖比例**进行比较，修正任务步数不同导致的偏置。
2. 移除“均衡/质量优先先固定选 Split”的结构先验；只有比较目标完全打平后才用结构作决胜。
3. 维持 YJR 质量状态：可信历史评分达标=qualified，必要评分缺失=provisional，低于门槛或模态/上下文不合格=excluded。
4. **Epoch AI 等新收集的不同协议原始分数只用于审计/解释，不被自动换算为 YJR 质量分；不能为了展示漂亮而对质量缺口填 0 或 80。**
5. 全路线预算约束、按任务 Top 3，以及先“所选总路线模型分工”后“每步 Top 3”保持 V5.7 的已确定交互。

## 测试及运行错误修复

- 历史冻结 `CandidateMatrix.theoretical.json` **未修改**。新增当前 `instruction_following` 非硬门槛策略对应的派生矩阵与 SHA256 锁；`yjr/scripts/verify_candidate_fixture.py` 检查当前策略、输入和新矩阵是否一致。
- 旧版 Node VM 测试加载 ES Module 的方式修复；它不改变浏览器的实际模块。
- 旧测试不再假设元数据事件前面一定没有别的事件。
- 修复规划模式 **模型执行列表为空时**，`getattr(..., self.models[0])` 的默认参数提前求值导致接口 502 的问题；HTTP 测试验证规划可用、`/api/v1/run` 返回拒绝执行。
- Python **455 passed、124 skipped、1663 subtests passed**（检查环境 Python 3.13；124 条中包含需要 Python 3.12 的隔离测试；本机 3.12 必须重新运行）。
- 前端 `npm test` 完整通过，包括新来源链接和 HTML 转义测试。
- 这些是容器内代码/进程内 HTTP 测试，**不是用户 Windows 机器上服务端口的真实 E2E**。

## 安装前提

- 先前已经安装 V5.6、V5.6.1、V5.7。
- 当前目录有 `syh/`、`yjr/`、`llc/`，并且存在 `yjr/data/catalog/livebench_v1_2026_06_25.json`。
- 下载 `SmartToken_V58_QualityEvidence_SYH_YJR_PATCH.zip`，上传之前请确保本地无密钥放在需要覆盖的文件中。
- **必须先备份再覆盖；不得将项目目录清空。**

## Windows PowerShell 备份并安装（整段粘贴）

```powershell
cd "$env:USERPROFILE\SmartToken_Course_Run"
$Root = (Get-Location).Path
$Patch = Join-Path $env:USERPROFILE "Downloads\SmartToken_V58_QualityEvidence_SYH_YJR_PATCH.zip"
if (-not (Test-Path -LiteralPath $Patch -PathType Leaf)) { throw "没有找到 ZIP，请检查 Downloads 路径" }
if (-not (Test-Path -LiteralPath ".\yjr\data\catalog\livebench_v1_2026_06_25.json")) { throw "当前项目没有安装 V5.7，先安装以前的补丁" }

$Backup = Join-Path $env:USERPROFILE ("SmartToken_pre_V58_" + (Get-Date -Format "yyyyMMdd_HHmmss"))
New-Item -ItemType Directory -Path $Backup -Force | Out-Null
Add-Type -AssemblyName System.IO.Compression.FileSystem
$Archive = [System.IO.Compression.ZipFile]::OpenRead($Patch)
try {
    foreach ($Entry in $Archive.Entries) {
        $Rel = $Entry.FullName.Replace("/", "\")
        if (-not $Rel -or $Rel.EndsWith("\")) { continue }
        if ($Rel -match '(^|\\)\.\.(\\|$)' -or [System.IO.Path]::IsPathRooted($Rel)) { throw "非法 ZIP 路径 $Rel" }
        $Src = Join-Path $Root $Rel
        if (Test-Path -LiteralPath $Src -PathType Leaf) {
            $Dst = Join-Path $Backup $Rel
            New-Item -ItemType Directory -Path (Split-Path $Dst) -Force | Out-Null
            Copy-Item -LiteralPath $Src -Destination $Dst -Force
        }
    }
}
finally { $Archive.Dispose() }

.\scripts\stop_services.ps1
Expand-Archive -LiteralPath $Patch -DestinationPath $Root -Force
.\scripts\start_course_mock.ps1
Write-Host "安装完成；原文件备份在 $Backup"
```

如果 ZIP 放在其他文件夹，只需修改 `$Patch`。

## 本机验收

在项目根目录执行：

```powershell
.\scripts\verify_planning_v58.ps1
```

该脚本会运行 YJR 证据锁、当前策略冻结矩阵锁、YJR/SYH Python 回归测试和前端 `npm test`。如果 PowerShell 禁止执行脚本，可以先阅读脚本内容，再用自己的允许方式执行。

再打开 `http://127.0.0.1:6007/`，`Ctrl + F5` 强制刷新，**重新提交**订单分析任务。检查：

- 三种策略最上方先写清 Direct/Split 整条路线所采用的模型及总费用；
- 展开每一步最多三个模型，第一行是本路线所选模型；
- Math/Knowledge/Multilingual 等展示按来源区分的原始成绩，可展开查证链接；
- 分数来源条件与估算费用保持可追溯，结果说明仅规划、未执行；
- 新的八维 CSV 在 `yjr/data/catalog/research-audit/YJR_7x8_evidence_coverage.csv`。

## 接下来要实现真正的 56 项同协议质量评分，缺什么？

1. 确认七个型号的**不可变版本 ID**（尤其 Haiku 4.5 历史别名）。
2. 为每个能力维度冻结具体题集、评分器、系统提示、工具框架、温度、推理努力、测试日期和重复次数。
3. 同版本/同协议批量评测。能调用的 Qwen API 可用于流程验证，但**不能代替 Claude/DeepSeek 这些不同模型自己的实测成绩**。
4. 如未获 Claude、DeepSeek 精确版本 API 或可复现实验记录，不能声称它们在全部八维“已经实测”。官方/独立原始基准可作为不同证据层，而非伪装成同一实验。
5. YJR 完成跨维度校准与置信区间后，再让 SYH 用质量下界进行多目标优化；之前不能宣称质量优先方案有真实质量保证。

> 请不要把“56 个档案字段完整”、“48 个位置有原始量化依据”和“56 个统一、可比较且已经认证的质量分”混为一谈。
