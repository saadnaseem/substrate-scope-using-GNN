# Plan — 023-sacc-splits-and-leakage

> Status: draft · Last updated: 2026-09-08

## 1. Approach
One script computes, for each dataset variant, three fold assignments and writes them as CSVs
with a hash manifest. Group-disjoint splits use a greedy largest-group-first assignment that
minimises `size + 0.5 × positives` per fold, which balances both fold size and class balance
without breaking any group. A leakage pass then measures, for every fold, the maximum ECFP4
Tanimoto from each held-out compound to the training set, and that table is published beside
every metric.

- **Rationale.** Splits as committed files, not as a seed, is the only way to guarantee that
  the D-MPNN and every baseline see the identical partition — a seed can drift across
  scikit-learn versions, and the original run's split cannot be recovered at all.
- **Rejected alternative — pass a seed and let each model split itself.** This is exactly what
  the original run did (`--split_type random` per seed), and it is why the published numbers
  cannot be compared across models.
- **Rejected alternative — DataSAIL.** Deferred by the roadmap. One fewer dependency, and the
  in-repo split already drives `frac_identical` to 0.000 on scaffold and class.

## 2. Constitution compliance
- Conforms to `tech-stack.md` §7 (splits computed once and hashed; leakage reported per split;
  repeated CV rather than a single holdout), mission P5, P7.
- Deviation: **none.** ADR-009 records the acyclic-scaffold keying decision.

## 3. Files to touch

| Action | Path | Reason |
|---|---|---|
| create | `analysis/sacc/scripts/03_splits.py` | FR-001…FR-010 |
| create | `analysis/sacc/out/splits_<variant>_<type>.csv` × 9 | outputs |
| create | `analysis/sacc/out/leakage_report.csv` | FR-006 |
| create | `analysis/sacc/out/splits_manifest.json` | FR-005, FR-009 |
| modify | `analysis/sacc/scripts/04_benchmark_baselines.py` | FR-008 alignment assertion |
| modify | `analysis/sacc/scripts/05_benchmark_dmpnn.py` | FR-008, FR-011 |
| modify | `sdd/product/decisions.md` | ADR-009 |

## 4. Data & contract changes
- **Schema delta:** `dataset_*.csv` gains `scaffold` and `chem_class`; nine new split files.
- **Migration plan:** the split files are the new contract. Any consumer must assert row
  alignment (FR-008) rather than assume it.
- **Backwards compatibility:** `activity_80.csv` / `activity_20.csv` are retained unmodified as
  the historical partition, with digests recorded in spec 026, so the published number stays
  attributable even though it cannot be regenerated.
- **Rollback plan:** delete the nine split files and the manifest.

## 5. Task groups

### TG-01 — split builder   [size: M]   [satisfies: FR-001, FR-002, FR-003, FR-005, FR-007, FR-009]
- **Objective:** three seeded fold assignments per variant, written and hashed.
- **Inputs:** `dataset_*.csv`; requirements §7.
- **Outputs:** nine `splits_*.csv`, `splits_manifest.json`.
- **Acceptance:** nine files written; manifest records seed, n, prevalence, group counts.
- **Verify:** `python analysis/sacc/scripts/03_splits.py`
- **Depends on:** 022 TG-01
- [x] complete

### TG-02 — acyclic scaffold keying   [size: S]   [satisfies: FR-004]
- **Objective:** acyclic molecules keyed by stereochemistry-stripped canonical SMILES.
- **Inputs:** RDKit `MurckoScaffold`; the phosphate valence failure.
- **Outputs:** `scaffold_of()`.
- **Acceptance:** `frac_identical` = 0.000 on every scaffold fold; no exception on PM4A
  phosphates.
- **Verify:** `leakage_report.csv`, scaffold rows.
- **Depends on:** —
- [x] complete — 112 scaffold groups over 156 carbon compounds

### TG-03 — chemical-class assignment   [size: S]   [satisfies: FR-003]
- **Objective:** 12 first-match-wins SMARTS classes.
- **Inputs:** requirements §7.
- **Outputs:** `class_of()`, `chem_class` column.
- **Acceptance:** every class SMARTS compiles at import; class distribution is not dominated
  by one catch-all class.
- **Verify:** `python -c` over `dataset_carbon_only.csv` grouping by `chem_class`.
- **Depends on:** —
- [x] complete — **after a defect fix.** The first implementation joined alternative SMARTS
  with commas and split on `,`, which shredded every in-bracket OR (`[OX1H0-,OX2H1]`) into
  invalid patterns that silently never matched. Result: only 5 classes fired and `polyol` +
  `alcohol` absorbed 130 of 156 compounds, giving a degenerate class split with fold sizes
  4–67 and three folds holding zero positives. Fixed by storing a **list** of SMARTS per class
  and asserting all compile at import. Post-fix: 12 classes, fold-size ratio 1.8, no empty
  folds. **All class-split metrics were recomputed after the fix; pre-fix class numbers are
  void.**

### TG-04 — leakage measurement   [size: S]   [satisfies: FR-006, FR-010, NFR-001, NFR-002]
- **Objective:** per-fold max-Tanimoto statistics.
- **Inputs:** ECFP4 fingerprints; the fold assignments.
- **Outputs:** `leakage_report.csv`.
- **Acceptance:** `frac_identical` = 0 on all scaffold and class folds; the random split's
  non-zero value is reported rather than fixed.
- **Verify:** `leakage_report.csv`
- **Depends on:** TG-01
- [x] complete

### TG-05 — alignment assertion in both benchmarks   [size: S]   [satisfies: FR-008, FR-011]
- **Objective:** abort if a split file is not row-aligned; never let chemprop split internally.
- **Inputs:** `04_*.py`, `05_*.py`.
- **Outputs:** `assert (folds.smiles.values == df.smiles.values).all()` in both; explicit
  `--separate_val_path` / `--separate_test_path`.
- **Acceptance:** both scripts abort on a shuffled split file.
- **Verify:** shuffle a split file, re-run, expect `AssertionError`.
- **Depends on:** TG-01
- [x] complete — assertion present in both; the negative test is ⬜ not yet automated (spec 028)

### TG-06 — fold-balance NFR check   [size: S]   [satisfies: NFR-003]
- **Objective:** assert max/min fold size ≤ 2.0 for group-disjoint splits, in the script.
- **Inputs:** `leakage_report.csv`.
- **Outputs:** an assertion or a printed WARN in `03_splits.py`.
- **Acceptance:** the script itself would have flagged the pre-fix degenerate class split.
- **Verify:** re-introduce the comma bug in a scratch copy; expect the check to fire.
- **Depends on:** TG-03
- [ ] complete — **not started. This is the check that would have caught TG-03's defect
  automatically instead of by inspection, so it is the highest-value remaining item here.**

### TG-07 — repeated splits   [size: M]   [satisfies: requirements §14 Q3]
- **Objective:** 10 repeats × 5 folds for the baselines, to put an interval on the split choice.
- **Acceptance:** an interval over repeats reported beside the bootstrap CI.
- **Depends on:** TG-01, and the user's answer on cost for the D-MPNN
- [ ] complete — **blocked on user input**

## 6. Coverage check

| Requirement | Task group(s) |
|---|---|
| FR-001, FR-002, FR-005, FR-007, FR-009 | TG-01 |
| FR-003 | TG-01, TG-03 |
| FR-004 | TG-02 |
| FR-006, FR-010 | TG-04 |
| FR-008, FR-011 | TG-05 |
| NFR-001, NFR-002 | TG-04 |
| NFR-003 | TG-06 |
| NFR-004 | TG-01 |
| NFR-005 | TG-01 |
| CON-001…004 | TG-01, TG-02 |
| CON-002 | TG-01 |
| CON-003 | TG-01, TG-02 |
| CON-004 | TG-04 |

Orphan requirements: none · Orphan task groups: none

## 7. Parallelization
- Independent: TG-02, TG-03 (pure functions); TG-06 once TG-03 lands.
- Strictly sequential: TG-01 → TG-04 → TG-05.

## 8. Risks

| Risk | Likelihood | Impact | Mitigation | Early signal |
|---|---|---|---|---|
| A SMARTS bug silently degrades a split, as happened in TG-03 | **occurred** | high — it produced a class split with three empty folds and a near-chance result that looked like a finding | compile-time assertion on every SMARTS; TG-06's fold-balance check; class distribution printed | one class holds > 50% of compounds; a fold has 0 positives |
| The class split is too aggressive at n=156 and near-chance reflects the split, not the model | medium | medium | fold balance now 1.8 and no empty folds; report class-split numbers as a bound, not a point estimate | fold prevalence varies by more than 3× |
| Greedy assignment is unlucky for one seed | medium | low | TG-07 repeats; the seed is recorded | metrics shift materially under TG-07 |
| Someone re-runs a model against a stale split file | low | high | FR-008 assertion plus the digest manifest | assertion fires |
| ECFP4 misses stereochemistry, understating leakage | certain | low | FR-004 groups stereoisomers explicitly, which is stricter than similarity | — |

## 9. Rollout
- Feature flag: n/a.
- Staged enablement: the split files become the sole partition source for specs 024 and 026.
- Monitor: `frac_identical` on scaffold/class folds must stay 0.000.
- Rollback trigger: NFR-001 or NFR-002 regresses above 0.
