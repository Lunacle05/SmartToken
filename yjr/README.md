# YJR · 截至 2026-10-31

状态：**READY_FOR_REVIEW**。补齐 V1.7 的 10/25 接口交付与 10/30 YJR MVP；V1.7 没有独立的 10/31 节点。最终 DDL 为 **2026-11-25**。本目录仅含 YJR 工作，不修改其他成员模块。

已完成可离线训练/推理的八维多标签基线、分组与样本检查、Macro/Micro-F1、DAG Streamlit 组件、Catalog 筛选及 SYH 服务兼容测试。`is_feasible` 属于提前准备的 11/04 基础。未宣布 LY 真实数据训练、团队真实 MVP、11/04 或之后真实验收通过；团队 10/30 的真实模型调用须由 LLC/SYH 验收。本轮没有调用真实 LLM。

## 安装与运行

在仓库根目录使用 Python 3.11。ML、Catalog 和核心测试只用标准库，无需下载模型。以下命令均从仓库根目录执行；PowerShell 可把 `python` 换成本机 Python 3.11 的绝对路径。

```powershell
python -B -m unittest discover -s yjr/tests -v
python -B -m yjr.src.task_decomposer.ml_baselines --dataset yjr/fixtures/task_labels.synthetic.json --output yjr/experiments/synthetic --synthetic
python -B -m venv yjr/.venv
yjr/.venv/Scripts/python.exe -m pip install -r yjr/requirements-ui.txt
yjr/.venv/Scripts/python.exe -B -m yjr.verify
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

Mock 演示才显式使用 `allow_unknown_quality=True`。不提供默认真实目录或默默替换上游。目录保持裸数组，CandidateMatrix 只有 `schema_version/request_id/eligible_models/rejected`，排除行只有 `subtask_id/model_id/reason_code`。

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

`python -B -m yjr.prepare_mock` 可重建 Mock（只在需要刷新演示时运行）。模型与价格逐字复制 SYH 原 fixture，`provider=mock`、`callable=true` 仅表示 Mock Adapter 可接，不证明真实 API 可调用。价格是规范虚拟值，所有质量分数保持 null。真实价格与能力目前没有来源，不能用于实际选型或实验结论。

## 待交付与验收边界

LY 提供真实任务文本/八维标签、原问题组 ID、来源与版本、train/val/test 划分、弱标签掩码/人工复核情况；当前脚本要求完整标签，部分未知标签不得当负例直接导入。相似改写/翻译/子任务由 LY 归入同一原问题组；代码另外拦截规范化后完全相同文本跨集合，无法自动发现全部语义近重复。

LLC 提供真实可调用精确模型 ID/版本、消息构建和精确计数；YJR 据可核对的服务商价格日期与同尺度质量证据补真实 Catalog。质量偏好差异目前没有证据，不把三种偏好虚构映射为阈值。SYH/LY 下游签收后才可标 ACCEPTED。

Sentence Transformer + sklearn/MLP 留待 LY 数据到位后对照；本实现明确是独立轻量 LR，不冒称已运行 Sentence Transformer。模型比较组件属于后续准备，本轮没有将其标为 10/30 必交或已完成。
