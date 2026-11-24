# LY Phase 0 Execution Report

Date: 2026-11-05  
Branch: `codex/ly-production-ready-v1`  
Phase: **Phase 0 — Baseline Freeze and Workspace Organization**

---

## 1. What was completed

| Item | Status | Evidence |
|---|---|---|
| Release branch created | Complete | `codex/ly-production-ready-v1` |
| Code root confirmed | Complete | `SmartToken-main/` |
| Evidence directories created | Complete | `integration/`, `ly/data/eval/`, and three experiment directories |
| Git ignore policy added | Complete | `SmartToken-main/.gitignore` |
| Baseline test results recorded | Complete | `docs/EXECUTION_BASELINE.md` |
| Artifact manifest created | Complete | `docs/ARTIFACT_MANIFEST.md` |
| Integration workspace documented | Complete | `integration/README.md` |
| Project README linked to governance docs | Complete | `README_SmartToken.md` |

### 1.1 Baseline test results

| Test | Result |
|---|---|
| LY unit tests | 22 / 22 passed |
| LLC -> LY end-to-end Mock | 5 / 5 passed |
| 30-case regression | 30 / 30 passed |

The regression run was initially blocked because `pandas` was missing. After installing `pandas 3.1.1`, the regression passed.

### 1.2 Version-control boundary

The release branch exists in the outer repository, but `SmartToken-main/` is still an untracked directory. Phase 0 therefore establishes the branch and baseline only; it does **not** yet constitute a committed version freeze.

Before final release, the project files must be committed and tagged.

---

## 2. What is not yet complete

| Phase | Status | Remaining work |
|---|---|---|
| Phase 1 — Independent gold test set | Complete | 100-row train-free gold set frozen; should_split, boundary, and eight-dimension evaluations complete |
| Phase 2 — YJR / LLC / SYH real full-chain | Not started | Wire LY, YJR, LLC, and SYH into one runtime chain and pass 5 Mock, 10 real, and 30 unified cases |
| Phase 3 — LLC DAG visualization | Not started | Implement true DAG rendering, node details, edge mapping, history, and responsive layout |
| Phase 4 — Sentence Transformer upgrade | Not started | Integrate multilingual embeddings and run structural-only, embedding-only, and combined-model comparisons |
| Phase 5 — User-traffic Prompt audit and active learning | Not started | Collect 100-200 user-traffic Prompts, annotate them, and run active-learning iterations |
| Phase 6 — Production hardening | Not started | Add authentication, rate limiting, monitoring, deployment, and rollback |
| Phase 7 — Version freeze | Not started | Commit, tag `ly-v1.0.0`, and produce release notes |

---

## 3. Four core unresolved problems

### Problem 1: Independent gold test set is missing

**What is unresolved:**  
The current 80 gold samples are not a fully independent test set because 62 came from the original training split.

**Why it blocks production readiness:**  
Current metrics can overstate generalization because the evaluation set is not cleanly separated from training data.

**Required completion:**  
Build an independent gold test set of at least 100 cases with no train-origin samples, documented annotation consistency, and separate evaluation reports for:

- should_split
- boundary
- eight-dimension classification

---

### Problem 2: Real full-chain integration is missing

**What is unresolved:**  
LY currently works with LLC in a local Mock chain, but YJR, LLC, and SYH are not yet running together as one real end-to-end workflow.

**Why it blocks production readiness:**  
The system cannot yet prove that `TaskPlan -> CandidateMatrix -> PredictionMatrix -> OptimizationDecision -> RunResult` works with real services, real calls, and real cost accounting.

**Required completion:**  
Create a unified integration runner and pass:

- 5 contract Mock cases
- 10 real end-to-end cases
- 30 unified regression cases

Every case must preserve a single `request_id` across all artifacts.

---

### Problem 3: LLC DAG visualization is missing

**What is unresolved:**  
The LLC frontend still presents subtasks as a list instead of a true directed acyclic graph.

**Why it blocks production readiness:**  
Without a DAG view, users cannot inspect dependencies, node inputs, dimensions, confidence, or execution state clearly.

**Required completion:**  
Implement a DAG view that supports:

- Direct single-node display
- 2-4 node split display
- Edge rendering from `depends_on`
- Node metadata
- Error-state visualization
- Desktop and mobile responsive checks

---

### Problem 4: User-traffic Prompt audit is missing

**What is unresolved:**  
There is no 100-200 case user-traffic Prompt review set.

**Important distinction:**  
The existing 1,061 Data A records are real prompts from public datasets. They are **benchmark-real**, not **user-traffic**. Phase 5 is about validating the model against prompts from actual product usage, not rejecting the value of Data A.

**Why it blocks production readiness:**  
Current tests are mostly synthetic or benchmark-like and do not prove that the model works on real user distribution, Chinese complex prompts, hard negatives, multilingual prompts, or implicit dependencies.

**Required completion:**  
Collect and annotate:

- 100-200 user-traffic Prompts
- At least 50 hard negatives
- At least 50 Chinese complex Prompts
- 20-30 multilingual Prompts
- At least 20 implicit-dependency Prompts

Then run active-learning iterations and record the final evaluation on the independent gold test set.

---

## 4. Secondary unresolved gaps

These are not counted in the four core P0 problems above, but they still block a full production release:

1. Sentence Transformer is not integrated.
2. Confidence calibration is incomplete.
3. Authentication, rate limiting, monitoring, and deployment hardening are incomplete.
4. Version freeze and Git tagging are incomplete.

---

## 5. Phase 0 review checklist

- [x] Release branch exists.
- [x] Code root is confirmed.
- [x] Evidence directories exist.
- [x] Git ignore policy exists.
- [x] Baseline unit tests are recorded and passing.
- [x] Baseline end-to-end Mock is recorded and passing.
- [x] Baseline 30-case regression is recorded and passing.
- [x] Artifact manifest exists.
- [x] Integration workspace is documented.
- [x] Independent gold test set exists.
- [ ] Real full-chain integration passes.
- [ ] LLC DAG visualization passes.
- [ ] User-traffic Prompt audit passes.
- [ ] Sentence Transformer comparison passes.
- [ ] Production hardening passes.
- [ ] Version freeze and release tag pass.

---

## 6. Next action

Proceed to **Phase 2 — YJR / LLC / SYH real full-chain integration**.

Phase 1 is complete; the frozen gold set must remain untouched during Phase 2 implementation work.
