# SmartToken 课程演示运行手册

## 1. 环境要求

- Windows 10/11 或 Windows Server 2019+。
- Python 3.12（建议使用项目内 `.venv`）。
- Node.js 20+。
- 至少 4 GB 可用内存；首次加载 LY/LLC 权重会占用较多内存。
- 本地不需要 Ollama 或任何外部 LLM 服务；课程 Mock 只模拟最后生成。

## 2. 安装

在仓库根目录执行：

```powershell
.\.venv\Scripts\Activate.ps1
python -m pip install -r llc\requirements-recommendation.txt pytest
```

如尚未准备 LLC Encoder / Qwen tokenizer，先运行：

```powershell
python llc\scripts\download_encoder.py
python llc\scripts\download_qwen_tokenizer.py
```

## 3. 环境检查

```powershell
.\scripts\check_environment.ps1
```

输出中所有布尔值应为 `true`，并显示 Python 3.12 和 Node 20+ 版本。

## 4. 旧版 SYH 演示服务（可选，不是新版独立页面）

```powershell
.\scripts\start_syh_demo.ps1
```

旧脚本仍可用于后端 Mock 接口验证。新版网页不再提供「SYH Demo 情景模拟」侧边栏入口；无需额外打开 SYH 专页。统一工作台入口见第 5 节。

## 5. 启动四人课程 Mock

```powershell
.\scripts\start_course_mock.ps1
```

脚本会启动：

1. LY 八头真实分类与 Data B ML 拆分服务（`127.0.0.1:8101`）。
2. SYH Demo API（`127.0.0.1:8200`）。
3. 四人课程 Mock API（`127.0.0.1:8202`）。
4. 集成 Web（`127.0.0.1:6007`）。

浏览器打开：

```text
http://127.0.0.1:6007/index.html
```

用户名：`smartspace`  
密码：脚本输出中的 `Local access password`。

## 6. 输入 Prompt

在统一工作台的输入框中输入任意中文或英文任务，例如：

```text
请先计算增长率，然后用中文解释这个增长率。
```

先比较省钱 / 均衡 / 质量三种偏好，选择其中一个，再点击“执行所选策略”。页面会显示：

- LY 生成的任务拆分。
- YJR 筛选出的候选模型。
- LLC 预测的预计 Token。
- SYH 选择的 Direct 或 Split 方案。
- 每个子任务分配的模型。
- 最后一步的合成生成结果，且明确标记为 `[COURSE_MOCK]`。

## 7. 查看原始 DAG、路线 DAG、逐任务模型与 Token

在统一工作台完成分析后，无需切换到另一个网页：

1. **LY 原始 TaskPlan**：显示 ML/规则拆分后的实际 `depends_on` 箭头，如 `T1 → T2/T3 → T4`；独立任务不画假边。此时尚未进行模型分配，显示「待分配」。
2. **三种优化偏好同屏对比**：省钱、均衡、质量卡片里逐任务列出 `subtask_id`、`model_id`、`input_tokens_est`、`output_tokens_est` 和依赖。若三种偏好实际选中相同分配，界面明确声明同一路线，绝不补三套虚假数据。
3. **选中路线的 DAG + 完整矩阵**：每个 DAG 节点显示对应模型和预测输入/输出 Token，下面的表格显示完整任务文本、能力标签、依赖与 `input_refs`。
4. **执行结果**：按真实执行 View 中的任务步骤展示 DAG 和最新尝试，并保留全部重试及规划/汇总开销供审计；实际 Token 只在可靠 Provider 回执存在时显示，课程 Mock 下显示未知。
5. **运行记录与报告**：保存同一次任务的 LY 原始 DAG、所选策略路线及每步预测/实际 Token；分析详情页只读取当前会话，不再手工生成第二份重复报告。

如果 LY 返回 `DIRECT`，只会有一个节点、没有依赖箭头；这不是 DAG UI 失效。如果 LY 提议了 `SPLIT` 但 SYH 最终选 `DIRECT`，页面会并列解释两者的区别。

如需从接口检查完整审计回执，可访问：

```text
http://127.0.0.1:8202/api/v1/runs/{request_id}/view
```

## 8. 导出结果

在页面右上角点击“导出”按钮，可下载 JSON 结果。导出内容包含：

- 运行摘要：`request_id` 和 `status`
- ExecutionView 1.1 安全投影
- 课程 Mock 的 `simulated_final_answer`
- 模式、来源标识、模型、预计 Token、attempt、费用与状态

导出不包含原始 Prompt、TaskPlan、CandidateMatrix 或 PredictionMatrix。

## 9. 关闭服务

```powershell
.\scripts\stop_services.ps1
```

该脚本只停止由启动脚本记录的进程，不会影响其它服务。

## 10. 统一任务工作台与动态报告（新版）

- 首页 `index.html` 统一展示四人协同的分析、三种偏好比较、LY 原始依赖 DAG、所选路线 DAG、逐任务模型与 Token、执行和记录入口。
- 旧版 `demo.html` 已退役并跳转首页，「SYH Demo 情景模拟」从导航中移除；**只移除重复网页，SYH 的优化器与后端 API 不会删除**。
- `real.html` 已退役，旧书签将跳转首页，不再保留独立的“Real 执行审计”表单。
- `reports.html` 不再自动加载固定客服优化样例；预览成功后会生成一条分析记录，按策略执行后会再生成运行记录。
- 三种优化偏好并不是三个独立模型。仅当后端返回不同物理路线时才能声称有三种分配结果。质量证据不足时偏好可能得到完全相同的路线。
- 选择方案时，会将 `quality_priority` 写入正式的 V1.0 请求约束；若偏好改变，会使用新的 `request_id`，执行前再次请求预览。`/run` 仍按同一约束重新计算 Top-1，UI 对比预览与实际分配，并在报告中记录是否一致。**没有引入虚假的 route lock 字段。**
- 若 Provider 用量没有完整回执，Actual Token / Actual 费用始终保留未知。课程 Mock 仍然标识 `[COURSE_MOCK]`，不能当作真实回答。
- 由于仓库默认只配置可调用的 qwen3-8b，其他候选模型仅可展示相关对照证据，不会被错误标为已实际执行。

部署注意：只覆盖 `C:\Users\Lucinda\SmartToken_Course_Run` 下同路径文件；重新启动这个目录的服务。如 6007 仍提供旧 JS，必须先确认监听进程和静态目录，不能仅凭 Ctrl+F5 判定为缓存。可访问 `http://127.0.0.1:6007/js/pages/chat-page.js` 检查首行是否含 `SmartSpace conversation workbench`。不要把旧 `SmartToken_Course_Integrated` 当成部署目录。

专项改动、真实数据边界、回归测试及逐文件归属见 `docs/SMARTSPACE_DAG_PER_STEP_V4.md`。
