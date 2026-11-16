# LY Full TaskPlan + Eight-Dimension Best8 · 2026-11-15

**交付类型：可运行的本地集成工程与研究实验包，不是生产验收证书。**

本包在此前 Best8 的五个 **V14 Historical Champion Head** 和三个 **V5 Head** 的真实权重基础上，把你原来 SmartToken 的 **Task Decomposer → TaskPlan Schema 1.0 → DAG / input_refs → LLC / YJR / SYH 本地契约**整合进同一个工程，并补上独立 LY Streamlit 页面与原始 HTTP API 入口。没有用伪造模型概率冒充 F1。

## 1. 已实现内容与边界

| 需求 | 本包实现 | 边界 |
|---|---|---|
| 原始 Prompt / 目标动作约束 | `ly_full/profile.py` 可审计的规则线索；原 prompt 完整保留 | 目标仅保留显式末步提示，不宣称语义规划 |
| Direct + 2–4 任务拆分 | 原 `ly/src/task_decomposer/` 规则版；可接原 ML 模型 | 老 Data B ML Splitter **权重没有上传**，默认仅规则版 |
| 全局约束 | 原规则提取和每子任务继承 | 不保证所有自然语言隐式约束都能识别 |
| DAG 串/并行 | 原 Rule Splitter / DAG Builder、无环校验 | 任意混合 DAG 尚未解决 |
| 明确四步混合 DAG | **新增** `IntegratedDecomposer` 的窄匹配规则：先 A、然后同时 B 和 C、最后 D | 只针对显式、安全的四步语法，其他请求回退原代码 |
| `depends_on` / `input_refs` | 原 TaskPlan 1.0，混合 DAG 支持多个上游输入 | 下游仍须真实提供 `Tn.output` |
| `output_type` | 保持冻结 `text` | 不私自扩展图片、视频接口；没有真实媒体文件调用 |
| 八维标签 | 真正加载 5×V14 + 3×V5 冻结原权重和阈值 | V12/V5 编码器逐 Token 等价性**未证明** |
| Streamlit | 新增 `streamlit_app.py`，Prompt、设置、DAG、TaskPlan、下载 | 本环境没有 Streamlit，未执行 UI 真人操作验收 |
| HTTP / LLC | 复用原 `ly/scripts/serve.py` Handler，支持 `/task-plan`、`/plans`、`/health` | HTTP 使用真实八头推理需要 Encoder 和可用依赖 |
| YJR / SYH | **真实源代码级契约验证**，可将 `TaskPlan` 交给两组 | **没有调用外部组员的实际服务或真实模型** |
| 历史指标 | 5 个 V14 OOF 可重算；3 个 V5 旧报告可核对 | 来自不同历史样本集，不是统一独立测试的八维 F1 |

### 你要的原八维目标（保持冻结）

| 维度 | 历史目标 F1 | Head |
|---|---:|---|
| Agents | 75.31% | V14 F1 Early LR |
| Coding | 82.96% | V14 F1 Early LR |
| Reasoning | 79.17% | V5 LR |
| Knowledge | 84.21% | V14 F0 Embed LR |
| Math | 81.58% | V5 LR |
| Multilingual | 92.05% | V14 F0 Embed LR |
| Multimodal | 85.71% | V5 LR |
| Instruction Following | 75.37% | V14 F1 Early LR |

> 历史 F1 不能保证新 Prompt / 新盲测仍达到这些数字；V14 是 3037 OOF，V5 是另一个 170 条旧测试的报告。本包没有做任何虚构的统一 F1。

## 2. 安装 & 本地结构演示：不用大模型就能跑

在工程根目录（需要 Python 3.11+）执行：

```bash
python -m pip install -r requirements-full-core.txt
python run_full_acceptance.py
python -m ly_full plan \
  --prompt '先识别收据，然后同时翻译内容和计算税额，最后汇总成中文表格。' \
  --handoff-dir results/demo_handoff \
  --out results/demo_task_plan.json
```

`structure-preview` 是 `plan` 默认模式。**它会输出真实的规则拆分与 DAG，但不会运行八维 Head，也不会伪造置信度**；LY 允许全 0 维度，但 YJR/SYH 正式交接要求非空维度，因此这种预览不能直接上线。输出中 `contract_checks` 会显式标记这一冲突。

### 旧 SYH fixture 兼容性差异

`python -m ly_full check-fixtures` 会真实运行原 SYH/YJR 的契约检查。旧 SYH fixture 里的 `direct_task` 没有 `dimension_confidence`，而当前严格 LY 校验器把这个字段当作必需字段。**原样保留旧例，不自动填造置信度。** 本项目自己生成的新 TaskPlan 都包含该字段。

## 3. 从新 Prompt 运行原始八维 Head（研究模式）

由于原 V5 Encoder 压缩包约 262 MB、你之前遇到下载问题，这个完整**代码**包没有重复塞入大型模型；它可通过已提供的五个分卷安装 Encoder。

先将前一轮的五个 `V5_Model_Part_01_of_05.bin` … `V5_Model_Part_05_of_05.bin` 放进同一个目录，执行：

```bash
python setup_encoder.py --parts-dir /path/to/your/downloads
```

或者有原始 V5 ZIP 时：

```bash
python setup_encoder.py --v5-zip /path/to/V5_original.zip
```

上述命令会重组并校验 V5 原始文件 SHA256，同时将 `embedding_model` 解压到 `models/v5_encoder/`。

再安装推理与 Streamlit 依赖：

```bash
python -m pip install -r requirements-full-live.txt
```

执行真实八头推理生成 TaskPlan（**研究用途，必须显式确认编码器风险**）：

```bash
python -m ly_full plan \
  --mode research \
  --encoder-dir models/v5_encoder \
  --accept-unverified-encoder \
  --prompt '先读取销售数据，然后计算同比，最后总结结果。' \
  --handoff-dir results/live_handoff
```

V5 SentenceTransformer 模型可在新输入上计算特征，V14 Head 按 128 Token 长度研究设置进行编码；**这不等于证明其与原 V12 SentencePiece 逐 ID 相同**。不能把推理成功当成新评估达标。

## 4. 启动 LY Streamlit（新增）

```bash
python -m streamlit run streamlit_app.py
```

功能：原始 Prompt 输入、2–4 子任务控制、冻结 Schema 1.0、独立 Direct Task、约束线索、DAG 图、逐维置信度（仅研究模式）、导出 TaskPlan / LLC / YJR / SYH 交接 JSON。

缺少 Encoder 时选择「结构预览」，不要把空标签导出结果当作已分类结果。可运行的 Streamlit 页面源码已提供，但**当前离线环境没有 Streamlit，未实际在浏览器中启动验收**。

## 5. HTTP API 对接 LLC

实际八头服务启动（需要 V5 Encoder、可安装的推理依赖、研究模式确认）：

```bash
export LY_API_KEY='replace-with-your-private-key'
python -m ly_full serve \
  --mode research \
  --encoder-dir models/v5_encoder \
  --accept-unverified-encoder \
  --splitter rule \
  --host 127.0.0.1 --port 8101
```

保留原始 `ly/scripts/serve.py` Handler：

- `GET /health`：本机健康检查。
- `POST /task-plan`：接受冻结 RunRequest 1.0 JSON，返回 LY TaskPlan 1.0。
- `POST /plans`：接受 LLC 所需 `prompt_id`, `original_prompt`, `input_refs`（空列表），通过原 adapter 返回 `task_plans.json`。

例如：

```bash
curl -X POST http://127.0.0.1:8101/task-plan \
  -H 'Content-Type: application/json' \
  -H "Authorization: Bearer $LY_API_KEY" \
  --data-binary @ly/fixtures/RunRequest.json
```

输入 `input_refs` 带媒体内容时原 LLC adapter 会拒绝，不会假装理解用户未上传的图片/文件。非回环地址绑定必须设置 API Key。原 HTTP 路由通过**本地注入测试分类器**验证，**不是已经与 LLC 的实际部署服务器完成联网联调**。

## 6. 团队交接文件

使用 `--handoff-dir results/live_handoff` 输出五个可追踪 JSON：

```text
01_run_request.json            - LY / SYH 原始 RunRequest 1.0
02_task_plan_LY.json           - LY 主 TaskPlan 1.0
03_task_plans_LLC.json         - LLC /plans 老接口适配格式
04_task_plan_YJR_SYH.json      - YJR / SYH 消费的同一 TaskPlan 1.0
05_contract_status.json        - 本地 Schema 验证和未联调项
```

LLC 只能接收 `03_task_plans_LLC.json` 的约定格式；YJR/SYH 使用冻结的原 `TaskPlan`，不可混用两个 JSON。完整 YJR 和 SYH 的历史代码、fixtures 在本包对应目录中。**这里完成的是本地代码级契约集成，不是组员实际运行的真实服务联调。**

## 7. 代码结构

```text
LY_Full_LY_TaskPlan_Best8_20261115/
  ly_full/                      新的整体编排 / 原八头 adapter / 混合 DAG / 团队交接
  ly/                           原 SmartToken LY Task Decomposer、规则与 ML Splitter、校验器、HTTP Handler
  ly_best8/                     已冻结的历史八维权重训练/验证/推理代码
  artifacts/                    V14/V5 原始 Head、历史 Gold / OOF / 缓存 Embedding
  syh/                          原 SYH 契约及 fixtures（源代码参考）
  yjr/                          原 YJR 契约、Streamlit 组件与 fixtures（源代码参考）
  integration/                  原 LY 团队交接代码与历史集成脚本
  streamlit_app.py              新 LY Streamlit 页面
  setup_encoder.py              下载分卷 / ZIP 解压和 SHA256 验证
  tests_full/                   新增契约、HTTP、DAG、八维头接入测试
  tests/                        原 Best8 研究测试
  reference/                    源文件哈希、原实验包、接口文档
  results/                      验收结果、示例 JSON
  run_full_acceptance.py        一键本地测试
```

原项目中 3,037 OOF 研究样本、V5 170 条旧报告、冻结模型 SHA、全部 F1 重审代码也都保留。可再次运行 `python -m ly_best8 verify`。

## 8. 仍未解决的生产门禁（必须实话实说）

1. **真实 V12 Encoder 的 Tokenizer 一致性没有通过逐 ID 验证**。新数据实测前，研究结果不能直接晋级。
2. **新的八维独立 Gold 评测尚未获得**。八个历史峰值不能作为合并模型的单测集验收分数。
3. **Streamlit 和新文本 SentenceTransformer 推理尚未在本轮离线环境实际启动**。代码和设置入口齐备，需要用户机器安装可选依赖后做完整现场验收。
4. **旧 Data B should_split/boundary 模型权重缺失**；保留了原 ML Splitter 代码和参数入口，但它不作为默认路径。
5. **任意复杂 DAG / 递归拆分并未实现**；新增的四步混合规则已测试，但超出明确语法的情况仍使用原保守规则。
6. **冻结 Schema 1.0 输出类型仅为 text**。不能保证真实图片/视频输入、输出文件交接。
7. **实际 LLC/YJR/SYH 实例、真实 Token Predictor、LLM Provider 调用仍未联调**。契约和本地 HTTP 测试通过 ≠ 联网组员系统已通过。
8. **原 V14 joblib 使用 scikit-learn 1.9.1 训练**；当前离线测试环境 1.8.0 加载时有版本不一致警告，`requirements-full-core.txt` 为迁移环境推荐 1.9.1。

如果准备交给老师审查，请把本 README 与 `results/full_integration_acceptance.json` 一起交付。**本交付修复的是“之前只有八维模型、不含任务系统”的遗漏，但不对未测试的新数据成绩或生产联调做虚假保证。**
