# Synthetic smoke · 2026-10-31

classifier.json 为可加载的实际训练产物；metrics.json 记录数据哈希、超参数、阈值、逐维 F1/support、Macro/Micro-F1 和空预测数；task_ml_metrics.csv 为摘要；verification.txt 是原接口、单元/交互测试和训练 CLI 的实际日志。

数据为 72 条明显重复模板构造的合成样本，固定 40/16/16 划分。日志中的 F1=1 只说明该简易合成例可被拟合，不代表 LY 真实分类质量、拆分覆盖或 DAG 正确率；正式指标待 LY 数据交付。
