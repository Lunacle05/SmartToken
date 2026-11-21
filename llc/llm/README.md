# LLC 单任务执行与 SYH 调度接入

Node 网页与既有执行入口位于 server/。adapter.py 为当前本地 Ollama 提供冻结单任务调用回执，消息模板读取 server/prompts.js，执行使用实际 generation 参数及关闭思考模式的 Qwen 模板。

count_input_tokens 使用固定版本官方 Qwen tokenizer，对完整系统消息、用户内容和生成前缀计数。三条中英文真实回执校准为 45/56/49，与 tokenizer 一致。未知用量保持 unavailable，输出截断保留已发生用量并返回 OUTPUT_TRUNCATED。重试由 SYH Runner 控制。

预测 ID 为 qwen3-8b，实际部署为 qwen3:8b。当前 Adapter 只允许本地 Ollama，不接受任意远程供应商。新模型需逐个确认 tokenizer、ID、价格和质量规则后添加。

服务器从项目根执行 bash scripts/start-syh.sh。仓库中 SYH/YJR 位于上层根目录，服务器功能目录可同时包含 syh/、yjr/ 供现有实现复用。Web 网关的认证 POST /api/v1/run 转发冻结 RunRequest 到 SYH，返回冻结 RunResult。原有 /api/executions 保留单模型网页格式执行。
