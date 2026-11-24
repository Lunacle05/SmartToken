# Sentence Transformer Upgrade

## 1. Objective

Replace the original TF-IDF + Logistic Regression classifier with a multilingual semantic embedding model to improve:

1. Chinese prompts
2. `instruction_following`
3. `agents`
4. overall macro-F1

## 2. Selected model

```text
intfloat/multilingual-e5-small
```

Reasons:

- small enough for local inference
- multilingual
- good semantic separation
- available offline after caching

## 3. Implementation

Training script:

```text
ly/scripts/train_sentence_transformer_classifier.py
```

Current production model:

```text
ly/data/models/task_classifier/sentence_transformer_active_learning_targeted_v2_if_only/model_bundle.joblib
```

## 4. Results

| Metric | TF-IDF baseline | Sentence Transformer | Active-learning targeted |
|---|---:|---:|---:|
| Micro-F1 | 0.7985 | 0.8250 | 0.8426 |
| Macro-F1 | 0.7379 | 0.8052 | 0.8203 |
| agents F1 | 0.0000 | 0.0000 | 0.6667 |
| instruction_following F1 | 0.3818 | 0.6491 | 0.6851 |

## 5. Remaining limitation

`agents` still has only two positive samples in the frozen independent test set, so its F1 remains unstable.

## 6. Reproduction

```powershell
python -X utf8 ly/scripts/train_sentence_transformer_classifier.py
```
