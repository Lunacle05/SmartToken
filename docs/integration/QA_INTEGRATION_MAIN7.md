# main (7) 四人双路径接线 QA（实际执行记录）

## 本次完成的自动测试

- `pytest -q syh/tests yjr/tests ly/tests llc/tests`：
  **314 passed、13 failed、4 skipped、1629 subtests passed**。
  和未修改 main (7) 基线相比，原有 13 个失败完全相同（原版 304 passed、13 failed、4 skipped），新增 10 项四人接口/HTTP/DAG 测试通过。
- `cd llc/frontend && npm test`：原有六组 Node 前端及网关测试**通过**。
- `node syh/web/demo.test.mjs`：原有 SYH Demo 页面测试**通过**。
- `node --check`：新增 Real UI 和修改后的 Gateway JS 语法**通过**。
- `bash -n`：四条新启动脚本语法**通过**。
- `python scripts/smoke-integrated-gateway.py`：**通过**，真实 Node Gateway → 真实 FastAPI 路由，在服务内部使用 `--mock`，检查 Reference/Demo/Routes/Run/RunView 同时存在。
- Mock 联通：空维度 Direct、IF-only、LY 失败时 Real fail-closed、ID 不一致、实际 Token 缺失保持 null、幂等请求不能重复调用、T1→T2 DAG 上游输出注入均通过。
- 测试输入与期望来自代码和内置 Mock；**没有真实大 Encoder、Ollama Provider/GPU 的运行记录，不代表真实权重或多模型已经联调成功**。

## 原仓遗留测试失败（未篡改数据）

1. 11 项 SYH/YJR：`yjr/data/catalog/lmspeed.snapshot.json` 的 SHA256 与配置证据快照不符。
2. 1 项 LY：Git LFS 指针环境下原 Encoder SHA 校验不符（用户确认在自己电脑上拥有大权重）。
3. 1 项 LY：v0.5.1 `rare3` 标注源 CSV 与冻结清单哈希不同。

这些**均在原始 main (7) 相同测试组合中出现**。因源数据未经确认，不改哈希来制造全绿。

## 部署限制

- 主链路真实 `create_service()` 需要用户本地的 **LY/LLC Encoder、Qwen tokenizer、Ollama qwen3:8b**。
- 真正可调用模型当前仅有 **qwen3-8b**；LLC 新参考五模型与 YJR 理论七模型不属于真实 Provider 适配器。
- 本地 Ollama 0 USD 价格不含本地 GPU 成本，单模型同价时优化器可能选择 Direct 而非执行 Split。
- Reasoning 0.80 校准仍是可选开关；Instruction Following 只不参与历史质量硬约束，用户原始格式要求仍保留。
- 缺少独立 Gold、新模型训练、真实多模型 A/B/C 质量与成本记录；不能用 Mock 或 Demo 充数。
