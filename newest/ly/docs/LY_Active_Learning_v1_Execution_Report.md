# LY Active Learning v1 Execution Report

Date: 2026-11-05  
Branch: `codex/ly-production-ready-v1`  
Scope: Human-reviewed active-learning supplement and classifier update

---

## 1. Objective

Use the 250 human-reviewed active-learning samples to improve the weakest dimensions:

- `agents`
- `instruction_following`

The update must not contaminate the existing independent validation or test splits.

---

## 2. Human review result

Dataset version:

```text
active_learning_gold_v1.0.0
```

| Metric | Value |
|---|---:|
| Total rows | 250 |
| Gold rows | 250 |
| Pending rows | 0 |
| Agents positive rows | 15 |
| Instruction-following positive rows | 94 |

Model-to-human agreement:

| Label | Agreement |
|---|---:|
| coding | 96.0% |
| math | 82.0% |
| reasoning | 85.2% |
| knowledge | 88.4% |
| multimodal | 98.8% |
| multilingual | 98.4% |
| agents | 86.8% |
| instruction_following | 52.8% |

The low `instruction_following` agreement confirms that this dimension needed human correction.

---

## 3. Boundary checks

Before merging, the 250 active-learning rows were checked against the existing train, valid, and test splits:

```text
train overlap = 0
valid overlap = 0
test overlap = 0
```

The merged split was created as:

```text
data/splits_active_learning_v1
```

Only the training split changed:

| Split | Rows | Change |
|---|---:|---|
| train | 10,715 | 10,465 original + 250 active-learning gold |
| valid | 2,548 | unchanged |
| test | 2,450 | unchanged |

---

## 4. Experiment 1: full retrain

A full Sentence Transformer retrain was run on `splits_active_learning_v1`.

| Metric | Previous production model | Full retrain |
|---|---:|---:|
| Micro-F1 | 0.8191 | 0.8169 |
| Macro-F1 | 0.7996 | 0.7971 |
| agents F1 | 0.1667 | 0.0000 |
| instruction_following F1 | 0.6491 | 0.6271 |

Result: **not adopted**.

Reason:

- Overall macro-F1 decreased.
- `agents` returned to zero.
- The active-learning distribution shifted thresholds in a way that did not generalize.

---

## 5. Experiment 2: targeted estimator update

A targeted update was run using the previous production model as the base and retraining only:

- `agents`
- `instruction_following`

All other estimators and thresholds were preserved.

| Metric | Previous production model | Targeted update |
|---|---:|---:|
| Micro-F1 | 0.8191 | 0.8199 |
| Macro-F1 | 0.7996 | 0.7999 |
| agents F1 | 0.1667 | 0.6667 |
| instruction_following F1 | 0.6491 | 0.6207 |

Result: **adopted as the new production model**.

Reason:

- Overall micro-F1 and macro-F1 improved slightly.
- `agents` improved substantially.
- `instruction_following` decreased slightly but remains much stronger than the original LogReg baseline.
- The update is lower risk because only the two weakest estimators changed.

---

## 6. Final thresholds

Thresholds were selected on human-reviewed validation data only:

| Label | Threshold |
|---|---:|
| coding | 0.55 |
| math | 0.20 |
| reasoning | 0.05 |
| knowledge | 0.20 |
| multimodal | 0.55 |
| multilingual | 0.60 |
| agents | 0.55 |
| instruction_following | 0.45 |

---

## 7. Final model

Production model:

```text
ly/data/models/task_classifier/sentence_transformer_active_learning_targeted_v1/model_bundle.joblib
```

The local embedding model is stored inside the same artifact directory:

```text
ly/data/models/task_classifier/sentence_transformer_active_learning_targeted_v1/embedding_model
```

Service defaults have been switched to this model.

---

## 8. Verification

| Test | Result |
|---|---|
| LY unit tests | 32 / 32 passed |
| LLC -> LY end-to-end Mock | 5 / 5 passed |
| 30-case regression | 30 / 30 passed |
| TaskPlan generation smoke test | Passed |

---

## 9. Remaining limitation

`agents` still has only 2 positive examples in the independent test split. Although the targeted update improves its F1 to 0.6667, this metric remains statistically unstable.

The next production blocker is now:

```text
Phase 2 — LY / YJR / LLC / SYH real full-chain integration
```
