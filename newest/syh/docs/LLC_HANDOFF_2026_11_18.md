# LLC 预测交付与 SYH 接入记录

截至 2026-11-18，检查的上游提交为 `02924a2`，北京时间 00:28。LLC 已交付 `pipeline.py`、`service.py`、ML 小权重、DL v3 小权重和服务器预测证据。Encoder 依 manifest 单独准备。其英文样例已记录 50 个模型的输出预测。中文及依赖样例带有 needs_review 或待补上下文状态。

## 本轮 SYH 完成

- 新增 `syh.src.llc_handoff.prepare_prediction`，读取 LLC 原生结果，调用 YJR Catalog 生成冻结 CandidateMatrix，按精确模型 ID 投影预测行，补入调用方提供的完整输入计数。
- `optimize_prediction` 复用现有 assign_models 和 choose_execution_plan。Catalog 须提供 cost_policy() 与 is_feasible()，真实目录可用 RealCatalog。
- 保留 needs_review、pending_predictions 及规划 audit 门槛。已有规划 LLM 调用需先提供可计价、可归一化的回执，本入口在此处报错。
- 使用 LLC 已提交的 prediction-english.json 验证输出预测可进入现有求解器。Mock Catalog 和合成输入计数仅用于测试。原样例的预算为零，求解结果为 infeasible。显式测试预算 0.05 时可得到 Direct 决策。
- 使用 YJR RealCatalog 验证所有型号未获准执行时返回 infeasible。当前候选全空，因此还需核对预测训练 ID 与实际可调用模型的交集。
- LY 更新已迁移目录并删除 TaskPlan 样例。离线验收改读保存在 SYH 的历史交付快照，来源为 7578621 下 ly/ly/fixtures 的两份 JSON，后续上游整理不影响复现。

## 调用方式

```python
from syh.src.llc_handoff import optimize_prediction
from yjr.src.model_catalog.real_catalog import RealCatalog

# result 是 LLC /predict 或 pipeline.py 保存的原生 JSON。
# complete_input_counter(model_id, rendered_prompt) 返回完整供应商输入 Token。
# 计数器须纳入实际执行时相同的系统消息、角色封装及 tokenizer。
decision = optimize_prediction(result, RealCatalog(), complete_input_counter)
```

LLC 的输出只提供 output_tokens_est。预测行中的 dimensions、label_source、phase 留在来源结果中，适配输出使用冻结 PredictionMatrix 核心字段。LLC 预留的 optimization/solver.py 仍待接入方配置。项目求解器入口为上述 SYH 函数。

## 验证与环境

从仓库根目录执行：

```powershell
python -B -m unittest syh.tests.test_llc_handoff -v
python -B -m syh.verify_upstream
python -B -m syh.acceptance
```

本地 Python 3.11 的 LLC 交付测试初跑为 19 项中 15 项通过，4 项因缺 joblib/numpy 导入失败。服务器证据记载的 235 项通过属于 LLC 已保存记录。本地完整 ML/DL 权重推理仍待匹配依赖和 Encoder。同步源码时跳过了 LY 的大型 LFS 权重下载，工作区源码已完成同步。

## 进入真实执行前的交接项

1. LLC 提供完整输入计数及与实际消息构造一致的表示，明确 qwen3-8b 与 qwen3:8b 的预测/部署名映射。
2. LLC 与 YJR 提交同一批精确型号的可调用状态、价格和质量规则，随后由 SYH 选择实际执行池。
3. LLC 提供单任务调用和归一化 Usage/错误回执，供现有 Runner 及账本消费。
4. 依赖任务在实际输出前预测不完整，会阻止现有全流程预选。需共同明确执行前的预测上下文估计或单独批准动态方案的预算与选型语义，再由 SYH 实现。补齐实际上游输出后的 repredict 已由 LLC 提供。
5. 规划复核的已有调用要计入账本。预算为零按零预算处理。

11/17 的至少 10 条真实端到端验收仍待执行。当前已完成预测结果到求解器的离线适配和状态阻断验证。
