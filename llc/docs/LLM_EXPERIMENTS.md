# LLM Prompt / 推理参数实验

正常线上推荐入口是 **plan-only、本地 ML 分类与拆解 + DL token 预测**，不调用 LLM。
本页记录可选研究入口的 Prompt 和推理参数，不将它们混同于线上运行依赖。
当前材料没有 LoRA、SFT 或其他 LLM 权重微调的训练证据，因此这里的“调参”指
Prompt 修改、结构化输出约束及推理配置实验，不是已经完成的权重微调。

## 当前代码与 Prompt

| 用途 | 当前权威来源 | 作用 |
| --- | --- | --- |
| decompose | `ml/hybrid/prompts.py::build_messages` | 按原请求提出最少必要任务、引用和依赖 |
| review | 同上 | 根据原请求、上次完整提案及校验错误，返回完整修正提案 |
| classify | 同上 | 对显式传入的 DIRECT / T1 / T2 等 ID 输出八维分数 |
| chat / report / execution | `llm/server/prompts.js` | 可选 Node 对话、报告和任务执行演示 |
| token forecast | `syh/recommendation_factory.py::forecast_text` | 为 DL 长度预测组织输入文本，不发送给任务执行 LLM |

规划 Prompt 的当前版本是 `hybrid-v3-policy-0.5.1`。系统消息定义任务边界、证据引用、
输出结构和八维口径；调用者内容只放在独立的 JSON user 消息中。
分数是 LLM 自报的需求分数，未经正确率校准。全零合法，中文/英文默认不触发 multilingual。
JSON Schema 不能替代本地对任务 ID、精确引文、依赖和作用域的校验。

完整文本和完整演示 payload 在 [`../prompts/`](../prompts/README.md)。
导出器直接调用当前 `build_messages()` 和 `output_schema()`；Node 只解析显式字符串常量，
遇到插值或计算表达式会报错，不执行 JavaScript。预测模板仅提取并运行当前常量/函数，
不导入模型工厂、下载模型或发送网络请求。其上游占位符会变成明确的
`[Unavailable upstream result: T1]`，不假装已有上游生成结果。

## 实际可配置参数

以下为 `ml/hybrid/llm.py` 与 `ml/hybrid/cli.py` 的真实接口。
推荐复现配置与代码默认值分列，避免把示例设置误当作默认行为。

| 项目 | 当前代码默认 | 本页可选 Qwen3 实验配置 | 接口 |
| --- | --- | --- | --- |
| 完整请求端点 | 必填 | `http://127.0.0.1:11434/v1/chat/completions` | `HYBRID_LLM_API_URL` |
| 模型名 | 必填 | `qwen3:8b` | `HYBRID_LLM_MODEL` |
| API key | 远程端点必填 | 本地回环允许空 | `HYBRID_LLM_API_KEY` |
| temperature | **固定 0** | 0 | Python transport 中写死；没有 temperature 环境变量 |
| max_tokens | 2048 | 2048 | `HYBRID_LLM_MAX_TOKENS`，范围 1–32768 |
| timeout | 30 秒 | 90 秒 | `HYBRID_LLM_TIMEOUT_SECONDS`，范围大于 0 且不超过 300；socket 超时而非工作流总限时 |
| reasoning_effort | 不发送 | 字符串 `none` | `HYBRID_LLM_REASONING_EFFORT`；空值表示不发送，非 Python `None` 字符串 |
| response_format | `json_object` | `json_schema` | `HYBRID_LLM_RESPONSE_FORMAT`；需服务端支持，仍须本地校验 |
| max_llm_calls | 2 | 2 | CLI `--max-llm-calls`，范围 0–2 |
| uncertainty_margin | 0.08 | 0.08 | CLI `--uncertainty-margin`，范围 0–0.5 |

API URL / key / model / timeout / max_tokens 各自回退读取同名无 `HYBRID_` 前缀的 `LLM_*`。
显式设置为空的前缀变量不会被旧变量覆盖。reasoning_effort 和 response_format 只有前缀接口。
`LLMClient` 每次 `complete()` 只发一次请求；重试和 review 共用 planner 的调用预算。
纯 LLM 模式通常需要 decompose + classify 两次调用；hybrid 使用 ML 分类并在有审查原因时调用
decompose / review，不保证每个输入都调用两次。

请求对象内 `generation.temperature` / `generation.max_output_tokens` 描述拟执行任务，
不能改变规划器的固定 temperature=0 或上述 provider 参数。Node 演示服务另有
`LLM_TEMPERATURE`（默认 0.25，范围 0–2），chat/report/execution 的默认上限分别为
2048/4096/2048，可通过 `LLM_CHAT_MAX_TOKENS`、`LLM_REPORT_MAX_TOKENS`、
`LLM_EXECUTION_MAX_TOKENS` 设置（1–8192）。Node 请求超时为 120 秒；report 使用
`json_object`，本地 HTTP 回环请求带 `reasoning_effort='none'`。不要将这组参数写入 Python
hybrid 的实验记录中。Node 可执行演示入口不是默认 plan-only 推荐服务。

## 复现命令

先按项目 README 安装依赖、准备本地 encoder，并确认已存在训练产物
`artifacts/planner-coverage-midpoint`。下面命令都在 `llc/` 执行。
导出检查本身仅需 Python 标准库，可以先离线完成：

```bash
python scripts/export_prompts.py --check
python -m unittest tests.test_prompt_release -v
python -m ml.hybrid.cli preflight --offline --artifact artifacts/planner-coverage-midpoint --encoder-path artifacts/encoder
python -m ml.hybrid.cli run --modes ml --offline --artifact artifacts/planner-coverage-midpoint --encoder-path artifacts/encoder --inputs ml/hybrid/examples/inputs.jsonl --outdir experiments/ml-current
```

`--encoder-path` 显式重定位冻结 artifact 中保存的旧 Encoder 路径，并校验目录哈希；
不会下载或替换 Encoder。`preflight --offline` 只检查本地条件，不构造 Provider；
不加 `--offline` 的 preflight 仍要求 Provider 配置。检查配置不代表已完成真实推理或网络连通性验证。

可选 LLM 实验需要已运行的本地 Ollama，并由使用者另行准备 `qwen3:8b` 模型。
本包不自动下载或启动模型。以下为 PowerShell 设置：

```powershell
$env:HYBRID_LLM_API_URL = 'http://127.0.0.1:11434/v1/chat/completions'
$env:HYBRID_LLM_MODEL = 'qwen3:8b'
$env:HYBRID_LLM_API_KEY = ''
$env:HYBRID_LLM_TIMEOUT_SECONDS = '90'
$env:HYBRID_LLM_MAX_TOKENS = '2048'
$env:HYBRID_LLM_REASONING_EFFORT = 'none'
$env:HYBRID_LLM_RESPONSE_FORMAT = 'json_schema'
python -m ml.hybrid.cli run --modes ml llm hybrid --artifact artifacts/planner-coverage-midpoint --encoder-path artifacts/encoder --inputs ml/hybrid/examples/inputs.jsonl --outdir experiments/qwen3-current --max-llm-calls 2 --uncertainty-margin 0.08
```

Linux/macOS 使用对应的 `export HYBRID_LLM_变量名=值` 后运行相同 Python 命令。
每次实验需使用新的 `--outdir`，CLI 会拒绝覆盖既有结果。服务端必须支持所请求的结构化输出
和 reasoning 参数；不兼容时应记录明确的配置变更与失败，不把失败删除或伪造为成功。
这里特意使用发布包自带的训练 artifact 比较 `ml / llm / hybrid`；不把依赖外部 `ly`
冻结模型的 `--backend v5` baseline 当成精简包开箱可用路径。

`manifest.json` 保存输入哈希、配置、记录数和运行状态；`results.jsonl` 保存逐请求输出与 audit。
audit 内记录实际规划调用、provider 配置、`prompt_sha256`、耗时、usage 和失败原因。
usage 缺失就是未知，不能补零当作真实消耗；这些统计仅覆盖规划，**不包括任务执行**。
另保存代码 commit、导出 `prompts/exports/manifest.json`、本地模型标识/摘要、服务版本和硬件，
以便区分环境变化。不要提交真实 API key、私密原始输入或本地 `.env`。

## 已知历史记录与证据边界

现有记录可确认：曾用版本 3 / 4 命名的服务端实验命令，以 backend `v5`、
`ml/hybrid/examples/inputs.jsonl` 运行 `baseline / llm / hybrid` 比较，未提供 Gold。
这只说明做过无标注样例的接口、结构和调用行为试验，不构成准确率 benchmark。
不把这些运行名当作当前 Prompt 版本号，也不声称当前源码逐字等同于当时的 Prompt；
缺少当时完整 Prompt 快照的版本无法严格重建。

发布包中的六条 `examples/inputs.jsonl` 同样是演示输入；`prompts/examples/payloads.json`
是展示消息结构的人造输入。两者都不包含独立人工 Gold，也未因此获得性能结论。
需要准确率时，应另备不参与训练/调参的人工审定 Gold、必要的任务对齐及语义审查，
再使用 CLI 的独立 `score` 流程。不要把训练种子、AI 标注、人工构造示例或 LLM 自评分数
代替独立测试集。当前 Prompt 导出测试只证明源代码一致性和漂移检测，不证明模型效果。

后续每次 Prompt/参数实验保持输入、模型和 artifact 固定，一次改变一个因素；保留完整输出、
失败记录、延迟和实际 usage，再独立评估语义正确性。若要探索 temperature，应明确修改
`ml/hybrid/llm.py` 的固定值并记录 commit；仅设置环境变量不会改变当前行为。
