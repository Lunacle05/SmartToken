# LY Execution Baseline

Date: 2026-11-05  
Branch: `codex/ly-production-ready-v1`  
Code root: `SmartToken-main/`

---

## 1. Purpose

This file freezes the current LY execution baseline before production-ready work begins. It records the branch, environment, test results, key artifacts, and known open risks so later changes can be compared against a stable starting point.

---

## 2. Environment

| Component | Version |
|---|---:|
| Python | 3.12.9 |
| pandas | 3.1.1 |
| NumPy | 2.4.6 |
| scikit-learn | 1.9.1 |
| joblib | 1.6.0 |

The regression script initially failed because `pandas` was missing. `pandas 3.1.1` was installed before the final regression run.

---

## 3. Baseline test results

### 3.1 Unit tests

Command:

```powershell
python -X utf8 -m unittest discover -s ly/tests -v
```

Result:

```text
Ran 22 tests in 0.016s
OK
```

Status: **PASS**

### 3.2 LLC -> LY end-to-end Mock

Command:

```powershell
python -X utf8 ly/scripts/e2e_mock.py
```

Result:

```text
PASS MOCK-DIRECT-001 steps=1
PASS MOCK-SPLIT-002 steps=2
PASS MOCK-SPLIT-003 steps=3
PASS MOCK-PARALLEL-004 steps=2
PASS MOCK-CONSTRAINT-005 steps=3
5-case LLC -> LY end-to-end smoke test: PASS
```

Status: **PASS**

### 3.3 30-case regression

Command:

```powershell
python -X utf8 ly/scripts/evaluate_task_decomposer.py
```

Result:

```text
Rule:
  cases = 30
  taskplan_valid_rate = 1.0
  should_split_accuracy = 1.0
  task_count_exact_match = 1.0
  task_count_mae = 0.0
  dependency_mode_accuracy = 1.0
  constraint_preservation_rate = 1.0

ML:
  cases = 30
  taskplan_valid_rate = 1.0
  should_split_accuracy = 1.0
  task_count_exact_match = 1.0
  task_count_mae = 0.0
  dependency_mode_accuracy = 1.0
  constraint_preservation_rate = 1.0
```

Status: **PASS**

---

## 4. Baseline model and data state

| Area | Current state |
|---|---|
| Data A | 1,061 manually reviewed records and 900 external supplement records |
| Data B | 600 silver records and 80 gold-reviewed records |
| Eight-dimension classifier | Trained; current model bundle is `ly/data/models/task_classifier/logreg/model_bundle.joblib` |
| should_split | Trained; current model bundle is `ly/data/models/dataB_600/structural_should_split_bundle.joblib` |
| boundary | Trained; current model bundle is `ly/data/models/dataB_600/boundary_gold_independent_bundle.joblib` |
| Default splitter | `ml` |
| Direct fallback | Enabled when ML fails |
| `input_refs.content` | Not supported; returns `400 MATERIAL_NOT_SUPPORTED` |

---

## 5. Current open risks

The current baseline is demo-ready, not production-ready.

The four core unresolved problems are:

1. **Independent gold test set:** the current 80 gold samples are not a fully independent test set because 62 came from train.
2. **Real full-chain integration:** YJR, LLC, and SYH are not yet wired into one real end-to-end runtime chain.
3. **DAG visualization:** the LLC frontend still shows a task list rather than a true DAG.
4. **User-traffic Prompt audit:** there is no 100-200 case user-traffic Prompt review set.

Additional known gaps are:

- Sentence Transformer is not yet integrated.
- Model confidence is not yet calibrated.
- Service authentication, rate limiting, monitoring, and production deployment are incomplete.
- Version freeze and release tagging are incomplete.

### Terminology note

The 1,061 Data A records are **benchmark-real dataset prompts**. They are real textual prompts from public datasets, but they are not the same as **user-traffic prompts** from a deployed product's request logs. Phase 5 requires the latter for production-distribution validation.

---

## 6. Reproduction

From `SmartToken-main/`, run:

```powershell
python -X utf8 -m unittest discover -s ly/tests -v
python -X utf8 ly/scripts/e2e_mock.py
python -X utf8 ly/scripts/evaluate_task_decomposer.py
```

All three commands must pass before later model or integration changes are accepted.

---

## 7. Version-control note

The branch `codex/ly-production-ready-v1` has been created, but `SmartToken-main/` is not yet committed in the outer repository. This baseline therefore records the starting state only; it is not yet a frozen release.

---

## 8. Phase 1 result

The 100-row train-free gold review worklist has been human-reviewed and frozen as `gold_independent_v1.0.0`:

- Gold rows: 100
- Pending review rows: 0
- Train rows: 0
- Duplicate prompts: 0
- should_split accuracy: 100%
- boundary prompt exact sequence match: 99%
- eight-dimension classifier micro-F1: 0.797
- eight-dimension classifier macro-F1: 0.734

Phase 1 is complete for the independent benchmark-real gold set. The remaining production gaps are full-chain integration, DAG visualization, user-traffic auditing, and model-quality improvement.
