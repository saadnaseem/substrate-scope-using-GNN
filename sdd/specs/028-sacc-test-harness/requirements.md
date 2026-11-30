# Requirements — 028-sacc-test-harness

> Status: draft · Approved by: — · Last updated: 2026-09-08

## 1. Summary
Phase S produced eight scripts whose correctness currently rests on assertions that fire during
manual runs. Two real defects were caught by eye rather than by a test: a SMARTS list joined
with commas silently shredded every in-bracket OR, so 10 of 12 chemical classes never matched
and the class split degenerated to three empty folds; and `chemprop_predict` rejected an
argument that `chemprop_train` accepts. This feature adds a `pytest` harness with a small
fixture, negative tests for every guard, and a golden-metric regression test, plus a pinned
environment so a cold clone reproduces the numbers.

## 2. Mission & roadmap link
- Serves **M3** (cold-clone reproducibility to ±0.01) and principle **P5**.
- Roadmap: **Phase S, FS.8.** The Saccharomyces instance of F0.2 + F0.4 + F0.5.
- Depends on: 021–027 (the code under test). Blocks: M3 sign-off and the Zenodo deposit.

## 3. User stories

### US-001 — a guard that never fires is not a guard
As the `author` I want each abort path exercised by a test so that an assertion cannot rot into
a comment.
Acceptance:
- WHEN a split file is shuffled out of row alignment THE benchmark SHALL abort, and a test
  SHALL assert that it does.
- WHEN a SMARTS pattern in the class list fails to compile THE split builder SHALL raise at
  import, and a test SHALL assert that it does.

### US-002 — a cold clone reproduces the numbers
As a `reproducer` I want one command that rebuilds the pinned environment and regenerates every
reported metric to ±0.01.
Acceptance:
- WHEN `REPRODUCE.md`'s command sequence is run in a fresh clone THE pipeline SHALL regenerate
  every metric in `metrics_all_models.csv` within 0.01 AUROC of the committed value.

## 4. Functional requirements

| ID | Requirement | Priority |
|---|---|---|
| FR-001 | THE harness SHALL provide a fixture of ~20 compounds with known plate provenance and labels, runnable in under 60 s end to end. | must |
| FR-002 | THE harness SHALL assert that every SMARTS in `CLASS_SMARTS` compiles, and SHALL fail if any class matches more than 40% of the fixture. | must |
| FR-003 | THE harness SHALL assert that a misaligned split file causes both benchmark scripts to abort. | must |
| FR-004 | THE harness SHALL assert that name agreement below 99% causes the label builder to abort without writing output. | must |
| FR-005 | THE harness SHALL assert that a changed section header causes the label builder to abort naming the mismatch. | must |
| FR-006 | THE harness SHALL assert that a duplicate `(plate, well)` key causes the label builder to abort. | must |
| FR-007 | THE harness SHALL assert that no group-disjoint split places any group in more than one fold. | must |
| FR-008 | THE harness SHALL assert that no group-disjoint split has a fold-size ratio above 2.0 or a fold with zero positives. | must |
| FR-009 | THE harness SHALL provide a golden-metric test comparing regenerated pooled AUROC/AUPRC against committed values within 0.01. | must |
| FR-010 | THE harness SHALL assert that a structure carrying contradictory labels never appears in any emitted dataset variant. | must |
| FR-011 | THE project SHALL commit a lockfile pinning every dependency, including chemprop 1.7.1, RDKit, torch and descriptastorus. | must |
| FR-012 | THE project SHALL provide `REPRODUCE.md` giving the exact command sequence from a fresh clone to the figures. | must |
| FR-013 | WHERE CI is available THE harness SHALL run on every push. | should |
| FR-014 | THE harness SHALL assert that no script writes to any path under `Data/`, `pipeline/` or `GNN_manuscript /`. | must |

## 5. Non-functional requirements

| ID | Requirement | Threshold | Measured by |
|---|---|---|---|
| NFR-001 | Fast test suite runtime (fixture only, no chemprop) | ≤ 60 s | `time pytest -m "not slow"` |
| NFR-002 | Full suite runtime including one chemprop fold | ≤ 600 s | `time pytest` |
| NFR-003 | Golden-metric tolerance | ≤ 0.01 AUROC and AUPRC | FR-009 test |
| NFR-004 | Coverage of the eight scripts' abort paths | 100% of `raise`/`assert` statements exercised | test inventory vs `grep -c "raise\|assert"` |
| NFR-005 | Cold-clone reproduction | one command, ≤ 30 min on CPU | `REPRODUCE.md` transcript |

## 6. Constraints

| ID | Constraint | Source |
|---|---|---|
| CON-001 | Python 3.12 modelling environment; the project's own `.venv` is Python 3.9.6 and empty, so it cannot run this code. | ADR-005; observed |
| CON-002 | CPU only. | mission §8 |
| CON-003 | The fixture must not require the raw supplementary workbooks, so tests run without the Google Drive tree. | portability |
| CON-004 | No network access during tests. | 025 NFR-005 |
| CON-005 | The project is **not** under version control, so "cold clone" is aspirational until `git init` happens. | roadmap F0.1 |

## 7. Interfaces & data

```
analysis/tests/
  conftest.py                 fixture construction
  fixtures/mini_labels.csv    ~20 compounds, 4 plates, known labels
  test_label_table.py         FR-004, FR-005, FR-006, FR-014
  test_audit.py               FR-010
  test_splits.py              FR-002, FR-007, FR-008
  test_benchmark.py           FR-003, FR-009
  test_reproducibility.py     FR-009, NFR-003

pytest.ini                    markers: slow (chemprop), needs_raw (workbooks)
requirements.lock             FR-011
REPRODUCE.md                  FR-012
```

## 8. Flows

**Happy path**
1. `pytest -m "not slow"` — fixture-based tests, no chemprop, under 60 s.
2. `pytest` — adds one chemprop fold and the golden-metric comparison.
3. `REPRODUCE.md` — full regeneration from a fresh environment.

**Alternate paths**
- Raw workbooks absent → tests marked `needs_raw` skip with a message; the fixture-based suite
  still passes, satisfying CON-003.
- chemprop absent → `slow` tests skip; the fast suite still gates the pure-Python logic.

## 9. Edge cases & failure modes

| Case | Expected behaviour | Requirement |
|---|---|---|
| a SMARTS is mistyped | import-time failure with the class named | FR-002 |
| a class swallows the whole fixture | test fails — this is the defect that actually occurred | FR-002 |
| split file row order changed | both benchmarks abort | FR-003 |
| a fold has no positives | test fails | FR-008 |
| a conflicted structure leaks into a variant | test fails | FR-010 |
| a metric drifts beyond tolerance | golden test fails and names the metric | FR-009 |
| a script writes into `Data/` | test fails | FR-014 |
| chemprop CLI changes its accepted arguments | the `slow` test catches it — this is the second defect that occurred | FR-003 |
| the environment cannot be rebuilt | `REPRODUCE.md` step fails loudly | FR-011 |

## 10. Reuse (existing code to build on)

| What | Path | Used for |
|---|---|---|
| Existing assertions in all eight scripts | `analysis/sacc/scripts/*.py` | the things to test |
| The declarative audit's check structure | `02_audit_labels.py` | FR-010 assertions reuse its verdicts |
| chemprop's own test suite | `pipeline/.../chemprop/tests/` | precedent for CLI-level testing |
| The pre-merge gate sequence | `tech-stack.md` §"Pre-merge gate" | what CI must run |
| The working environment already built | chemprop 1.7.1 + RDKit 2025.03.3 + torch 2.14.0 + numpy 1.26.4 on Python 3.12 | the versions to pin in FR-011 |

## 11. Out of scope (mandatory)
- **Testing chemprop itself.** It ships its own suite; only the integration is tested here.
- **A full 45-fold run in CI.** One fold proves the wiring; the matrix is run manually.
- **Property-based or fuzz testing.** Overkill at this size.
- **Testing the figure *appearance*.** Only that figures are produced and the manifest is
  complete; visual review stays human.
- **`git init` and the Zenodo deposit.** Roadmap F0.1 and F3.4.

## 12. Decisions made while shaping

| Decision | Rationale | Alternative rejected |
|---|---|---|
| A committed 20-compound fixture rather than the real tables | Tests run in seconds, work without the Drive tree, and can encode deliberately broken cases | run tests against the real data |
| Negative tests are mandatory, not optional | Both Phase S defects were in code paths that "looked right"; only an exercised abort path would have caught the SMARTS bug automatically | positive tests only |
| A golden-metric test with a 0.01 tolerance | Tight enough to catch a real regression, loose enough to survive a BLAS or RDKit patch bump | exact equality |
| Two pytest markers (`slow`, `needs_raw`) | Keeps the fast suite usable as a pre-commit gate | one monolithic suite |
| Pin the *observed working* versions, not the newest | The environment that produced these results is the one that must be reproducible | pin to latest |

## 13. Assumptions
- `[DERIVED: the class-SMARTS defect and the `chemprop_predict --target_columns` rejection]`
  Both Phase S defects were of a kind a negative test would have caught, which is the direct
  justification for FR-002 and FR-003.
- `[DERIVED: .venv/pyvenv.cfg — Python 3.9.6, only pip and setuptools]` The project's committed
  virtualenv is empty and cannot run the modelling code; a new pinned environment is required.
- `[DERIVED: git: no]` There is no repository yet, so FR-013 and NFR-005 are contingent on
  roadmap F0.1.
- `[ASSUMED]` A 20-compound fixture is enough to exercise every guard. It cannot exercise the
  statistical behaviour, which is what FR-009's golden test covers instead.

## 14. Open questions

| Question | Owner | Needed by phase |
|---|---|---|
| Should `git init` happen now, so that these tests have somewhere to live and the golden metrics have a baseline commit? Everything in Phase S is currently unversioned in a Google Drive folder — the largest single risk to the whole project. | user | **immediately** |
| CI host: GitHub Actions, or is an LBNL-internal runner required by policy for lab data? | user | FR-013 |
| Is a 0.01 AUROC tolerance acceptable, given the bootstrap CIs are ~0.2 wide at this n? A tighter tolerance is achievable for the deterministic baselines but not for chemprop. | user | FR-009 |
