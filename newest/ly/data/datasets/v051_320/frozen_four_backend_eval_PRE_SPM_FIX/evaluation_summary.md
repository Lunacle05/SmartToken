# Frozen Eight-Model Research Evaluation

Evaluation label: `RESEARCH_EVALUATION_V051_AI_LABELS`

This is not an independent human blind test and is not a release score.

## Overall

| Split | V5 | Candidate C | Best8 | Hybrid-H1 |
|---|---:|---:|---:|---:|
| Validation | 0.6127 | 0.7185 | 0.7468 | 0.7397 |
| Research Test | 0.6304 | 0.7455 | 0.7246 | 0.7194 |

Best8 and Hybrid-H1 are marked `UNVERIFIED_PARITY_RESEARCH_ONLY` because the original V12 SentencePiece tokenizer was not present and token-ID parity could not be re-verified.

## Validation Per Dimension

| Model | Dimension | Precision | Recall | F1 | Accuracy | TP | FP | FN | TN | Positive Support | Negative Support |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| v5 | coding | 1.0000 | 0.6667 | 0.8000 | 0.9583 | 4 | 0 | 2 | 42 | 6 | 42 |
| v5 | math | 0.6667 | 0.9333 | 0.7778 | 0.8333 | 14 | 7 | 1 | 26 | 15 | 33 |
| v5 | reasoning | 0.4571 | 0.9412 | 0.6154 | 0.5833 | 16 | 19 | 1 | 12 | 17 | 31 |
| v5 | knowledge | 0.8000 | 0.5714 | 0.6667 | 0.7500 | 12 | 3 | 9 | 24 | 21 | 27 |
| v5 | multimodal | 1.0000 | 0.8462 | 0.9167 | 0.9583 | 11 | 0 | 2 | 35 | 13 | 35 |
| v5 | multilingual | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 4 | 0 | 0 | 44 | 4 | 44 |
| v5 | agents | 0.0000 | 0.0000 | 0.0000 | 0.9375 | 0 | 1 | 2 | 45 | 2 | 46 |
| v5 | instruction_following | 0.0698 | 0.6000 | 0.1250 | 0.1250 | 3 | 40 | 2 | 3 | 5 | 43 |
| candidate_c | coding | 1.0000 | 0.8333 | 0.9091 | 0.9792 | 5 | 0 | 1 | 42 | 6 | 42 |
| candidate_c | math | 0.6818 | 1.0000 | 0.8108 | 0.8542 | 15 | 7 | 0 | 26 | 15 | 33 |
| candidate_c | reasoning | 0.4571 | 0.9412 | 0.6154 | 0.5833 | 16 | 19 | 1 | 12 | 17 | 31 |
| candidate_c | knowledge | 0.6957 | 0.7619 | 0.7273 | 0.7500 | 16 | 7 | 5 | 20 | 21 | 27 |
| candidate_c | multimodal | 1.0000 | 0.9231 | 0.9600 | 0.9792 | 12 | 0 | 1 | 35 | 13 | 35 |
| candidate_c | multilingual | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 4 | 0 | 0 | 44 | 4 | 44 |
| candidate_c | agents | 1.0000 | 0.5000 | 0.6667 | 0.9792 | 1 | 0 | 1 | 46 | 2 | 46 |
| candidate_c | instruction_following | 0.0345 | 0.2000 | 0.0588 | 0.3333 | 1 | 28 | 4 | 15 | 5 | 43 |
| best8 | coding | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 6 | 0 | 0 | 42 | 6 | 42 |
| best8 | math | 0.6818 | 1.0000 | 0.8108 | 0.8542 | 15 | 7 | 0 | 26 | 15 | 33 |
| best8 | reasoning | 0.4211 | 0.9412 | 0.5818 | 0.5208 | 16 | 22 | 1 | 9 | 17 | 31 |
| best8 | knowledge | 0.6061 | 0.9524 | 0.7407 | 0.7083 | 20 | 13 | 1 | 14 | 21 | 27 |
| best8 | multimodal | 1.0000 | 0.8462 | 0.9167 | 0.9583 | 11 | 0 | 2 | 35 | 13 | 35 |
| best8 | multilingual | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 4 | 0 | 0 | 44 | 4 | 44 |
| best8 | agents | 0.5000 | 1.0000 | 0.6667 | 0.9583 | 2 | 2 | 0 | 44 | 2 | 46 |
| best8 | instruction_following | 0.1538 | 0.8000 | 0.2581 | 0.5208 | 4 | 22 | 1 | 21 | 5 | 43 |
| hybrid_h1 | coding | 1.0000 | 0.8333 | 0.9091 | 0.9792 | 5 | 0 | 1 | 42 | 6 | 42 |
| hybrid_h1 | math | 0.6818 | 1.0000 | 0.8108 | 0.8542 | 15 | 7 | 0 | 26 | 15 | 33 |
| hybrid_h1 | reasoning | 0.4571 | 0.9412 | 0.6154 | 0.5833 | 16 | 19 | 1 | 12 | 17 | 31 |
| hybrid_h1 | knowledge | 0.6061 | 0.9524 | 0.7407 | 0.7083 | 20 | 13 | 1 | 14 | 21 | 27 |
| hybrid_h1 | multimodal | 1.0000 | 0.8462 | 0.9167 | 0.9583 | 11 | 0 | 2 | 35 | 13 | 35 |
| hybrid_h1 | multilingual | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 4 | 0 | 0 | 44 | 4 | 44 |
| hybrid_h1 | agents | 0.5000 | 1.0000 | 0.6667 | 0.9583 | 2 | 2 | 0 | 44 | 2 | 46 |
| hybrid_h1 | instruction_following | 0.1538 | 0.8000 | 0.2581 | 0.5208 | 4 | 22 | 1 | 21 | 5 | 43 |

## Research Test Per Dimension

| Model | Dimension | Precision | Recall | F1 | Accuracy | TP | FP | FN | TN | Positive Support | Negative Support |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| v5 | coding | 1.0000 | 0.7143 | 0.8333 | 0.9583 | 5 | 0 | 2 | 41 | 7 | 41 |
| v5 | math | 0.8500 | 1.0000 | 0.9189 | 0.9375 | 17 | 3 | 0 | 28 | 17 | 31 |
| v5 | reasoning | 0.4865 | 1.0000 | 0.6545 | 0.6042 | 18 | 19 | 0 | 11 | 18 | 30 |
| v5 | knowledge | 0.6667 | 0.6000 | 0.6316 | 0.7083 | 12 | 6 | 8 | 22 | 20 | 28 |
| v5 | multimodal | 0.8462 | 1.0000 | 0.9167 | 0.9583 | 11 | 2 | 0 | 35 | 11 | 37 |
| v5 | multilingual | 1.0000 | 0.7500 | 0.8571 | 0.9792 | 3 | 0 | 1 | 44 | 4 | 44 |
| v5 | agents | 0.0000 | 0.0000 | 0.0000 | 0.9583 | 0 | 0 | 2 | 46 | 2 | 46 |
| v5 | instruction_following | 0.1304 | 1.0000 | 0.2308 | 0.1667 | 6 | 40 | 0 | 2 | 6 | 42 |
| candidate_c | coding | 0.8571 | 0.8571 | 0.8571 | 0.9583 | 6 | 1 | 1 | 40 | 7 | 41 |
| candidate_c | math | 0.7727 | 1.0000 | 0.8718 | 0.8958 | 17 | 5 | 0 | 26 | 17 | 31 |
| candidate_c | reasoning | 0.5000 | 1.0000 | 0.6667 | 0.6250 | 18 | 18 | 0 | 12 | 18 | 30 |
| candidate_c | knowledge | 0.7826 | 0.9000 | 0.8372 | 0.8542 | 18 | 5 | 2 | 23 | 20 | 28 |
| candidate_c | multimodal | 0.9167 | 1.0000 | 0.9565 | 0.9792 | 11 | 1 | 0 | 36 | 11 | 37 |
| candidate_c | multilingual | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 4 | 0 | 0 | 44 | 4 | 44 |
| candidate_c | agents | 1.0000 | 0.5000 | 0.6667 | 0.9792 | 1 | 0 | 1 | 46 | 2 | 46 |
| candidate_c | instruction_following | 0.0645 | 0.3333 | 0.1081 | 0.3125 | 2 | 29 | 4 | 13 | 6 | 42 |
| best8 | coding | 0.8750 | 1.0000 | 0.9333 | 0.9792 | 7 | 1 | 0 | 40 | 7 | 41 |
| best8 | math | 0.7083 | 1.0000 | 0.8293 | 0.8542 | 17 | 7 | 0 | 24 | 17 | 31 |
| best8 | reasoning | 0.4615 | 1.0000 | 0.6316 | 0.5625 | 18 | 21 | 0 | 9 | 18 | 30 |
| best8 | knowledge | 0.5882 | 1.0000 | 0.7407 | 0.7083 | 20 | 14 | 0 | 14 | 20 | 28 |
| best8 | multimodal | 0.7857 | 1.0000 | 0.8800 | 0.9375 | 11 | 3 | 0 | 34 | 11 | 37 |
| best8 | multilingual | 1.0000 | 0.7500 | 0.8571 | 0.9792 | 3 | 0 | 1 | 44 | 4 | 44 |
| best8 | agents | 0.4000 | 1.0000 | 0.5714 | 0.9375 | 2 | 3 | 0 | 43 | 2 | 46 |
| best8 | instruction_following | 0.2143 | 1.0000 | 0.3529 | 0.5417 | 6 | 22 | 0 | 20 | 6 | 42 |
| hybrid_h1 | coding | 0.8571 | 0.8571 | 0.8571 | 0.9583 | 6 | 1 | 1 | 40 | 7 | 41 |
| hybrid_h1 | math | 0.7083 | 1.0000 | 0.8293 | 0.8542 | 17 | 7 | 0 | 24 | 17 | 31 |
| hybrid_h1 | reasoning | 0.5000 | 1.0000 | 0.6667 | 0.6250 | 18 | 18 | 0 | 12 | 18 | 30 |
| hybrid_h1 | knowledge | 0.5882 | 1.0000 | 0.7407 | 0.7083 | 20 | 14 | 0 | 14 | 20 | 28 |
| hybrid_h1 | multimodal | 0.7857 | 1.0000 | 0.8800 | 0.9375 | 11 | 3 | 0 | 34 | 11 | 37 |
| hybrid_h1 | multilingual | 1.0000 | 0.7500 | 0.8571 | 0.9792 | 3 | 0 | 1 | 44 | 4 | 44 |
| hybrid_h1 | agents | 0.4000 | 1.0000 | 0.5714 | 0.9375 | 2 | 3 | 0 | 43 | 2 | 46 |
| hybrid_h1 | instruction_following | 0.2143 | 1.0000 | 0.3529 | 0.5417 | 6 | 22 | 0 | 20 | 6 | 42 |

## Main Source Macro-F1

| Split | Model | Source | Rows | Macro-F1 |
|---|---|---|---:|---:|
| Validation | v5 | llmrouter_generic | 10 | 0.4504 |
| Validation | v5 | memory_locomo | 5 | 0.0000 |
| Validation | v5 | memory_longmemeval | 4 | 0.1750 |
| Validation | v5 | multimodal_geometry3k | 3 | 0.3125 |
| Validation | v5 | multimodal_mathvista | 4 | 0.2946 |
| Validation | v5 | personalized | 15 | 0.4486 |
| Validation | v5 | timeseries | 3 | 0.1250 |
| Validation | v5 | video | 4 | 0.2500 |
| Validation | candidate_c | llmrouter_generic | 10 | 0.4331 |
| Validation | candidate_c | memory_locomo | 5 | 0.0417 |
| Validation | candidate_c | memory_longmemeval | 4 | 0.1750 |
| Validation | candidate_c | multimodal_geometry3k | 3 | 0.3125 |
| Validation | candidate_c | multimodal_mathvista | 4 | 0.2821 |
| Validation | candidate_c | personalized | 15 | 0.6725 |
| Validation | candidate_c | timeseries | 3 | 0.1250 |
| Validation | candidate_c | video | 4 | 0.2500 |
| Validation | best8 | llmrouter_generic | 10 | 0.4365 |
| Validation | best8 | memory_locomo | 5 | 0.1250 |
| Validation | best8 | memory_longmemeval | 4 | 0.1750 |
| Validation | best8 | multimodal_geometry3k | 3 | 0.3125 |
| Validation | best8 | multimodal_mathvista | 4 | 0.2946 |
| Validation | best8 | personalized | 15 | 0.7069 |
| Validation | best8 | timeseries | 3 | 0.1250 |
| Validation | best8 | video | 4 | 0.2500 |
| Validation | hybrid_h1 | llmrouter_generic | 10 | 0.4306 |
| Validation | hybrid_h1 | memory_locomo | 5 | 0.1250 |
| Validation | hybrid_h1 | memory_longmemeval | 4 | 0.1750 |
| Validation | hybrid_h1 | multimodal_geometry3k | 3 | 0.3125 |
| Validation | hybrid_h1 | multimodal_mathvista | 4 | 0.2821 |
| Validation | hybrid_h1 | personalized | 15 | 0.7113 |
| Validation | hybrid_h1 | timeseries | 3 | 0.1250 |
| Validation | hybrid_h1 | video | 4 | 0.2500 |
| Research Test | v5 | llmrouter_generic | 8 | 0.4500 |
| Research Test | v5 | memory_locomo | 5 | 0.0000 |
| Research Test | v5 | memory_longmemeval | 4 | 0.1750 |
| Research Test | v5 | multimodal_geometry3k | 4 | 0.3571 |
| Research Test | v5 | multimodal_mathvista | 4 | 0.3155 |
| Research Test | v5 | personalized | 15 | 0.5194 |
| Research Test | v5 | timeseries | 5 | 0.2188 |
| Research Test | v5 | video | 3 | 0.2500 |
| Research Test | candidate_c | llmrouter_generic | 8 | 0.4500 |
| Research Test | candidate_c | memory_locomo | 5 | 0.1111 |
| Research Test | candidate_c | memory_longmemeval | 4 | 0.1750 |
| Research Test | candidate_c | multimodal_geometry3k | 4 | 0.3571 |
| Research Test | candidate_c | multimodal_mathvista | 4 | 0.3155 |
| Research Test | candidate_c | personalized | 15 | 0.5896 |
| Research Test | candidate_c | timeseries | 5 | 0.2188 |
| Research Test | candidate_c | video | 3 | 0.2500 |
| Research Test | best8 | llmrouter_generic | 8 | 0.4500 |
| Research Test | best8 | memory_locomo | 5 | 0.1250 |
| Research Test | best8 | memory_longmemeval | 4 | 0.1750 |
| Research Test | best8 | multimodal_geometry3k | 4 | 0.3571 |
| Research Test | best8 | multimodal_mathvista | 4 | 0.3155 |
| Research Test | best8 | personalized | 15 | 0.6636 |
| Research Test | best8 | timeseries | 5 | 0.2604 |
| Research Test | best8 | video | 3 | 0.2500 |
| Research Test | hybrid_h1 | llmrouter_generic | 8 | 0.4500 |
| Research Test | hybrid_h1 | memory_locomo | 5 | 0.1250 |
| Research Test | hybrid_h1 | memory_longmemeval | 4 | 0.1750 |
| Research Test | hybrid_h1 | multimodal_geometry3k | 4 | 0.3571 |
| Research Test | hybrid_h1 | multimodal_mathvista | 4 | 0.3155 |
| Research Test | hybrid_h1 | personalized | 15 | 0.6735 |
| Research Test | hybrid_h1 | timeseries | 5 | 0.2604 |
| Research Test | hybrid_h1 | video | 3 | 0.2500 |

## Blocking Evidence

- V14 original tokenizer parity remains unverified.
- The v0.5.1 labels are AI-reviewed research labels, not independently adjudicated human Gold.
- Full historical training/evaluation overlap isolation remains `UNVERIFIED`.
- No model is promoted by this evaluation.
