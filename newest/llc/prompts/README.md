# 当前 Prompt 与可复现导出

本目录保存**当前发布代码实际使用的 Prompt**，不还原缺失的历史版本。
正常推荐服务仅运行本地 ML/DL，生成计划和 token 预测，不调用任务执行 LLM。
这里的 hybrid / Node Prompt 是显式开启的研究或演示入口；预测模板只是 DL 的文本输入。

## 文件

| 文件 | 内容 |
| --- | --- |
| `examples/payloads.json` | 完整的人造演示 payload；不是真实实验记录，不含人工 Gold |
| `exports/{decompose,review,classify}.messages.json` | 当前构建器生成的精确 system / user 消息；user 为规范 JSON 字符串 |
| `exports/{decompose,review,classify}.schema.json` | 与对应 payload 匹配的 JSON Schema；classify 示例包含 DIRECT、T1、T2 |
| `exports/node_templates.json` | chat / report / execution 三个 system 文本及其当前消息组装代码片段 |
| `exports/recommendation_forecast.json` | 预测模板原文、版本和 Direct / 依赖 / 资料输入三个演示 |
| `exports/manifest.json` | 上游来源 commit、当前源文件与导出 SHA-256、Prompt 版本和消息哈希 |

唯一权威来源是同一发布包中的 `ml/hybrid/prompts.py`、`llm/server/prompts.js`、
`syh/recommendation_factory.py` 等代码。不要只编辑导出文件，否则检查会报告漂移。
Node 的报告 JSON 结构来自原始提示词；没有把它伪装成服务器并未提供的 JSON Schema。
消息 JSON 可直接检查或载入请求；`node_templates.json` 中的代码片段用于审计动态组装规则。

## 离线导出与检查

在 `llc/` 运行（Python 3，仅标准库；不需要 ML 包、Node、Ollama 或网络）：

```bash
python scripts/export_prompts.py
python scripts/export_prompts.py --check
python scripts/export_prompts.py --output-dir /tmp/smarttoken-prompts
python -m unittest tests.test_prompt_release -v
```

也可在任意目录通过脚本绝对路径执行；默认目标始终是包内 `prompts/exports/`。
`--check` 只读：文件缺失或内容漂移返回退出码 1；无法读取或解析当前源代码返回 2。
正常导出只写这 9 个文件，不删除目标目录的其他文件。
源文件与导出文件哈希采用 UTF-8 / LF，避免 Windows 与 Linux 换行差异造成误报。
`message_sha256` 使用与 `LLMClient.complete()` 相同的消息序列化规则。

示例中 `review.prior_proposal` **故意含有向后依赖错误**，用于完整展示纠错输入，
不是正确答案。所有导出只验证代码与文档的一致性，不能作为 LLM 准确率证据。

推理参数、Qwen3:8b 可选实验及历史记录边界见 [LLM_EXPERIMENTS.md](../docs/LLM_EXPERIMENTS.md)。
