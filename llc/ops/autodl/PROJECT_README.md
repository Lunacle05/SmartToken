# SmartToken 实例目录

项目根目录：`/root/autodl-tmp/smarttoken`。

```text
smarttoken/
├── frontend/       网页、浏览器 JS、npm start 与测试
├── llm/            Node API、提示词、Ollama 模型与 Modelfile
├── ml/             未来的任务拆分/分类算法（目前只有说明）
├── dl/             未来的 Token Predictor（目前只有说明）
├── docs/           架构与接口说明
├── config/         前端参数与仅 root 可读的网页密码
├── scripts/        启动、停止、状态、调试说明
├── logs/           当前运行日志
├── run/            进程 PID 文件
└── runtime/        Node.js 运行程序
```

## 常用命令

```bash
cd /root/autodl-tmp/smarttoken
bash scripts/start.sh        # Ollama + Node 前端
bash scripts/status.sh       # 进程、模型与端口
bash scripts/stop.sh         # 只停止 Node 前端
bash scripts/stop.sh all     # 全部停止
```

Node 前端监听 `127.0.0.1:6006`，AutoDL 的「自定义服务」提供相应 HTTPS 地址。Ollama 只监听 `127.0.0.1:11434`；`qwen3:8b` 的模型仓库在 `llm/models/ollama/`。网页和 API 需要 HTTP Basic 登录，用户名 `smartspace`，密码只存于 `config/smartspace-access.env`。请勿将密码或模型权重提交 Git。实例重启后再次运行 `bash scripts/start.sh`。

## 修改与调试

- 生成温度、聊天/报告/执行输出上限：编辑 `config/frontend.env`，重启前端。
- 聊天、报告、子任务系统提示词：编辑 `llm/server/prompts.js`，重启前端。
- 模型上下文长度：编辑 `llm/Modelfile.qwen3-8b`，按 `scripts/README.md` 重建模型。
- 错误日志：`tail -n 60 logs/frontend.log`、`tail -n 60 logs/ollama.log`。
- 显卡状态：`nvidia-smi`；模型状态：`bash scripts/status.sh`。
- 代码测试：`cd frontend && PATH=/root/autodl-tmp/smarttoken/runtime/node-v24.22.1-linux-x64/bin:$PATH npm test`。

完整的前台 Node 启动、停止和模型调试命令见 `scripts/README.md`。模块边界和 ML/DL 接入顺序见 `docs/ARCHITECTURE.md`。

## 当前功能边界

聊天、报告生成和按导入 TaskPlan 执行任务调用真实 Qwen3；ML 拆分与 DL Token 预测页面仍使用演示数据。执行结果只保存在当前 Node 进程内。后续算法放到各自的 `ml/` 与 `dl/` 目录，并在接口验收后再关闭演示开关。
