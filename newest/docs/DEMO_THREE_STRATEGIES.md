# 演示三种策略：真实任务与确定性离线实验

## A. 输入网页的真实任务（建议演示）

将 [`examples/business_analysis_prompt_zh.txt`](../examples/business_analysis_prompt_zh.txt) 全部复制到工作台，页面预算设置为 **0.05 USD**，允许 Split，最大子任务数设置为 4（如果高级设置可见）。

另有面向当前 YJR 已收录部分独立能力维度的 [编程/数学/推理/指令遵循 Prompt](../examples/benchmark_friendly_prompt_zh.txt)。

这是**包含真实数学、推理和中英文本处理需求的规划输入**。LY 可能生成四个阶段，SYH 可能对 Direct/Split 分配不同模型。由于当前 YJR 完整质量可比数据不足，**三种策略可能仍选择同一条路线**。这种结果真实且允许，不能要求 Prompt 保证“必分成三张不同卡片”。

观察重点：

1. 省钱 / 均衡 / 质量各自的 `plan_type`、分配模型、估算费用；
2. 用户手动 Direct↔Split 后，DAG、逐步 Token 与最终方案报告是否变化；
3. 当证据不完整时，页面是否明确说明缺口而不宣称质量已验证；
4. 这是规划，不能把任务分析文本当作模型已经生成的正确答案。

## B. 保证三种结果不同的**合成**演示（建议用于项目答辩）

从仓库根目录执行：

```powershell
.\.venv\Scripts\python.exe examples\three_strategy_demo.py
```

演示脚本调用**当前 SYH 规划器**，故意构造三个在**相同合成质量尺度**上已测的模型，并使其价格不同：

| 策略 | 预期选中 | 构造的质量分 | 构造的单价倍率 | 是否真实模型 |
|---|---|---:|---|---|
| 省钱优先 | `synthetic-economy` | 60 | 低价 | 否 |
| 均衡推荐 | `synthetic-middle` | 82 | 折中 | 否 |
| 质量优先 | `synthetic-premium` | 96 | 高价 | 否 |

脚本还提供第二个 `structure_tradeoff` 场景：在同一合成数据协议下，低成本与均衡选择 `Direct + synthetic-generalist`，质量优先选择 `Split + 推理专家、知识专家`。这用于解释**结构层面的差异**，但不是实际终端任务质量评估。

运行机器可读版本：

```powershell
.\.venv\Scripts\python.exe examples\three_strategy_demo.py --json
```

合成结果**严禁**声称为 DeepSeek、Claude、Qwen 或其他真实模型的测量结果，严禁写回 YJR 的真实证据快照。它仅验证“当输入证据足够且可比时，算法的三个目标可区分”。

## C. 未来怎样让真实网页更容易展示三种差异？

先建立同版、同协议的任务级质量评测集，而不是试图靠措辞强制三种结果分离：

- 为订单计算、知识检索、报告遵循等任务设计明确评分 rubrics；
- 固定 Prompt、任务输入、评测协议、模型版本、参数和成本基准；
- 每模型运行多次，记录各维度分数和方差；
- 特别对比 **Direct 最终答案 vs Split 汇总答案**，仅逐子任务得分高并不能推断最后成品质量更好；
- 将经过审核的质量来源和覆盖率接入 YJR，再由 SYH 进行选择。

真实评测数据在没有独立审核前必须标记为 `provisional` 或 `research`，不作为已验证质量宣传。
