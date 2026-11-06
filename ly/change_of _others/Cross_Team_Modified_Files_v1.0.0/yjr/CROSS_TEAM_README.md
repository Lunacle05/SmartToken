# YJR Change Set

Date: 2026-11-06  
Baseline: `SmartToken-main (2).zip`

## 1. Summary

YJR core source code was not modified.

The changes in this package are limited to:

1. Repairing stale LMSpeed snapshot hash references.
2. Rebuilding catalog validation and offline quality reports.
3. Re-running the synthetic-1107 verification.

## 2. Why the change was needed

The YJR update initially failed `RealCatalog` tests with:

```text
quality snapshot hash mismatch
```

The configs referenced snapshot SHA256 `ef9e4f56...`, while the included snapshot's actual SHA256 was `425ef909...`.

Running `python -X utf8 -m yjr.build_real_catalog` repaired the references and regenerated the dependent reports.

## 3. Modified files

| File | Change |
|---|---|
| `configs/models.json` | Updated each model's `quality_source` to the correct snapshot hash. |
| `configs/quality_policy.json` | Updated the source ID and evidence snapshot hash. |
| `data/catalog/offline_quality_report.json` | Regenerated with the corrected source ID. |
| `data/catalog/validation.json` | Regenerated with current config and snapshot hashes. |
| `data/catalog/verification.txt` | Re-ran the YJR test suite. |
| `experiments/synthetic-1107/baseline/classifier.json` | Rebuilt baseline classifier artifact. |
| `experiments/synthetic-1107/baseline/metrics.json` | Rebuilt baseline metrics. |
| `experiments/synthetic-1107/tuned/classifier.json` | Rebuilt tuned classifier artifact. |
| `experiments/synthetic-1107/verification.txt` | Re-ran the synthetic-1107 verification. |

## 4. Files intentionally unchanged

The following YJR files were not modified:

- `configs/model_sources.json`
- `data/catalog/lmspeed.snapshot.json`
- `src/model_catalog/real_catalog.py`
- `build_real_catalog.py`
- `verify_real_catalog.py`
- `app/components/dag_view.py`
- `tests/test_task_plan.py`

The DAG component and tests already existed in the YJR baseline.

## 5. Verification

Commands:

```powershell
python -X utf8 -m unittest discover -s yjr/tests -v
python -X utf8 -m yjr.verify_real_catalog
```

Results:

```text
31 / 31 PASS
PASS
```

## 6. Commit guidance

The YJR owner should review the 9 files in this directory and commit them using the same relative paths if the hash repair is accepted.

