# 冻结的复现输入

这里仅保留复现当前实验需要的数据，不包含服务器密码、API key、运行缓存或用户新上传文件。

## ML

- `ml/reviewed_train_validation.jsonl`：原种子训练的审核记录，来自项目既有训练输入；审核字段只是原记录的声明，不代表本次重新执行人工审核。
- `ml/v051_320/train.csv`、`validation.csv`：项目原 v0.5.1 研究数据，AI 标注身份与原划分保持不变。
- `ml/v051_320/test_inputs.csv`：无标签 Test，仅用于训练时排除身份/文本泄漏。
- 不包含 `TEST_GOLD_PRIVATE/test_labels.csv`；不能以这个发布包宣称独立人工测试准确率。

## DL

`dl/records.arrow` 无损包含原 630,909 条记录。`dataset-manifest.json` 冻结压缩文件、原始 Parquet、各附属文件的 SHA-256，以及原 Arrow Schema 与恢复所需的 writer 版本。恢复不会改变行顺序、划分、真实历史 Token 数、模型 ID 或来源。

原始数据来源为项目已经使用的 **xRouteBench** 和 **LLMRouterBench**；源字段保留在每条记录中。`catalog.json` 保留模型和来源，`mapping_rules.json`/`mapping_report.json` 保留类别代理标签的公开参考与局限。请遵守这些上游数据集和模型各自的许可，本项目不对上游内容重新授权。

数据按归一化原始问题固定分组，Train/Valid/Test 比例规则为 70/15/15（seed 42）。训练与校准必须沿用划分，不能按模型记录重新随机打散。

恢复命令与双环境要求见 `../docs/REPRODUCE.md`。训练数据是历史观测，网页输入的实际执行结果仍未知。
