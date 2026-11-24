# SmartToken LY v0.5.1 — 可直接训练的八维研究数据包（320 条）

**你只需要保留这个 ZIP，不需要让 Codex 或其他人再标注。**

## 只用下面 3 个文件

- `train.csv`：224 条；训练用，带八维 0/1 标签。
- `validation.csv`：48 条；调参及阈值选择用，带八维 0/1 标签。
- `test_inputs.csv`：48 条；最终研究测试输入，**不带标签**。

研究测试的答案已经按相同 v0.5.1 规则标好并单独存放在 `TEST_GOLD_PRIVATE/test_labels.csv`。**不要把这个私有文件传给负责训练和调参的代码**；等模型、阈值、预处理全部冻结后才由评估人员按 `sample_id` 对齐计算 Test 八维 F1。

## 模型怎么读

- 训练输入文本：`text`。它只保留当前用户实际任务，未把 Benchmark 固定输出脚手架当作用户 IF。
- 可选多轮上下文：`context`，不能把 `context` 中的历史 assistant 回复当作新的当前任务。若使用它，训练与推理必须同一格式。
- 八个真实标签列：`coding, math, reasoning, knowledge, multimodal, multilingual, agents, instruction_following`。
- `group_id`：同组禁止跨 Train/Validation/Test；`source` 只用于分来源分析，不应作为训练特征。
- `none_reason`：八维全零时填写，不作为第九个标签。
- 只允许用八维 0/1 作为监督目标；不得从 `source/group_id` 预测标签。

## 标注是谁做的

依照用户上传的《SmartToken LY 八维标注完整规范 v0.5.1》，由 ChatGPT 完成并复核。以前的初审版本又按 v0.5.1 纠正了确定性 Math/Reasoning 边界问题；具体修订在 `annotation_qa_fixes.csv`，**Codex 不需要做标注，也不允许擅自覆盖标签**。

注意：v0.5.1 标准文件自己写着“建议稿，需要团队签字确认”，这不妨碍**锁定 v0.5.1 作为本次研究数据的标注口径**，但无法凭此宣称团队已正式批准。AI 复核也不等于两个人工标注员达成一致的 Gold。

## 必须明白的两项限制

1. 这是 **320条直接可读的研究训练数据**，不是保证达到八维 Macro-F1 0.85 的完整生产 Gold，也不代表把 16,907 条原始任务全部标注完成。
2. 48 条 Test 来自历史已知的 xRouteBench；历史 1061 工作表的相同任务已经排除，但是没有完整 LY 3954 训练池、旧 VALID191/TEST170/Agents holdout100 全部原文，因此**不能称为新的独立盲测**。Agents/Multilingual 测试正例过少，八维泛化结论不能只靠它。

这份 ZIP **不包含**历史 `changed_rows`、IF 冲突审计、未裁决的老 Gold，也不会自动更新 V5 或 Candidate C。
