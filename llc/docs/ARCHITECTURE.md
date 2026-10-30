# SmartToken LLC 目录与接口

## 目录职责

| 目录 | 内容 | 当前状态 |
| --- | --- | --- |
| `frontend/` | HTML/CSS/浏览器 JS、页面测试、`npm start` 入口 | 前端 1.0 可运行 |
| `llm/` | Node API、提示词、任务执行器；AutoDL 上另存 Ollama 模型 | Qwen3 8B 单模型已接入 |
| `ml/` | TaskPlan 生成和维度分类算法 | 预留，未接入 |
| `dl/` | Token Predictor、训练与推理算法 | 预留，未接入 |
| `ops/autodl/` | AutoDL 启动、停止、状态脚本与运行说明 | 可在当前实例使用 |

AutoDL 实例根目录为 `/root/autodl-tmp/smarttoken/`，与 GitHub 的 `llc/` 对应。实例另有 `config/`（环境变量及仅 root 可读的密码文件）、`logs/`（当前日志）、`run/`（PID）、`runtime/`（Node 二进制）；这些运行时内容不属于源代码。模型权重只在实例的 `llm/models/`，GitHub 只放代码与说明。

## 当前数据流

```text
浏览器 frontend/
  └─ 同源 HTTP 请求 → llm/server/index.js:6006
       ├─ 聊天/报告/任务执行 → Ollama 127.0.0.1:11434 → Qwen3 8B
       └─ ML/DL 网关 → 待接入的算法服务
```

`frontend/js/config.js` 中的 `LLM_DEMO_MODE=false`、`EXECUTION_DEMO_MODE=false` 表示聊天、报告、执行使用真实 Node API。`DEMO_MODE=true` 表示 ML/DL 仍是演示数据。任务执行目前使用导入的 `task_plans.json`，按依赖顺序调用同一个 Qwen3；没有自动模型分配。服务重启后，内存中的执行记录会消失。

## 后续 ML/DL 接入

1. ML 服务生成真实 TaskPlan，按 `frontend/docs/FRONTEND_ML_DL_INTEGRATION.md` 校验结构。把服务地址配置为 `ML_PLAN_SERVICE_URL`，然后再关闭 ML 演示开关。
2. DL 服务对 `subtask_id × model_id` 预测 Token；通过 `DL_TOKEN_SERVICE_URL` 和 `DL_MODEL_POOL_SERVICE_URL` 接入。预测值必须与模型实际返回的 usage 分开标记。
3. 与 LY/YJR/SYH 的 V1.0 契约联调后，再把优化决策与多模型执行接入。正式链路中的模型选择、预算和重试由 Runner 决定，LLM 模块只负责调用和返回用量。

不要在 `frontend/` 内存放训练数据或权重，不要把模型、缓存、密码写入 Git。接口变更先更新契约和测试，再改页面。
