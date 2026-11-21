# LY Phase 4 Remediation Report

Date: 2026-11-05  
Branch: `codex/ly-production-ready-v1`  
Scope: Eight-dimension classifier quality remediation

---

## 1. Objective

Improve the eight-dimension classifier after the independent gold evaluation identified weak performance in:

- `agents`
- `math`
- `coding`
- `instruction_following`

The remediation focused on data coverage, semantic embeddings, threshold calibration, and active-learning preparation.

---

## 2. Remediation actions

| Action | Status | Result |
|---|---|---|
| Merge external data into the training pool | Complete | `data/splits_external_reviewed` created |
| Add agents hard cases | Complete | 300 synthetic positive and 300 hard-negative rows added |
| Add instruction-following hard cases | Complete | 200 positive and 200 hard-negative rows added |
| Add real external agents data | Complete | 250 Hermes + 250 ToolBench rows added |
| Integrate Sentence Transformer | Complete | `intfloat/multilingual-e5-small` integrated |
| Save embedding model locally | Complete | Stored under the final model artifact directory |
| Calibrate per-label thresholds | Complete | Tuned on human-reviewed validation only |
| Prepare active-learning worklist | Complete | 250 high-uncertainty rows selected |

---

## 3. Final model

Production candidate:

```text
ly/data/models/task_classifier/sentence_transformer_remediation_final_v1/model_bundle.joblib
```

Architecture:

```text
intfloat/multilingual-e5-small
+ per-label LogisticRegression
```

The embedding model is saved locally, so service startup does not require downloading the model from Hugging Face.

---

## 4. Evaluation result

Human-reviewed test rows: `170`

| Metric | Baseline logreg | Final Sentence Transformer |
|---|---:|---:|
| Micro precision | 0.7985 | 0.8191 |
| Micro recall | 0.7985 | 0.8191 |
| Micro F1 | 0.7985 | 0.8191 |
| Macro precision | 0.7538 | 0.7884 |
| Macro recall | 0.7272 | 0.8439 |
| Macro F1 | 0.7379 | 0.7996 |

Per-dimension F1:

| Dimension | Baseline | Final |
|---|---:|---:|
| coding | 0.4865 | 0.7925 |
| math | 0.3600 | 0.6027 |
| reasoning | 0.6533 | 0.7868 |
| knowledge | 0.7873 | 0.8142 |
| multimodal | 0.8571 | 0.8571 |
| multilingual | 0.5926 | 0.7451 |
| agents | 0.0000 | 0.1667 |
| instruction_following | 0.3818 | 0.6491 |

---

## 5. Agents tradeoff

The pure Sentence Transformer model without agents remediation achieved:

```text
macro-F1 = 0.8052
agents F1 = 0.0000
```

The final remediation model achieved:

```text
macro-F1 = 0.7996
agents F1 = 0.1667
```

The final model was selected because:

1. It keeps macro-F1 close to the best model.
2. It improves `agents` from 0 to 0.1667.
3. It substantially improves `instruction_following`.

`agents` remains weak because the test set contains only 2 positive examples. This metric is unstable and should not be treated as fully validated.

---

## 6. Active learning

A 250-row worklist was generated from the active-learning pool:

```text
ly/data/active_learning/active_learning_worklist_v1.csv
```

Selection criteria:

| Reason | Rows |
|---|---:|
| Agents threshold uncertainty | 100 |
| Instruction-following threshold uncertainty | 100 |
| High label entropy | 50 |

All rows are pending human review.

---

## 7. Verification

| Test | Result |
|---|---|
| LY unit tests | 32 / 32 passed |
| LLC -> LY end-to-end Mock | 5 / 5 passed |
| 30-case regression | 30 / 30 passed |
| Sentence Transformer classifier smoke test | Passed |
| TaskPlan generation with final model | Passed |

---

## 8. Remaining limitation

The largest remaining limitation is `agents` data coverage. The final model improves it, but 2 test positives are insufficient for a stable production claim.

Next required action:

1. Review the 250-row active-learning worklist.
2. Add the confirmed labels to the training pool.
3. Retrain the final model.
4. Re-evaluate on a newly frozen independent test set.
