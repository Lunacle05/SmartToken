# 任务八维分类基线

ml_baselines.py 仅用 Python 标准库；字符哈希 n-gram + 八个二元 Logistic Regression，明确不是 Sentence Transformer。CLI 和 LY 数据约定见 yjr/README.md。训练标签必须完整；未知标签不得当负例。

`Classifier.fit(train)`、`predict(text)`、`save(path)`、`load(path)`；完整评估入口先用 `validate_dataset` 检查 LY 指定的集合，再分别训练/评估。空预测保留给 LY 审核，不直接构造无标签 TaskPlan。

evaluate_baselines.py 为 11/07 前新增评估入口：比较三组训练参数，支持 train-only 类别平衡权重，val 选择逐维阈值/配置，test 只在选定后报告。输出验证曲线、正负分布及 test 错例；完整命令见主 README。
