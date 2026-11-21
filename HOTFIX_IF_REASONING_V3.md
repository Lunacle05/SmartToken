# SmartToken V3：IF 辅助路由 + Reasoning 版本对齐与阈值实验

适用：`SmartToken_4Backend_8Head_MLFirst_FULL.zip`（V2）之上的增量补丁。
**没有重训、没有新标签、没有改冻住的 Evaluation CSV/预测文件/大模型权重**。

## A. instruction_following 的准确技术含义

`TaskPlan.dimensions` 仍允许八维，`instruction_following` 仍由八头组合预测，原置信度仍保留；
**只在模型能力评分和质量约束层**设为 `nonblocking`。不要混淆“不会因 IF 历史质量分淘汰模型”
与“用户原始格式/语言/条数约束可以不遵守”。运行 LLM Prompt 与原始用户指令原样传递；
后者的执行正确性还需由 Runner/评估检查，当前补丁不声称已实现任意 JSON 格式校验器。

单点规则：`syh/src/optimizer/dimension_policy.py`：

```python
NONBLOCKING_QUALITY_DIMENSIONS = frozenset({'instruction_following'})
def quality_dimensions(task):
    return [d for d in task['dimensions'] if d not in NONBLOCKING_QUALITY_DIMENSIONS]
```

同步消费：
- `syh/src/optimizer/solver.py`: `conservative_feasible` 与 `quality_mode_active`
- `syh/src/optimizer/objectives.py`: `task_quality`
- `syh/src/optimizer/routes.py`: `rank_routes` 和证据说明
- `yjr/src/optimizer/constraints.py`: `is_feasible`
- `yjr/src/model_catalog/real_catalog.py`: `_quality_issues`
- `yjr/configs/quality_policy.json`: 明确辅助路由策略
- `llc/frontend/js/components/route-workbench.js`, `llc/frontend/js/pages/pipeline-page.js`: 显示辅助标识

硬条件照旧：模型可调用、Text/Multimodal 适配、Agents 工具支持、上下文长度、
完整费用与预算。只有 IF 的质量门槛放宽，其他标签的历史评分证据不放宽。
IF-only 无有效质量证据时成本优先，并标注 `quality_unscored = true`。

## B. 不是“Reasoning Recall 低”，而是过多假阳性

v0.5.1 48 条既有 AI 辅助 Validation（非独立 Gold）：Candidate C
原始阈值 0.45：TP 16，FP 19，FN 1，F1 0.6154，Recall 0.9412。
因此不要加“只要出现分析/推荐/为什么就强制标 Reasoning”的规则。

`ly/data/datasets/v051_320/annotation_qa_fixes.csv` 显示 Reasoning
有 13 条历史 1→0、仅 1 条 0→1，更容易与团队口头说的“扩大定义”出现版本不一致。
v0.5.1 注释明确把单纯事实回忆、普通算术等判为 0。老的 170 条
Reasoning F1 约 0.7868，评估集/口径不同，不能直接叫退化。

建议统一为：多步推理、因果解释、条件判断、事实证据综合、实质性比较取舍、
非模板化规划、带独立证明需求的复杂编程/数学。单点检索、直套公式、
单纯普通推荐、Simple Hello World 不自动标 Reasoning。
**如果团队后来确定了更广定义，先更新标签政策版本并重评估，不能把 v0.5.1 F1
强行说成“更广定义下的 F1”，更不能直接改冻结测试文件凑成绩。**

## C. Reasoning 阈值可选校准（在你们签收标签定义后开启）

只用了现有冻结 **Validation** 选择 0.80（0.45..0.90 步长 0.05）。
独立的既有 Research Test 仅用于最终读结果，没有拿它反选阈值。
两份均是现有 AI 辅助/Pre-SPM-fix 研究证据，非新盲测。

| 策略 | Val TP/FP/FN | Val F1 | 既有 Research Test F1 |
|---|---|---:|---:|
| 原阈值 0.45 | 16/19/1 | 0.6154 | 0.6667 |
| 选用 0.80 | 12/2/5 | 0.7742 | 0.7333 |
| 0.80 + 简单事实检索负向保护 | 12/1/5 | 0.8000 | 0.7333 |

F1 不是新权重的能力提升，而是同一概率输出采用不同阈值后对**当前标签口径**
的分类指标变化。改阈值后 Recall 从 16/17 下降到 12/17，同时 Precision 提升。
结果未证明适用于团队尚未同步的“更宽泛”标签。

三个配置：

```bash
# A. 最保守：保持 V2 原始 Reasoning 阈值及原分类规则
export SMARTTOKEN_REASONING_CALIBRATION=off
export SMARTTOKEN_REASONING_GUARD=off

# B. 推荐先做一次 A/B 回归的校准版本（不重训）
export SMARTTOKEN_REASONING_CALIBRATION=v051
export SMARTTOKEN_REASONING_GUARD=off

# C. 仅在本机复测通过后可选启用的窄负向守卫
export SMARTTOKEN_REASONING_CALIBRATION=v051
export SMARTTOKEN_REASONING_GUARD=on

bash llc/scripts/start-ly-ml.sh
curl -s http://127.0.0.1:8101/health
```

代码路径：
- `ly/src/task_decomposer/research_backends.py`: `BestPerDimensionClassifier.__init__`
  仅对 `reasoning` 读取配置，默认不改；`classify` 可选负向拦截；不更改其它七维分类头。
- `ly/src/task_decomposer/reasoning_policy.py`: 只对明显简单事实检索做保守**负向**
  保护；出现“why/比较+理由/因果/反事实/多步”时不删；**永不强制补正标签**。
- `ly/configs/reasoning_calibration_v051.json`: 冻结来源 SHA256、阈值、证据和风险。
- `ly/scripts/audit_reasoning_release.py`: 只读现有 Validation/Test，输出逐阈值对照；
  `ly/release_evidence/reasoning_threshold_ablation.json`: 实际复算结果。
- `ly/tests/test_reasoning_release_policy.py`: 默认关/显式开/负向规则/来源校验测试。

**版本边界：** 本次只为 `best_per_dimension` 中从 Candidate C 选出的 Reasoning 头
提供校准；不能把 0.80 无条件用于 V5/Best8 的 Reasoning 原始分数。

## D. 建议由组内确认的最后三项

1. LY+YJR 确认实际 `reasoning` 标注政策版本：旧版 v0.5.1，还是后来正式扩宽？
   扩宽不得直接改历史验证集，不得将新旧成绩直接对比。
2. LY 在本地完整 Encoder 下开关 A/B 运行不少于 5 条仓库已有对照 Prompt，
   包含简单检索、直接算术、复杂推理、因果取舍、普通闲聊。核对
   `/health.dimension_head_mapping.reasoning.threshold` 从 0.45 → 0.80。
3. SYH/YJR 用同一份 TaskPlan 验证 IF-only 与 Reasoning+IF：
   IF 不淘汰，Reasoning 质量证据照旧生效，原始格式要求仍传到 LLM。

测试：
```bash
python -m pytest -q syh/tests/test_instruction_following_auxiliary.py ly/tests/test_reasoning_release_policy.py
python ly/scripts/audit_reasoning_release.py
```

**当前已知限制：** YJR 冻结 `lmspeed.snapshot.json` 与旧质量政策 SHA256 不一致，
属于原始 V2 已存在的阻断；本补丁不更新来源快照/哈希规避验证。
大 Encoder 也没上传，未进行真实 Provider / 真实 Encoder E2E 验证。
