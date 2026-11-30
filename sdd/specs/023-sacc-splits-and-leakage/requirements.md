# Requirements — 023-sacc-splits-and-leakage

> Status: draft · Approved by: — · Last updated: 2026-09-08

## 1. Summary
The published *S. cerevisiae* result rests on a single 80/20 partition created by
`df.sample(frac=0.8)` with no `random_state`, so it cannot be regenerated; 37% of its test
compounds have a structurally identical neighbour in training. This feature replaces it with
seeded, hashed, committed fold definitions in three flavours — random, Bemis-Murcko scaffold,
and chemical-class holdout — and publishes a leakage measurement beside every one.

## 2. Mission & roadmap link
- Serves **M1** (leakage-controlled result), **M3** (cold-clone reproducibility),
  **M4** (confound-free comparison); principle P5 (reproducible from cold).
- Roadmap: **Phase S, FS.3.** The Saccharomyces instance of F1.1.
- Depends on: 021, 022. Blocks: 024, 026.

## 3. User stories

### US-001 — a split is a committed artefact
As a `reviewer/reproducer` I want the exact fold assignment as a file so that I can re-run any
model on the identical partition without trusting a seed to reproduce across library versions.
Acceptance:
- THE split builder SHALL write one row per compound recording its fold index.
- THE split builder SHALL record a SHA-256 digest of every split file in a manifest.
- WHEN a model is evaluated THE benchmark SHALL assert the split file is row-aligned with the
  dataset file before training.

### US-002 — leakage is measured, not assumed
As the `author` I want the maximum train/test structural similarity per fold so that a claim of
generalization is bounded by a number rather than by the word "scaffold".
Acceptance:
- THE split builder SHALL report, per fold, the fraction of held-out compounds whose maximum
  Tanimoto similarity to any training compound is ≥ 0.999, ≥ 0.7, and the median.

## 4. Functional requirements

| ID | Requirement | Priority |
|---|---|---|
| FR-001 | THE split builder SHALL produce a `random` split: stratified 5-fold, seeded. | must |
| FR-002 | THE split builder SHALL produce a `scaffold` split in which no Bemis-Murcko scaffold group straddles train and test. | must |
| FR-003 | THE split builder SHALL produce a `class` split in which no coarse chemical-class group straddles train and test. | must |
| FR-004 | THE split builder SHALL assign acyclic molecules — the majority of this library — to a scaffold group keyed by their stereochemistry-stripped canonical SMILES, so that D-/L- pairs and anomers cannot straddle the split. | must |
| FR-005 | THE split builder SHALL record the seed, fold count, n, prevalence and group count in the manifest for every split. | must |
| FR-006 | THE split builder SHALL emit a leakage report giving, per (dataset, split, fold), `n_test`, `test_prevalence`, `identical_in_train`, `frac_identical`, `frac_ge_0_7`, `median_max_tanimoto`. | must |
| FR-007 | WHEN group-disjoint folds are built THE split builder SHALL balance fold size and positive count across folds. | must |
| FR-008 | IF a split file is not row-aligned with its dataset file THEN THE benchmark SHALL abort. | must |
| FR-009 | THE split builder SHALL be deterministic: identical inputs produce identical file digests. | must |
| FR-010 | THE leakage report SHALL be reproduced beside every metric table so no metric can be read without its leakage context. | should |
| FR-011 | THE split builder SHALL NOT use `--split_type` inside chemprop; the outer partition is supplied explicitly via `--separate_val_path` and `--separate_test_path`. | must |

## 5. Non-functional requirements

| ID | Requirement | Threshold | Measured by |
|---|---|---|---|
| NFR-001 | Identical-structure leakage in the scaffold split | `frac_identical` = 0.000 on every fold | `leakage_report.csv` |
| NFR-002 | Identical-structure leakage in the class split | `frac_identical` = 0.000 on every fold | `leakage_report.csv` |
| NFR-003 | Fold-size imbalance in any group-disjoint split | max/min fold size ≤ 2.0 | `leakage_report.csv` `n_test` column |
| NFR-004 | Determinism | SHA-256 identical across two runs | `splits_manifest.json` diff |
| NFR-005 | Runtime | ≤ 120 s for all 9 split files | `time python 03_splits.py` |

## 6. Constraints

| ID | Constraint | Source |
|---|---|---|
| CON-001 | 5 folds, not a single holdout — n≈150 makes a single 20% test set too small for a stable estimate. | mission P7 |
| CON-002 | Splits are computed once, before any model is trained. | roadmap F1.1 |
| CON-003 | No new dependency for splitting; RDKit + scikit-learn only. | roadmap "not now": DataSAIL |
| CON-004 | ECFP4 (Morgan radius 2, 2048 bits) is the similarity basis, matching the manuscript's Tanimoto baseline. | mission glossary |

## 7. Interfaces & data

```
python analysis/sacc/scripts/03_splits.py
  writes  out/dataset_<variant>.csv        (+ scaffold, chem_class columns)
          out/splits_<variant>_<type>.csv  (smiles, activity, scaffold, chem_class, fold)
          out/leakage_report.csv
          out/splits_manifest.json
```

| `splits_*.csv` field | Type | Notes |
|---|---|---|
| smiles | str | must be row-identical to `dataset_<variant>.csv` |
| activity | int | duplicated for readability; the dataset file is authoritative |
| scaffold | str | `ring:<smiles>` or `acyclic:<flat smiles>` |
| chem_class | str | one of 12 SMARTS-defined classes, or `other` |
| fold | int | 0…4 |

## 8. Flows

**Happy path**
1. Load a variant; compute `scaffold` and `chem_class` per compound.
2. Random: `StratifiedKFold(5, shuffle=True, random_state=SEED)`.
3. Group-disjoint: sort groups largest-first; assign each to the fold minimising
   `size + 0.5 × positives`, with a seeded tie-break.
4. For each fold, compute max Tanimoto of every held-out compound to the training set.
5. Write splits, leakage report and manifest.

**Alternate paths**
- A group larger than one fold's target size → it is still assigned whole; the resulting
  imbalance is reported, not silently rebalanced by breaking the group.
- A fold with no positives → recorded; downstream reporting is pooled out-of-fold.

## 9. Edge cases & failure modes

| Case | Expected behaviour | Requirement |
|---|---|---|
| all molecules acyclic | scaffold split still viable via FR-004 keying | FR-004 |
| one group holds > 20% of compounds | assigned whole; imbalance reported | FR-007, NFR-003 |
| `MakeScaffoldGeneric` raises on phosphates | not used at all; documented in the code | FR-004 |
| stereoisomers with identical ECFP4 | grouped together by FR-004, so they cannot straddle | NFR-001 |
| fold with 0 positives | AUROC undefined for that fold; pooled OOF reported | CON-001 |
| split file edited by hand | digest mismatch against the manifest | FR-009 |
| dataset re-emitted with different row order | FR-008 assertion aborts the benchmark | FR-008 |
| chemprop asked to split internally | forbidden | FR-011 |

## 10. Reuse (existing code to build on)

| What | Path | Used for |
|---|---|---|
| Dataset variants | `analysis/sacc/out/dataset_*.csv` | input |
| ECFP4 / Tanimoto convention | mission glossary; `pipeline/putida/tanimoto/` | similarity basis |
| chemprop's `--separate_val_path` / `--separate_test_path` | `pipeline/.../chemprop` | how the external split is injected |

## 11. Out of scope (mandatory)
- **DataSAIL or other similarity-aware split libraries.** Roadmap defers them; revive if the
  in-repo split proves inadequate.
- **Time-based or organism-based splits.** No temporal field exists; organism holdout is
  roadmap F3.2.
- **Nested CV for hyperparameter selection.** The hyperparameters are frozen at the original
  run's values precisely so that no tuning advantage confounds the comparison. Nested tuning
  is spec 024's deferred item.
- **Choosing which split is "the" headline.** That is the verdict memo's job (022 TG-04).

## 12. Decisions made while shaping

| Decision | Rationale | Alternative rejected |
|---|---|---|
| Acyclic molecules keyed by flat canonical SMILES | Standard Bemis-Murcko returns `""` for ~60% of this library, making a group-disjoint split impossible; the flat-SMILES key separates exactly the D-/L- and anomer pairs that leak | Literal Bemis-Murcko — one mega-group, split is vacuous |
| Three splits, not two | Scaffold holdout still allows same-class analogues; the class split is the stricter test and it is the one that changes the conclusion | Scaffold only |
| Greedy largest-first group assignment | Simple, deterministic, and balances both size and positives; exact balancing is NP-hard and unnecessary at n≈150 | Exact bin-packing |
| 5 folds | At 20 positives, 10 folds gives folds with 2 positives; 5 gives 4 | 10-fold; single 80/20 holdout |

## 13. Assumptions
- `[DERIVED: 37% of the original test set has an identical training structure]` The published
  split leaks heavily, so the leakage report is the load-bearing new measurement.
- `[DERIVED: data_analysis_V2.ipynb cells 7-8]` The original split is unseeded and therefore
  unrecoverable; it is not reproduced, it is replaced.
- `[ASSUMED]` ECFP4 Tanimoto is an adequate leakage proxy. It ignores stereochemistry, which
  is why FR-004 groups stereoisomers explicitly rather than relying on similarity.
- `[ASSUMED]` The 12 SMARTS classes are chemically sensible for a Biolog carbon library. They
  are first-match-wins and unvalidated by a chemist — flagged as an open question.

## 14. Open questions

| Question | Owner | Needed by phase |
|---|---|---|
| Should the 12 SMARTS chemical classes be reviewed by a chemist, or replaced with the plate's own compound-family annotation if Biolog publishes one? | user | before 026 (the class-split figure) |
| The class split drives every model to chance on carbon-only. Is that the headline finding (structure-only models do not extrapolate across chemical class) or evidence the class split is too aggressive at n=156? | user | **blocks 024's verdict** |
| Should the seed (20260908) be varied — e.g. 10 repeats of 5-fold — to put an interval on the split choice itself? Cheap for baselines, ~10× cost for the D-MPNN. | user | 024 |
