# 零 API 调用的离线数据包

bundle.json 是已执行 build_offline.py 得到的结果。5 个精确型号来自 LLC 当前 DL 规范化人口中的非 Demo 历史记录，在 HumanEval / MBPP / MATH500 / AIME 四个基准上只保留模型共有问题。问题分组沿用项目原划分：训练 1186、验证 254、测试 250。质量分数和单价推导均仅用共同训练部分。

32 道测试题按基准交错、问题哈希排序固定抽取，不按成功与否挑选。缓存输出 Token 来自服务器实际加载的 model_aware_v3；输入 Token 用训练 Token/字符比例近似。每个模型的输入/输出单价由训练历史账单的两变量线性拟合恢复，全部训练行最大绝对残差不超过 1e-8 USD；它是历史价格情景，不能称当前 API 报价。

最低质量 .5 是可配置的实验门槛，不是经过验证的商业 SLA。质量尺度为同一共同训练样本上的 0..1 客观二元评分；不混入其他来源分数。仿真上下文上限 131072 仅为情景配置。内部 callable 标志仅表示离线可分配，不表示部署或调用了这些 LLM；数据包仅由无 Adapter 的 OfflineRouting 读取。

另有一个编程→数学的两步复利模拟，任务指令和标签为明确的模拟场景，不冒充 LY 拆分结果；其预测由本地 DL 生成，未来上下文由优化器估计，没有真实生成的答案或链路评分。历史回答的原始生成设置与页面温度/输出限制并未确认相同。

服务器复现：

```sh
python -m syh.build_offline --raw-root /root/autodl-tmp/smarttoken-backup-20261116-before-full-update/dl/data/raw/llmrouterbench/extracted/bench-release --data-dir /root/autodl-tmp/dl-multilabel-20261117/data/dataset-proxy-v2 --output syh/data/offline/bundle.json --llc-root /root/autodl-tmp/smarttoken
python -m syh.src.offline --output outputs/offline-evaluation.json
```

脚本只加载已有文件与本地 DL 模型，没有 LLM API 网络调用。数据包保留原始文件、规范化人口的 SHA256 与共有训练统计。原始完整模型回答未复制进此包。
