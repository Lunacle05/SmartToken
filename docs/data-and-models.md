# Data and models

This reference describes the frozen data and model assets used by SmartToken. Commands assume that the extracted project directory is named `SmartToken` and that the shell is in that directory. Runtime paths are relative to this root. Runtime settings are in `config/runtime.json`; the file inventory is `manifest.json`. Use `python scripts/manage.py check` to inspect the local installation, and `start`, `status`, `access`, and `stop` through the same entry point to manage it.

## Token prediction data

The selected checkpoint's historical training population contained **630,909 normalized model–prompt records**, representing **50 model identities**. A record is an observed prompt/model pair with recorded input and output token counts. The number of records is not the number of unique prompts. Training data is supplied through upstream download links; this package retains the model configuration, catalog, and provenance sidecars and does not bundle the normalized Arrow or Parquet records. It also does not contain the generation weights of the 50 external models.

| Upstream collection | Records in the frozen normalized dataset | Reference |
| --- | ---: | --- |
| LLMRouterBench | 485,071 | [Repository](https://github.com/ynulihao/LLMRouterBench); [evaluation documentation](https://github.com/ynulihao/LLMRouterBench/blob/main/evaluation/README.md) |
| xRouteBench | 145,838 | [Hugging Face dataset](https://huggingface.co/datasets/ulab-ai/xRouteBench); [dataset documentation](https://huggingface.co/datasets/ulab-ai/xRouteBench/blob/main/README.md) |

`deep_learning/data/dl/catalog.json`, `mapping_rules.json`, and `mapping_report.json` describe the historical identity catalog and dimension mapping. The source counts above and split counts below describe that historical population. Rebuilding from the current upstream downloads creates a new local dataset; neither its record counts nor its bytes are promised to match the historical population.

Each row retains `source`, `dataset`, `source_split`, normalized `model_id`, `raw_model_name`, `prompt`, `original_query`, `input_tokens`, `output_tokens`, and the frozen training `split`. Annotation metadata is retained in `dimensions`, `dimension_mask`, `label_source`, `label_policy_version`, `mapping_version`, `mapping_evidence`, `mapping_reference`, and `mapping_scope`. `source_split` describes the upstream source; `split` controls model training. They are separate fields.

| Frozen split field | Records |
| --- | ---: |
| `train` | 438,964 |
| `valid` | 96,334 |
| `test` | 95,611 |

Training reads the dataset's stored split field. For a new download, normalization assigns deterministic 70/15/15 splits by SHA-256 of the seed and whitespace-normalized, case-folded original question. All executions of the same question stay in the same split. The loader also checks that normalized question and available parent identifiers do not cross splits. A changed upstream population can change the realized split counts.

The dimension mapping is `dataset_proxy_0.5.1_v2`, with label policy `0.5.1`. It maps benchmark categories to partial task requirements; these are not human annotations of every individual prompt. The dataset retains 598,017 rows with dataset proxies and 32,892 rows with missing annotations. Unknown dimensions remain unknown through the explicit mask. In particular, the stored mapping does not establish multilingual, multimodal, or instruction-following annotations. The mapping also references [KOR-Bench](https://github.com/KOR-Bench/KOR-Bench).

## Download and normalize training data

The xRouteBench dataset card exposes `llmrouter_generic/train.parquet` and `llmrouter_generic/test.parquet`. LLMRouterBench's evaluation documentation links the full result archive on Hugging Face. Use these direct downloads:

| Required file | Download |
| --- | --- |
| xRouteBench training source split | [train.parquet](https://huggingface.co/datasets/ulab-ai/xRouteBench/resolve/main/llmrouter_generic/train.parquet?download=true) |
| xRouteBench held-out source split | [test.parquet](https://huggingface.co/datasets/ulab-ai/xRouteBench/resolve/main/llmrouter_generic/test.parquet?download=true) |
| LLMRouterBench execution archive | [bench-release.tar.gz](https://huggingface.co/datasets/NPULH/LLMRouterBench/resolve/main/bench-release.tar.gz?download=true) |

The LLMRouterBench archive is about 1.28 GB compressed. Allow additional disk space for extraction, normalized records, and encoder features. The commands below download the full archive, not the small example archive. Create a **separate Python 3.12 training environment** with the dedicated requirements. That file pins `pyarrow==25.0.1` as part of the historical training dependency set; this links-only workflow does not use byte-exact compact-dataset restoration.

```bash
uv venv --python 3.12.16 .venv-training --seed
.venv-training/bin/python -m pip install -r deep_learning/requirements-training.txt
mkdir -p outputs/reproduction/raw/llmrouterbench/extracted/bench-release
curl -L --fail --retry 3 'https://huggingface.co/datasets/ulab-ai/xRouteBench/resolve/main/llmrouter_generic/train.parquet?download=true' -o outputs/reproduction/raw/train.parquet
curl -L --fail --retry 3 'https://huggingface.co/datasets/ulab-ai/xRouteBench/resolve/main/llmrouter_generic/test.parquet?download=true' -o outputs/reproduction/raw/test.parquet
curl -L --fail --retry 3 'https://huggingface.co/datasets/NPULH/LLMRouterBench/resolve/main/bench-release.tar.gz?download=true' -o outputs/reproduction/raw/llmrouterbench/bench-release.tar.gz
tar -xzf outputs/reproduction/raw/llmrouterbench/bench-release.tar.gz -C outputs/reproduction/raw/llmrouterbench/extracted/bench-release
.venv-training/bin/python -m deep_learning.dl.data_pipeline --raw-dir outputs/reproduction/raw --output-dir outputs/reproduction/data --seed 42
```

These shell commands target Linux/WSL, matching the runtime bootstrap. In PowerShell, create the environment with `py -3.12 -m venv .venv-training`, replace `.venv-training/bin/python` with `.venv-training/Scripts/python.exe`, create the extraction directory with `New-Item -ItemType Directory -Force`, and use `curl.exe` for the downloads. `tar` is available in current Windows installations.

The raw layout consumed by `deep_learning.dl.data_pipeline` is:

```text
outputs/reproduction/raw/
  train.parquet
  test.parquet
  llmrouterbench/
    bench-release.tar.gz
    extracted/
      bench-release/
        ... execution result JSON files, discovered recursively ...
```

The archive can retain its own nested top-level directories inside the extraction destination. Keep its internal dataset/split/model hierarchy intact: the parser uses document metadata first and the containing directories as a fallback. A usable LLMRouterBench result JSON has a `records` list, with `prompt`, `origin_query`, `prompt_tokens`, and `completion_tokens`; model identity comes from `model_name` or the parent directory. Demo files are excluded. xRouteBench requires `task_name`, `query`, `model_name`, `input_tokens`, and `output_tokens` columns.

Normalization accepts the fixed published model identities, drops missing or nonpositive token counts and empty texts, removes duplicate source/dataset/model/prompt/original-query combinations, groups question splits, and writes `records.parquet`, `catalog.json`, and a local `manifest.json` under `outputs/reproduction/data`. It fails if expected model coverage is missing. Keep this generated catalog with its records; do not overwrite the runtime catalog with it. Use a fresh output directory to avoid replacing previous work.

The raw normalization command does not generate task capability annotations. For the label-free training command below, absent annotations are accepted as missing. The historical mapping sidecars explain the saved checkpoint's provenance; they are not a new set of human labels for freshly downloaded records.

| Asset | SHA-256 |
| --- | --- |
| Historical normalized `records.parquet` fingerprint | `f7f782a430bd30c0aef9efaa3fcdaa6115ed0d9910f5c45fce117b907c8534c7` |
| Historical catalog fingerprint | `d9aed9d415029bb42a9005c0f8fe3e1ca7d90fe003cdbed34ce1ef738f9cef86` |

These fingerprints identify the saved artifact's historical inputs. They are not download checksums for the current upstream files and are not an assertion that a fresh normalization recreates those inputs exactly.

## Selected token predictor

The active checkpoint is `deep_learning/artifacts/token_predictor/selected/model.pt`, accompanied by `model_config.json`. Its architecture identifier is `model_aware_v3`.

The frozen text encoder is [sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2](https://huggingface.co/sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2), pinned to revision `e8f8c211226b894fcb81acc59f3b34ba3efd5f42`. Text is sampled in up to eight uniformly spaced windows of at most 120 encoder tokens, including both ends. The first, mean, and last normalized window embeddings provide 1,152 semantic features. Another 22 features describe the full prompt's length, structure, character ratios, and explicit length constraints, giving a 1,174-dimensional text vector.

The regression network adds log character length, uses two shared 128-unit ReLU layers, a 16-dimensional model identity embedding, a conditioned 64-unit layer, and a separate output head for each model identity. It predicts `log1p(output_tokens)` and converts that prediction back to an output token estimate. Identity ordering comes from the saved model configuration and catalog.

**The selected checkpoint does not consume task label features.** Its saved configuration has `use_label_features: false`, `label_dimensions: 0`, and `embedding_dim: 1174`. The v3 implementation can accept labels, masks, and annotation sources, but that optional input path is disabled in the active artifact. Retaining a label schema and annotation provenance in its configuration does not mean those labels were network inputs. Changing the selected checkpoint to enable labels would require training a compatible new artifact.

## Train a new checkpoint

Run these commands from the SmartToken root after downloading and normalizing the data. The supplied encoder must remain at `deep_learning/artifacts/encoder`, with every file listed in `deep_learning/artifacts/encoder-manifest.json`. The explicit local encoder option verifies this manifest and loads the encoder without downloading weights.

```bash
.venv-training/bin/python -m deep_learning.dl.train_v3 --data-dir outputs/reproduction/data --output-dir outputs/reproduction/no-labels --cache-dir outputs/reproduction/features-v3 --encoder-path deep_learning/artifacts/encoder --epochs 20 --patience 4 --lr 0.001 --hidden-dim 128 --raw-loss-weight 0.5 --seed 42 --device cpu --batch-size 1024 --no-label-features
```

These model and optimization arguments match the selected artifact's recorded configuration. The freshly downloaded data may differ from its historical inputs. `--device cuda` can use a compatible GPU environment. Upstream data, hardware, and numerical library differences can change newly fitted weights; this workflow trains a new checkpoint and does not promise byte-identical reproduction of the saved weights.

Feature preparation can be run separately with the same local encoder and cache destination:

```bash
.venv-training/bin/python -m deep_learning.dl.train_v3 --data-dir outputs/reproduction/data --output-dir outputs/reproduction/no-labels --cache-dir outputs/reproduction/features-v3 --encoder-path deep_learning/artifacts/encoder --device cpu --prepare-only
```

The feature cache is tied to prompt order, encoder revision, and feature configuration. The trainer uses AdamW with weight decay `1e-4`. Its mixed objective is smooth L1 on log tokens with `beta=0.5`, plus `0.5 * original_token_MAE / 1000`. Checkpoint selection uses minimum validation MAE in original token units, with rounded predictions of at least one token. The held-out split is excluded from checkpoint selection. Use a new output directory for each candidate; the trainer refuses to overwrite an existing artifact. New training outputs do not automatically replace the runtime checkpoint.

## Planning population, prices, and token estimates

`artifacts/model_registry/historical50_registry_v2.json` preserves all **50** prediction identities. Only **24** have the required historical price evidence and enter cost-based planning. The remaining **26** retain predictions for audit purposes and are excluded from recommendations with missing price evidence. The registry marks historical models `callable: false`; a recommendation does not invoke any of those external models.

Historical rates come from exact matches to archived training records with observed prompt tokens, completion tokens, and billed costs. The fit has two columns, no intercept, rank two, nonnegative rates, and a maximum absolute billing residual of `1e-8` USD. If pooled billing is inconsistent, the builder fits whole source-file cohorts and deterministically chooses the largest verified cohort, with source path as a tie break. It retains competing regimes and the failed pooled fit. A selected rate describes that historical source cohort, not every historical request or today's provider quote. The xRoute archive does not supply the billing field needed by this procedure.

Prices use USD per million input or output tokens. The base cost expression is:

```text
(estimated_input_tokens * input_usd_per_1m
 + predicted_output_tokens * output_usd_per_1m) / 1_000_000
```

Dependency outputs contribute to later steps' input/context accounting. The historical input-token estimator uses each model's training-only ratio `sum(input_tokens) / sum(prompt_characters)`, applied to the actual rendered prompt length and rounded upward. This historical path applies ratio estimates to all 50 identities. The bundled Qwen tokenizer is a separate asset and does not make these estimates official model-specific tokenizer counts. Output tokens are predicted before generation and should be interpreted accordingly.

Capabilities and context capacity are separate constraints. Documented model-specific context windows and modalities can be loaded from the evidence file. A maximum observed input-plus-output length in the training archive is only an empirical lower bound on demonstrated context use; it does not establish a provider's physical context capacity. Score completion does not grant image or tool support to an unsupported model.

## Capability scores and their sources

The eight dimensions are `agents`, `coding`, `reasoning`, `knowledge`, `math`, `multilingual`, `multimodal`, and `instruction_following`. The active planning path uses the historical registry plus `model_evaluation/data/catalog/historical50_web_evidence.json` and `optimization/src/planning_scores.py`. Other catalog snapshots and benchmark policies in the repository are not substitutes for this active path.

The frozen historical anchors are coding, knowledge, math, and reasoning. They are means of binary archive scores on a common cohort of 1,547 questions available for all priced models, grouped by the stored category mapping. Only training records enter this construction. Raw per-dataset archive means are also retained separately, because unmatched cohorts are unsuitable for direct cross-model comparisons. Neither those raw means nor the common-cohort anchors establish final answer accuracy for a composed user workflow.

Missing dimensions are completed using an explicit heuristic:

1. Preserve an existing historical anchor.
2. For an identity that the evidence file treats as verified, use an eligible published absolute percentage divided by 100. Fixed benchmark-name preferences choose among metrics; lower values resolve the same preference rank when reasoning settings are uncertain. Error rates, relative improvements, win rates, and metrics explicitly excluded by the evidence are not used.
3. If no eligible metric exists, use inverse-distance weighting over up to three nearest models in the four historical anchor dimensions. Zero-distance peers are averaged. Donors come from the initial observed or published-proxy values, so a previously imputed value is not reused as a new donor label.
4. If no donor exists, use the model's own mean across the four historical anchors.

An unsupported dimension stays excluded. The current priced population contains 192 dimension positions: 96 historical values, 43 published benchmark proxies, 40 nearest-model estimates, and 13 explicit unsupported positions. Published percentages from different benchmarks are not calibrated to a common quality scale. Nearest-model values are estimates without an independent benchmark measurement. The resulting planning profile is marked heuristic and is not final answer accuracy.

The evidence file retains model version identity, native metric name, value, unit, source URL, and setting notes. Alias ambiguity matters: `gpt-5-chat` and `fin-r1` are marked `identity_verified: false`, so their published identity-dependent claims do not become score inputs. Comparative charts can quote another model's measurement; the notes distinguish those measurements from a vendor's own report.

The following index links to the frozen evidence's identity references. Consult each model's dimension entries for the exact metric source and setting before interpreting a score.

| Model identity | Identity reference | Published percentage metric sources retained in the evidence |
| --- | --- | --- |
| `claude-sonnet-4` | [Version reference](https://platform.claude.com/docs/en/release-notes/system-prompts/claude-sonnet-4) | [Source 1](https://www.anthropic.com/news/claude-4) |
| `gemini-2.5-pro` | [Version reference](https://storage.googleapis.com/deepmind-media/Model-Cards/Gemini-2-5-Pro-Model-Card.pdf) | [Source 1](https://storage.googleapis.com/deepmind-media/Model-Cards/Gemini-2-5-Pro-Model-Card.pdf) |
| `gemini-2.5-flash` | [Version reference](https://storage.googleapis.com/deepmind-media/Model-Cards/Gemini-2-5-Flash-Model-Card.pdf) | [Source 1](https://storage.googleapis.com/deepmind-media/Model-Cards/Gemini-2-5-Flash-Model-Card.pdf) |
| `gpt-5` | [Version reference](https://developers.openai.com/api/docs/models/gpt-5) | [Source 1](https://openai.com/index/introducing-gpt-5-for-developers/); [Source 2](https://cdn.openai.com/gpt-5-system-card.pdf) |
| `gpt-5-chat` | [Alias unresolved](https://openai.com/index/introducing-gpt-5-for-developers/) | No eligible published percentage listed |
| `glm-4.6` | [Version reference](https://huggingface.co/zai-org/GLM-4.6) | No eligible published percentage listed |
| `kimi-k2-0905` | [Version reference](https://huggingface.co/moonshotai/Kimi-K2-Instruct-0905) | [Source 1](https://huggingface.co/moonshotai/Kimi-K2-Instruct-0905/resolve/main/README.md?download=true) |
| `deepseek-r1-0528` | [Version reference](https://huggingface.co/deepseek-ai/DeepSeek-R1-0528) | [Source 1](https://huggingface.co/Qwen/Qwen3-235B-A22B-Thinking-2507); [Source 2](https://huggingface.co/deepseek-ai/DeepSeek-R1-0528-Qwen3-8B); [Source 3](https://huggingface.co/deepseek-ai/DeepSeek-R1-0528) |
| `deepseek-r1-0528-qwen3-8b` | [Version reference](https://huggingface.co/deepseek-ai/DeepSeek-R1-0528-Qwen3-8B) | [Source 1](https://huggingface.co/deepseek-ai/DeepSeek-R1-0528-Qwen3-8B) |
| `deepseek-r1-distill-qwen-7b` | [Version reference](https://api-docs.deepseek.com/news/news250120/) | [Source 1](https://huggingface.co/deepseek-ai/DeepSeek-R1-Distill-Qwen-7B) |
| `deepseek-v3-0324` | [Version reference](https://huggingface.co/deepseek-ai/DeepSeek-V3-0324) | [Source 1](https://huggingface.co/Qwen/Qwen3-235B-A22B-Instruct-2507); [Source 2](https://huggingface.co/deepseek-ai/DeepSeek-V3-0324) |
| `deepseek-v3.1-terminus` | [Version reference](https://api-docs.deepseek.com/news/news250922/) | [Source 1](https://huggingface.co/deepseek-ai/DeepSeek-V3.2-Exp) |
| `qwen3-235b-a22b-2507` | [Version reference](https://github.com/QwenLM/Qwen3) | [Source 1](https://huggingface.co/Qwen/Qwen3-235B-A22B-Instruct-2507) |
| `qwen3-235b-a22b-thinking-2507` | [Version reference](https://github.com/QwenLM/Qwen3) | [Source 1](https://huggingface.co/Qwen/Qwen3-235B-A22B-Thinking-2507) |
| `qwen3-8b` | [Version reference](https://github.com/QwenLM/Qwen3) | [Source 1](https://arxiv.org/html/2505.09388v1) |
| `deephermes-3-llama-3-8b-preview` | [Version reference](https://huggingface.co/NousResearch/DeepHermes-3-Llama-3-8B-Preview) | No eligible published percentage listed |
| `fin-r1` | [Alias unresolved](https://huggingface.co/SUFE-AIFLM-Lab/Fin-R1) | [Source 1](https://arxiv.org/html/2503.16252v5) |
| `gemma-2-9b-it` | [Version reference](https://huggingface.co/google/gemma-2-9b-it) | [Source 1](https://arxiv.org/html/2503.19786v1) |
| `intern-s1` | [Version reference](https://huggingface.co/internlm/Intern-S1) | [Source 1](https://huggingface.co/internlm/Intern-S1) |
| `intern-s1-mini` | [Version reference](https://huggingface.co/internlm/Intern-S1-mini) | [Source 1](https://huggingface.co/internlm/Intern-S1-mini) |
| `llama-3.1-8b-instruct` | [Version reference](https://huggingface.co/meta-llama/Llama-3.1-8B-Instruct) | [Source 1](https://huggingface.co/meta-llama/Llama-3.1-8B-Instruct) |
| `llama-3.1-8b-ultramedical` | [Version reference](https://huggingface.co/TsinghuaC3I/Llama-3.1-8B-UltraMedical) | [Source 1](https://huggingface.co/TsinghuaC3I/Llama-3.1-8B-UltraMedical) |
| `llama-3.1-nemotron-nano-8b-v1` | [Version reference](https://huggingface.co/nvidia/Llama-3.1-Nemotron-Nano-8B-v1) | [Source 1](https://huggingface.co/nvidia/Llama-3.1-Nemotron-Nano-8B-v1); [Source 2](https://arxiv.org/html/2505.00949v1) |
| `nvidia-nemotron-nano-9b-v2` | [Version reference](https://huggingface.co/nvidia/NVIDIA-Nemotron-Nano-9B-v2) | [Source 1](https://huggingface.co/nvidia/NVIDIA-Nemotron-Nano-9B-v2) |

## Required runtime assets

Keep the selected token checkpoint and its configuration, the complete frozen encoder and its manifest, the complete Qwen tokenizer and its manifest, the 50-identity catalog, the historical registry, and the historical web evidence file. Preserve binary files, catalog ordering, hashes, and serialized metadata.

The ML task classifier also needs its stored encoder/tokenizer, classifier heads, learned decomposition artifact, selection configuration, and the compact `selection_data` metadata read and hashed by `head_selector`. That metadata is a runtime dependency for head selection. Removing it changes or prevents model loading even though its contents originated in validation analysis. Historical internal module identifiers inside serialized artifacts are handled by the compatibility code; do not edit those strings by hand.

Runtime inference uses the saved checkpoint and catalog and does not retrain at startup. Training records are obtained separately through the upstream links above. The original normalized Arrow and Parquet files are not bundled, so an exact reconstruction of the 630,909 historical rows is not guaranteed by this package. Full upstream execution archives are also needed to rebuild billing/score evidence from source; normalized token records do not retain every upstream score and bill. Rebuilding those records does not automatically update the frozen planning registry.

The optional local semantic planner uses separately installed Ollama generation weights such as `qwen3:8b`. Those generation weights are separate from the ML/DL inference assets and are not supplied by the token prediction checkpoint. Their availability affects semantic planning, while the frozen token predictor itself uses its bundled local encoder and regression weights.
