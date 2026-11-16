# Reproduce Round 7

```powershell
python -X utf8 ly\scripts\run_round7_targeted.py --epochs 2
python -X utf8 -m pytest -q ly\tests\test_runtime_context_smoke.py
```

The model command is a CPU-only small-scale pilot. It does not use the 191 VALID or historical 170 TEST for selection and does not claim eight-dimension promotion.

Human adjudication merge is intentionally blocked until both reviewer files are completed:

```powershell
python -X utf8 ly\scripts\adjudicate_round7.py --output-dir ly\experiments\round7_targeted
```
