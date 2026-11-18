# SYH 服务器集成记录

2026-11-18。基于服务器 /root/autodl-tmp/smarttoken 的已复现版本，合并仓库原有 SYH 求解器、Runner、持久化账本与 YJR Catalog，并增加 LLC 本地模型单任务 Adapter。

## 已落地

- llc/optimization/solver.py 已替换占位入口，导入唯一 SYH 核心，四参数入口及冻结 JSON V1.0 保持可用。
- syh.team_integration:create_service 绑定真实 ML 规划、DL v3 指令预测、YJR 筛选、Qwen 实际执行、Token 计数和 SQLite。
- LLC 消息模板沿用 llm/server/prompts.js。Adapter 返回带模型/任务/请求 ID 的真实用量、延迟和错误，截断保留用量，异常回执保持未知。
- 官方 tokenizer 固定在 Qwen/Qwen3-8B 的 b968826d9c46dd6066d109eabc6255188de91218，两个文件均校验 SHA-256。三个中英文实测计数为 45、56、49，与 Ollama provider 回执一致。
- SYH API 已监听 127.0.0.1:8200。既有网页网关的认证 POST /api/v1/run 转发冻结 RunRequest，返回 RunResult。网页旧 /api/executions 继续使用原网页格式单模型执行器。
- 当前账本位于服务器 logs/syh-real.sqlite3。完整请求防重、快照和拒绝记录已写入并对账。

## 默认配置与实测范围

当前只绑定实测可调用的 qwen3:8b，预测 ID 为 qwen3-8b。本地 Ollama 无逐 Token API 账单，因此 Catalog 中这两项单价为零。GPU 租金单独核算。这个模型无法构成多模型商业成本对照，同价规则自然偏向 Direct。

Qwen 缺少 YJR 目录维度质量评分，默认质量规则拒绝未知分数。服务器保持 SMARTTOKEN_INTEGRATION_ALLOW_UNKNOWN_QUALITY=0。

首轮对十个不同英文任务请求和两个 Split Runner 验收计划进行默认模式检查。一个英文质数请求和两个 Split 验收计划在质量门槛返回不可行，其余九个英文请求被 ML 标为待复核。12 个请求均保存拒绝结果，provider_calls=0，账本全部自洽。后续授权进程的真实生成结果见下文。

先前组件校准的三次真实 Ollama 调用用于输入计数验证，证据在 tokenizer-calibration.json。上一轮真实单模型网页执行证据保存在服务器 outputs/reproduction-20261118-01/。

## 验证证据

[server-integration-2026-11-18/](server-integration-2026-11-18/README.md) 保存服务器结果。

- LLC 完整 Python 回归为 25 + 142 + 74，共 241 项通过。
- SYH 完整 99 项测试通过，统一测试、HTTP、性能、预算压力和手算五项验收通过。
- 合并后四组前端测试通过。
- 实际网关验证了认证 401、正常请求转发、重复请求复用及零调用账本对账。
- 新增兼容入口和单任务 Adapter 的 8 项变更回归通过。

## 预测上下文口径

原 LLC pipeline 的 ready/pending 状态保持原设计。新的 RunService 仅接受 audit.status=ok 的 ML 计划，从任务指令及原始 Prompt 预测输出长度。尚未生成的上游输出属于未知值，调用前的预测矩阵将 input_includes_context 设为 false，按预测输出计转移开销，Runner 按生成上限预留后续费用。

predictor_version 追加 instruction-only-context-forecast-v1，标明这是根据现有指令产生的执行前估计。后续实际调用会传递真实上游输出并重新计数，可能因窗口或预算不足而停止。这一输入分布仍需用真实拆分任务校准。

## 部署与复现

服务器已经部署 SYH/YJR 代码。仓库中二者位于根目录，独立功能部署时需将 syh/、yjr/ 同步到服务器项目根部。服务器配置继续从 config/runtime.env 加载。

```bash
cd /root/autodl-tmp/smarttoken
# 下载或离线拷贝两个固定版本 tokenizer 文件
/root/autodl-tmp/smarttoken-ml-venv/bin/python scripts/download_qwen_tokenizer.py
# 默认严格质量模式
bash scripts/start-syh.sh
# 另一个终端启动带 SYH 转发的网页
bash scripts/start-web.sh
```

已运行的端口启动前先检查进程。原接入文件备份位于 outputs/syh-merge-20261118/before-merge.tar。实例重启后需按配置恢复服务。

批量真实调用验收入口为 python -m syh.verify_live_integration --output-dir 一个新目录。该命令可能实际调用模型，使用当前质量策略。它会记录 ML/DL 自动路径和明确标记的 Split Runner 专项场景。当前默认质量检查下调用数为零。

## 授权后的真实验收及剩余事项

首轮自动审批因缺少明确授权拒绝了未知质量例外。随后用户明确要求继续，已仅在独立联调进程启用 SMARTTOKEN_INTEGRATION_ALLOW_UNKNOWN_QUALITY=1，真实回执和结果见 [授权联调证据](authorized-live-2026-11-18/README.md)。

最新批次三条 ML/DL 自动 Direct 链路和两个经审核的 Split Runner 专项均完成，7 次调用的 Token 计数和账本一致。独立核查四个场景通过，一个两期复利回答错误，原始结果已保留。质量分数继续缺失，quality_check_passed 保持 null。ML needs_review 门槛仍生效。

11/17 的至少十条完整真实端到端、真实 Split 及多模型价格/质量对比尚未验收，30 条 A/B/C 正式实验仍待团队共同完成。
