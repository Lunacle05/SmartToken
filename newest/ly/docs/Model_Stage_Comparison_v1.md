# Model Stage Comparison v1

## 1. Compared stages

| Stage | Model |
|---|---|
| Baseline | TF-IDF + Logistic Regression |
| Semantic | multilingual-e5-small + per-label Logistic Regression |
| Targeted v2 | semantic model with instruction_following-only active-learning update |

## 2. Results

| Metric | Baseline | Semantic | Targeted v2 |
|---|---:|---:|---:|
| Micro-F1 | 0.7985 | 0.8250 | 0.8426 |
| Macro-F1 | 0.7379 | 0.8052 | 0.8203 |
| agents F1 | 0.0000 | 0.0000 | 0.6667 |
| instruction_following F1 | 0.3818 | 0.6491 | 0.6851 |

## 3. Interpretation

1. Semantic embeddings provide the largest overall gain.
2. Active learning on `instruction_following` further improves macro-F1.
3. `agents` remains statistically unstable because the independent test set contains only 2 positive samples.

## 4. Boundary

This is a **stage comparison**, not a clean structural-only / embedding-only / combined-feature ablation. A true combined-feature ablation would require a model using both structural features and embeddings in the same estimator.
