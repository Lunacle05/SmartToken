# LY Current Status Review v1

Date: 2026-11-05  
Branch: `codex/ly-production-ready-v1`  
Scope: LY production-ready workstream

---

## 1. Overall status

LY is currently **demo-ready with Phase 0 and Phase 1 complete**.

| Phase | Status |
|---|---|
| Phase 0 — Baseline freeze and workspace organization | Complete |
| Phase 1 — Independent gold test set | Complete |
| Phase 2 — YJR / LLC / SYH real full-chain | Internal integration complete; provider integration pending |
| Phase 3 — LLC DAG visualization | Complete |
| Phase 4 — Sentence Transformer upgrade | Complete |
| Phase 5 — User-traffic Prompt audit and active learning | Active learning complete; user traffic pending |
| Phase 6 — Production hardening | In progress |
| Phase 7 — Version freeze and release | Not started |

---

## 2. Completed work

### 2.1 Model and data baseline

| Item | Status | Evidence |
|---|---|---|
| Data A benchmark-real dataset | Complete | 1,061 manually reviewed records and 900 external supplement records |
| Data B silver dataset | Complete | 600 rows |
| Data B original gold review | Complete | 80 rows, all marked gold |
| should_split model | Complete | Trained and loaded from `ly/data/models/dataB_600/structural_should_split_bundle.joblib` |
| boundary model | Complete | Trained and loaded from `ly/data/models/dataB_600/boundary_gold_independent_bundle.joblib` |
| Eight-dimension classifier | Complete | Trained and loaded from `ly/data/models/task_classifier/logreg/model_bundle.joblib` |
| TaskPlan v1.7 validation | Complete | Schema, DAG, dependency, input refs, dimensions, and confidence checks implemented |
| LLC adapter | Complete | TaskPlan v1.7 to LLC `task_plans.json` conversion implemented |

### 2.2 Test baseline

| Test | Result |
|---|---|
| LY unit tests | 32 / 32 passed |
| LLC -> LY end-to-end Mock | 5 / 5 passed |
| 30-case regression | 30 / 30 passed |
| TaskPlan valid rate | 100% |
| should_split accuracy | 100% |
| task count exact match | 100% |
| dependency mode accuracy | 100% |
| constraint preservation rate | 100% |

### 2.3 Governance baseline

| Item | Status |
|---|---|
| Release branch | Created: `codex/ly-production-ready-v1` |
| Execution plan | Created: `docs/LY_Production_Ready_Execution_Plan_v1.md` |
| Final review checklist | Created: `docs/LY_Production_Ready_Review_Checklist_v1.md` |
| Phase 0 execution report | Created: `docs/LY_Production_Ready_Phase0_Execution_Report.md` |
| Baseline record | Created: `docs/EXECUTION_BASELINE.md` |
| Artifact manifest | Created: `docs/ARTIFACT_MANIFEST.md` |
| Integration workspace | Created: `integration/README.md`, `integration/fixtures/`, `integration/reports/` |
| Git ignore policy | Created: `SmartToken-main/.gitignore` |
| Experiment directories | Created for gold test, Sentence Transformer, and real Prompt audit |

### 2.4 Phase 1 completion

The 100-row train-free gold review worklist has been human-reviewed and frozen as `gold_independent_v1.0.0`.

| Metric | Value |
|---|---:|
| Total rows | 100 |
| Rows from `valid` | 54 |
| Rows from `test` | 46 |
| Rows from `train` | 0 |
| Duplicate prompts | 0 |
| Unique prompts | 100 |
| Already reviewed gold rows | 100 |
| Pending review rows | 0 |
| Direct rows | 30 |
| Split rows | 70 |
| Chinese split rows | 7 |

Leak check status: **PASS**

Independent evaluation results:

| Model / task | Metric | Result |
|---|---|---:|
| should_split | accuracy | 100% |
| should_split | F1 | 1.000 |
| boundary | candidate accuracy | 99.16% |
| boundary | prompt exact sequence match | 99% |
| boundary | near-boundary match | 100% |
| eight-dimension classifier | human-reviewed test rows | 173 |
| eight-dimension classifier | micro-F1 | 0.797 |
| eight-dimension classifier | macro-F1 | 0.734 |

Boundary independence note: the production boundary model is `boundary_gold_independent_bundle.joblib`; its threshold is selected by 5-fold cross-validation on the `train` split only. The legacy `boundary_bundle.joblib` used `valid` for threshold tuning and is retained only as a historical artifact.

Relevant files:

```text
ly/data/eval/gold_independent/gold_review_100.csv
ly/data/eval/gold_independent/gold_review_100_stats.json
ly/data/eval/gold_independent/leak_check.json
ly/data/eval/gold_independent/manifest.json
ly/data/eval/gold_independent/REVIEW_CHECKLIST.md
ly/scripts/build_gold_test_set.py
ly/scripts/finalize_gold_test_set.py
ly/scripts/evaluate_gold_test.py
ly/docs/Independent_Gold_Test_Spec.md
ly/experiments/gold_test_v1/ERROR_ANALYSIS.md
```

---

## 3. Partially complete work

### 3.1 Version control

**What is complete:**

- The release branch exists.
- A `.gitignore` policy exists.

**What is missing:**

- `SmartToken-main/` is still untracked in the outer repository.
- No commit has been made.
- No release tag has been created.
- Therefore this is not yet a version freeze.

---

## 4. Not yet started

| Workstream | Missing deliverable |
|---|---|
| Real full-chain integration | Unified LY -> YJR -> LLC -> SYH runner, 5 Mock cases, 10 real cases, and 30 unified cases |
| Contract-level Mock integration | Complete: 5 / 5 cases pass |
| YJR real catalog | Complete: 7 documented models, offline quality evidence, and full test suite integrated |
| DAG visualization | Complete |
| Additional agents data | More diverse natural-language agents examples beyond the current 300 positive and hard-negative set |
| User-traffic Prompt audit | 100-200 prompts from actual product usage |
| Hard negatives | At least 50 hard negative cases |
| Multilingual audit | 20-30 multilingual cases |
| Implicit dependency audit | At least 20 implicit dependency cases |
| Active learning v2 | Complete: merged, retrained, and production model updated to `sentence_transformer_active_learning_targeted_v2_if_only` |
| Real traffic intake protocol | Complete |
| Real traffic collector | Complete |
| Real traffic collector validation | Complete: example input normalized successfully |
| Real traffic data | Missing; waiting for LLC export |
| Context and material contract proposal | Complete |
| Authorization and timeout policy | Complete |
| PR curves | Complete |
| Local alert checker | Complete |
| Sentence Transformer upgrade documentation | Complete |
| Production hardening | Authentication, rate limiting, structured logs, metrics collection, deployment docs, operations docs, and security docs complete; external alerting pending |
| Release freeze | Commit, tag `ly-v1.0.0`, release notes, reproducibility report, and final audit |

---

## 5. Four current core unresolved problems

### Problem 1: Real full-chain integration is missing

LY, YJR, LLC, and SYH have not yet been connected into one real runtime chain. The current 5-case end-to-end result covers LLC -> LY only, not the complete `TaskPlan -> CandidateMatrix -> PredictionMatrix -> OptimizationDecision -> RunResult` chain.

### Problem 2: LLC DAG visualization is missing

The frontend still needs a true DAG view. The current task list does not adequately expose node instructions, dimensions, confidence, input references, dependency edges, execution states, or error states.

### Problem 3: User-traffic Prompt audit is missing

The 1,061 Data A records are benchmark-real dataset prompts, not user-traffic prompts. A production-readiness claim still requires a 100-200 case audit set drawn from actual product usage, including hard negatives, complex Chinese prompts, multilingual prompts, and implicit dependencies.

### Problem 4: Agents coverage remains insufficient

The original frozen gold evaluation found:

- `agents` F1 = 0.000 with only 2 positive samples.

After Phase 4 remediation:

- Overall macro-F1 improved from 0.7379 to 0.7996.
- `instruction_following` improved from 0.3818 to 0.6491.
- `agents` improved from 0.0000 to 0.1667.
- `agents` still has only 2 positive test examples, so its F1 remains unstable.

The 250-row active-learning worklist has been reviewed and merged. The targeted model update improved `agents` F1 from 0.1667 to 0.6667, but the independent test still contains only 2 positive examples.

---

## 6. Secondary unresolved gaps

These are important, but they are behind the four core blockers:

1. Confidence calibration is incomplete for production use.
2. The gold set has only 7 Chinese split rows.
3. The gold set has no user-traffic, hard-negative, multilingual, or implicit-dependency groups.
4. Service authentication, rate limiting, monitoring, and deployment are incomplete.
5. `input_refs.content` has no final support design.
6. No release commit or tag exists.

---

## 7. Next actions

1. Review the 250-row active-learning v2 worklist.
2. Proceed to Phase 5: user-traffic Prompt collection and audit.
3. Add a real provider adapter and reconcile actual usage and cost.
4. Keep the frozen `gold_independent_v1.0.0` untouched.
5. Preserve the 30-case internal integration artifacts as the Phase 2 baseline.

