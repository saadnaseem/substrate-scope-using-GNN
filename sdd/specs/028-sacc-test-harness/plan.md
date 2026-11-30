# Plan — 028-sacc-test-harness

> Status: draft · Last updated: 2026-09-08

## 1. Approach
A committed ~20-compound fixture drives a `pytest` suite in which every abort path in the eight
Phase S scripts is exercised by a negative test, plus a golden-metric test that regenerates the
pooled baseline metrics and compares them against committed values. Two markers keep the fast
suite usable as a pre-commit gate: `slow` (needs chemprop) and `needs_raw` (needs the
supplementary workbooks).

- **Rationale.** Both defects found during Phase S — the comma-shredded SMARTS list and the
  `chemprop_predict --target_columns` rejection — lived in code paths that read correctly and
  failed silently or late. A negative test per guard is the cheapest thing that would have
  caught either automatically.
- **Rejected alternative — test against the real tables.** Slow, requires the Google Drive
  tree, and cannot encode a deliberately broken input.
- **Rejected alternative — coverage percentage as the bar.** Line coverage would have been high
  while the SMARTS bug was live, because the buggy line *ran*; it just never matched. The bar is
  therefore "every abort path exercised", not a coverage number.

## 2. Constitution compliance
- Conforms to `tech-stack.md` §8 (testing strategy) and the pre-merge gate; mission M3, P5.
- Deviation: **none.** ADR-013 records the pinned versions.

## 3. Files to touch

| Action | Path | Reason |
|---|---|---|
| create | `analysis/tests/conftest.py`, `fixtures/mini_labels.csv` | FR-001 |
| create | `analysis/tests/test_{label_table,audit,splits,benchmark,reproducibility}.py` | FR-002…FR-010, FR-014 |
| create | `pytest.ini` | markers |
| create | `requirements.lock` | FR-011 |
| create | `REPRODUCE.md` | FR-012 |
| create | `.github/workflows/ci.yml` | FR-013 |
| modify | `analysis/sacc/scripts/01_build_label_table.py` | add the duplicate-(plate, well) guard FR-006 |
| modify | `analysis/sacc/scripts/03_splits.py` | add the fold-balance guard FR-008 (023 TG-06) |
| modify | `sdd/product/decisions.md` | ADR-013 |

## 4. Data & contract changes
- **Schema delta:** none. The fixture mirrors the `labels_*.csv` contract.
- **Migration plan:** none.
- **Rollback plan:** delete `analysis/tests/`.

## 5. Task groups

### TG-01 — fixture and conftest   [size: S]   [satisfies: FR-001, CON-003]
- **Objective:** ~20 compounds spanning all four plates, with two deliberately conflicting
  labels and one deliberately mis-resolved shared structure.
- **Acceptance:** the fast suite runs without any file under `Data/`.
- **Verify:** `pytest -m "not slow and not needs_raw"`
- [ ] complete — **not started**

### TG-02 — negative tests for every guard   [size: M]   [satisfies: FR-002…FR-007, FR-010, FR-014, NFR-004]
- **Objective:** one test per `raise`/`assert` in the eight scripts.
- **Inputs:** `grep -n "raise\|assert" analysis/sacc/scripts/*.py` as the inventory.
- **Acceptance:** every listed abort path has a test that triggers it.
- **Verify:** `pytest -m "not slow" -q`
- [ ] complete — **not started. Highest priority in this spec** — FR-002 and FR-003 are the
  two tests that would have caught the defects Phase S found by eye.

### TG-03 — fold-balance and class-degeneracy guards   [size: S]   [satisfies: FR-002, FR-008]
- **Objective:** move the checks into the scripts, so they fail at generation time rather than
  in review. This is the same work as 023 TG-06.
- **Acceptance:** re-introducing the comma bug in a scratch copy makes `03_splits.py` fail.
- [ ] complete — **not started**

### TG-04 — golden-metric regression test   [size: M]   [satisfies: FR-009, NFR-003]
- **Objective:** commit the current pooled baseline metrics and compare on re-run.
- **Inputs:** `metrics_pooled.csv` (51 rows).
- **Acceptance:** the test passes now and fails if any pooled AUROC moves by > 0.01.
- **Verify:** `pytest analysis/tests/test_reproducibility.py`
- [ ] complete — **not started**

### TG-05 — pinned environment and REPRODUCE.md   [size: S]   [satisfies: FR-011, FR-012, NFR-005]
- **Objective:** lock the observed-working versions and write the command sequence.
- **Versions to pin** (observed working, this session): Python 3.12, `rdkit==2025.3.3`,
  `torch==2.14.0`, `numpy==1.26.4`, `scikit-learn==1.9.0`, `pandas`, `scipy`, `matplotlib`,
  `seaborn`, `openpyxl==3.1.5`, `descriptastorus`, `typed-argument-parser==1.12.0`,
  `tensorboardX==2.6.5`, `pandas-flavor==0.8.1`, `hyperopt`, and `chemprop==1.7.1` installed
  from the in-tree source with `--no-deps`.
- **Acceptance:** `uv venv --python 3.12 && uv pip install -r requirements.lock` then the
  pipeline runs clean.
- [ ] complete — **not started**, though the environment itself is built and working

### TG-06 — CI   [size: S]   [satisfies: FR-013]
- **Objective:** run the fast suite on every push.
- **Depends on:** `git init` (roadmap F0.1) and the CI-host decision
- [ ] complete — **blocked: there is no repository**

## 6. Coverage check

| Requirement | Task group(s) |
|---|---|
| FR-001 | TG-01 |
| FR-002 | TG-02, TG-03 |
| FR-003, FR-004, FR-005, FR-006, FR-007 | TG-02 |
| FR-008 | TG-03 |
| FR-009 | TG-04 |
| FR-010, FR-014 | TG-02 |
| FR-011, FR-012 | TG-05 |
| FR-013 | TG-06 |
| NFR-001, NFR-002 | TG-01, TG-02 |
| NFR-003 | TG-04 |
| NFR-004 | TG-02 |
| NFR-005 | TG-05 |
| CON-003 | TG-01 |
| CON-001 | TG-05 |
| CON-002 | TG-01, TG-02 |
| CON-004 | TG-01 |
| CON-005 | TG-06 (blocked — no repository) |

Orphan requirements: none · Orphan task groups: none

## 7. Parallelization
- Independent: TG-05 can be done now; TG-03 is a two-line change per script.
- Strictly sequential: TG-01 → TG-02 → TG-04.
- TG-06 is blocked on version control.

## 8. Risks

| Risk | Likelihood | Impact | Mitigation | Early signal |
|---|---|---|---|---|
| **The project is not under version control at all** | **certain** | **highest in the project** — eight scripts, three CSV tables and ten figures exist only in a Google Drive folder with no history; a bad overwrite is unrecoverable and the golden test has no baseline | `git init` is roadmap F0.1 and is the single highest-value action available | — |
| Golden metrics drift on a dependency bump | medium | low | 0.01 tolerance; the lockfile pins the working set | test fails after an upgrade |
| The fixture drifts from the real schema | medium | medium | the fixture is validated against the `labels_*.csv` column contract in `conftest.py` | a schema change breaks only the real run |
| chemprop tests make CI too slow | medium | low | `slow` marker excluded in CI | CI exceeds its budget |
| Tests are written to pass rather than to catch | medium | medium | each negative test must be shown to fail when the guard is removed | a test still passes with its guard deleted |

## 9. Rollout
- Feature flag: n/a.
- Staged enablement: fast suite first as a pre-commit gate; `slow` suite before any reported
  number changes.
- Monitor: suite green; NFR-004 abort-path inventory reviewed when a script gains a guard.
- Rollback trigger: none — tests are additive.
