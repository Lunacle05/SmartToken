# English diagrams and highlight examples

The two originals are `01-System-Architecture.png` and `02-Level-1-DFD.png`. Both are English-only 3840 x 2160 PNGs with the team blue/white palette and bold labels.

The two `-Annotated.png` images demonstrate a single animation state each. Architecture highlights Route Optimization and the three objectives. DFD highlights the saved plan and route-choice data.

For actual PowerPoint animation, insert an original PNG, then add native PowerPoint outline shapes, a numbered badge and a short text callout. Apply Fade In and Fade Out to those shapes. The annotated examples are flattened PNGs; their marks cannot animate separately.

Suggested narration: "We compare feasible routes under budget, capability and context constraints." Then: "The user's route choice is matched to a saved plan before the workflow is organized."

Reproduce with `build_english_examples.py`; temporary PDF/SVG files stay in ignored syh/logs. Use pdftoppm to export the four PNGs. The two originals and two examples were visually checked after shortening English labels to fit the boxes.

Architecture layout revision: four 350-unit cards with 120-unit connector gutters; shorter two-line descriptions; independent objective tiles; shortened data labels; explicit text-width checks. The clean architecture PNG and annotated example share the revised layout. The DFD PNG is unchanged.

Latest revision: removed both page headers/subtitles and bottom-right signatures. DFD processes increased from 270x130 to 300x175, with 30-point process titles, 23-point details and larger data-flow labels. Long titles wrap; stored data labels are larger and vertically centered. Original and annotated PNGs are synchronized.

For crisp file insertion: `01-System-Architecture-8K.png` is a native vector-to-PNG render at 7680 x 3920, with the unused top strip removed. It is not an upscale of the 4K PNG. Export command after generation: `pdftoppm -scale-to 7680 -x 0 -y 400 -W 7680 -H 3920 -png -singlefile syh/logs/english-diagrams/01-System-Architecture.pdf syh/docs/presentation-2026-11-23/figures/English-PNG/01-System-Architecture-8K`. Insert the PNG file directly; chat previews and screenshots may be resized.

Architecture presentation refinement: the top bar now contains only four large centered bold actions connected by drawn arrows. Workbench heading and member names removed. CORE descriptions use three short lines; ampersand/slash-separated labels are rewritten. Balanced objective is expressed as highest Q per dollar. The 4K original, annotated example and native 8K export are synchronized.

Latest compact layout: USER sits above the top panel, matching the left alignment of CORE and DATA, with more space before the first user action. CORE cards use larger 26-point keywords. Task Planning keeps Plan beside Direct and Split with an open gap and no brace. Original, annotated and native 8K architecture PNGs share this layout.

Highlighted flow arrows now use 4.5-unit strokes with matching label colors: red planning/recommendation flows, cyan Route, and orange selection/results. A native editable one-slide PowerPoint version is provided in `../Editable-PPT/SmartToken-System-Architecture-Editable.pptx`.
