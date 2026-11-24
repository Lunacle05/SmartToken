# SmartToken V5.6.1：八维能力依据可读化补丁

## 本次解决的问题
本补丁针对 V5.6 客户报告和路线分析中的技术化表格：
- 移除主表中的 `provisional`、`benchmark_points`、`not_published_for_exact_version` 等内部枚举；
- 将“状态与缺口 / 原始官网能力指标”改为“候选模型 / 相关能力表现 / 预计费用 / 比较结论”；
- 每个 T1—T4 先说明**当前任务需要的能力维度**，并用中文展示相关官网基准的原始成绩；
- 历史同口径评分与官网原始基准明确区分，不会把 GDPval-AA 的 1846 分伪装成 Knowledge 的 0—100 评分；
- 官网来源、测试条件、模型质量验证范围保留在“查看官网依据与质量说明”中；
- 同步调整规划报告页面、Markdown 和 PDF 的用户可读描述。

## 核心研究结论
这次只改**可读性和证据呈现**，没有为模型伪造八维评分。
V5.6 以前的七模型八维数据依然只有少量同口径历史数值，
厂商各类基准的测试题、工具、模型版本与分数尺度不一致。
八维评分体系应该先统一基准、评测条件、能力映射及验证规则，再驱动 SYH 质量优化。

每个模型应有八维**档案**；每个子任务只呈现它实际需要的维度。
没有某一基准的公开成绩，不等于模型没有该能力。
不可比较的基准成绩不能证明模型通过质量门槛。

## 安装前提
- 已安装 V5.6 官方八维证据补丁。
- 当前项目根目录为 `C:\Users\Lucinda\SmartToken_Course_Run` 或你自己的实际路径。
- 不需要模型 API Key。先停止服务、备份文件，再覆盖补丁。

## Windows PowerShell 安装
在 PowerShell 中执行，先修改 `$Patch` 到你下载 ZIP 的真实路径：

```powershell
cd "$env:USERPROFILE\SmartToken_Course_Run"
$Root = (Get-Location).Path
$Patch = "$env:USERPROFILE\Downloads\SmartToken_V561_Capability_Evidence_UI_PATCH.zip"
if (-not (Test-Path -LiteralPath $Patch)) { throw "找不到补丁 ZIP，请检查路径" }

$Backup = Join-Path $env:USERPROFILE ("SmartToken_UI_backup_" + (Get-Date -Format "yyyyMMdd_HHmmss"))
$Files = @(
    "llc/frontend/js/core/formal-routes.js",
    "llc/frontend/js/pages/report-detail-page.js",
    "llc/frontend/js/services/markdown-export.js",
    "llc/frontend/js/services/pdf-export.js",
    "llc/frontend/css/reports.css"
)
foreach ($Rel in $Files) {
    $Src = Join-Path $Root $Rel
    if (Test-Path -LiteralPath $Src) {
        $Dst = Join-Path $Backup $Rel
        New-Item -ItemType Directory -Path (Split-Path $Dst) -Force | Out-Null
        Copy-Item -LiteralPath $Src -Destination $Dst -Force
    }
}
.\scripts\stop_services.ps1
Expand-Archive -LiteralPath $Patch -DestinationPath $Root -Force
.\scripts\start_course_mock.ps1
```

重启后在浏览器按 `Ctrl+F5`，建议**重新提交一次任务并生成新报告**。
以前已经保存的报告如果没有完整候选证据字段，无法自动恢复缺失数据。

## 复核
```powershell
cd "$env:USERPROFILE\SmartToken_Course_Run\llc\frontend"
node tests/candidate-evidence-v561.mjs
npm test
```

## 已验证
- 新增可读性、来源域名与 HTML 转义测试：通过。
- 前端全套 `npm test`：通过。
- JS 语法检查：通过。
- Windows 现场运行和 PDF 文件的真实视觉验收：尚未验证。

## 限制
- 没有修改 YJR 原始质量评分和 SYH 计算逻辑；
- 没有补齐缺失的八维统一数值；
- 不代表质量优先已能在数据不足时给出真正质量最优推荐；
- 不代表模型实际执行、答案质量或真实账单已经验证。
