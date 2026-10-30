# AutoDL 运行命令

实例目录：`/root/autodl-tmp/smarttoken`。启动脚本使用本机 11434 的 Ollama、6006 的 Node 前端。模型文件和访问密码均保存在实例内，不提交到 Git。

```bash
cd /root/autodl-tmp/smarttoken
bash scripts/start.sh          # 启动 Ollama + 前端
bash scripts/status.sh         # 查看进程、模型、端口
bash scripts/stop.sh           # 只停前端
bash scripts/stop.sh all       # 前端和 Ollama 都停
```

单独控制：`bash scripts/start.sh ollama`、`bash scripts/start.sh frontend`、`bash scripts/stop.sh ollama`。进程通过 `nohup` 留在后台，退出 SSH 不会停；实例关机后需要重新启动。前端的 HTTP Basic 用户名是 `smartspace`，密码在权限为 600 的 `config/smartspace-access.env`；请勿把它复制到公开仓库。6006 的公网 HTTPS 链接在 AutoDL 控制台「自定义服务」中查看。

## 直接运行 Node 前端（用于看错误日志）

先启动 Ollama，再在前台启动 Node：

```bash
cd /root/autodl-tmp/smarttoken
bash scripts/stop.sh frontend
bash scripts/start.sh ollama
set -a
. config/frontend.env
. config/smartspace-access.env
set +a
export HOST=127.0.0.1 PORT=6006
export LLM_API_URL=http://127.0.0.1:11434/v1/chat/completions
runtime/node-v24.22.1-linux-x64/bin/node llm/server/index.js
```

前台按 `Ctrl+C` 停止。后台运行时用 `bash scripts/stop.sh frontend`。如果想用 `npm start`，先运行 `export PATH=/root/autodl-tmp/smarttoken/runtime/node-v24.22.1-linux-x64/bin:$PATH`，再 `cd frontend && npm start`；同样需要上述环境变量。

## LLM 调试

```bash
cd /root/autodl-tmp/smarttoken
bash scripts/status.sh
tail -n 60 logs/ollama.log
tail -n 60 logs/frontend.log
curl -sS http://127.0.0.1:11434/api/tags
OLLAMA_HOST=127.0.0.1:11434 /usr/local/bin/ollama run qwen3:8b '只回答：模型正常'
```

如果 `ollama ps` 显示 CPU 而非 GPU，先运行 `nvidia-smi` 检查显卡，再查 Ollama 日志。浏览器聊天失败时，先检查 `status.sh` 的 11434 是否为 200、6006 是否为 401，再看 `logs/frontend.log` 中的错误。Node 服务只调用 `127.0.0.1:11434`，不要公开 Ollama 端口。

调模型时编辑 `config/frontend.env`：`LLM_TEMPERATURE` 为生成温度；三个 `*_MAX_TOKENS` 分别控制聊天、报告、每个子任务输出上限。编辑后运行 `bash scripts/stop.sh frontend && bash scripts/start.sh frontend`。提示词在 `llm/server/prompts.js`，修改后同样重启前端。上下文长度在 `llm/Modelfile.qwen3-8b` 的 `PARAMETER num_ctx`，修改后执行 `OLLAMA_MODELS=/root/autodl-tmp/smarttoken/llm/models/ollama ollama create qwen3:8b -f llm/Modelfile.qwen3-8b`，再重启 Ollama；模型导入可能需要几分钟。报告 JSON 字段名不要随意删除，修改后在 `frontend/` 运行 `npm test` 并实际生成一份报告。
