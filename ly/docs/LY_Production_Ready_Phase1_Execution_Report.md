# LY Phase 1 Execution Report

Date: 2026-11-05  
Branch: `codex/ly-production-ready-v1`  
Phase: **Phase 1 — Independent Gold Test Set**

---

## 1. Completion status

Phase 1 is **complete**.

| Item | Status |
|---|---|
| 100-row train-free gold worklist | Complete |
| Human review of all 100 rows | Complete |
| Final gold freeze | Complete |
| Leak checks | Pass |
| should_split evaluation | Complete |
| boundary evaluation | Complete |
| Eight-dimension classifier evaluation | Complete |
| Error analysis | Complete |
| Artifact manifest and SHA256 | Complete |

---

## 2. Human review

The reviewer inspected the 100-row worklist and confirmed the existing labels. The pending status in the source CSV was a bookkeeping omission, not unresolved review work.

All rows now have:

```text
review_decision = confirm
review_status = gold
```

Agreement between the original candidate labels and the reviewer-confirmed labels:

| Field | Agreement |
|---|---:|
| should_split | 100% |
| task_count | 100% |
| boundaries | 100% |
| dependency_mode | 100% |

Inter-annotator kappa is not applicable because there was one human reviewer. The review method is recorded in `manifest_v1.json`.

---

## 3. Frozen gold set

Version:

```text
gold_independent_v1.0.0
```

Composition:

| Metric | Value |
|---|---:|
| Total rows | 100 |
| Rows from `valid` | 54 |
| Rows from `test` | 46 |
| Rows from `train` | 0 |
| Duplicate prompts | 0 |
| Unique prompts | 100 |
| Direct rows | 30 |
| Split rows | 70 |
| Chinese split rows | 7 |

Leak check:

```text
status = PASS
train_rows = 0
duplicate_prompt_count = 0
```

---

## 4. Boundary independence correction

The original boundary model selected its threshold on the Data B `valid` split. Because the frozen gold set includes `valid` rows, that threshold-selection process would not be fully independent.

To fix this, a new production boundary model was trained:

```text
ly/data/models/dataB_600/boundary_gold_independent_bundle.joblib
```

The new model:

- trains only on the `train` split
- selects its threshold by 5-fold cross-validation on `train`
- does not use `valid` or `test` for threshold selection
- is now the default model in `serve.py`, `evaluate_task_decomposer.py`, `evaluate_gold_test.py`, and `generate_task_plan.py`

The older `boundary_bundle.joblib` is retained only as a legacy artifact.

---

## 5. Independent evaluation results

### 5.1 should_split

| Metric | Result |
|---|---:|
| Accuracy | 100% |
| F1 | 1.000 |
| Brier score | 0.000499 |
| Expected calibration error | 0.013047 |
| Error rows | 0 / 100 |

### 5.2 boundary

| Metric | Result |
|---|---:|
| Candidate accuracy | 99.16% |
| Candidate F1 | 0.9958 |
| Prompt exact sequence match | 99% |
| Near-boundary match | 100% |
| Error rows | 1 / 100 |

The only boundary error is the introductory cue `首先`, which was incorrectly selected as a split boundary.

### 5.3 Eight-dimension classifier

Evaluation source:

```text
Data A test split
label_source = human_reviewed
rows = 173
```

| Metric | Result |
|---|---:|
| Micro precision | 0.797 |
| Micro recall | 0.797 |
| Micro F1 | 0.797 |
| Macro precision | 0.750 |
| Macro recall | 0.723 |
| Macro F1 | 0.734 |

Weakest dimensions:

| Dimension | F1 | Positive support |
|---|---:|---:|
| agents | 0.000 | 2 |
| math | 0.353 | 41 |
| instruction_following | 0.364 | 74 |
| coding | 0.444 | 28 |

---

## 6. Verification

The following tests pass after the gold-independent boundary model was installed as the production default:

| Test | Result |
|---|---|
| LY unit tests | 29 / 29 |
| LLC -> LY end-to-end Mock | 5 / 5 |
| 30-case regression | 30 / 30 |
| Gold evaluation script | Pass |
| Production-default TaskPlan generation smoke test | Pass |
| Script syntax compilation | Pass |

---

## 7. Remaining limitations

Phase 1 is complete for the independent benchmark-real gold set, but it does not close all production risks:

1. The gold set is benchmark-real, not user-traffic.
2. It has only 7 Chinese split rows.
3. It has no explicit hard-negative group.
4. It has no multilingual group.
5. It has no implicit-dependency group.
6. The eight-dimension classifier still has weak dimensions.
7. Sentence Transformer has not yet been integrated.

These limitations are intentionally deferred to Phase 4 and Phase 5.

---

## 8. Next phase

Proceed to:

```text
Phase 2 — YJR / LLC / SYH real full-chain integration
```

Do not modify `gold_independent_v1.0.0` during Phase 2. Use it only as a frozen evaluation reference.
