# Validation — 028-sacc-test-harness

> Status: draft · Last updated: 2026-09-08
> **This feature is SPECIFIED, not built.** No test file exists yet. Every verdict below says
> so. The justification for the spec is that two real defects were caught by eye during Phase S,
> and both are of a kind a negative test would have caught automatically.

## 1. Definition of done
- [x] The abort-path inventory is known: the eight scripts contain guards worth testing, listed
      in CK-01.
- [x] The two defects that motivate the spec are documented with their mechanism (§3 CK-02).
- [x] A working environment exists and its versions are recorded for pinning (CK-07).
- [ ] Fixture and `conftest.py` (TG-01).
- [ ] Negative test per guard (TG-02).
- [ ] Fold-balance and class-degeneracy guards moved into the scripts (TG-03).
- [ ] Golden-metric regression test (TG-04).
- [ ] `requirements.lock` + `REPRODUCE.md` (TG-05).
- [ ] CI (TG-06). **Blocked: no repository.**

## 2. Traceability matrix

| ID | Requirement (short) | Task group | Check | Type | Verdict | Evidence |
|---|---|---|---|---|---|---|
| FR-001 | ~20-compound fixture, < 60 s | TG-01 | CK-03 | automated | ⬜ | not built |
| FR-002 | SMARTS compile + no class > 40% | TG-02, TG-03 | CK-02 | automated | ⚠ | the compile assertion **was added** to `03_splits.py` after the defect; the coverage check is not implemented |
| FR-003 | misaligned split file aborts | TG-02 | CK-04 | automated | ⚠ | the assertion exists in both benchmarks; no test triggers it |
| FR-004 | < 99% name agreement aborts | TG-02 | CK-05 | automated | ⚠ | assertion exists in `01_build_label_table.py`; no test |
| FR-005 | changed section header aborts | TG-02 | CK-05 | automated | ⚠ | assertion exists and **fired for real** during development; no test |
| FR-006 | duplicate (plate, well) aborts | TG-02 | CK-05 | automated | ❌ | **guard does not exist** — the only listed guard that is missing from the code |
| FR-007 | no group straddles folds | TG-02 | CK-06 | automated | ⚠ | verified by hand (023 CK-03); not a test |
| FR-008 | fold ratio ≤ 2.0, no empty-positive fold | TG-03 | CK-06 | automated | ❌ | **not implemented.** This is the check that would have caught the class-split degeneracy automatically |
| FR-009 | golden-metric test ±0.01 | TG-04 | CK-08 | automated | ⬜ | not built; the baseline values exist in `metrics_all_models.csv` |
| FR-010 | no conflicted structure in a variant | TG-02 | CK-06 | automated | ⚠ | verified by hand (022 CK-03); not a test |
| FR-011 | lockfile | TG-05 | CK-07 | automated | ⬜ | versions known, file not written |
| FR-012 | `REPRODUCE.md` | TG-05 | CK-09 | inspection | ⚠ | the command sequence exists in `analysis/sacc/RESULTS.md` §9 but not as a standalone `REPRODUCE.md` |
| FR-013 | CI on every push | TG-06 | — | automated | ⬜ | blocked, no repository |
| FR-014 | no script writes to `Data/`, `pipeline/`, `GNN_manuscript /` | TG-02 | CK-10 | automated | ⚠ | true in practice (digests verified in 026 CK-09); no test enforces it |
| NFR-001 | fast suite ≤ 60 s | TG-01 | CK-03 | measured | ⬜ | |
| NFR-002 | full suite ≤ 600 s | TG-02 | CK-03 | measured | ⬜ | one chemprop fold measured at **21–29 s**, so the budget is comfortable |
| NFR-003 | golden tolerance ≤ 0.01 | TG-04 | CK-08 | measured | ⬜ | |
| NFR-004 | 100% of abort paths exercised | TG-02 | CK-01 | measured | ❌ | **0%** |
| NFR-005 | cold-clone reproduction | TG-05 | CK-09 | measured | ⬜ | not possible — no repository (CON-005) |
| CON-001 | Python 3.12 env | TG-05 | CK-07 | inspection | ✅ | built and working; the project's own `.venv` is Python 3.9.6 and empty |
| CON-004 | no network during tests | TG-01 | CK-11 | inspection | ✅ | no script imports a network library |
| CON-002 | see requirements §6 | TG-01, TG-02 | CK-03 | inspection | ⬜ | CPU-only by construction; not yet measured because no test exists |
| CON-003 | see requirements §6 | TG-01 | CK-03 | inspection | ⬜ | the fixture is specified to be self-contained; not yet built |

Verdicts: ⬜ not built · ✅ pass · ❌ fail · ⚠ guard exists but is untested.

## 3. Automated checks

### CK-01 — the abort-path inventory
- Covers: NFR-004
- Command: `grep -n "raise \|assert " analysis/sacc/scripts/*.py`
- Guards currently in the code, each needing a test:

  | Script | Guard | Requirement | Tested? |
  |---|---|---|---|
  | `01_build_label_table.py` | section header text mismatch | FR-005 | no |
  | `01_build_label_table.py` | well count ≠ 384 | FR-005 | no |
  | `01_build_label_table.py` | row-count mismatch after offset | FR-004 | no |
  | `01_build_label_table.py` | name agreement < 99% | FR-004 | no |
  | `01_build_label_table.py` | *duplicate (plate, well)* | FR-006 | **guard missing** |
  | `03_splits.py` | every `CLASS_SMARTS` pattern compiles | FR-002 | no (added post-defect) |
  | `03_splits.py` | *fold-size ratio and empty-positive folds* | FR-008 | **guard missing** |
  | `04_benchmark_baselines.py` | split file row-aligned | FR-003 | no |
  | `05_benchmark_dmpnn.py` | split file row-aligned | FR-003 | no |
  | `05_benchmark_dmpnn.py` | `chemprop_train` on PATH | flows | no |
  | `06_figures.py` | input CSV present before rendering | 026 US-001 | no |

- Actual: **0 of 11 exercised by a test.** Two of the eleven do not exist yet.

### CK-02 — the two defects this spec exists to prevent
- Covers: FR-002, FR-003
- **Defect 1 — comma-shredded SMARTS.** `CLASS_SMARTS` stored alternatives as a
  comma-joined string and `class_of` did `sma.split(",")`. SMARTS uses commas as in-bracket OR,
  so `[OX1H0-,OX2H1]` became `[OX1H0-` and `OX2H1]`, both unparseable; `Chem.MolFromSmarts`
  returned `None` and the pattern silently never matched. Ten of twelve classes never fired.
  `polyol` + `alcohol` absorbed 130 of 156 carbon compounds, producing a class split with
  fold sizes 4–67 and **three folds holding zero positives** — and a near-chance class-split
  AUROC that looked like a scientific finding.
  - **Caught by:** reading the class distribution by hand.
  - **Would have been caught by:** FR-002 (compile assertion + no class > 40% of the fixture).
  - **Fixed by:** storing a list of SMARTS per class and asserting all compile at import.
  - **Blast radius:** class-split metrics only. Random and scaffold fold vectors were verified
    byte-identical across the fix (023 CK-08), so those results were unaffected.
- **Defect 2 — CLI argument mismatch.** `chemprop_predict` rejects `--target_columns`, which
  `chemprop_train` accepts. Both were passed from one shared argument block.
  - **Caught by:** the first real run failing.
  - **Would have been caught by:** FR-003's single-fold `slow` test.
  - **Fixed by:** moving `--target_columns` into the train-only block.

### CK-06 — split-integrity assertions as tests
- Covers: FR-007, FR-008, FR-010
- Command (once TG-02/TG-03 land):
  ```
  pytest analysis/tests/test_splits.py -q
  ```
- The assertions to encode, all currently verified only by hand:
  ```
  assert s.groupby('chem_class').fold.nunique().max() == 1        # FR-007
  assert (g.pos > 0).all()                                        # FR-008
  assert g.n.max() / g.n.min() <= 2.0                             # FR-008
  assert not set(variant.smiles) & set(conflicts)                 # FR-010
  ```
- Actual: ⬜ not run as tests. Current hand-verified values: class split fold sizes
  27/33/25/45/26 with positives 1/5/7/5/2 — ratio 1.8, no empty folds.

### CK-07 — the environment to pin
- Covers: FR-011, CON-001
- Actual — **observed working this session**, and these are the versions FR-011 must pin:
  ```
  Python 3.12.13   rdkit 2025.03.3   torch 2.14.0   numpy 1.26.4   scikit-learn 1.9.0
  chemprop 1.7.1 (from the in-tree source, --no-deps)   openpyxl 3.1.5
  typed-argument-parser 1.12.0   tensorboardX 2.6.5   pandas-flavor 0.8.1
  descriptastorus   pandas   scipy   matplotlib   seaborn   tqdm   hyperopt
  ```
  chemprop 1.7.1 does not support Python 3.13, which is the system interpreter here — so the
  pinned Python version is load-bearing, not incidental.

### CK-08 — golden metrics
- Covers: FR-009, NFR-003
- Baseline values to commit (from `metrics_all_models.csv`, seed 20260908):

  | dataset | split | model | AUROC | AUPRC |
  |---|---|---|---|---|
  | merged_as_published | scaffold | plate_prior | 0.762 | 0.603 |
  | merged_as_published | scaffold | ecfp_gbm | 0.770 | 0.636 |
  | carbon_only | scaffold | ecfp_logreg | 0.741 | 0.280 |
  | carbon_only | scaffold | tanimoto_1nn | 0.710 | 0.241 |
  | carbon_only | class | ecfp_logreg | 0.748 | 0.370 |

- Actual: ⬜ not built. The five deterministic baseline rows above are suitable golden values;
  the D-MPNN rows are **not**, because at one seed per fold their run-to-run spread exceeds
  0.01 (see `RESULTS.md` §6 item 1).

### CK-09 — cold-clone reproduction
- Covers: FR-012, NFR-005
- Actual: ⚠ **the command sequence exists** (`RESULTS.md` §9, verified end to end this session:
  01 → 02 → 03 → 04 → 05 → 08 → 06). It has **not** been run from a fresh clone, because
  **there is no repository** (CON-005).

## 4. Manual verification script
1. `grep -c "raise \|assert " analysis/sacc/scripts/*.py` → expected: the counts in CK-01;
   each must map to a test once TG-02 lands.
2. Delete the `_COMPILED` assertion from a scratch copy of `03_splits.py`, re-introduce the
   comma join, and run the class-split check. → expected: **the check fails.** If it passes,
   FR-002 is not doing its job.
3. Shuffle a `splits_*.csv` and run `04_benchmark_baselines.py`. → expected:
   `AssertionError: split file … is not row-aligned with the dataset`.
4. Change one plate header string in a scratch copy of the raw workbook path handling. →
   expected: abort naming the expected and found strings.
5. Run the pipeline twice and diff `metrics_pooled.csv`. → expected: identical for the six
   deterministic baselines.

## 5. Non-functional verification

| NFR | Tool | Measurement | Threshold | Result |
|---|---|---|---|---|
| NFR-001 | `pytest -m "not slow"` | fast suite | ≤ 60 s | ⬜ |
| NFR-002 | `pytest` | full suite | ≤ 600 s | ⬜ (one chemprop fold = 21–29 s, so feasible) |
| NFR-003 | golden test | AUROC/AUPRC drift | ≤ 0.01 | ⬜ |
| NFR-004 | CK-01 | abort paths exercised | 100% | **0%** ❌ |
| NFR-005 | `REPRODUCE.md` | cold clone, one command | ≤ 30 min | ⬜ blocked, no repo |

## 6. Edge-case checks

| Case (from requirements §9) | Check | Expected | Result |
|---|---|---|---|
| a SMARTS is mistyped | CK-02 | import-time failure naming the class | ✅ guard added; ⬜ untested |
| a class swallows the fixture | CK-02 | test fails | ❌ not implemented |
| split row order changed | CK-04 | both benchmarks abort | ⚠ guard exists, untested |
| fold with no positives | CK-06 | test fails | ❌ not implemented |
| conflicted structure in a variant | CK-06 | test fails | ⚠ hand-verified only |
| metric drifts | CK-08 | golden test fails, names the metric | ⬜ |
| a script writes to `Data/` | CK-10 | test fails | ⚠ true in practice, unenforced |
| chemprop CLI changes | CK-02 | `slow` test catches it | ⚠ happened once; no test |
| environment unrebuildable | CK-07 | loud failure | ⬜ |

## 7. Regression protection

| Existing behaviour at risk | Why | Check that proves it still works |
|---|---|---|
| The eight Phase S scripts | adding guards could break a working path | the golden-metric test (TG-04) is exactly this protection — and it does not exist yet |
| Random/scaffold split stability | the class fix proved these are separable | 023 CK-08's fold-vector comparison; make it a test |
| The published artefacts | must stay untouched | FR-014 test; currently only 026 CK-09's manual digest check |
| **All of Phase S** | **it exists only in a Google Drive folder with no version history** | **nothing. `git init` is the missing control.** |

## 8. Human review checklist
- [ ] **Decide on `git init`** (requirements §14 Q1). Without it there is no baseline for the
      golden test, no CI, no cold-clone reproduction, and no recovery from an overwrite. This is
      the single highest-value action available in the project.
- [ ] Accept the 0.01 golden tolerance for the deterministic baselines, and accept that the
      D-MPNN cannot be golden-tested at one seed per fold.
- [ ] Each negative test is shown to fail when its guard is removed (manual step 2) — a test
      that passes without its guard is worse than no test.
- [ ] CI host decided.
- [ ] The two missing guards (duplicate `(plate, well)`, fold balance) are added.

## 9. Out-of-scope confirmation
- [x] chemprop's own test suite is not re-run or modified.
- [x] No 45-fold run is proposed for CI.
- [x] No property-based or fuzz testing.
- [x] Figure appearance is not asserted, only production and manifest completeness.
- [x] `git init` and the Zenodo deposit remain roadmap F0.1 / F3.4, not this spec.

## 10. Sign-off

| Role | Who | Evidence needed | Date |
|---|---|---|---|
| Owner | <EMAIL> | `pytest` green, CK-01 inventory fully mapped, manual step 2 demonstrated for FR-002 and FR-003, lockfile committed | — |
