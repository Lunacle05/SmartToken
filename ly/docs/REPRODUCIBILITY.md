# LY Reproducibility

## 1. Environment

- Python 3.12.9
- pandas 3.1.1
- NumPy 2.4.6
- scikit-learn 1.9.1
- joblib 1.6.0
- pyarrow 26.0.1
- sentence-transformers 6.2.0

## 2. Reproduce tests

```powershell
python -X utf8 -m unittest discover -s ly/tests -v
python -X utf8 ly/scripts/e2e_mock.py
python -X utf8 ly/scripts/evaluate_task_decomposer.py
python -X utf8 ly/scripts/evaluate_gold_test.py
python -X utf8 integration/team_e2e_internal_10.py
python -X utf8 integration/team_e2e_internal_30.py
```

## 3. Artifacts

See:

```text
docs/ARTIFACT_MANIFEST.md
```

## 4. Frozen evaluation set

```text
ly/data/eval/gold_independent/gold_independent_v1.csv
```

Do not tune models against this file.
