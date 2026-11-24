# 从干净目录复现

本说明对应 2026-11-21 的只推荐版本。所有命令从 `llc/` 执行；复制这一个目录也可使用。固定预测权重和校准参数随包提供，Encoder 通过固定 revision + SHA-256 清单准备。不会自动执行用户任务或调用收费 LLM。

## 1. 明确复现范围

| 层次 | 提供内容 | 验证方式 |
|---|---|---|
| 当前网页/API | 前端、网关、内部推荐 API、ML/DL 权重、校准与公开证据 | `README.md` 与 `docs/RUNNING.md` |
| ML 训练/评估 | 原审核种子记录、AI 标注研究数据、原始划分、参数、代码 | 重训种子、扩展标签、比较验证集 |
| DL 训练/评估 | 全部 630,909 条历史记录、50 模型目录、划分和标签来源 | 无损恢复、特征缓存、labels/no-labels 对照 |
| 历史校准 | 原 no-labels 权重、五模型数学/编程范围、分组规则 | Validation 拟合后再评估 Test |
| 可选 LLM 实验 | 完整提示词、JSON Schema、示例请求、推理参数 | `docs/LLM_EXPERIMENTS.md` |

“复现”不表示新的任务准确率有保证。GPU 训练涉及浮点数和硬件差异；原始数据和已发布权重可以按哈希验证，重新训练的权重不承诺逐字节相同。LLM 实验是 Prompt/推理参数调整，没有 LoRA/SFT 权重微调产物。

## 2. 准备两个环境

### 推理和 ML 环境

使用 Python 3.12，按主页安装 `requirements-recommendation.txt` 和 `requirements-dev.txt`。这些版本与已部署的 ML 序列化权重匹配。完成以下步骤后可以完全离线推理：

```bash
python scripts/download_encoder.py
python scripts/export_prompts.py --check
python scripts/verify_release.py
python scripts/run.py config
```

Encoder 清单固定 `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` 的 revision `e8f8c211226b894fcb81acc59f3b34ba3efd5f42`，大权重不存 Git。可用 `--source-dir /已有的同版本Encoder` 校验并复制，不能随意换同名新版本。

### DL 训练和数据恢复环境

原 DL 训练使用另一组依赖，不要覆盖在线推理环境：

```bash
python3.12 -m venv .venv-training
source .venv-training/bin/activate
python -m pip install -r requirements-training.txt
```

Windows 使用 `py -3.12 -m venv .venv-training` 和 `.venv-training\Scripts\Activate.ps1`。原训练使用 RTX 4090、Torch 2.8.0 CUDA 构建；请确认安装的 Torch 支持设备后再加 `--device cuda`。CPU 也支持相同训练流程，但速度与数值不承诺完全相同。历史环境记录在 `docs/evidence/dl-environment.lock`，部署环境记录在 `docs/evidence/python-runtime.lock`。

**数据恢复需要 PyArrow 25.0.1。** 原 Parquet writer 元数据也参与文件哈希；用 26.x 重新写文件即使数据相同，字节哈希也会不同。恢复脚本会明确拒绝版本不匹配，绝不会修改模型内保存的原始哈希来伪造一致。

## 3. 恢复完整历史训练数据

```bash
python scripts/reproduce.py restore-data
```

`data/dl/records.arrow` 是原始 Parquet 的字典编码与 Zstd 无损压缩，约 40 MB；将恢复为约 704 MB 的 `outputs/reproduction/data/records.parquet`。同一段重复文本仅存一次，模型记录、Token 目标、顺序、原始 Train/Valid/Test 划分和标签来源全部保留。恢复后校验原 SHA-256：

```text
f7f782a430bd30c0aef9efaa3fcdaa6115ed0d9910f5c45fce117b907c8534c7
```

数据共 630,909 行：Train 438,964、Valid 96,334、Test 95,611，50 个模型，32,464 道归一化原始问题。来源为既有 xRouteBench 与 LLMRouterBench 执行记录。数据标签是部分 `dataset_proxy`/`missing`，不能冒充人工 Gold。许可与来源沿用上游项目，见 `data/README.md`；这里没有重新生成执行结果。

## 4. 复现 ML 识别与覆盖扩展

切回推理/ML 环境，使用同一个已校验 Encoder：

```bash
python scripts/reproduce.py train-ml
python scripts/reproduce.py train-coverage
python scripts/reproduce.py evaluate-ml
```

- 种子输入为 `data/ml/reviewed_train_validation.jsonl`，37 个训练请求、11 个验证请求；保留原审核声明和记录，不重新伪造人工审核。
- 覆盖数据为 `data/ml/v051_320/`：224 Train、48 Validation。48 个无标签 Test 输入只用于身份/泄漏排除；不提供或读取私有 Test 标签。
- `train-coverage` 明确以随包的原 `artifacts/planner` 为起点，保留原拆分与边界分类器，只重训八个标签头。该命令不会自动改用刚刚重训的种子模型，避免浮点差异被误认为同一个基线。
- 使用 `equivalent-midpoint` 阈值位置，保留 0.08 复核距离。研究验证集 F1 不能作为独立盲测准确率。
- `evaluate-ml` 默认比较随包原基线与当前 `planner-coverage-midpoint`，用于复查已报告诊断。比较你重新训练的候选时，可直接使用 `python -m ml.hybrid.cli compare-coverage --help` 并显式指定候选目录。

## 5. 复现 DL 特征、训练与对照

切回 DL 训练环境，先完成数据恢复。输入文本编码使用已固定的本地 Encoder，脚本不会隐式下载：

```bash
python scripts/reproduce.py prepare-dl --device cuda
python scripts/reproduce.py train-dl --device cuda
python scripts/reproduce.py evaluate-dl --device cuda

# 有标签对照；与无标签版本使用相同记录、划分、随机种子与文本特征
python scripts/reproduce.py train-dl --labels --device cuda
python scripts/reproduce.py evaluate-dl --labels --device cuda
```

参数：seed 42、hidden dimension 128、learning rate 0.001、batch size 1024、最多 20 epochs、patience 4、raw loss weight 0.2。文本采用最多 8 个、每个 120 Token 的窗口，首/均值/末语义表示及 22 个结构特征。训练权重仅按 Validation MAE 选择，Test 不用于拟合和选参。

正常网页使用 `no-labels` 预测器；`labels` 是研究对照。DL 训练覆盖 50 模型，正式严格推荐仅使用有同口径历史数据的 5 个参考模型。预测支持列表不等于已部署这些 LLM。

## 6. 复现历史偏差校准

数据已恢复后，在推理环境中执行：

```bash
python scripts/reproduce.py calibrate
```

此步骤使用随包 `artifacts/token_predictor/no-labels` 原权重，读取恢复后的原始记录，先冻结 Validation 拟合结果，再计算 Test 误差；不会重新训练预测器。默认不截取问题组，符合当时五模型、HumanEval/MBPP/Math500/AIME 的范围。预期测试规模为 251 原始问题 / 1,260 模型记录。参考指标见 `docs/EVALUATION.md`。

校准时模型权重、配置、模板和数据哈希都保留为证据。输出目录为 `outputs/reproduction/calibration/`，不会覆盖随包线上校准文件。

## 7. 输出、验收与限制

每个步骤都可加 `--dry-run` 查看完整命令，或用 `--output-root` 指定新输出目录。原训练和恢复入口会拒绝覆盖已有产物；需要重跑时换新目录。`reproduce.py` 仅执行显式指定步骤，不自动跑完整训练。

```bash
python scripts/verify.py
cd frontend
npm test
```

材料/OCR 测试需要 `requirements-recommendation.txt`；扫描 PDF/图片还需要 Tesseract 中英语言包。网页的参考预测与通过质量门槛的推荐分开；损坏/不支持文件应报明确错误。新请求的实际 Token、费用、最终答案质量与真实节省始终未知。
