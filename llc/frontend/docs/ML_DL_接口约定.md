# ML → DL 子任务接口约定

本文件供任务拆分（ML）和 Token 预测（DL）两位同学对接。目标是让 DL 模块拿到**真正会发送给执行模型的子任务内容**，而不只是关键词或八维标签。

## 1. ML 同学交付什么文件

交付一个 UTF-8 编码的 `task_plans.json`。一个原始用户 Prompt 对应 `plans` 中的一个计划；计划中的 `subtasks` 按执行顺序排列。即使采用“直接由一个模型完成”的方案，也保留一个子任务。

```json
{
  "schema_version": "1.0",
  "plans": [
    {
      "prompt_id": "P001",
      "original_prompt": "2024年销售额100，2025年120。计算增长率并用中文解释。",
      "planning_method": "rules_ml",
      "subtasks": [
        {
          "step_id": "T1",
          "order": 1,
          "prompt_template": "根据2024年销售额100、2025年销售额120，计算增长率。给出公式和数值结果。",
          "dimensions": ["math", "reasoning"],
          "depends_on": [],
          "context_from": []
        },
        {
          "step_id": "T2",
          "order": 2,
          "prompt_template": "根据计算结果 {{T1.output}}，用中文简要解释销售额变化，并引用计算结果。",
          "dimensions": ["reasoning", "multilingual", "instruction_following"],
          "depends_on": ["T1"],
          "context_from": [
            {"step_id": "T1", "mode": "full_output"}
          ]
        }
      ]
    }
  ]
}
```

| 字段 | 要求 |
|---|---|
| `prompt_id`、`step_id` | 稳定且唯一，用于关联预测和真实执行日志。 |
| `order` | 执行顺序，从 1 开始。仍须保留 `depends_on`，因为顺序本身不说明数据依赖。 |
| `prompt_template` | 可执行的完整子任务指令，保留原任务的事实、语言、格式和长度要求；未知的上游结果用 `{{T1.output}}` 等占位符。不要为“扩写”添加用户没有要求的新目标。 |
| `dimensions` | 多标签数组，允许值：`agents`、`coding`、`reasoning`、`knowledge`、`math`、`multilingual`、`multimodal`、`instruction_following`。一个子任务可有多个标签。 |
| `depends_on` | 该步骤必须等待完成的步骤 ID。依赖关系不能成环。 |
| `context_from` | 明确哪些上游结果会放进本步输入。第一版统一用 `full_output`；若以后只传部分字段，需另约定提取规则。 |
| `planning_method` | `rules_ml` 或 `llm_assisted`，用于区分规则/ML 生成与外接 LLM 辅助规划。 |

如果原任务附有文件或很长的资料，不要只传文件名。可以另加 `input_refs` 指向资料，但执行模块必须在预测前把实际要发送的内容填入请求。DL 模块需要看到最终输入文本或其可靠的长度信息。

## 2. 外接规划 LLM 什么时候使用

**优先不用额外的规划 LLM。** 对于简单 Prompt，或规则拆分已经能生成完整、可执行、依赖清楚的子任务时，直接输出上述 JSON。八维分类负责识别任务需要的能力；它本身不等于已经拆出了可执行步骤。

仅当初步计划无法通过下列检查、且原始 Prompt 包含足够信息时，调用外接 LLM 辅助规划：

1. 多个动作的边界或先后关系不清，无法确定子任务及 `depends_on`。
2. 只识别出关键词/维度，无法生成含输入、动作和输出要求的可执行 `prompt_template`。
3. 规则拆分遗漏了原始目标或格式约束，需要按原始 Prompt 重新整理计划。

规划 LLM 的输入应包括**完整原始 Prompt**和 ML 已识别的动作/维度；输出仍必须是相同结构的 JSON，通常控制在 2–4 个有实际需要的步骤。它负责整理指令和依赖，不负责补造缺失的数据、事实或用户需求。若原始输入本身缺少执行所必需的资料，应标记缺失并请求补充，不能让 LLM 猜测。输出后检查步骤覆盖、占位符引用、依赖无环以及约束是否保留。

这里的“规划 LLM”和执行子任务的 LLM 是**两种调用角色**，可以使用同一个服务或模型，但规划调用的输入/输出 Token、模型及费用必须单独记录并计入总成本。`planning_method` 为 `llm_assisted` 时，执行日志还应保存这次规划调用的实际用量。

## 3. DL 模块如何使用这个文件

对每个子任务，DL 模块结合候选 `model_id`、生成设置和渲染后的输入，逐个预测该模型的**输出 Token**。候选模型、Tokenizer、系统提示词和生成设置由模型池/执行模块提供，不要求 ML 同学在 `task_plans.json` 中预测或填写真实 Token 数。

执行前，`{{T1.output}}` 尚无内容：先用 T1 在被选模型上的预测输出长度，**估计**传给 T2 的上下文长度和费用。这个估计不能视为 T2 的精确输入 Token 数，因为 T1 和 T2 可能使用不同的 Tokenizer，实际内容也未知。

T1 执行后，把真实输出填入 T2 的 `prompt_template`，再使用 **T2 所选模型的 Tokenizer** 重新计数并更新费用预测。若系统指令、包装文本或资料也会发送给 T2，同样要计入 T2 的最终输入。

## 4. 训练标签从哪里来

`task_plans.json` 是**预测时的接口文件**，不是 DL 的监督训练标签。训练 Token 预测器还需另一份真实调用记录，例如 `execution_records.csv`，至少包含 `prompt_id`、`step_id`、`model_id`、实际发送的输入、生成设置、真实 `input_tokens` 和真实 `output_tokens`。一行对应一次实际的“子任务 × 模型”调用。

公开数据可先用 xRouteBench 的 `output_tokens` 和 LLMRouterBench 的 `completion_tokens` 训练基础预测器；这些记录主要针对完整问题。针对新拆分的依赖型子任务，仍需少量真实执行记录做校准和独立评估。不要把模型预测出的 Token 数当作真实训练标签。
