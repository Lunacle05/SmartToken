# DAG UI Specification

## 1. Scope

The LLC pipeline page now renders `task_plans.json` as a directed acyclic graph.

The YJR Streamlit DAG component already existed and is used as a reference for contract validation. The LLC implementation is independent and renders in the web frontend.

## 2. Node rules

### Direct plan

A one-step plan renders as one node:

```text
DIRECT · T1
```

### Split plan

A split plan renders 2-4 nodes.

Nodes are grouped by dependency depth:

1. No dependencies
2. Depends on level-1 nodes
3. Depends on deeper nodes
4. Final nodes

## 3. Edge rules

Each `depends_on` entry renders one directed edge.

Example:

```text
T1 -> T2
```

The edge is drawn as an SVG path and exposes an accessible title.

## 4. Node details

Each node shows:

- `step_id`
- `instruction`
- `dimensions`
- `dimension_confidence`
- `input_refs`
- execution status

If `dimension_confidence` is absent, the UI shows `—` instead of inventing a value.

## 5. Interaction

The DAG supports:

1. Node selection
2. Full node details
3. Zoom out
4. Zoom reset
5. Zoom in
6. Pointer drag panning
7. Horizontal scrolling on mobile

Zoom range:

```text
50% to 150%
```

## 6. History

The pipeline stores the latest 20 task-plan requests.

Each history entry records:

- `prompt_id`
- `original_prompt`
- source
- timestamp
- full `task_plans.json`

Selecting a history entry restores:

- the task plan
- the original prompt
- the DAG
- the node details

Predictions and execution state are cleared to avoid mixing results from different requests.

## 7. Error states

The DAG shows an error state when:

- the plan is missing
- dependencies are cyclic
- a dependency is unknown

Execution failures are shown as failed nodes.

## 8. Verification

The DAG is verified by:

1. Pure model tests for:
   - Direct
   - 2-step
   - 3-step
   - 4-step
   - cycle rejection
   - execution status
   - input references
2. Browser visual tests for:
   - Direct rendering
   - 2-step rendering
   - 4-step rendering
   - history
   - node details
   - zoom
   - drag panning
   - mobile scrolling

## 9. Files

```text
llc/frontend/js/components/dag-view.js
llc/frontend/js/services/history-service.js
llc/frontend/js/pages/pipeline-page.js
llc/frontend/css/pipeline.css
llc/frontend/tests/dag-view.mjs
llc/frontend/tests/dag-visual.mjs
```
