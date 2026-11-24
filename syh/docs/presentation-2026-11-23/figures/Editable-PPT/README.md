# Editable architecture and DFD slides

## Round-two layout refinement (latest)

`SmartToken-Technical-Architecture-Refined-Editable.pptx` and `../English-PNG/07-Technical-Architecture-Refined.png` retain the technical diagram's content and provenance while refining layout. All five headers share a baseline and height, INPUT has a matching boundary, the wordmark aligns with the common page rule, and stage bodies share the same bottom edge. Capability labels increase from 17 to 21 logical points. Three strategy rows use vertically paired task/model nodes, model labels increase from 17 to 22 points, and row spacing increases from 45 to 68 units. Vertical assignment arrows are not task-dependency edges. Main data-flow strokes are 4–4.5 units; auxiliary paths and orange control/review lanes remain lighter.

Use `build_technical_architecture_refined.py`, then `build_editable_architecture.mjs --refined` and `export_visual_architecture.mjs --refined` to regenerate. The source pipeline and content boundaries in `../ARCHITECTURE_CONTENT_MAP.md` still apply. The preceding technical edition is preserved. This edition keeps five native groups, editable diagrams/text and five sourced brand images; the PNG is rendered from the final grouped PPT. Review includes 1920-wide and 1280-wide renders in addition to package/import validation.

## Dense technical architecture (first edition)

`SmartToken-Technical-Architecture-Editable.pptx` and `../English-PNG/06-Technical-Architecture.png` are the latest requested technical/paper figure. Input leads to ML planning, DL estimates, constrained optimization and selected-plan report delivery. Native objects show an eight-dimension capability vector, Direct and a fork/join task DAG, a model-aware regressor, task/model proxy-cost heatmap, conceptual cost-quality frontier and task-model allocations. Five stage groups can be ungrouped/regrouped; only the five model-family brand marks are raster assets. PNG is 5760 x 3240, rendered from the finalized PPT.

Qwen, Llama, DeepSeek, Gemma and Claude are example families from the **DL catalogue**. The figure separately shows the **routing catalogue** for price, capability and historical quality; these catalogues have different membership. The planner's current Qwen3-8B reference-token basis is explicitly labelled. ML uses local E5 and relevant TF-IDF features, not the DL MiniLM encoder. No PDF/CSV ingestion, measured quality, live Provider execution or measured savings is claimed. See `../ARCHITECTURE_CONTENT_MAP.md` for exact repository sources and scope.

Rebuild using `build_technical_architecture.py`, `build_editable_architecture.mjs --technical`, then `export_visual_architecture.mjs --technical`. Font, package, geometry and first-party import checks are followed by final visual inspection. Full asset URLs and license remain in slide notes.

## Previous USER / CORE / DATA layout refinement

`SmartToken-Architecture-Final-Editable.pptx` and `../English-PNG/05-Reference-Architecture.png` follow the user's latest selected reference: USER / CORE / DATA, with Task Planning, Resource Estimates, Route Optimization and Workflow Delivery. The chosen reference takes precedence over the separate conference-pipeline variant below. Main objects remain editable and grouped; only the two sourced brand marks are embedded images.

Reviewed flow directions: task/budget enters Task Planning; recommendations go from Route Optimization to Compare routes; user choice goes from Choose a route to delivery; reports/estimates return from delivery to View results. Choice and results use separate arrows instead of one ambiguous bidirectional arrow. DL estimates feed Tokens, and Tokens plus reference model prices feed Cost quotes. Catalogue membership is not live execution; ML capabilities, DL token estimates, historical quality and derived cost stay distinct. Latest integration notes in `newest/docs/ARCHITECTURE.md` and `newest/docs/SMARTTOKEN_V55_PLAN_ONLY.md` informed these boundaries. The current output is labelled Plan report / Cost estimate.

Provider/model-family symbols Claude and DeepSeek are examples from the current reference catalogue's provider families; each symbol can represent multiple catalogue variants. Icons come from Lobe Icons static PNG 2.12.0. Credits, resolved URLs and the MIT license are stored under `../assets/model-brands/`, and source/license details are embedded in slide notes. They are not claimed as official asset downloads or endorsements. Remaining objects are original native vectors.

Rebuild: `build_reference_architecture.py`, `build_editable_architecture.mjs --reference`, then `export_visual_architecture.mjs --reference`. PNG is 5760 x 3240, rendered from the finalized deck. Verification includes package, layout, font-policy and first-party import checks, nine native groups, no grouping restriction, and two embedded logo byte sequences matching the source SHA256 values. The final render is visually checked for image visibility and arrow/label alignment.

## Conference-paper pipeline (preferred, 2026-11-24)

`SmartToken-Research-Pipeline.pptx` and `../English-PNG/04-Research-Pipeline.png` implement the clarified request: Input followed by three algorithm blocks, ML, DL and Optimization. The product UI/workflow/data-layer structure is removed. Native vectors show two ML feature paths, an eight-head capability vector and Direct/Split plan; five candidate model identities, text/structure/model inputs and model-aware MLP; a schematic task-by-model output-token matrix; and reference price/quality, feasibility filtering and three strategy rankings. Capability labels belong to ML, token prediction belongs to DL, costs derive from token estimates and prices, and Q remains historical reference data. Matrix cells carry symbols rather than invented experimental values.

The four columns are native editable PowerPoint groups. PNG is 5760 x 3240, rendered from the finalized grouped PPTX. Source checks: `llc/dl/model.py` for model-aware output-token regression and model embeddings, `llc/dl/dimensions.py` for capability vocabulary, and `llc/dl/features_v2.py` for structural features. Networks, vectors, tasks and route paths are illustrations rather than an assertion that every pictured node equals a trained unit or a current live execution step.

Rebuild with `build_research_pipeline.py`, `build_editable_architecture.mjs --research`, then `export_visual_architecture.mjs --research`. Keep runtime environment variables as below and select fresh final filenames for a new revision. Final package, geometry, font-policy and first-party import checks pass; the final grouped file was reimported and rendered, with four groups, no raster pictures and no grouping locks.

## Illustrated architecture (2026-11-24)

`SmartToken-Architecture-Illustrated.pptx` is the new illustrated, one-slide architecture. The matching report image is `../English-PNG/03-Visual-Architecture.png` (5760 x 3240), rendered directly from the validated grouped PPTX. It replaces repeated prose with capability chips, Direct/Split task graphs, a five-model candidate pool, a schematic model-aware MLP, three sets of ranked route diagrams, model chips and output/cost document icons. Blue/white remains dominant; model identities and flow types use restrained theme colors.

Model icons are original letter/chip symbols, not official logos. Short labels Llama, Qwen, DeepSeek, Hermes and Gemma denote the project's existing candidate families (Llama-3.1-8B-Instruct, Qwen3-8B, DeepSeek-R1-Distill-Qwen-7B, DeepHermes-3-Llama-3-8B-Preview and Gemma-2-9B-IT). They are catalogue candidates; inclusion does not establish live execution. The neural graph and nine route paths are schematic; node counts do not specify trained layer widths and route drawings are not measured performance results. Q remains a historical reference.

The nine native groups cover USER, the four CORE modules and four DATA modules. No images are flattened into the PPTX and no `noGrp` restriction remains. For report readability, insert the PNG across a landscape page instead of shrinking it into a narrow column.

Rebuild with `build_visual_architecture.py`, `build_editable_architecture.mjs --visual`, then `export_visual_architecture.mjs`, using the bundled runtime environment variables described below. The export script reimports the finalized PowerPoint to keep PNG and PPT content identical. Existing delivered files are preserved; select a new final filename when rebuilding a revision.

Use `SmartToken-Architecture-DFD-Editable-Grouped.pptx`: slide 1 is the architecture, slide 2 is the Level 1 DFD. Both use native editable objects with grouping locks removed. Eleven architecture modules and ten DFD modules are pre-grouped so their boxes and text move together. Select multiple objects and press Ctrl+G to group; Ctrl+Shift+G ungroups. Click inside a selected group to edit an individual text box or shape.

The earlier `SmartToken-System-Architecture-Editable.pptx` is preserved as a previous version. Its exporter emitted `noGrp="1"` on shapes, which blocked PowerPoint grouping. Use the new grouped file for further edits.

Open `SmartToken-System-Architecture-Editable.pptx` in PowerPoint. All text, panels, cards and arrows are native editable objects. Use the Selection Pane to select an object by its text-based name, then edit its text, shape fill, line color or animation. There is no flattened diagram image on the slide.

The slide keeps the blue/white design, USER above the top panel, and the open gap between Plan and Direct/Split. Highlighted flow arrows are thicker: planning and recommendations use theme red, Route uses cyan, and selection/results use the orange theme family. Each arrow label matches its arrow color.

To regenerate both diagrams: run `build_english_examples.py`, then `build_editable_architecture.mjs --both`. Set `SMARTTOKEN_RUNTIME` to the bundled dependencies directory and `SMARTTOKEN_PRESENTATION_SKILL` to the presentations skill directory. The builder reads vector primitives from ignored `syh/logs/english-diagrams`, creates native shapes, removes grouping locks and creates native module groups with `group_editable_diagrams.py`, then validates the PPTX before delivery. Use a fresh output filename for revisions; the finalizer protects existing outputs. Private builds and validation reports stay in `syh/logs/editable-architecture`.

Validation of the grouped deck: two slides, 11/10 native module groups, zero grouping locks and zero flattened images. Package, geometry and first-party import checks pass. Both final slides were reimported, rendered and visually inspected after grouping.
