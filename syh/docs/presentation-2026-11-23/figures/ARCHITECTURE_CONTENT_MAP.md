# Technical architecture: source and scope

This note accompanies `English-PNG/06-Technical-Architecture.png` and `Editable-PPT/SmartToken-Technical-Architecture-Editable.pptx`. It records repository evidence, not live model performance. The diagram follows task understanding, token estimation, constrained allocation, user selection and planning-report delivery.

The same content/source boundaries apply to the second-round layout revision, `English-PNG/07-Technical-Architecture-Refined.png` and `Editable-PPT/SmartToken-Technical-Architecture-Refined-Editable.pptx`. Its vertical task-to-model arrows denote assignments; task execution dependencies remain exclusively in the fork/join DAGs. The revision changes layout and hierarchy, not the underlying architecture or evidence.

## Input and ML

- Prompt and context are supported inputs. Budget and quality/preferences are control inputs to allocation. Arbitrary PDF/CSV/DOC ingestion is deliberately omitted: `newest/ly/src/task_decomposer/adapter.py` rejects nonempty `input_refs` in the current contract.
- `newest/ly/src/task_decomposer/research_backends.py` implements local V5/E5 features, character TF-IDF in relevant candidates, and dimension-specific classifier selection. `newest/scripts/start_course_mock.ps1` selects `best_per_dimension`. Feature branches in the figure summarize these sources; they do not claim every dimension uses an identical fused head. Research acknowledgements and encoder-parity limits remain as recorded in those sources.
- The eight capabilities are agents, coding, reasoning, knowledge, math, multilingual, multimodal and instruction following. Short labels in the figure are space-saving labels for these dimensions, not additional dimensions.
- `newest/ly/src/task_decomposer/decomposer.py` and `ml_splitter.py` implement task decomposition, structural validation and fallback. `newest/syh/src/subtask_classification.py` reclassifies split subtasks. Direct contains one task before allocation. Split edges represent `depends_on`; the pictured four-task fork/join is an example, not an asserted topology for all requests.

## DL catalogue versus routing catalogue

- `llc/data/dl/catalog.json` and `newest/llc/data/dl/catalog.json` include Qwen, Llama, DeepSeek, Gemma and Claude variants, among other families. The five marks are examples from that DL catalogue, not its exhaustive membership. The Meta mark identifies the Llama family.
- `newest/llc/dl/model.py` implements `ModelAwareRegressor`: text vectors and text length, a model-ID embedding, conditioned regression and model-specific heads predict log output-token count. `newest/llc/dl/predictor.py` maps model IDs to estimates. The drawn network is a structural illustration, not exact layer widths.
- The **current integrated planning path** uses Qwen3-8B reference Token estimates to quote other candidates using their dated prices. See `newest/syh/src/planning_allocator.py`, `newest/syh/team_integration.py`, `newest/docs/SMARTTOKEN_V55_PLAN_ONLY.md`. Therefore the matrix is labelled **proxy quotes**, not independent measurements/predictions for every catalogue model.
- Routing eligibility, historical prices and historical quality come from the separate YJR catalogue (`newest/yjr/configs/models.json`, `newest/yjr/src/model_catalog/planning_catalog.py`). Its current membership must not be conflated with the broader DL catalogue. A Qwen entry in the DL catalogue does not by itself establish a Qwen entry in every active routing configuration.
- The green reference-data box feeds the allocation input. Historical Q is reference evidence; it is not a neural prediction of the correctness of the delivered answer. Capability requirements are ML outputs; catalogue capability/eligibility is reference data.

## Optimization and delivery

- `newest/syh/src/planning_allocator.py` evaluates Direct/Split allocations with budget, capability, context and applicable quality evidence. `newest/docs/ARCHITECTURE.md` defines cost, balanced and quality priorities. Evidence gaps can cause fallback ordering and identical winners across strategies.
- Matrix shading, cost-quality frontier points, and the three allocation rows are **schematics with no empirical numbers**. `m1`, `m2`, `m3` denote abstract routing candidates; they do not assign the five brand families to measured ranks. The figure does not prove savings, different winners, or a quality improvement.
- Choice gates the selected task-model plan, which is kept with its snapshot/report. The delivered fork/join preserves the same dependencies as the planning example. The orange loop means user review/revision; it does not represent online training.
- This figure shows the current planning/report path. Existing Workflow Runner and Adapter interfaces are retained elsewhere in the project; the diagram does not imply that candidate Providers were executed. No services or model calls are required to regenerate the figure.

## Editable asset provenance

All text, graphs, heatmap cells, curves, arrows and panels are native editable PowerPoint objects. Only five brand marks are raster images, sourced from Lobe Icons static PNG 2.12.0. Exact URLs and MIT notice are retained in `assets/model-brands/` and in the slide notes. Brand marks do not imply endorsement. Five native stage groups have grouping restrictions removed.

Rebuild: `build_technical_architecture.py`, `build_editable_architecture.mjs --technical`, then `export_visual_architecture.mjs --technical`. Set the bundled runtime and presentation-skill environment variables as described in `Editable-PPT/README.md`. Final PNG is rendered from the finalized grouped PPT, not from a separate drawing. Select a fresh final filename or archive the preceding unpublished output before a revision.
