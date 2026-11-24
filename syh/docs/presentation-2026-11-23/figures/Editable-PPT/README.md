# Editable architecture and DFD slides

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
