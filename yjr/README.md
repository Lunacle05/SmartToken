# YJR · 11/10 交付（2026-11-08 更新）

2026-11-18 已从与 DL 预测器匹配的 LLMRouterBench 原始记录恢复 Qwen3-8B 的编程、数学、推理、知识历史分数。全部 15,527 条模型记录精确匹配，说明与复现见 [同源能力参考](docs/QWEN_DATASET_QUALITY.md)。

**READY_FOR_REVIEW**。审阅页已读取 LY 的归档 TaskPlan，可导入同请求的预测和决策，并展示正式与理论候选。八维 F1 归档复算、子任务覆盖审阅和 SYH 穷举核对见 [11/10 交接](docs/handoff_2026-11-10.md)。

**真实模型目录已单独补齐**：当前入口 `configs/models.json` 包含 7 个真实型号；版本/官方价格分档及来源见 `configs/model_sources.json`，质量规则见 `configs/quality_policy.json`。只使用真实公开数据。按用户要求调用保持未验证，不进行模型 API 请求；当前可执行 CandidateMatrix 因而保守为空，离线公开质量核查可独立使用。[完整交付与复现](docs/REAL_CATALOG.md)。

11/04 节点的调参、阈值和不平衡分析见 [基线交接](docs/handoff_2026-11-07.md)。最终 DDL 为 **2026-11-25**。

只做理论选型时，可用 `RealCatalog().theoretical_candidate_matrix(task_plan)`，或运行目录 CLI 并添加 `--theoretical`。随附的理论矩阵保留证据不足的型号供比较，逐项标明质量状态、窗口和单价。 [理论候选矩阵](docs/REAL_CATALOG.md#理论候选矩阵)

已完成可离线训练/推理的八维多标签基线、分组与样本检查、Macro/Micro-F1、Streamlit 输入/DAG/模型比较组件、Catalog 及 SYH 服务兼容与约束边界测试。LY 真实数据训练和团队真实模型调用仍待主责验收。本轮没有调用真实 LLM。

## 安装与运行

在仓库根目录使用 Python 3.11。ML、Catalog 和核心测试只用标准库，无需下载模型。以下命令均从仓库根目录执行；PowerShell 可把 `python` 换成本机 Python 3.11 的绝对路径。

```powershell
python -B -m unittest discover -s yjr/tests -v
python -B -m yjr.src.task_decomposer.ml_baselines --dataset yjr/fixtures/task_labels.synthetic.json --output yjr/experiments/synthetic --synthetic
python -B -m venv yjr/.venv
yjr/.venv/Scripts/python.exe -m pip install -r yjr/requirements-ui.txt
yjr/.venv/Scripts/python.exe -B -m yjr.verify
yjr/.venv/Scripts/python.exe -X utf8 -B -m yjr.verify_1110
yjr/.venv/Scripts/python.exe -B -m streamlit run yjr/app/review.py --browser.gatherUsageStats=false
yjr/.venv/Scripts/python.exe -B -m streamlit run yjr/app/demo.py --browser.gatherUsageStats=false
```

核心环境没有 Streamlit 时，交互测试会明确显示 SKIP；完整验收使用安装 UI 依赖后的 `yjr.verify`，要求交互测试实际通过。独立原接口检查：`python -B syh/fixtures/validate_handoff.py`。本地生成环境、缓存均被 yjr/.gitignore 排除。

本次通过测试的完整 UI 依赖版本记录在 `requirements-ui.lock.txt`，需要重现同一环境时用它代替 requirements-ui.txt 安装。

## 使用接口

```python
from yjr.src.model_catalog.catalog import Catalog
from yjr.src.optimizer.constraints import is_feasible
from yjr.app.components.dag_view import render_dag

# 默认拒绝未知质量；必须显式提供真实 Catalog 和同尺度质量规则。
catalog = Catalog.load('path/to/reviewed/models.json', minimum_quality={'math': 0.8})
candidates = catalog.filter_candidates(task_plan)
# 注入现有 RunService：filter_candidates=catalog.filter_candidates,
# models=catalog.models, is_feasible=is_feasible。
# SYH CostPolicy.minimum_quality / allow_unknown_quality 应与 Catalog 一致。
render_dag(task_plan, key='ly_plan')
```

Mock 演示可显式使用 `allow_unknown_quality=True`。仓库默认真实目录通过 `RealCatalog()` 读取。目录保持裸数组，CandidateMatrix 只有 `schema_version/request_id/eligible_models/rejected`，排除行只有 `subtask_id/model_id/reason_code`。

初筛没有 LLC 预测时，无法精确确认窗口或依赖上下文是否容纳；候选代表“尚未排除”，不代表可执行。已知完整输入与输出上限可通过内部 `token_reservations={(subtask_id, model_id): (input_tokens, output_cap)}` 注入（不是新增 JSON 字段）。SYH 始终继续检查预测窗口、完整预算并在真实执行前重新计数。`is_feasible` 只处理单候选能力和质量；预算/依赖组合由唯一 SYH 求解器判断。

八维分类推理：`Classifier.load(path).predict(text)` 返回 `(labels, scores)`。空预测保留并计数，由 LY 审核后生成 TaskPlan；不强行填标签。分类器不生成 DAG，不预测 Token。

## 文件结构与证据

- `src/task_decomposer/ml_baselines.py`：哈希字符 1–3 gram + 八个二元 Logistic Regression，固定种子、可配置八维阈值、模型保存加载。
- `src/plan_validation.py`：复用 `syh.src.contracts.validate_inputs/topological` 校验 TaskPlan。
- `src/model_catalog/catalog.py`、`src/optimizer/constraints.py`：筛选与 SYH 签名兼容的质量回调。
- `app/components/dag_view.py`、`app/demo.py`：DAG、任务选择、八维标签、输入引用与编辑错误演示。
- `fixtures/`：冻结字段的 Mock 与明确命名的合成分类样本。
- `docs/handoff_2026-10-31.md`：10/25 清单、前端字段表和待上游事项。
- `tests/`：数据泄漏、训练推理、独立手算 F1、候选排除、DAG、Streamlit AppTest 和 SYH RunService 兼容冒烟。
- `experiments/synthetic/`：实际生成的训练模型、指标、运行日志；**仅 smoke 证据，不是正式分类成果**。

`python -B -m yjr.prepare_mock` 仅重建旧 Mock 回归样本。fixtures 中价格是规范虚拟值，不参与新真实目录。真实目录使用 configs/models.json 和 data/catalog/lmspeed.snapshot.json，来源和限制见 docs/REAL_CATALOG.md。

## 待交付与验收边界

LY 归档预测已用于复核八维指标。独立重训仍需 LY 交付训练和验证数据、原问题组 ID 及划分说明。当前训练脚本要求完整标签，部分未知标签需先复核。相似改写、翻译和子任务由 LY 归入同一原问题组。代码另检查规范化后完全相同的文本跨集合。

本轮真实 Catalog 已有可核对的官方价格、版本和同源质量参考。LLC 消息构建、精确计数和真实调用验证留待执行阶段；用户本轮明确只要目录与筛选。质量偏好差异仍无业务验证，不把三种偏好虚构映射成质量保证。SYH/LY 下游签收后才可标 ACCEPTED。

YJR 自有训练脚本实现轻量 LR。LY 已保存的 Sentence Transformer 与 Active Learning 计划可用于 DAG 审阅。正式费用联调等待 LLC 预测交付。

## 本轮新增与复现

`src/task_decomposer/evaluate_baselines.py` 比较三组 epoch/学习率/类别权重配置；仅用 train 训练并计算平衡权重，仅用 val 选逐维阈值和配置，选定后报告一次 test。无验证正例的维度保持 0.5。analysis.json 保存各集合正负样本数、验证曲线、逐维 F1/support 和 test 错例 ID/组/标签/分数；不导出测试原文。

```powershell
python -B -m yjr.src.task_decomposer.evaluate_baselines --dataset yjr/fixtures/task_labels.synthetic.json --output yjr/experiments/synthetic-1107/tuned --synthetic
yjr/.venv/Scripts/python.exe -B -m yjr.verify
```

新证据位于 `experiments/synthetic-1107/`，汇总为 `experiments/task_ml_metrics.csv`，每行带 synthetic 标记。旧 synthetic/ 保留 10/31 记录。真实数据用 LY 文件路径替换 dataset，去掉 --synthetic；数据来源、标签及分组仍需 LY 签收。

`render_request_input()` 生成冻结 RunRequest，`analyze_request(request, analyze)` 可注入 LY 函数并验证 request_id、任务数及 DAG。Demo 提供输入表单和 Mock 编辑器，`app/review.py` 读取 LY 归档和用户上传的 V1.0 文件。

`render_model_comparison(plan, candidates, models, predictions=None, decision=None)` 展示候选、预测单任务费用、排除原因与 SYH 选择理由，校验同 request_id 和完整预测覆盖。没有预测时费用保持 null；完整成本由 SYH 负责。函数位于 app/components/model_comparison.py，供 LLC Results 页面复用。交接与真实验收缺项见 docs/handoff_2026-11-07.md。
