# LY 与 LLC / YJR / SYH 的真实接口及责任边界

**本次只修改 GitHub 仓库的 `ly/` 目录。** 本地整仓预览里的 `llc/`、`yjr/`、`syh/`、`wyp/` 是用户上传的原文件，未改一个字节。

## A. LLC → LY（可按现有接口直接连接）

LLC Node 网关已有 `POST /api/plans`，从环境变量 `ML_PLAN_SERVICE_URL` 转发。

从仓库根目录启动冻结 V5（原始大模型文件齐全时）：

```bash
python ly/scripts/preflight_delivery.py --strict-runtime
python ly/scripts/serve.py --backend v5 --splitter rule --host 127.0.0.1 --port 8101
```

在 LLC 进程设置：

```text
ML_PLAN_SERVICE_URL=http://127.0.0.1:8101/plans
ML_SERVICE_API_KEY=<与 LY_API_KEY 相同的值，如果启用了鉴权>
```

LLC 对 LY `/plans` 发送示例：

```json
{"prompt_id":"P001","original_prompt":"先总结资料，再给出三个要点。","input_refs":[]}
```

LY 返回 `schema_version=1.0`、`plans[].subtasks[]`、`step_id`、`prompt_template`、`dimensions`、`dimension_confidence`、`context_from`。原始 RunRequest 使用另一个端点 `POST /task-plan`，返回原始 `TaskPlan v1.0`，包括 `direct_task` 与 `subtasks`。

**已知契约限制**：LLC 的 `input_refs` 非空材料尚不支持，返回 `MATERIAL_NOT_SUPPORTED`，不静默丢附件。LLC 早期页面配置含 Demo 选项；是否切换真实请求由 LLC 组决定，本次不改他们代码。

**全零维度**：八维全0是可能合法的预测，但冻结下游契约不接受空 `dimensions`。LY 会返回 `CLASSIFICATION_EMPTY_OR_UNKNOWN`，不会伪造 Instruction Following=1；下游必须采用已沟通的 Sidecar 或正式更新契约后才能执行全零任务。

## B. SYH Runner 注入（已有真实入口）

SYH 仓库自带 `syh.app.runtime_api:create_application` 工厂，配置 `SMARTTOKEN_SERVICE_FACTORY` 以获取 RunService。LY 提供：

```text
SMARTTOKEN_SERVICE_FACTORY=ly.integration.service_factory:create_service
SMARTTOKEN_LY_BACKEND=v5
```

当且仅当实际 Provider 和 Token 回调就绪时，再设置：

```text
SMARTTOKEN_TOKEN_PREDICTOR=package.module:callable
SMARTTOKEN_EXECUTION_ADAPTER=package.module:callable
SMARTTOKEN_BUILD_MESSAGES=package.module:callable
SMARTTOKEN_COUNT_INPUT_TOKENS=package.module:callable
```

上述 callback **不是**占位示例的自动实现，不能用随意写的 Mock 作为真实执行。LY 复用 `ly.integration.service_factory` 和 SYH 原生 `RunService`，不会创建第二个 Runner。SYH 的真实执行依赖 YJR 与 LLC 的可调用模型，当前同仓配置尚未验收。

## C. YJR 筛选（现状为真实阻塞）

YJR 提供 `RealCatalog` / `filter_candidates`，但源 ZIP 里模型目录标记为不可调用，而且质量快照与配置哈希存在冲突。**本次不修改 YJR 的任何文件，不把不可调用模型改成 true，也不移除哈希校验。** 团队须提供已验证、可调用 Provider 及匹配的质量证据后，SYH 的完整真实执行才可能通过。

## D. 合规防回退

- 官方 V5 是唯一默认，研究后端必须显式选择。
- Candidate C / Best8 / Hybrid-H1 保留独立权重、Tokenizer 和阈值。
- 任务分类是任务需求，不可把 YJR supports_tools 作为 Agents Gold。
- 任务规划与八维原始请求分类是两件事，不能以子任务标签覆写原始请求标签。
- `TaskPlan V1.0` 的 `output_type` 当前仅支持 `text`。图片/文件输出需要团队升级协议，不能静默伪造。
- LY 本地 HTTP 对接 ≠ SYH/LLC/YJR 真实 Provider 已联调成功。
