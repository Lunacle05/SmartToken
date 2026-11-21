# SmartToken：任务规划与 Token 预测交付版

更新日期：2026-11-18。仓库外层位于 `llc/`。ML/DL 和模型调用按功能组织，服务器集成时导入仓库根部的 SYH/YJR 实现。

SYH 接入已提供 `syh.team_integration:create_service`、单任务 Ollama Adapter、持久化账本和认证网关转发。服务器执行 `bash scripts/start-syh.sh` 后，Web 网关 POST `/api/v1/run` 可接收冻结 RunRequest。默认质量检查启用，Qwen 尚缺目录质量评分时返回不可行。说明见仓库根部 `syh/docs/SERVER_INTEGRATION_2026_11_18.md`。

**当前结论：可以交给 SYH 开始写优化算法、联调真实预测接口；还不能宣称任意输入均可全自动优化并执行。** 已在服务器实际跑通英文 prompt → ML 规划/八维标签 → DL v3 → 50 个已训练模型的输出 Token 预测，并通过真实 HTTP 与 Node 网关验证。中文复杂输入有真实预测，但部分仍返回 `needs_review`；依赖步骤在获得实际上游输出前不会伪造完整预测。实测结果见 [交付验收](docs/交付验收.md)。

## 1. 每个目录放什么

```text
llc/                          # GitHub 外层目录，以下命令均在此目录执行
├── pipeline.py               # 单一 prompt→任务规划→Token 预测入口及命令行
├── service.py                # 本机 HTTP 服务、原生 API、网页格式适配
├── requirements.txt          # 与交付 ML 权重匹配的 Python 运行依赖
├── requirements-dev.txt      # 加上训练/回归测试所需 pandas、pyarrow
├── ml/
│   ├── hybrid/               # 已训练拆分/边界/八标签模型、可选 LLM 复核、训练与评估
│   ├── src/task_decomposer/  # TaskPlan、校验器、DAG、既有规划与格式适配
│   └── tests/                # 本版本维护的 ML 回归测试
├── dl/                       # v3 Token 预测与训练；v1/v2 公用特征/网络代码
├── optimization/             # SYH 写优化算法的位置：协议、输入适配、solver 入口
├── frontend/                 # 网页、API 客户端、静态资源、前端测试
├── llm/server/               # Node 网关、聊天/报告提示词、既有单模型执行器
├── artifacts/
│   ├── planner/              # 人工审核种子数据训练的 ML 小权重、元数据、哈希
│   ├── token_predictor/      # DL v3 labels 主模型和 no-labels 对照权重
│   ├── encoder-manifest.json# 固定 Encoder revision、10 个文件及 SHA-256
│   └── encoder/              # 运行前准备，约 480 MB；Git 忽略、不上传大权重
├── config/                   # runtime.env.example；实际 runtime.env 仅留服务器/本机
├── examples/                 # 可实际推理的 RunRequest 示例
├── scripts/                  # 下载/校验 Encoder、启动、回归与真实链路验收
├── tests/                    # 总入口、可移植性、HTTP、优化交接边界测试
└── docs/                     # 中文交付边界与必要验收证据
```

本次移除了交付目录中的旧实验输出、大型预测 CSV、原始数据、缓存、过时部署报告及重复组员工作区。小型 ML/DL 权重随代码交付；原始训练数据、旧冻结模型与独立历史实验不包含在此精简代码包中。重新训练需要另外准备真实训练数据。

## 2. 配置环境

推荐 **Python 3.12**；交付环境为 Linux Python 3.12.16、CPU Torch 2.14.1。Encoder 和小型预测网络可以在 CPU 上运行，无需调用收费模型 API。可选网页需要 Node.js 20+。如使用 `hybrid`，还需配置 OpenAI-compatible Provider；服务器已用真实本地 Qwen3 8B 做过复核测试。

### Linux / 服务器

```bash
cd /你的路径/GTSC2143-group-project/llc
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements-dev.txt
python scripts/download_encoder.py
```

`requirements.txt` 是推理依赖；需要运行全部测试或 DL 训练时装 `requirements-dev.txt`。本仓库不会自动升级服务器已有环境。CPU Torch 如需单独安装，可先通过你所在环境可用的官方 CPU wheel 源安装对应版本，再安装其余依赖。完整已验证环境记录在 `docs/evidence/python-runtime.lock`；其中 `+cpu` 是服务器 Torch 的构建后缀。

### Windows PowerShell

```powershell
cd '你的仓库路径\llc'
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements-dev.txt
python scripts/download_encoder.py
```

Windows 的 Python/依赖需要按以上步骤另行安装；本次完整模型链路验收运行在服务器，未声称已在当前本地 Windows 安装完模型运行环境。平台无关的入口/优化边界测试已在本地 Python 执行。

### Encoder 下载或复用

下载脚本固定使用 `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` 的 revision `e8f8c211226b894fcb81acc59f3b34ba3efd5f42`，逐文件校验。首次需要联网；之后推理离线加载。网络无法访问时，可将这 **10 个文件**完整拷贝过来，不能用同名新版本替代。

```bash
# 已有相同 Encoder 时不再下载
python scripts/download_encoder.py --source-dir /已有的冻结Encoder目录

# 或运行时显式指向已有目录（仍校验与 ML 训练时相同的哈希）
python pipeline.py --input examples/request.json --encoder-path /已有的冻结Encoder目录
```

现有目标目录的文件不匹配时，脚本会报错，不会自动覆盖。请换空目录或确认旧文件用途后再处理。

## 3. 一条命令输出真实预测

```bash
python pipeline.py --input examples/request.json --output outputs/result.json
```

或者直接输入 prompt；可以用 `--model-id` 精确选择训练过的模型，省略则输出全部 50 个模型：

```bash
python pipeline.py \
  --prompt 'Write a Python function to check whether an integer is prime.' \
  --model-id qwen3-8b --model-id gpt-5
```

命令行默认 `--mode ml --device cpu`，不会调用 LLM。`output_tokens_est` 是预测输出 Token，**不是回答文本或真实使用量**。预测模型 ID 如 `qwen3-8b` 与 Ollama 部署名 `qwen3:8b` 属于不同命名空间，不要混用。

输出主要字段：

| 字段 | 含义 |
|---|---|
| `task_plan.direct_task` | 完整原始 prompt 的直接执行备选 |
| `task_plan.subtasks` | 拆分备选，带八维标签、依赖、输入引用 |
| `prediction_matrix.predictions` | 每个可完整渲染任务 × 每个候选模型的实际 DL 估计 |
| `planning_audit` | 模型来源、全八维分数、复核状态、LLM 调用与 usage |
| `pending_predictions` | 仍需实际上游文本的步骤及缺失项 |
| `ready_for_optimization` | 是否通过当前规划门槛且预测完整；不等于优化算法已完成 |
| `execution_performed` | 本链路固定为 `false`，没有执行用户任务 |

退出码 `0`：`ready_for_optimization=true`；`2`：结果已输出但需复核、补输入或上下文；`1`：命令/模型加载等错误。结果文件已存在时不会覆盖，请换新路径。

### 依赖步骤的再次预测

不能用虚构的上游输出填补 Token 预测。保存首次结果后，将真实运行得到的文本保存为 JSON，例如键为 `T1`、值为实际完整输出；再执行：

```bash
python pipeline.py --previous-result outputs/first-result.json \
  --completed-outputs outputs/actual-upstream.json --output outputs/updated-result.json
```

这一步复用**原来那份计划和 audit**，不会重新拆分后把同名任务的输出误接到另一条任务。`needs_review` 不会因为补齐了上下文自动消失。调度依赖必须已经完成，但只有 `input_refs` / 显式占位符允许的上游内容才会进入后续 prompt。

### 可选：启用 ML + LLM 复核

设置 `config/runtime.env.example` 中的 `LLM_* / HYBRID_LLM_*`，导入到当前环境，然后使用 `--mode hybrid`。Linux 可执行 `set -a; source config/runtime.env; set +a`。纯 CLI 不会自动读取 env 文件；启动脚本会读取。

复核最多调用两次 LLM；仍不确定时保持 `needs_review`，不会降低阈值来伪造通过。模型对这些输入的泛化准确率需要另外用独立人工 Gold 评估。

## 4. 运行 HTTP 与网页

复制 `config/runtime.env.example` 为 `config/runtime.env`，填写不同的随机长字符串作为 `SMARTTOKEN_API_KEY` 与 `SMARTSPACE_ACCESS_PASSWORD`。如果不通过已激活的虚拟环境启动，还需把 `SMARTTOKEN_PYTHON` 改成 Python 3.12 虚拟环境解释器的绝对路径。

Linux / 服务器开两个终端：

```bash
# 终端 1：LLC Token/DL API，仅监听本机 8100
bash scripts/start-api.sh

# 终端 2：从项目根目录启动 LY 真正的 V5 + Data B ML 服务 8101
# （先安装你们本地的原始 Encoder 权重；终端需设置相同 SMARTTOKEN_API_KEY）
bash scripts/start-ly-ml.sh

# 终端 3：网页与 Node 网关，默认 6006
bash scripts/start-web.sh
```

Windows 激活环境后：

```powershell
# 终端 1：两个终端分别设置同样的 API key
$env:SMARTTOKEN_API_KEY='自己生成的随机长字符串'
python service.py --port 8100

# 终端 2
$env:SMARTTOKEN_API_KEY='与终端1相同'
$env:SMARTSPACE_ACCESS_PASSWORD='另一个随机网页密码'
$env:ML_PLAN_SERVICE_URL='http://127.0.0.1:8101/plans'
$env:DL_TOKEN_SERVICE_URL='http://127.0.0.1:8100/token-predictions'
$env:DL_MODEL_POOL_SERVICE_URL='http://127.0.0.1:8100/models'
$env:ML_SERVICE_API_KEY=$env:SMARTTOKEN_API_KEY
$env:DL_SERVICE_API_KEY=$env:SMARTTOKEN_API_KEY
$env:PORT='6006'
node llm/server/index.js
```

浏览器打开 `http://127.0.0.1:6006/pipeline.html`，用户名 `smartspace`，密码为自行设置的网页密码。ML/DL 演示开关已关闭，缺少真实服务时会报错。英文验收样例可生成计划并得到 50 条预测。材料附件接口暂不支持，请将必要文字直接写入 prompt；系统会拒绝附件，避免默默丢失资料。

聊天、报告、旧单模型执行功能另外需要 `LLM_API_URL / LLM_MODEL` 等 Provider 设置；它们不等于 SYH 的多模型优化执行器。`/models` 返回训练支持的模型 ID，`callable=false`；不要把“支持预测”当成“有 50 个真实 Provider 可以执行”。

### API

| 方法与路径（8100） | 请求 |
|---|---|
| `GET /health` | 检查模型已加载，无需鉴权 |
| `GET /models` | 已训练模型列表 |
| `POST /predict` | 原生 RunRequest，可附 `model_ids` |
| `POST /repredict` | `previous_result` + `completed_outputs`，可附 `model_ids` |
| `POST /plans` | 网页格式 `prompt_id / original_prompt`；待复核返回 422 |
| `POST /token-predictions` | `task_plans`，可附 `completed_outputs / model_ids` |

除 `/health` 外均需 `Authorization: Bearer <SMARTTOKEN_API_KEY>`。原生 `/predict` 即使返回 HTTP 200，仍须检查 JSON 的 `status`，不能仅凭 HTTP 状态认为已通过业务验收。

## 5. 如何验证

```bash
python scripts/verify.py
cd frontend && npm test
cd ..
python scripts/smoke_real.py --outdir outputs/real-check-001
```

第三条需要准备好真实 Encoder 与小权重，会实际加载它们并启动临时 HTTP；如果找得到 Node，还会验证真实网页网关。输出目录必须是新目录。`--mode hybrid` 会调用已配置的真实 Provider，并记录 LLM 调用次数。

## 6. 交给 SYH 的范围

请从 [optimization/README.md](optimization/README.md) 开始。`optimization/solver.py` 已复用现有 SYH 求解器，输入需先补全完整输入计数并按冻结 CandidateMatrix 筛选。模型目录、质量和计价来源随配置提供。

ML 权重目前只是 37 条训练请求、11 条验证请求的人工审核种子版本。DL v3 有 50 个固定模型、历史测试集 MAE 1186.59 Token，不能把历史公共测试当成独立依赖子任务准确率证明。保留这些限制是交付状态的一部分。
