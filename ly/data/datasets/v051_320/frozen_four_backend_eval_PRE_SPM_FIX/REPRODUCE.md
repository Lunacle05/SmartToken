# Reproduce

Run from `SmartToken-main`:

```powershell
python -X utf8 ly/scripts/run_frozen_eight_model_eval.py --stage predict
python -X utf8 ly/scripts/run_frozen_eight_model_eval.py --stage score
```

The prediction stage does not read `TEST_GOLD_PRIVATE/test_labels.csv`. It writes and hashes:

- `validation_predictions.csv`
- `research_test_predictions.csv`
- `encoder_hash_verification.json`
- `tokenizer_embedding_parity.json`
- `model_mapping_verification.json`
- `run_manifest.json`

Only the score stage reads the private research test labels and writes:

- `metrics_validation.json`
- `metrics_research_test.json`
- `evaluation_summary.json`
- `evaluation_summary.md`

The evaluation uses the original local encoder directory, frozen model bundles, frozen thresholds, and fixed Hybrid-H1 dimension routing. No training, threshold search, or model selection is performed.
