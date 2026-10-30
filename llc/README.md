# LLC 工作区：前端 1.0 + 本地 Qwen3 LLM 接入

`frontend/` 放 SmartSpace Web 1.0 页面，`llm/` 放 Node API、提示词和 Ollama 模型说明；`ml/`、`dl/` 是后续算法的独立入口。Node 同时提供静态网页和 API，服务端通过本机 Ollama 调用 Qwen3 8B。**聊天、报告生成、任务执行是真实模型请求**；页面中的 ML 任务规划和 DL Token 预测仍使用示例数据，不能当作已经训练好的 LLC Token Predictor，也不能当作完整 SmartToken 多模型优化链路。任务执行目前对给定 `task_plans.json` 中的步骤依次调用同一个 `qwen3:8b`，记录 Ollama 返回的实际 Token 用量；没有实现 SYH 的模型分配决策、费用核算或持久化账本。目录与接口说明见 [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md)。

## 1. 在自己的电脑上启动

需要 [Node.js 20+](https://nodejs.org/en/download)、[Ollama](https://ollama.com/download)，以及足够放下并运行模型的内存或显存。此项目没有 npm 运行依赖；在 `frontend/` 执行 `npm start` 会启动 `llm/server/index.js`。

先在终端确认 `node -v`、`npm -v`、`ollama -v`。安装 Ollama 后，Windows/macOS 桌面程序通常会启动本地服务；Linux 可在一个终端运行 `OLLAMA_HOST=127.0.0.1:11434 ollama serve`。另一个终端执行：

```bash
ollama pull qwen3:8b
ollama run qwen3:8b "只回答：模型正常"
```

### Windows PowerShell

从仓库根目录执行；把密码替换成自己生成的长随机值，不要提交到 Git：

```powershell
cd llc/frontend
$env:LLM_API_URL='http://127.0.0.1:11434/v1/chat/completions'
$env:LLM_MODEL='qwen3:8b'
$env:SMARTSPACE_ACCESS_PASSWORD='在这里设置自己的长随机密码'
npm start
```

### Linux/macOS Bash

```bash
cd llc/frontend
export HOST=127.0.0.1 PORT=3000
export LLM_API_URL=http://127.0.0.1:11434/v1/chat/completions
export LLM_MODEL=qwen3:8b
read -rsp '网页访问密码: ' SMARTSPACE_ACCESS_PASSWORD; export SMARTSPACE_ACCESS_PASSWORD; echo
npm start
```

打开 <http://127.0.0.1:3000/>，浏览器登录用户名为 `smartspace`、密码为上面设置的值。Windows 示例默认也是 3000 端口。若仅需看静态原型，参见 [`frontend/README.md`](frontend/README.md) 的离线演示说明。

## 2. 从魔搭下载 Qwen3 GGUF

`ollama pull qwen3:8b` 最简单。若 Ollama 仓库下载不通，或希望明确使用千问官方[魔搭 Qwen3-8B-GGUF](https://modelscope.cn/models/Qwen/Qwen3-8B-GGUF/summary) 的 `Q4_K_M` 文件，可在 Linux / AutoDL 的项目 `llc/` 目录执行以下替代流程。该量化文件约 5 GB，预留额外空间给 Ollama 导入后的副本。

```bash
python3 -m pip install -U modelscope
mkdir -p llm/models/source
modelscope download --model Qwen/Qwen3-8B-GGUF Qwen3-8B-Q4_K_M.gguf --local_dir "$PWD/llm/models/source"
printf 'FROM %s/llm/models/source/Qwen3-8B-Q4_K_M.gguf\nPARAMETER num_ctx 8192\n' "$PWD" > llm/Modelfile.qwen3-8b
ollama create qwen3:8b -f llm/Modelfile.qwen3-8b
ollama run qwen3:8b "只回答：模型正常"
```

上面使用的是[魔搭下载 CLI](https://modelscope.cn/docs/models/download)和 [Ollama 的 GGUF Modelfile 导入方式](https://docs.ollama.com/modelfile)。如果模型文件名或仓库版本变化，以魔搭模型页实际文件为准。Windows 用户也可从模型页下载 GGUF，再把 `FROM` 改成自己电脑上的绝对路径。

## 3. 租用 AutoDL 显卡并运行

1. 在 [AutoDL 控制台](https://www.autodl.com/)注册并进入「我的实例」→「租用新实例」。按可用库存选择地区、按需计费、单卡 NVIDIA GPU 和 Linux 镜像；先查看显存、内存、数据盘及每小时价格。Q4_K_M 权重约 5 GB，还需上下文和运行开销，建议从 **12 GB 及以上显存**的卡试起；24 GB 卡对 8192 上下文更宽裕。价格和库存随时变化，以创建页面为准。实例显示「运行中」会计费，不用时及时关机。[AutoDL 创建实例说明](https://www.autodl.com/docs/quick_start/) · [GPU 选型](https://www.autodl.com/docs/gpu)
2. 实例启动后，从控制台复制 **该实例**的 SSH 命令和密码；不要使用本仓库或别人的旧连接信息。连接后执行 `nvidia-smi` 确认显卡。AutoDL 的数据盘通常是 `/root/autodl-tmp`，模型和仓库建议放在这里。[SSH 文档](https://www.autodl.com/docs/ssh/) · [磁盘说明](https://www.autodl.com/docs/env)
3. 安装 Node.js 20+ 和 [Ollama Linux 版](https://docs.ollama.com/linux)，确认 `node -v`、`ollama -v`。克隆代码，在一个终端启动只监听本机的 Ollama；若已有 Ollama 服务运行，无需重复启动：

   ```bash
   cd /root/autodl-tmp
   git clone https://github.com/Lunacle05/SmartToken.git
   cd SmartToken/llc
   mkdir -p llm/models/ollama
   OLLAMA_MODELS="$PWD/llm/models/ollama" OLLAMA_HOST=127.0.0.1:11434 OLLAMA_NO_CLOUD=1 ollama serve
   ```

4. 在另一个终端先进入 `/root/autodl-tmp/SmartToken/llc`，用第 2 节的魔搭方法导入模型，或执行 `ollama pull qwen3:8b`；用 `ollama ps` 和一次 `ollama run qwen3:8b "你好"` 检查。然后启动前端：

   ```bash
   cd /root/autodl-tmp/SmartToken/llc/frontend
   export HOST=127.0.0.1 PORT=6006
   export LLM_API_URL=http://127.0.0.1:11434/v1/chat/completions
   export LLM_MODEL=qwen3:8b
   read -rsp '网页访问密码: ' SMARTSPACE_ACCESS_PASSWORD; export SMARTSPACE_ACCESS_PASSWORD; echo
   npm start
   ```

5. 在 AutoDL 实例的「自定义服务」找到 **6006 的 HTTPS 地址**并访问。浏览器会要求输入用户名 `smartspace` 和刚设的访问密码。AutoDL 为实例映射 6006/6008，实际 URL 每个实例不同。[端口说明](https://www.autodl.com/docs/port/)；若不使用公网地址，可以用 [SSH 隧道](https://www.autodl.com/docs/ssh_proxy/)在本机访问。演示期间保持两个进程运行；想退出 SSH 后继续运行，可用 `screen`/`tmux` 守护会话或配置服务管理器。实例关机后进程需重启，数据是否保留及计费以 AutoDL 控制台说明为准。

Ollama 只应监听 `127.0.0.1:11434`，不要把 11434 端口公开映射。Node 服务对网页与 API 使用同一个 HTTP Basic 密码；若部署给多人长期使用，还需补充账户、限流、数据持久化和访问审计。**仓库不包含模型权重、SSH 密码或网页密码。**

## 4. 修改参数与提示词

参数在启动 Node 前设置为环境变量，修改后重启服务：

| 环境变量 | 默认 | 说明 |
| --- | ---: | --- |
| `LLM_TEMPERATURE` | `0.25` | `0–2`；降低可使报告和任务输出更稳定 |
| `LLM_CHAT_MAX_TOKENS` | `2048` | 单次聊天输出上限 |
| `LLM_REPORT_MAX_TOKENS` | `4096` | 报告输出上限，过小会截断 JSON |
| `LLM_EXECUTION_MAX_TOKENS` | `2048` | 每个任务步骤输出上限 |

例如 `export LLM_TEMPERATURE=0.1 LLM_REPORT_MAX_TOKENS=3072`；PowerShell 用 `$env:LLM_TEMPERATURE='0.1'`。Node 会将这些参数发送到 Ollama 的 OpenAI 兼容 `/v1/chat/completions`。参数代码见 [`llm/server/index.js`](llm/server/index.js)；聊天、报告、任务执行的系统提示词分别在 [`llm/server/prompts.js`](llm/server/prompts.js)。编辑后重启 Node 并运行 `npm test`。报告提示词中的 JSON 字段名不要随意删除，否则解析会失败。上下文长度通过 Ollama Modelfile 的 `PARAMETER num_ctx` 控制；它与每次回答的输出上限不同。[Ollama Modelfile 参数表](https://docs.ollama.com/modelfile)

## 5. 验证与接口边界

```bash
cd llc/frontend
npm test
```

测试覆盖任务计划校验、前端聊天/报告/执行服务、Ollama 兼容接口和实际 Token 字段。浏览器中可依次尝试聊天、生成报告、在「任务与 Token 分析」页执行示例计划。报告中真实质量/节省指标尚无数据源时保持空值，不能用模型生成的数字替代实测数据。

本版本是 **前端 1.0 + 单模型本地接入**。`frontend/js/config.js` 的 `DEMO_MODE=true` 表示 ML/DL 计划与预测仍是演示；`LLM_DEMO_MODE=false`、`EXECUTION_DEMO_MODE=false` 表示聊天、报告、执行请求真实 Node API。与 LY、YJR、SYH 的正式 V1.0 JSON 接口联调说明见 [`frontend/docs/FRONTEND_ML_DL_INTEGRATION.md`](frontend/docs/FRONTEND_ML_DL_INTEGRATION.md)。完整 LLC Token Predictor、多候选模型 Adapter、费用与质量评估还需要按仓库根目录 V1.7 分工文档继续实现。
