# LLM 模块

这里放 Node 模型服务、提示词和 Ollama 模型的配置说明。`server/index.js` 同时提供 `../frontend/` 的静态页面与 API；`server/local-executor.js` 按已验证的任务计划执行子任务，实际 Token 数读取 Ollama 返回的 `usage`；`server/prompts.js` 集中管理聊天、报告和执行提示词。

从 `../frontend/` 执行 `npm start` 启动。需要 `LLM_API_URL=http://127.0.0.1:11434/v1/chat/completions`、`LLM_MODEL=qwen3:8b` 和 `SMARTSPACE_ACCESS_PASSWORD`。模型权重不进入 Git；AutoDL 实例上保存在 `/root/autodl-tmp/smarttoken/llm/models/ollama/`，留一份原始 GGUF 在 `llm/models/source/` 供重建模型使用。

`LLM_TEMPERATURE` 与三个 `LLM_*_MAX_TOKENS` 通过环境变量设置；提示词编辑 `server/prompts.js`。修改参数或提示词后重启 Node。上下文长度在 AutoDL 的 `llm/Modelfile.qwen3-8b` 中设置，修改后需要重新执行 `ollama create`。不要把 11434 公开映射，也不要将密码文件提交到仓库。

当前仅有单个 `qwen3:8b` 模型，且任务执行记录在 Node 内存里。多模型选择、费用核算和持久化账本属于后续联调，不应从当前界面推断已经完成。
