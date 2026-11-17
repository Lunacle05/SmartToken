# 优化算法接入（SYH）

本目录是优化算法的唯一工作入口，不再以组员名字建立项目内部目录。

## 现有交付

- `interfaces.py`：`OptimizationAlgorithm` 协议及完整预测结果到优化输入的适配函数。
- `solver.py`：预留 `optimize(...)` 函数；当前明确抛出 `NotImplementedError`，由 SYH 实现，不包含伪装完成的算法。
- 上游真实入口为项目根目录 `pipeline.py` / `service.py`。先阅读根目录 `README.md` 和 `docs/交付验收.md`。

## 算法输入

```python
import json
from optimization.interfaces import build_optimization_input
from optimization.solver import optimize

prediction = json.load(open("outputs/result.json", encoding="utf-8"))
candidates = json.load(open("my_candidate_matrix.json", encoding="utf-8"))
inputs = build_optimization_input(prediction, candidates)
decision = optimize(**inputs)  # 待 SYH 实现；当前抛 NotImplementedError
```

`inputs` 中包含：

| 参数 | 内容 |
|---|---|
| `run_request` | 原始 prompt、预算、质量偏好、是否允许拆分、生成上限 |
| `task_plan` | `direct_task` 直接执行备选、`subtasks` 拆分备选、依赖和八维标签 |
| `prediction_matrix` | 每条为 `subtask_id / model_id / output_tokens_est / dimensions / label_source` |
| `candidate_matrix` | 由候选模型模块提供的模型资格、价格、质量与上下文限制；本次不虚构这些数据 |

预算 `budget_usd=0.0` 是示例请求输入，不能解释成“不限预算”；优化算法应明确预算语义。

候选矩阵外层使用 `request_id` 和非空 `candidates` 数组，每项必须有 `model_id`。该 ID 必须精确出现在已训练预测器的模型列表中。其余价格、质量字段及决策输出格式请与下游约定，`build_optimization_input` 只验证基本对齐，不替代价格、质量、可调用性验证。

## 必须处理的状态

- `status=ok` 且 `ready_for_optimization=true`：当前请求的预测完整，可作为算法输入。
- `needs_review`：八维分类、拆分或约束存在复核信号；可查看已有预测，但不能当成已经通过复核的自动决策依据。
- `awaiting_context` 或非空 `pending_predictions`：依赖步骤需要实际上游输出。将首次完整结果放在 `previous_result`，再用 `completed_outputs={"T1":"实际上游文本"}` 调用 `/repredict`；CLI 使用 `--previous-result first.json --completed-outputs actual.json`。再次预测会沿用原计划，避免重新规划造成任务 ID 含义变化。
- `needs_input / failed`：先补充用户输入或修复错误。

预测结果同时保留 DIRECT 与 Split 备选。优化时应在直接执行和整个拆分方案之间比较，不要把 DIRECT 与全部拆分步骤累加为同一方案。

## 能做与不能承诺的事

现在可以开始编写模型分配、预算约束、目标函数和求解策略，使用真实上游 Token 预测联调。当前没有候选模型统一真实调用、优化后任务执行、真实费用账本、效果节省证明；HTTP `/models` 中的 `callable=false` 明确表示只有预测支持。

输出 Token 是 DL 估计，不等于实际使用量；也不包含输入 Token、系统提示词和供应商消息封装。计算成本前须以对应供应商 tokenizer/计费口径处理完整输入，并验证候选价格的币种、时间和单位。不能把未训练过的新版本模型名模糊映射到旧模型。
