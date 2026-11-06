# LLC Change Set

Date: 2026-11-06  
Baseline: `SmartToken-main (2).zip`

## 1. Summary

The LLC frontend and API bridge were directly modified to support:

1. Task DAG visualization.
2. Request history.
3. Real backend ML-plan routing.
4. DAG-specific tests and documentation.

These are direct changes to LLC-owned files, not an LY-side adapter.

## 2. Modified files

| File | Change |
|---|---|
| `frontend/README.md` | Documented DAG visualization and history support. |
| `frontend/css/pipeline.css` | Added DAG, node-detail, history, zoom, drag, and mobile-scroll styles. |
| `frontend/js/config.js` | Changed `DEMO_MODE` from `true` to `false`. |
| `frontend/js/pages/pipeline-page.js` | Integrated DAG rendering, request history, node detail, and history restore. |
| `frontend/package.json` | Added `tests/dag-view.mjs` to the frontend test script. |
| `frontend/tests/local-qwen.mjs` | Updated the local Qwen test to expect backend `/api/plans` routing. |
| `llm/server/index.js` | Added a default `ML_PLAN_SERVICE_URL` for the ML plan gateway. |

## 3. Added files

| File | Purpose |
|---|---|
| `frontend/docs/DAG_UI_SPEC.md` | DAG interaction and visual specification. |
| `frontend/js/components/dag-view.js` | DAG model, renderer, zoom, drag, and status display. |
| `frontend/js/services/history-service.js` | Per-workflow request history storage and restore. |
| `frontend/tests/dag-view.mjs` | Pure DAG model tests. |
| `frontend/tests/dag-visual.mjs` | Browser-level DAG visual tests. |

## 4. Behavioral impact

These changes alter LLC behavior:

1. `DEMO_MODE` is now disabled by default.
2. The frontend expects the ML plan service through `/api/plans`.
3. The pipeline page renders a DAG in addition to the subtask list.
4. The latest 20 task-plan requests are retained per workflow.

The LLC owner should review these changes before merging.

## 5. Verification

Commands used during the DAG phase:

```powershell
node tests/dag-view.mjs
node tests/dag-visual.mjs
npm test
```

Results:

```text
PASS
PASS
PASS
```

## 6. Commit guidance

Commit the 12 source files in this directory to the LLC repository using the same relative paths.

