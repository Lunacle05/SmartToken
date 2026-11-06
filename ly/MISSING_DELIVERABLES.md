# Missing Deliverables and Blockers

## 1. 当前阻塞结论

LY 自己负责的核心工作已经完成。

当前无法达到完整 production-ready 的原因，主要是缺少其他组员的真实交付，而不是 LY 代码未完成。

---

## 2. LLC 缺失交付

LLC 是当前最主要的阻塞方。

### 2.1 真实用户流量日志

需要字段：

```text
request_id
session_id
timestamp
language
original_prompt
turn_index
has_material
material_reference
```

目标数量：

| 类别 | 数量 |
|---|---:|
| 真实用户 Prompt | 100-200 |
| hard negative | 50 |
| 中文复杂 Prompt | 50 |
| 多语言 Prompt | 20-30 |
| 隐式依赖 Prompt | 20 |

### 2.2 真实 Token Predictor

LY 需要完整 `PredictionMatrix`：

```text
schema_version
request_id
predictor_version
predictions[]
```

每个 prediction 必须包含：

```text
subtask_id
model_id
input_tokens_est
output_tokens_est
```

### 2.3 真实 Provider Adapter

需要真实模型调用结果：

```text
schema_version
request_id
subtask_id
model_id
status
text
input_tokens
output_tokens
usage_source
latency_ms
error
```

### 2.4 真实 model pool

需要可调用模型清单，而不是仅目录信息。

当前问题：

- YJR RealCatalog 有 7 个真实模型
- 但全部 `callable=false`
- 因此可执行 CandidateMatrix 为空

### 2.5 真实 usage / cost / latency

当前内部链路的费用和延迟来自 Mock。

还不能用于：

- 真实成本结论
- 真实节省率结论
- 真实性能结论

---

## 3. YJR 缺失交付

YJR 已完成：

1. 7 个真实模型目录
2. 官方价格
3. LMSpeed 质量证据
4. `filter_candidates()`
5. CandidateMatrix 合同
6. 离线质量报告
7. 31 项测试

仍缺：

1. 真实调用验证
2. 将 `callable=false` 改为有证据的 `callable=true`
3. 与真实 LLC Provider / Token Predictor 联调

---

## 4. SYH 缺失交付

SYH 内部优化器和 Runner 已可用。

仍缺：

1. 真实 Provider 执行结果
2. 真实费用对账
3. 真实延迟统计
4. 真实失败路径回执

---

## 5. WYP 缺失交付

WYP 不阻塞 LY 主链路，但影响最终实验结论。

仍缺：

1. 最终实验口径
2. Dashboard 字段
3. 真实流量统计

---

## 6. 全组合同缺口

以下需要全组共同决策：

1. `input_refs.content` 采用 v1.8 还是 sidecar
2. 多轮上下文字段
3. 长材料传递方案
4. 上下文窗口预留策略

---

## 7. 已预留接口

LY 已在包内保留显式接口：

```text
integration/llc_interfaces.py
```

包含：

1. `get_user_traffic_source()`
2. `get_real_token_predictor()`
3. `get_real_provider_adapter()`

这些接口全部 fail closed，不会返回 Mock 数据。

