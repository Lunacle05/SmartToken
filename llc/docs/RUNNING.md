# 本地推荐服务运行指南

本指南对应 `scripts/run.py` 的 **plan-only** 部署：API 与网页各一个进程，均固定监听 `127.0.0.1`，不执行用户任务。`llc/` 可整体移动；无需外层 `syh/`、`ly/` 或 `yjr/` 目录。

## 1. 安装环境

使用 Python 3.12 与 Node.js 20+。本地 ML/DL 使用 CPU；不需要生成模型服务或 GPU。Node 网关使用内置模块，默认网页启动无需 npm 安装。

Linux shell（先进入复制后的 `llc/`）：

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements-recommendation.txt
node --version
```

Windows PowerShell：

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements-recommendation.txt
node --version
```

如果 PowerShell 不允许激活脚本，可直接使用 `.\.venv\Scripts\python.exe` 替代下文 `python`，无需修改系统执行策略。`requirements.txt` 保留与交付权重配套的版本；API 版本来自源 SYH 锁文件，材料解析版本来自材料依赖与实际测试记录。`docs/evidence/python-runtime.lock` 是已验证环境快照，与 API 锁文件可能不是同一批环境，不要混成一份新锁文件。

训练与数据处理另外安装 `requirements-dev.txt`；运行全部测试还需其实际导入的测试依赖。不要为了运行网页默认安装 CUDA 历史训练环境。CPU Torch 的已记录版本为 `2.14.1+cpu`，基础依赖固定为 `torch==2.14.1`；安装来源和平台 wheel 可用性需要与本机匹配。

## 2. 明确准备 Encoder

小型 planner / predictor 权重已包含在仓库。唯一必需的大型模型是多语句向量 Encoder，约 480 MB。下载操作只在显式执行以下命令时发生：

```bash
python scripts/download_encoder.py
```

脚本读取 `artifacts/encoder-manifest.json`，固定仓库 `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2`、revision `e8f8c211226b894fcb81acc59f3b34ba3efd5f42`，逐一校验 10 个文件的大小和 SHA-256。默认写入 `artifacts/encoder/`；已存在但不匹配的目录会报错，不会自动覆盖。

离线机器可复制已有的同一冻结 Encoder：

```bash
python scripts/download_encoder.py --source-dir /path/to/frozen-encoder
```

也可以设置 `SMARTTOKEN_ENCODER_PATH` 为已有目录。`run.py` 强制 `HF_HUB_OFFLINE=1` 与 `TRANSFORMERS_OFFLINE=1`，不会因缺少文件而自动联网获取模型。不要把生成模型的 GGUF 或其他 embedding 版本当成此 Encoder。

## 3. 配置与秘密

Linux：

```bash
cp config/recommendation.env.example config/recommendation.env
```

PowerShell：

```powershell
Copy-Item config/recommendation.env.example config/recommendation.env
```

编辑复制的文件，填写自己的 `SMARTSPACE_ACCESS_PASSWORD`。真实 `.env` 文件受 `config/*.env` 忽略，模板不含凭据。网页启动必须有非空密码；浏览器 Basic 用户名固定为 `smartspace`。

`SMARTTOKEN_API_KEY` 是可选的网关转发值；当前 bundled API 不验证此 Bearer key。API 的访问边界是本机回环地址，网页由 Basic 密码保护。不要把 API 当成已具备外网身份认证的服务。

文件格式为 `KEY=value`，支持空行、整行 `#` 注释、空白前置的行尾注释、单引号与双引号包围的字面值。引号内的 `#` 和反斜杠原样保留；不处理转义、变量替换、`export`、命令替换或 shell 语句。未知变量不会从 env 文件传入进程。操作系统环境优先于文件；`PLAN_ONLY`、监听地址与离线加载设置由启动器强制覆盖。

默认文件始终为启动器旁 `llc/config/recommendation.env`。显式 `--env-file` 的相对路径按调用时工作目录解析；模型 / 数据的相对路径按 `SMARTTOKEN_LLC_ROOT` 解析，后者默认是启动器所在 `llc/`。缺失的 env 文件使用默认值，`config` 仍可运行，`web` 真正启动前仍检查密码。

| 配置 | 默认值 / 用途 |
|---|---|
| `SMARTTOKEN_LLC_ROOT` | 启动器所在 `llc/` |
| `SMARTTOKEN_PLANNER_DIR` | `artifacts/planner-coverage-midpoint` |
| `SMARTTOKEN_PREDICTOR_DIR` | `artifacts/token_predictor/no-labels` |
| `SMARTTOKEN_ENCODER_PATH` | `artifacts/encoder` |
| `SMARTTOKEN_CALIBRATION_PATH` | `artifacts/token_calibration/empirical.json` |
| `SMARTTOKEN_OFFLINE_BUNDLE` | `syh/data/offline/bundle.json` |
| `SMARTTOKEN_PUBLIC_QUALITY_PATH` | `syh/data/public_quality.json` |
| `SMARTTOKEN_RECOMMENDATION_PORT` | `8211`，API 端口 |
| `PORT` | `6006`，网页端口 |
| `SMARTTOKEN_PYTHON` | 空时使用调用 `run.py` 的解释器；可填绝对路径 |
| `SMARTTOKEN_NODE` | 空时使用 PATH 中的 `node`；可填 `node.exe` 绝对路径 |
| `SMARTTOKEN_OCR_LANGUAGES` | 模板为 `eng+chi_sim`；需安装相应语言包 |

例如 PowerShell 中可临时覆盖配置；两个终端分别设置所需值：

```powershell
$env:SMARTTOKEN_RECOMMENDATION_PORT='8212'
$env:PORT='6007'
$env:SMARTTOKEN_NODE='C:\Program Files\nodejs\node.exe'
$env:SMARTTOKEN_ENCODER_PATH='D:\models\frozen-encoder'
python scripts/run.py config
```

只把可执行文件路径放在 `SMARTTOKEN_NODE` / `SMARTTOKEN_PYTHON`，不要添加命令参数。Python 与 Node 都通过参数数组调用，不经 shell 执行。

## 4. 两个终端启动

两个终端激活同一个 Python 环境并读取同一个 env 文件：

```bash
# 终端 1
python scripts/run.py api

# 终端 2
python scripts/run.py web
```

API 命令是 `python -m uvicorn syh.recommendation_factory:create_application --factory --host 127.0.0.1 --port 8211`；工作目录为 `llc/`。工厂显式 `execution_enabled=False`，启动时加载本地 ML/DL。Node 命令是 `node llm/server/index.js`，收到固定 `PLAN_ONLY=1`、网关实际检查的 `SMARTTOKEN_PLAN_ONLY=1`，以及指向该 API 端口的 `SYH_RECOMMENDATION_SERVICE_URL`。网页登录后访问 `http://127.0.0.1:6006/`。

可从任意目录调用完整路径，例如：

```powershell
& 'D:\SmartToken\llc\.venv\Scripts\python.exe' 'D:\SmartToken\llc\scripts\run.py' api
```

Linux 也可使用 `bash /path/to/llc/scripts/start-recommendation.sh` 与 `bash /path/to/llc/scripts/start-web.sh`。包装脚本把所有参数传给 Python 入口，不会 `source` 配置。需要覆盖启动包装脚本的解释器时，在 shell 中设置 `SMARTTOKEN_PYTHON`。

`config` 与 `--dry-run` 不加载模型、不启动子进程、不要求密码：

```bash
python scripts/run.py config --env-file config/recommendation.env
python scripts/run.py api --dry-run
python scripts/run.py web --dry-run
```

输出只有路径、端口、plan-only 状态与命令参数，不打印密码或 API key。Ctrl+C 停止各自终端中的服务。旧 `runtime.env`、LLM Provider 与执行服务设置不用于此入口；继承的生成模型 / 执行服务变量也会移除。

## 5. 文件与可选 OCR

支持 TXT、MD、CSV、JSON、PDF、DOCX、XLSX、PNG、JPEG。请求最多 4 个文件，每个解码文件最多 4 MiB，总计最多 8 MiB；提取文本合计最多 100,000 字符，其他格式级限制仍可能更早拒绝请求。上传实际文件字节；不会读取用户提供的服务器路径或下载 URL。

文本类文件、Office 文档与可提取文本的 PDF 不要求 OCR。PNG/JPEG 与扫描 PDF 需要系统安装的 Tesseract。Debian / Ubuntu 可选安装：

```bash
sudo apt-get install tesseract-ocr tesseract-ocr-eng tesseract-ocr-chi-sim
tesseract --list-langs
```

Windows 安装可信的 Tesseract 发行版，确保 `tesseract.exe` 在启动终端的 PATH 中，并有 `eng`、`chi_sim` 语言数据。只安装英语时，把配置改成 `SMARTTOKEN_OCR_LANGUAGES=eng`。PDF 渲染使用固定 `pypdfium2`，不依赖云 OCR。

扫描、图像与公式相关内容可能返回 `needs_review`；识别出文本不代表完成了视觉理解。需要复核时会保留参考预测和原因，不生成伪造的严格推荐。材料内容只作为来源数据传入预测，不作为任务规划指令。

## 6. 验证与排查

```bash
python -m unittest discover -s tests -p test_launcher.py -v
python scripts/run.py config
```

| 现象 | 检查 |
|---|---|
| 找不到 Python 模块 | 是否用安装依赖的虚拟环境解释器；检查 `SMARTTOKEN_PYTHON` |
| Encoder 缺失 / 校验失败 | 先完成固定 manifest 下载或复制，确认 `SMARTTOKEN_ENCODER_PATH` |
| 校正指纹不匹配 | 使用配套 no-labels 权重、配置与 empirical.json，不混用训练版本 |
| Web 拒绝启动 | 填写非空 `SMARTSPACE_ACCESS_PASSWORD`；检查 Node 路径 |
| 网关 502 / 无法连接 | API 是否完成加载；两个终端的推荐端口是否相同 |
| 端口已占用 | 修改配置中的 API / Web 端口并重新启动对应进程 |
| OCR 不可用 | `tesseract --list-langs` 能否列出配置的语言；检查 PATH |
| `needs_review` 或无严格方案 | 查看审核 / 材料 / 质量缺口；这不是服务启动失败 |

全部模型推理验收需要真实 Encoder；无依赖的 launcher 测试只验证启动配置与安全边界，不代表本机已完成模型加载。复现与评估范围见 [REPRODUCE.md](REPRODUCE.md)，可选提示词研究见 [LLM_EXPERIMENTS.md](LLM_EXPERIMENTS.md)。
