# Plan — 024-sacc-honest-rebenchmark

> Status: draft · Last updated: 2026-09-08

## 1. Approach
Two scripts, one contract. `04_benchmark_baselines.py` holds the six cheap comparators in a
single loop over (variant × split × model × fold); `05_benchmark_dmpnn.py` drives chemprop
1.7.1 through the same loop by writing per-fold `train.csv` / `val.csv` / `test.csv` from the
committed split file and passing them as `--separate_val_path` / `--separate_test_path`. Both
write per-compound out-of-fold predictions, so every downstream artefact — curves,
calibration, applicability domain, error analysis — is computed from stored predictions and
never requires retraining.

- **Rationale.** Splitting the work by cost, not by model family, means the informative
  comparison (plate prior vs everything) is available in minutes while the 45-fold D-MPNN
  matrix runs. Storing predictions rather than metrics is what makes specs 026's figures
  regenerable in seconds.
- **Rejected alternative — one script for all seven models.** A chemprop failure would abort
  the baselines too, and the runtimes differ by two orders of magnitude.
- **Rejected alternative — chemprop's Python API instead of the CLI.** The CLI is what the
  original run used and what a reader can reproduce; `args.json` in the shipped checkpoints is
  the CLI's own record, which makes FR-006 fidelity checkable.

## 2. Constitution compliance
- Conforms to `tech-stack.md` §7 (identical splits, prevalence beside AUPRC, bootstrap CIs,
  repeated CV over single holdout), mission P4 (baselines get equal effort), P7 (intervals at
  small n), ADR-004.
- Deviation: **one, recorded as ADR-010.** The original run averaged a 10-seed ensemble; this
  spec uses one seed per fold. Justification and cost are in requirements §11 and §14.

## 3. Files to touch

| Action | Path | Reason |
|---|---|---|
| create | `analysis/sacc/scripts/04_benchmark_baselines.py` | FR-001…FR-005, FR-007, FR-009 |
| create | `analysis/sacc/scripts/05_benchmark_dmpnn.py` | FR-006, FR-008 |
| create | `analysis/sacc/out/metrics_pooled.csv`, `metrics_baselines.csv`, `oof_baselines.csv` | outputs |
| create | `analysis/sacc/out/metrics_dmpnn.csv`, `oof_dmpnn.csv` | outputs |
| create | `analysis/sacc/out/metrics_all_models.csv` | merged table for the manuscript |
| create | `analysis/sacc/VERDICT.md` | FR-012 |
| modify | `sdd/product/decisions.md` | ADR-010 |

## 4. Data & contract changes
- **Schema delta:** five new derived tables. Nothing existing is modified.
- **Migration plan:** `performance_results.txt` in the pipeline directory remains as the
  historical record. Its numbers are quoted in `VERDICT.md` with their provenance.
- **Backwards compatibility:** the original notebooks still run against their own CSVs.
- **Rollback plan:** delete the five tables; the splits and labels are untouched.

## 5. Task groups

### TG-01 — baseline benchmark   [size: M]   [satisfies: FR-001…FR-005, FR-007, FR-009, FR-010, NFR-001, NFR-002]
- **Objective:** six comparators × 3 splits × 3 variants, pooled OOF metrics with bootstrap CIs.
- **Inputs:** `dataset_*.csv`, `splits_*.csv`; requirements §7 comparator table.
- **Outputs:** `metrics_pooled.csv`, `metrics_baselines.csv`, `oof_baselines.csv`.
- **Acceptance:** every row carries `auroc_lo/hi`, `auprc_lo/hi`, `prevalence`; `plate_prior`
  present on all three splits of `merged_as_published`.
- **Verify:** `python analysis/sacc/scripts/04_benchmark_baselines.py`
- **Depends on:** 023 TG-01
- [x] complete — 51 metric rows, 45 folds, all CIs populated

### TG-02 — D-MPNN on the committed splits   [size: L]   [satisfies: FR-001, FR-006, FR-008, NFR-003]
- **Objective:** 45 chemprop folds, external partition, original hyperparameters.
- **Inputs:** `hyperparameters.json` and `checkpoints_rdkit/0/args.json` from the original run.
- **Outputs:** `oof_dmpnn.csv`, `metrics_dmpnn.csv`.
- **Acceptance:** `--split_type` never passed; validation set drawn only from training folds;
  per-fold runtime under 180 s.
- **Verify:** `python analysis/sacc/scripts/05_benchmark_dmpnn.py --epochs 30`
- **Depends on:** TG-01, 023 TG-01
- [~] **in progress** — wiring verified by `--smoke` (16 s/fold at 5 epochs; carbon_only
  scaffold fold 0 gave AUROC 0.676, AUPRC 0.257). The full 45-fold run at 30 epochs is
  executing; `oof_dmpnn.csv` is not yet written.

### TG-03 — under-power flag and feature-set columns   [size: S]   [satisfies: FR-010, FR-011]
- **Objective:** add `feature_set`, `tuning_budget`, `underpowered` to `metrics_pooled.csv`.
- **Inputs:** the comparator table in requirements §7.
- **Outputs:** three new columns.
- **Acceptance:** every row names its feature set; `carbon_only_strict` (18 positives) flagged.
- **Verify:** column presence and correctness.
- **Depends on:** TG-01
- [ ] complete — **not started.** Currently the feature set is documented only in the script's
  docstring and in requirements §7, not in the emitted table.

### TG-04 — calibration and applicability domain   [size: M]   [satisfies: FR-013, FR-014]
- **Objective:** reliability curves + ECE, and per-compound max-training-Tanimoto with
  performance stratified in/out of a Tanimoto 0.4 domain.
- **Inputs:** `oof_*.csv`, `splits_carbon_only_scaffold.csv`.
- **Outputs:** figures F7 and F8 in `06_figures.py`; an `applicability_domain.csv`.
- **Acceptance:** ECE printed per model; AUROC reported separately in and out of domain.
- **Verify:** `python analysis/sacc/scripts/06_figures.py`
- **Depends on:** TG-01, TG-02
- [~] **partial** — implemented inside `06_figures.py` (F7, F8). The standalone
  `applicability_domain.csv` table is not yet emitted.

### TG-05 — verdict memo   [size: M]   [satisfies: FR-012]
- **Objective:** upheld / superseded / withdrawn, with the CI comparison quoted.
- **Inputs:** `metrics_all_models.csv`, `leakage_report.csv`, `performance_results.txt`.
- **Outputs:** `analysis/sacc/VERDICT.md`.
- **Acceptance:** one unambiguous verdict sentence plus the numbers that justify it.
- **Verify:** human read; cited by spec 026 and by the manuscript diff.
- **Depends on:** TG-02
- [~] **partial** — the baseline half of the comparison is decisive already (plate prior
  AUROC 0.767 [0.703, 0.823] contains the published 0.753). The memo is written but marked
  provisional until TG-02's D-MPNN numbers land.

### TG-06 — reproducibility check   [size: S]   [satisfies: NFR-005]
- **Objective:** re-run both scripts at the same seed and confirm the pooled AUROC moves by
  ≤ 0.01.
- **Acceptance:** the delta is recorded in `VERDICT.md`.
- **Depends on:** TG-02
- [ ] complete — **not started; needs TG-02 to finish first.**

### TG-07 — 10-seed ensemble decision   [size: L]   [satisfies: requirements §14 Q1]
- **Objective:** either reproduce the 10-seed ensemble or record the single-seed choice as an
  accepted limitation in the methods section.
- **Depends on:** user
- [ ] complete — **blocked on user input** (cost ≈ 10 h CPU)

## 6. Coverage check

| Requirement | Task group(s) |
|---|---|
| FR-001 | TG-01, TG-02 |
| FR-002, FR-003, FR-004, FR-005 | TG-01 |
| FR-006, FR-008 | TG-02 |
| FR-007 | TG-01, TG-02 |
| FR-009 | TG-01 |
| FR-010, FR-011 | TG-03 |
| FR-012 | TG-05 |
| FR-013, FR-014 | TG-04 |
| NFR-001, NFR-002 | TG-01 |
| NFR-003 | TG-02 |
| NFR-004 | TG-01, TG-02 |
| NFR-005 | TG-06 |
| CON-001…004 | TG-02 |
| CON-001 | TG-01, TG-02 |
| CON-002 | TG-02 |
| CON-003 | TG-01, TG-05 |
| CON-004 | TG-02 |

Orphan requirements: none · Orphan task groups: none

## 7. Parallelization
- Independent: TG-01 and TG-02 run concurrently (they were, which roughly doubled each one's
  wall clock — worth serialising if the machine is otherwise in use).
- Strictly sequential: TG-02 → TG-05 → TG-06.
- TG-03 can land at any time.

## 8. Risks

| Risk | Likelihood | Impact | Mitigation | Early signal |
|---|---|---|---|---|
| 45 CPU folds exceed the time budget | medium | medium | `--datasets` / `--splits` narrow the matrix; the informative cells are `carbon_only` × {scaffold, class} | per-fold time exceeds 180 s |
| 30 epochs is too few on the 156-compound variant | medium | medium | the original logs plateau by epoch 27; validation AUC per fold is in the chemprop logs and can be inspected | best-epoch equals the last epoch on many folds |
| Single seed per fold gives a noisy D-MPNN estimate | **high** | medium | the bootstrap CI already spans ~0.2 AUROC at this n, so seed noise is small relative to sampling noise; TG-07 puts the call to the user | D-MPNN CI far wider than the baselines' |
| Deleting chemprop checkpoints by default loses evidence | low | low | `--keep-runs` preserves them; the per-fold logs and `preds.csv` are kept regardless | — |
| The D-MPNN turns out to beat every baseline on carbon-only | low | **positive** | it would be reported as the result; nothing in the protocol favours a negative outcome | — |
| Reader concludes the whole manuscript is wrong | medium | high | `VERDICT.md` scopes the finding to the *S. cerevisiae* transfer probe and states plainly that the *P. putida* headline has its own audit pending (spec 027) | — |

## 9. Rollout
- Feature flag: n/a.
- Staged enablement: `metrics_all_models.csv` becomes the single source for every
  *S. cerevisiae* number in the manuscript.
- Monitor: NFR-001 (all CIs populated) and NFR-002 (alignment assertions) on every run.
- Rollback trigger: TG-06 shows a re-run delta above 0.01 AUROC, which would mean the protocol
  is not deterministic enough to report.
