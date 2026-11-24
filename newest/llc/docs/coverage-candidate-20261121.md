> 历史研究设计记录。当前可直接运行的本地数据路径与命令见 [REPRODUCE.md](REPRODUCE.md)；本记录中的原服务器路径只作来源说明。

# Label coverage research candidate — 2026-11-21

This implements the approved label-only research expansion. It creates a new
artifact; it does not promote that artifact or execute any requested task.

## Why label-only refitting

The delivered planner has 37 reviewed training requests and 11 validation
requests. Its math head has no positive validation examples. A saved Chinese
growth-rate example has math score 0.94394 but is blocked by the multimodal
score 0.01815 falling within 0.08 of its 0.095528 threshold. The uncertainty
decision is preserved; this change addresses training coverage and makes each
blocking dimension visible.

The existing v0.5.1 dataset contains 224 Train and 48 Validation inputs with
eight labels. Its manifest explicitly identifies ChatGPT annotation, not human
Gold. It contains only two Chinese-containing training texts and none in
Validation. Broader Chinese coverage therefore requires measurement, not an
assumption based on dataset size.

## Training command

Run from `llc/`, with an existing verified LLC encoder directory:

```bash
python -m ml.hybrid.cli train-coverage \
  --base-artifact artifacts/planner \
  --dataset-dir ../ly/data/datasets/v051_320 \
  --reviewed-data /root/autodl-tmp/smarttoken-hybrid-20261117-01/hybrid_reviewed_20261117/reviewed_train_validation.jsonl \
  --encoder-path artifacts/encoder \
  --outdir artifacts/planner-coverage-v1 \
  --acknowledge-ai-research
```

`--reviewed-data` is required when the retained base contains distinct subtask
inputs, including the delivered base artifact. Its raw records must match every
original base record hash, pass the unchanged strict human-review schema, and
be disjoint from the AI research inputs. It may be omitted only when the base
fingerprints establish that all retained label inputs are the direct prompt.
Do not alter provenance or move a row between splits to make validation pass.

The fresh output is loadable with `TaskModels.load(path, encoder_path=...)`.
Its original `features` and `gates` serve splitting/boundaries and the predictor's
shared encoder. Separate `label_features` and eight refitted heads serve label
classification. The label transform uses the same verified LLC encoder and the
existing `context + "\nUSER:\n" + text` convention. No LY encoder is substituted.

### Optional threshold placement for a fresh candidate

`train-coverage` defaults to `--threshold-policy original`, retaining the existing
F1-selected threshold exactly. For an explicitly requested new candidate, add
`--threshold-policy equivalent-midpoint` and choose a fresh output directory.

After the unchanged `_fit_head`, this research-only option rescans that head's
scores from the same `valid_x` calibration batch. It places the threshold halfway
between the largest score below the selected threshold and the smallest score
at-or-above it, only when a strictly interior floating-point value exists. An
invariant verifies that every `score >= threshold` calibration decision remains
identical. Missing sides or an unrepresentable interior retain the original
threshold. Original `train_models`, `_select_threshold`, frozen gate heads and
the 0.08 review margin are unchanged.

Each label's `calibration.<label>.threshold_placement` records the policy,
original threshold, neighbors, gap width, chosen threshold, status and decision
invariant. This avoids placing a threshold directly on an observed probability
when an equivalent gap exists; it does not promise that every future input
clears the review margin or improve independent accuracy. The new candidate
still requires validation/probe comparison before any selection.

## Data and artifact guarantees

- The original human-only `train_models` contract is unchanged.
- Only Train labels fit the vocabulary and classifiers. Validation labels fit
  calibrators and thresholds; at least two distinct positive and negative
  validation inputs are required for each dimension.
- Label-free Test inputs are read only for identity/group/text exclusions.
  `TEST_GOLD_PRIVATE/test_labels.csv` is never opened or fitted.
- Sample IDs, groups, normalized text and normalized text/context cannot cross
  partitions. Opposite-split overlaps with the base artifact are rejected.
- Retained base sources are independently checked against Test even when raw
  reviewed data is omitted. Raw source records are required whenever hashed
  subtasks alone cannot establish text-only isolation; each supplied original
  record must match its recorded base hash.
- Identical classifier inputs are deduplicated; conflicting labels fail closed.
- Source files and the base artifact are fingerprinted and rechecked before
  output. Existing nonempty output directories are rejected.
- The manifest records source hashes, AI provenance, the optional reviewed-seed
  hash, validation support, base artifact fingerprints, preserved gate state,
  and `CANDIDATE_NOT_PROMOTED`. It makes no independent human-Gold claim.
- Split/boundary heads, features and thresholds are retained. The 0.08 margin
  and semantic review checks are unchanged.

Planning audits now include `uncertain_dimensions[task_id]`, with each blocked
dimension's score, threshold, absolute distance, margin and selected-label flag.
This explains the review decision; it does not waive it.

## Verification and remaining acceptance

Test-first checks cover false human claims, Test contamination, group/text
leakage, insufficient validation support, exact serialized gate preservation,
identical gate scores, immutable source assets, candidate loading, malformed
probabilities, corrupted artifacts, the CLI and uncertainty details.

On 2026-11-21, this command passed **93 tests** using real joblib 1.5.2,
scikit-learn 1.7.2 and scipy 1.16.3 in an isolated local dependency directory:

```bash
python -m unittest ml.tests.test_hybrid_coverage ml.tests.test_hybrid_models \
  ml.tests.test_hybrid_planner ml.tests.test_hybrid_cli -v
```

The actual v0.5.1 loader separately passed with 272 Train/Validation label rows
and 48 label-free Test inputs audited. No private Test labels were opened.

The later review found a conditional retained-base/Test exclusion gap when raw
reviewed records were omitted. Three regressions reproduced the gap before the
fix. The fix adds provenance checks only; it does not alter label fitting,
calibration, threshold selection, the 0.08 margin or frozen gate behavior.

Use the read-only evaluator to re-audit an already trained candidate and inspect
validation F1, abstention and the actual scores surrounding each threshold:

```bash
python -m ml.hybrid.cli compare-coverage \
  --base-artifact artifacts/planner \
  --candidate-artifact artifacts/planner-coverage-v1 \
  --dataset-dir ../ly/data/datasets/v051_320 \
  --reviewed-data /root/autodl-tmp/smarttoken-hybrid-20261117-01/hybrid_reviewed_20261117/reviewed_train_validation.jsonl \
  --encoder-path artifacts/encoder \
  --output coverage-validation-comparison.json
```

The output includes every validation score, per-dimension F1 and uncertainty
counts, and nearest scores below/at-or-above the frozen threshold. Any reported
gap midpoint is diagnostic only. The evaluator does not move thresholds, tune
models, promote a candidate, inspect private Test labels or execute tasks.
The exact supplied `text`/`context` convention is retained. Label-only clearance
does not assert that split or semantic gates also pass.

Real encoder training, comparison with the seed artifact, validation/probe
coverage, and any deployment selection remain separate server acceptance work.
Validation is used for calibration/threshold selection and is not a blind
accuracy benchmark. Historical full-pool independence remains unverified.
No candidate-quality improvement or promotion is claimed by these unit tests.
