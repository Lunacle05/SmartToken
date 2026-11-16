# V0.5.1 Data A rare-dimension proposal integration

Three subdirectories:

- `rare3/`: USER-SUPPLIED original AI labeling proposals and the original LY/YJR review workbook (not overwritten).
- `diagnostic/`: 124-row research diagnostic and provisional labels; NOT independent Gold, has **zero** Agents positives.
- `exports/`: source-checked, origin split protected, target-only shadow-training CSVs and manifest.

Read `ly/docs/V051_DATA_INTEGRATION_TEAM_HANDOFF_20261116.md` before use.

**Policy**: zh/en and zh↔en alone do not set `multilingual`; a requested non-zh/en language does. Labels in `rare3` remain unadjudicated; user acceptance is for developmental use, not Gold certification.

**Important**: train files deliberately only contain a single target label + `label_mask`. Never merge them into the frozen eight-label training Parquet with other dims set to zero.
