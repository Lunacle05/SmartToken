# SmartToken V3 IF/Reasoning patch — verified QA summary

Source archive: `SmartToken_4Backend_8Head_MLFirst_FULL.zip` (V2).
This patch does not alter pretrained weights, model head selection, original
validation/test labels or frozen model-evaluation prediction CSVs.

## Tests executed
- New + prior LY tests: **97 passed / 2 failed**. The two pre-existing issues:
  original encoder SHA cannot be verified with the uploaded LFS pointer,
  and v0.5.1 rare3 annotation source hash differs from its frozen manifest.
- SYH+YJR + selected LY integration: **181 passed / 11 failed / 3 skipped**.
  All 11 failures are the pre-existing `RealCatalog` quality snapshot mismatch:
  the uploaded `yjr/data/catalog/lmspeed.snapshot.json` digest differs from
  `yjr/configs/quality_policy.json:evidence_snapshot_sha256`.
  We did NOT change evidence hashes or source snapshots to suppress these failures.
- New focused IF + Reasoning + eight-head selection regression: **11 passed**.
- Opt-in reasoning validation threshold 0.45 -> 0.80:
  validation F1 0.6154 -> 0.7742;
  read-only existing research-test F1 0.6667 -> 0.7333.
  With optional negative retrieval guard: validation F1 0.8000,
  research-test unchanged 0.7333. Not independent Gold.
- Full V5/E5 encoder and provider E2E not run in this environment.

## Defaults
- IF quality gating is NONBLOCKING and is visible as auxiliary in the UI.
- Reasoning calibration is OFF by default, pending label-policy signoff.
- Reasoning negative rule guard is OFF by default.
- Eight-label TaskPlan V1.0 and ML-first Data B splitter remain unchanged.
