# Gold Test v1 Error Analysis

Date: 2026-11-05  
Dataset version: `gold_independent_v1.0.0`

---

## 1. Evaluation scope

This evaluation uses two independent sources:

1. **Data B independent gold set:** 100 rows from `valid/test`, with 0 rows from `train`.
2. **Data A human-reviewed test subset:** 173 rows from the independent test split, filtered to `label_source=human_reviewed`.

The Data A subset is used for the eight-dimension classifier because the 100-row Data B gold set contains split and boundary labels, but not eight-dimension labels.

---

## 2. should_split

| Metric | Result |
|---|---:|
| Accuracy | 100% |
| F1 | 1.000 |
| Brier score | 0.000499 |
| Expected calibration error | 0.013047 |
| Error rows | 0 / 100 |

No should-split errors were found.

Model independence:

- The structural should_split model is trained on the `train` split only.
- Its threshold is fixed at 0.5 and is not tuned on `valid` or `test`.

Interpretation:

- The current structural should_split model performs perfectly on this train-free benchmark-real gold set.
- This result does not prove robustness on user-traffic prompts, hard negatives, implicit dependencies, or multilingual user inputs.

---

## 3. boundary

### 3.1 Candidate-level result

| Metric | Result |
|---|---:|
| Accuracy | 99.16% |
| Precision | 99.16% |
| Recall | 100% |
| F1 | 0.9958 |
| ROC-AUC | 0.9915 |
| Error candidates | 1 / 119 |

Model independence:

- The production boundary model is `boundary_gold_independent_bundle.joblib`.
- Its threshold is selected by 5-fold cross-validation on the `train` split only.
- The legacy `boundary_bundle.joblib` used `valid` for threshold tuning and is not used for this frozen evaluation.

### 3.2 Prompt-level result

| Metric | Result |
|---|---:|
| Exact sequence match | 99% |
| Set match | 99% |
| Near-boundary match | 100% |
| Count MAE | 0.01 |
| Error rows | 1 / 100 |

### 3.3 Error case

The only error is:

```text
GOLD-096 / DATAB600-CS-0004
Prompt: 首先分析这组数据，然后画出趋势说明，最后给出两条建议。
Expected: 然后|最后
Predicted: 首先|然后|最后
```

Root cause:

- The boundary model treated the sentence-initial cue `首先` as a task boundary.
- The gold label treats `首先` as an introductory marker, not a split boundary.
- The model threshold is 0.05, which is permissive and favors recall.

Required follow-up:

- Do not tune the threshold on this frozen gold set.
- Add more examples where `首先` appears at the start of a prompt but is not a boundary.
- Add real user-traffic prompts with implicit and absent dependency cues.
- Re-evaluate on a newly frozen gold set after model changes.

---

## 4. Eight-dimension classifier

Evaluation subset:

```text
Data A test split
label_source = human_reviewed
rows = 173
```

### 4.1 Overall result

| Metric | Result |
|---|---:|
| Micro precision | 0.797 |
| Micro recall | 0.797 |
| Micro F1 | 0.797 |
| Macro precision | 0.750 |
| Macro recall | 0.723 |
| Macro F1 | 0.734 |

### 4.2 Per-dimension result

| Dimension | F1 | Positive support | Main issue |
|---|---:|---:|---|
| coding | 0.444 | 28 | Low recall |
| math | 0.353 | 41 | Low recall |
| reasoning | 0.646 | 108 | Precision and recall both moderate |
| knowledge | 0.788 | 100 | False positives |
| multimodal | 0.857 | 12 | Small but strong support |
| multilingual | 0.582 | 21 | False positives |
| agents | 0.000 | 2 | Too few positive samples |
| instruction_following | 0.364 | 74 | Low recall |

### 4.3 Main findings

1. `agents` has only 2 positive samples and F1 is 0.
2. `math`, `coding`, and `instruction_following` have low recall.
3. `multilingual` has high ROC-AUC but weak thresholded F1.
4. `knowledge` performs relatively well but still produces many false positives.
5. 144 of 173 rows have at least one dimension-label error.

Required follow-up:

- Introduce a multilingual Sentence Transformer.
- Add more `agents`, `math`, `coding`, and `instruction_following` examples.
- Add user-traffic prompts and hard negatives.
- Perform active learning based on low-confidence and high-error rows.

---

## 5. Dataset limitations

This Phase 1 gold set is complete for its defined scope, but it does not replace Phase 5:

1. It is benchmark-real, not user-traffic.
2. It contains only 7 Chinese split rows.
3. It has no explicit hard-negative group.
4. It has no multilingual group.
5. It has no implicit-dependency group.
6. Annotation was confirmed by one human reviewer; inter-annotator kappa is not applicable.

The reviewer confirmed all 100 rows without label changes:

| Field | Agreement |
|---|---:|
| should_split | 100% |
| task_count | 100% |
| boundaries | 100% |
| dependency_mode | 100% |

---

## 6. Conclusion

Phase 1 is complete for the independent benchmark-real gold set:

- 100 rows are frozen.
- No train rows are present.
- should_split, boundary, and eight-dimension evaluations are available.
- Error analysis and artifact hashes are recorded.

The next production blocker is Phase 2: real `LY -> YJR -> LLC -> SYH` full-chain integration.
