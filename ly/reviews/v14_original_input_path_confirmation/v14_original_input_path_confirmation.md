# V14 Original Input Path Confirmation

## Final Status

`ORIGINAL_INPUT_PATH_CONFIRMED`

The original V14/V12 research training path was **reconstructed SentencePiece**, not the original FastTokenizer.

Before this fix, the current Best8 research backend used the original FastTokenizer at 128 tokens for V14 heads. That was an `ORIGINAL_INPUT_PATH_MISMATCH`.

The minimal fix now routes the five V14 dimensions through the reconstructed SentencePiece path. The three V5-sourced dimensions continue through the original V5 FastTokenizer path.

## Historical Evidence

Actual source evidence:

- `V14_RESEARCH/src/ly_exp_common.py`, line 67:

```python
em=root/"output"/"embeddings_original_weights_reconstructed_json.npy"
```

- `V14_RESEARCH/src/exp0102_nested_cv.py`, line 203:

```python
"source":"V12 RECONSTRUCTED_TOKENIZER_RESEARCH_ONLY"
```

- `V14_RESEARCH/src/fit_research_heads.py`, lines 23-34:
  - `predict_from_embedding(bundle,prompts,E)`
  - requires aligned finite 384-dimensional embeddings
  - does not encode text inside the V14 head fitting script

- `reference/v19_original/LY_V19_multimodal_reasoning/run_v19.py`, lines 6-8:

```text
Available research embeddings come from reconstructed SentencePiece
```

- `reference/v19_original/ly_opt_work/run_v18_repair_fast.py`, line 229:

```text
'embedding_origin':'V12 128-token reconstructed SPM original weights'
```

## Cache Evidence

The only supplied cache is:

`embeddings_original_weights_reconstructed_json.npy`

SHA256:

`9a98cc116ed8809281e2a00f36f2b41ba07d628d138e93d0513203be052c5d88`

Shape:

`3831 x 384`

This is explicitly a reconstructed cache. No independently preserved original embedding cache and no original embedding-generation script were found in the supplied assets.

## Special-Token Impact

Input:

```text
<s> hello </s> <pad> <unk> [CLS]
```

Embedding difference between the original FastTokenizer and reconstructed SPM:

- Max absolute error: `0.055001795291900635`
- Cosine similarity: `0.929212212562561`

The five frozen V14 heads produced these differences:

| Dimension | Fast score | SPM score | Threshold | Fast prediction | SPM prediction | Flipped |
|---|---:|---:|---:|---:|---:|---:|
| Coding | 0.0645825098 | 0.1582675583 | 0.50 | 0 | 0 | No |
| Knowledge | 0.1180900329 | 0.2094721740 | 0.40 | 0 | 0 | No |
| Multilingual | 0.2161417608 | 0.2635373046 | 0.30 | 0 | 0 | No |
| Agents | 0.0273332230 | 0.0361658473 | 0.55 | 0 | 0 | No |
| Instruction Following | 0.0216590627 | 0.1422458015 | 0.35 | 0 | 0 | No |

No binary label flipped for this special-token case.

## Correct Current Path

After the minimal fix:

- V14 dimensions:
  - Coding
  - Knowledge
  - Multilingual
  - Agents
  - Instruction Following
  - use reconstructed SentencePiece, prompt-only, 128 tokens.

- V5-sourced dimensions:
  - Math
  - Reasoning
  - Multimodal
  - use original V5 FastTokenizer, prompt-only, 512 tokens.

No threshold, model weight, or Hybrid-H1 mapping was changed.

Official V5 remains the default production classifier.

## Residual Limit

The historical path is confirmed from explicit source labels and reports, but the original embedding-generation script and an independent non-reconstructed cache were not supplied. Therefore the path identity is confirmed, while exact historical cache-generation code remains unavailable.
