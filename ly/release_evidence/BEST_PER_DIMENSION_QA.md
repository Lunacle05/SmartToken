# V2 eight-head corrective patch: verification notes

- Original user's ZIP: `SmartToken-main (6).zip`, V1 cumulative hotfix maintained.
- New browser default LY planner: `best_per_dimension` classifier, `ml` trained Data B splitter.
- Four candidate classifier backends remain: V5, Candidate C, Best8, Hybrid H1.
- The eight selected heads come from the frozen historical validation metrics; no model retrained.
- Candidate C and Best8 share one actual V5/E5 encoder instance.
- Unit/interface tests: **32 passed** in targeted pytest suite.
- Whole LY tests: **94 passed, 2 failed**, with pre-existing encoder SHA mismatch
  (full weight not uploaded) and altered v0.5.1 rare3 annotation source hash.
  We did not mutate existing weights or datasets or edit the original reference hashes.
- Actual huge-encoder / vendor-Provider end-to-end inference cannot be run here:
  user must execute with their local weight and environment.
- Existing validation max-per-label macro F1: 0.756458 (selection-set score).
- Frozen PRE-SPM-FIX AI-assisted Research Test reconstruction: macro F1 0.773583.
  These research results are not new independent blind Gold, and Best8 tokenizer
  parity has not been independently verified.

Smoke test:
```bash
bash llc/scripts/start-ly-ml.sh
curl -s http://127.0.0.1:8101/health
python ly/scripts/report_best_per_dimension.py
python -m pytest -q ly/tests/test_best_per_dimension_selection.py
```
