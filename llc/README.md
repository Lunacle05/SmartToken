# SmartToken：执行前规划与 Token 预测

更新：2026-11-21。此 `llc/` 目录包含网页、Node 网关、本地 ML/DL 模型与 SYH 推荐后端，可独立复制运行，不依赖仓库外层的组员目录。

输入 prompt，可附文件；系统给出 Direct 参考预测，并在规划与质量约束通过时比较 Direct / Split 方案。**默认仅规划，不执行用户任务，也不调用收费生成模型。** 实际 Token、实际费用、实际质量与真实节省始终未知。

## 当前功能与边界

- 本地 ML 规划器判断任务拆分与能力维度；本地 DL 回归器预测输出 Token。
- 在线推荐使用 `planner-coverage-midpoint` 与 `token_predictor/no-labels`，候选来自冻结历史 bundle 的五个参考型号。
- 五个参考型号不是五个已部署或可调用的大语言模型；本版本不下载这些生成模型。
- Reference 表对完整输入给出五型号 Direct 预测；即使任务计划待复核，也可显示带限制说明的参考结果。
- Strict 推荐还需通过规划审核、历史质量门槛、预算、上下文与输出限制；无可行方案时保留空结果与原因。
- 公共 benchmark 证据保留来源、原始量表与设置；不会转换成新任务质量保证，也不会补造缺失能力分。
- 历史校正只在匹配的模型、模板和任务范围内应用；不是对新请求的预测区间或覆盖率保证。

支持 TXT、MD、CSV、JSON、PDF、DOCX、XLSX、PNG、JPEG。上传的是文件内容，不是服务器路径或外部链接。扫描 PDF / 图片需要本地 OCR；图像理解、公式缓存与不完整提取会标记待复核。文件限制与安装说明见 [运行指南](docs/RUNNING.md)。

## 架构

```text
浏览器 prompt + 文件
        │
        ▼
Node 网关 127.0.0.1:6006  ── Basic 登录 / PLAN_ONLY=1
        │ POST /api/v1/recommendations
        ▼
FastAPI 127.0.0.1:8211
        ├── 文件提取与本地 OCR
        ├── ML planner + 冻结多语 Encoder
        ├── DL no-labels Token predictor + 历史校正
        └── 参考预测 / 严格可行性筛选 / 路由排序
```

小型 ML/DL 权重、历史参考 bundle 与校正文件随仓库提供。约 480 MB 的 Encoder 通过固定 manifest 单独准备；启动器强制离线加载，不会自动下载任何模型。

## 快速开始

需要 **Python 3.12**、**Node.js 20+**。默认 CPU 运行，无需 GPU、Ollama 或模型 API 密钥。以下命令在 `llc/` 下执行；安装完成后启动器也可用绝对路径从任意工作目录调用。

Linux / macOS shell：

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements-recommendation.txt
python scripts/download_encoder.py
cp config/recommendation.env.example config/recommendation.env
```

Windows PowerShell：

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements-recommendation.txt
python scripts/download_encoder.py
Copy-Item config/recommendation.env.example config/recommendation.env
```

在 `config/recommendation.env` 填写 `SMARTSPACE_ACCESS_PASSWORD`，使用自己的随机长密码。该文件受 Git 忽略。然后开两个已激活同一环境的终端：

```bash
# 终端 1：推荐 API；初次加载 Encoder 需要等待
python scripts/run.py api

# 终端 2：网页与网关
python scripts/run.py web
```

打开 `http://127.0.0.1:6006/`，Basic 用户名 `smartspace`，密码为刚才设置的值。也可直接打开 `recommendations.html`。两个进程各自用 Ctrl+C 停止。

Linux 包装脚本等价：`bash scripts/start-recommendation.sh` 与 `bash scripts/start-web.sh`。它们不执行 `source`，由 Python 安全解析 env 文件。详细安装、端口、OCR、离线准备与故障排查见 [RUNNING.md](docs/RUNNING.md)。

### 仅检查配置

无需安装 ML/DL 依赖、Encoder 或填写凭据：

```bash
python scripts/run.py config
python scripts/run.py api --dry-run
python scripts/run.py web --dry-run
```

这些命令只输出路径、端口和非敏感启动参数，不启动服务。`--env-file /path/to/custom.env` 可指定其他配置；缺失的 env 文件使用默认值。系统环境优先于文件，但不能关闭 plan-only、离线加载或改成对外监听。

## 目录

```text
llc/
├── scripts/run.py                # api / web / config 可移植入口
├── config/recommendation.env.example
├── requirements-recommendation.txt
├── frontend/                    # 网页与 Node 测试
├── llm/server/                  # 本地网关；默认禁止生成与执行端点
├── syh/                         # 推荐 API、提取器、优化器、参考证据
├── ml/                          # 任务规划训练与推理
├── dl/                          # Token 回归训练与推理
├── artifacts/                   # 小型权重、校正与 Encoder manifest
├── pipeline.py                  # 高级 / 旧版独立预测 CLI
├── tests/                       # 启动、集成与回归检查
└── docs/                        # 运行、复现、实验与证据
```

## 高级入口与实验

`pipeline.py` 保留既有独立预测流程：默认 ML + CPU，省略 `--model-id` 时使用其已训练的 50 型号模型池。这与网页的五参考型号推荐不是同一个默认配置。示例：

```bash
python pipeline.py --input examples/request.json --model-id qwen3-8b
```

该 CLI 输出计划和预测，不输出任务答案；依赖步骤需要真实上游结果后才能再预测。可选 `--mode hybrid` 与旧聊天 / 执行代码属于另外的研究路径；此处 `run.py` 不会启用它们，也不读取旧 `config/runtime.env`。

训练与重现实验见 [REPRODUCE.md](docs/REPRODUCE.md)。提示词与可选生成模型实验见 [LLM_EXPERIMENTS.md](docs/LLM_EXPERIMENTS.md)。没有 LoRA / 大模型微调训练证据，不应把本地回归权重或提示词实验描述为训练了五个生成模型。

## 检查

```bash
# 标准库检查：不加载模型、不启动服务、不联网
python -m unittest discover -s tests -p test_launcher.py -v

# 已准备对应依赖后：项目回归与前端检查
python scripts/verify.py
cd frontend
npm test
```

`requirements.txt` 提供推理依赖；`requirements-recommendation.txt` 追加 API 和材料解析依赖；完整运行测试另装 `requirements-dev.txt`。原始训练记录以无损压缩格式随包提供，恢复及 DL 训练使用独立的 `requirements-training.txt` 环境。大型中间缓存与生成模型权重不存 Git。历史环境记录是复现证据，不是跨平台安装成功的保证。

准备 Encoder 和 OCR 后，可运行 `python scripts/smoke_recommendation.py --output outputs/release-smoke.json`，在临时端口检查真实文字、PDF、扫描件与表格预测；测试完成自动停止临时服务。文件清单及哈希检查：`python scripts/verify_release.py`。
