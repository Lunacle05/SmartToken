# Gold Review 100 Checklist

Status: **COMPLETE**

## Current status

- **Total rows:** 100
- **Allowed source splits:** `valid`, `test`
- **Forbidden source split:** `train`
- **Train rows found:** 0
- **Duplicate prompts:** 0
- **Already reviewed gold rows:** 100
- **Pending review rows:** 0

## Composition

| Family | Count |
|---|---:|
| `direct_normal` | 30 |
| `split_2_parallel` | 10 |
| `split_2_sequential` | 22 |
| `split_3_sequential` | 15 |
| `split_4_sequential` | 16 |
| `split_chinese` | 7 |

## Review checklist

- [x] Worklist contains exactly 100 rows.
- [x] All rows come from `valid` or `test`.
- [x] No row comes from `train`.
- [x] No duplicate `prompt`.
- [x] No duplicate `sample_id`.
- [x] Existing 18 gold rows are preserved.
- [x] 82 new candidate rows are marked `pending`.
- [x] All 82 pending rows are human-reviewed.
- [x] Every reviewed row has `review_status=gold`.
- [x] Every reviewed row has a valid `review_decision`.
- [x] Every reviewed row has consistent split, boundary, and dependency fields.
- [x] Final gold set is frozen with a new manifest and SHA256.
- [x] Final gold set is evaluated against should_split, boundary, and eight-dimension classifier.

## Known limitations

This 100-row worklist is a **train-free seed set**, not the final production-ready user-traffic test set.

It still lacks:

1. User-traffic Prompts
2. Hard negatives
3. Multilingual samples
4. Implicit dependency samples
5. Sufficient Chinese complex Prompt coverage

These must be added in Phase 5 after the seed set is reviewed.
