# Independent Gold Test Set

Current status: **frozen gold v1.0.0**

This directory contains the train-free gold review worklist.

The worklist is based on existing Data B `valid/test` rows. It is not a user-traffic audit set.

## Files

- `gold_review_100.csv`: 100-row review worklist
- `gold_review_100_stats.json`: composition statistics
- `leak_check.json`: train exclusion and duplicate checks
- `manifest.json`: source, seed, version, and SHA256 records

## Important

The 100-row worklist has been human-reviewed and frozen as `gold_independent_v1.0.0`. All rows now have `review_status=gold`, and no row comes from `train`.
