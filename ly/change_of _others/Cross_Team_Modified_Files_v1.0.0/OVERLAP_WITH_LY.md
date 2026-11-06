# Overlap With LY Deliverable

Date: 2026-11-06  
Compared package: `LY_Deliverable_v1.0.0.zip`  
Precedence rule: **LY package wins for any overlapping path.**

## 1. Why this note exists

This cross-team package and the LY deliverable intentionally cover different purposes:

- `LY_Deliverable_v1.0.0.zip` is the canonical LY-owned deliverable.
- `Cross_Team_Modified_Files_v1.0.0.zip` is a review-only change set for LLC, YJR, and cross-team integration files.

If you need to merge both packages into one LY repository, use the LY package as the source of truth for every overlapping path.

## 2. Overlapping paths

The following paths appear in both packages:

| Path | Content status | Merge guidance |
|---|---|---|
| `README.md` | Different | Use the LY version. |
| `FILE_MANIFEST.csv` | Different | Use the LY version. |
| `integration/llc_interfaces.py` | Identical | Use the LY version. |
| `integration/README.md` | Identical | Use the LY version. |
| `integration/team_e2e_internal_10.py` | Identical | Use the LY version. |
| `integration/team_e2e_internal_30.py` | Identical | Use the LY version. |

## 3. Files only in this package

The following integration runner is not present in the LY package:

- `integration/team_e2e_mock.py`

If you need this runner, take it from this cross-team package.

## 4. Recommended merge order

1. Start with `LY_Deliverable_v1.0.0.zip`.
2. Add the LLC and YJR files from this package.
3. Add `integration/team_e2e_mock.py` from this package.
4. Do not overwrite any overlapping path with the version from this package.

