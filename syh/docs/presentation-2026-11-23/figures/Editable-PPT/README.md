# Editable architecture and DFD slides

Use `SmartToken-Architecture-DFD-Editable-Grouped.pptx`: slide 1 is the architecture, slide 2 is the Level 1 DFD. Both use native editable objects with grouping locks removed. Eleven architecture modules and ten DFD modules are pre-grouped so their boxes and text move together. Select multiple objects and press Ctrl+G to group; Ctrl+Shift+G ungroups. Click inside a selected group to edit an individual text box or shape.

The earlier `SmartToken-System-Architecture-Editable.pptx` is preserved as a previous version. Its exporter emitted `noGrp="1"` on shapes, which blocked PowerPoint grouping. Use the new grouped file for further edits.

Open `SmartToken-System-Architecture-Editable.pptx` in PowerPoint. All text, panels, cards and arrows are native editable objects. Use the Selection Pane to select an object by its text-based name, then edit its text, shape fill, line color or animation. There is no flattened diagram image on the slide.

The slide keeps the blue/white design, USER above the top panel, and the open gap between Plan and Direct/Split. Highlighted flow arrows are thicker: planning and recommendations use theme red, Route uses cyan, and selection/results use the orange theme family. Each arrow label matches its arrow color.

To regenerate both diagrams: run `build_english_examples.py`, then `build_editable_architecture.mjs --both`. Set `SMARTTOKEN_RUNTIME` to the bundled dependencies directory and `SMARTTOKEN_PRESENTATION_SKILL` to the presentations skill directory. The builder reads vector primitives from ignored `syh/logs/english-diagrams`, creates native shapes, removes grouping locks and creates native module groups with `group_editable_diagrams.py`, then validates the PPTX before delivery. Use a fresh output filename for revisions; the finalizer protects existing outputs. Private builds and validation reports stay in `syh/logs/editable-architecture`.

Validation of the grouped deck: two slides, 11/10 native module groups, zero grouping locks and zero flattened images. Package, geometry and first-party import checks pass. Both final slides were reimported, rendered and visually inspected after grouping.
