# Qwen3-8B 同源数据集能力参考

2026-11-18。从当前 Token 预测器所用的 LLMRouterBench 数据恢复 Qwen3-8B 历史评分，完整结果在 data/catalog/qwen3_dataset_quality.json，可重建脚本为 yjr/build_dataset_quality.py。

## 已核对的来源

原始数据位于服务器 smarttoken-backup-20261116-before-full-update/dl/data/raw/llmrouterbench/extracted/bench-release。仅使用 model_name 精确为 Qwen3-8B 的 22 个结果文件，文件 SHA-256 已逐份记录。当前规范化数据中属于该模型的 15,527 行全部按任务、实际 Prompt、原始问题及输入输出 Token 数匹配成功，未遗漏评分。

规范化数据为 dataset-proxy-v2/records.parquet，共 630,909 行，SHA-256 为 f7f782a430bd30c0aef9efaa3fcdaa6115ed0d9910f5c45fce117b907c8534c7，匹配其 mapping_report.json。数据仍按原始问题分组，训练/验证/测试保持隔离。

服务器实际部署的 DL v3 labels 权重与 runs/v3-cu128-20261117-01/labels/model.pt 的 SHA-256 相同，均为 6f1d798a95cc77b89682b08e184075567b883efae766f0b844b2ce8d06c11292。

## 训练部分形成的能力参考

用项目 train 部分构建参考分数，valid/test 的各项结果单列在 JSON。分数定义为相关客观二元评分记录中 score=1 的比例，各题等权。

- coding 为 945 / 1,533 = 61.64%，来自 HumanEval、LiveCodeBench、MBPP。
- math 为 1,112 / 1,378 = 80.70%，来自 AIME、FinQA、LiveMathBench、MATH500、MathBench。
- reasoning 为 5,707 / 7,992 = 71.41%，类别遵循当前 DL 数据的 dataset_proxy_0.5.1_v2 映射。
- knowledge 为 2,650 / 3,357 = 78.94%，来自 ARC-Challenge、FinQA、GPQA、MedQA、MMLU-Pro。
- agents、multilingual、multimodal、instruction_following 对该型号在当前映射下没有匹配证据，保留 null。

同一记录可以属于多个能力维度，四项样本量不能相加作为唯一题数。类别映射是任务类别代理，具体任务仍需独立验证。每个基准得分及原始 performance 也保留在 benchmarks。

ArenaHard 的 0/0.5/1 Judge 类指标独立展示，未混入二元正确率。该参考尺度为 0..1，和现有 LMSpeed V3 的 0..100 标准分属于不同口径。质量来源字符串包含数据和原文件指纹。

## 与本地部署的关系

历史来源型号为 Qwen3-8B。本机运行的是 Q4_K_M 量化、关闭思考的 qwen3:8b。历史记录未提供足够信息证明生成设置与该部署完全相同，因此本文件标记为历史能力参考，量化部署仍需独立校准。

该数据文件补齐同源历史参考及样本来源。运行时质量门槛应使用同一尺度的明确配置，局部 Demo 成败单独记录。上一轮两期复利输出 110 的错误样例继续保留。

## 复现

服务器项目根目录执行以下命令。

```bash
/root/autodl-tmp/smarttoken-ml-venv/bin/python -m yjr.build_dataset_quality \
  --raw-root /root/autodl-tmp/smarttoken-backup-20261116-before-full-update/dl/data/raw/llmrouterbench/extracted/bench-release \
  --data-dir /root/autodl-tmp/dl-multilabel-20261117/data/dataset-proxy-v2 \
  --deployed-weights artifacts/token_predictor/labels/model.pt \
  --trained-weights /root/autodl-tmp/dl-multilabel-20261117/runs/v3-cu128-20261117-01/labels/model.pt \
  --output outputs/qwen3-dataset-quality-20261118.json
```

脚本验证数据哈希、分组、映射和模型身份，输出分基准、分维度、分训练/验证/测试的结果。三项回归覆盖划分隔离、Judge 指标排除、精确用量连接和发布文件的分基准成功数复算，均通过。

评分来源和公开评价定义见 [LLMRouterBench](https://github.com/ynulihao/LLMRouterBench) 与 [官方评价模块](https://github.com/ynulihao/LLMRouterBench/blob/main/evaluation/README.md)。
