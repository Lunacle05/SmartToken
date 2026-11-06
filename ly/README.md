# LY Deliverable v1.0.0

这是 **LY Task Decomposer 的独立交付包**。

本包只包含 LY 自己负责的代码、测试、文档、评估证据，以及 LY 自己维护的跨组接口说明。

不包含：

- YJR 源代码
- LLC 源代码
- SYH 源代码
- WYP 源代码
- 模型权重
- 原始大数据集
- 本地数据库
- 运行日志

---

## 1. 目录结构

```text
LY_Deliverable_v1.0.0/
├─ README.md
├─ MISSING_DELIVERABLES.md
├─ CHANGE_SCOPE.md
├─ FILE_MANIFEST.csv
├─ ly/
│  ├─ README.md
│  ├─ requirements.txt
│  ├─ src/task_decomposer/
│  ├─ scripts/
│  ├─ tests/
│  ├─ docs/
│  ├─ fixtures/
│  ├─ data/eval/gold_independent/
│  ├─ data/real_prompts/
│  └─ experiments/
├─ docs/
└─ integration/
```

---

## 2. 模块说明

| 路径 | 内容 |
|---|---|
| `ly/src/task_decomposer/` | LY 核心模块：RunRequest 校验、TaskPlan 生成、DAG 校验、分类器、splitter、adapter |
| `ly/scripts/` | 训练、评估、服务、active learning、真实流量导入、监控、告警等脚本 |
| `ly/tests/` | LY 单元测试、gold 测试、服务加固测试 |
| `ly/docs/` | LY 模块级设计、运行、审查、真实流量、上下文、材料、授权说明 |
| `ly/fixtures/` | RunRequest / TaskPlan 示例 |
| `ly/data/eval/gold_independent/` | 独立 gold 测试集与泄漏检查证据 |
| `ly/data/real_prompts/` | 真实用户流量导入模板、示例和校验结果 |
| `ly/experiments/` | gold 评估、PR 曲线、错误分析、回归结果 |
| `docs/` | LY 阶段报告、交付清单、部署、运维、安全、复现、版本冻结 |
| `integration/` | LY 维护的跨组接口与内部集成 runner，不包含其他组员源代码 |

---

## 3. 运行边界

本包是 **交付快照**，不是完整自运行工程。

原因：

1. 模型权重被排除。
2. 原始大数据被排除。
3. `integration/team_e2e_internal_10.py` 和 `integration/team_e2e_internal_30.py` 依赖完整 `SmartToken-main` 中的 YJR / LLC / SYH 模块。

如果要在完整工程中运行：

```powershell
cd SmartToken-main
python -X utf8 -m unittest discover -s ly/tests -v
python -X utf8 ly/scripts/e2e_mock.py
python -X utf8 ly/scripts/evaluate_task_decomposer.py
python -X utf8 ly/scripts/evaluate_gold_test.py
```

模型权重与数据 artifact 的 SHA256 见：

```text
docs/ARTIFACT_MANIFEST.md
```

---

## 4. 当前 LY 状态

已完成：

1. RunRequest / TaskPlan v1.7 主链路
2. 独立 gold 测试集
3. Sentence Transformer 分类器
4. Active Learning v1 / v2
5. 服务认证、限流、日志、监控、告警
6. PR 曲线与错误分析
7. 真实用户流量导入接口
8. LY 侧跨组接口
9. 版本冻结准备文档

仍被外部阻塞：

1. 真实用户流量日志
2. 真实 Token Predictor
3. 真实 Provider Adapter
4. 真实 model pool
5. 真实 usage / cost / latency

详细缺口见：

```text
MISSING_DELIVERABLES.md
```

---

## 5. 复现入口

完整复现说明：

```text
docs/REPRODUCIBILITY.md
```

模型与数据版本：

```text
docs/ARTIFACT_MANIFEST.md
```

服务运行：

```text
ly/docs/Service_Runbook.md
```

真实流量导入：

```text
ly/docs/Real_Traffic_Intake_Schema.md
ly/scripts/collect_real_prompts.py
```

