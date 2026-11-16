# Independent Gold Test Set Specification

## 1. Purpose

The independent gold test set is used to measure whether LY's task decomposer generalizes beyond the training set. It must never contain rows from the original `train` split.

## 2. Source rule

Only these source splits are allowed:

```text
valid
test
```

This split is forbidden:

```text
train
```

The build script must fail if any selected row has `original_split=train`.

## 3. Phase 1 seed set

The frozen gold set contains **100 rows**:

- 18 rows are already human-reviewed gold from `valid/test`.
- 82 rows are new candidates sampled only from `valid/test`.
- All 82 candidates were subsequently human-reviewed and confirmed.
- All 100 rows now have `review_status=gold`.

The set is frozen as **`gold_independent_v1.0.0`**.

## 4. Target composition

| Family | Target |
|---|---:|
| `direct_normal` | 30 |
| `split_2_parallel` | 10 |
| `split_2_sequential` | 22 |
| `split_3_sequential` | 15 |
| `split_4_sequential` | 16 |
| `split_chinese` | 7 |
| **Total** | **100** |

## 5. Review requirements

Every row has been reviewed. The reviewer confirmed the original values for:

1. `reviewer_should_split`
2. `reviewer_task_count`
3. `reviewer_boundaries`
4. `reviewer_dependency_mode`
5. `reviewer_global_constraints`
6. `review_decision`
7. `reviewer_comment`
8. `review_status`

Only rows with `review_status=gold` may enter the frozen independent test set.

## 6. Leak checks

The worklist must pass:

- `original_split != train`
- No duplicate `prompt`
- No duplicate `sample_id`
- No cross-split exact prompt overlap

These checks are written to:

```text
ly/data/eval/gold_independent/leak_check.json
```

## 7. Current limitation

The current 100-row seed set comes from the existing 600-row Data B pool. It does **not** yet satisfy the final user-traffic distribution requirement because:

- only 7 Chinese split rows are available in `valid/test`
- there are no user-traffic Prompts
- there are no hard negatives
- there are no multilingual or implicit-dependency samples

Therefore, after this seed set is reviewed, Phase 5 must still add user-traffic Prompts before the final production claim.

The 1,061 Data A records remain useful benchmark-real samples, but they do not replace the user-traffic audit set.

## 8. Output files

```text
ly/data/eval/gold_independent/
  gold_review_100.csv
  gold_review_100_stats.json
  leak_check.json
  manifest.json
  gold_independent_v1.csv
  cases.jsonl
  labels.csv
  manifest_v1.json
```

## 9. Boundary independence

The original boundary model selected its threshold on the Data B `valid` split. Because this gold set includes `valid` rows, that model is retained only as a legacy artifact.

The production boundary model is:

```text
ly/data/models/dataB_600/boundary_gold_independent_bundle.joblib
```

Its threshold is selected by 5-fold cross-validation on the `train` split only. Therefore the frozen `valid/test` gold set is independent of its threshold-selection process.
