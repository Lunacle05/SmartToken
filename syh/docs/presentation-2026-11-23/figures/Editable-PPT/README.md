# Editable architecture slide

Open `SmartToken-System-Architecture-Editable.pptx` in PowerPoint. All text, panels, cards and arrows are native editable objects. Use the Selection Pane to select an object by its text-based name, then edit its text, shape fill, line color or animation. There is no flattened diagram image on the slide.

The slide keeps the blue/white design, USER above the top panel, and the open gap between Plan and Direct/Split. Highlighted flow arrows are thicker: planning and recommendations use theme red, Route uses cyan, and selection/results use the orange theme family. Each arrow label matches its arrow color.

To regenerate: run `build_english_examples.py`, then `build_editable_architecture.mjs`. Set `SMARTTOKEN_RUNTIME` to the bundled dependencies directory and `SMARTTOKEN_PRESENTATION_SKILL` to the presentations skill directory. The builder reads vector primitives from ignored `syh/logs/english-diagrams`, creates native shapes, renders a preview and validates the PPTX before delivery. Use a fresh output filename for revisions; the finalizer protects existing outputs. Private builds and validation reports stay in `syh/logs/editable-architecture`.
