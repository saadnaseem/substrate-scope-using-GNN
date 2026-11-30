# Results — *P. putida* Phase P

> Generated from committed artefacts by `scripts/34_write_reports.py`. Every number names its split, seeds (20261011–20261015, 5×5 repeated stratified group CV) and n; CIs are 2,000-resample class-stratified bootstraps. Full tables: `out/metrics_all_models.v2.csv`, `out/pairwise_tests.v2.csv`.

## combined (n = 226, prevalence 0.496) — random stratified group split (primary split; primary variant)

| model | features | AUROC (95% CI) | AUPRC (95% CI) (prevalence) | MCC (95% CI) | tuning budget |  |
|---|---|---|---|---|---|---|
| D-MPNN + RDKit 2D | graph + rdkit_2d_normalized (200) | 0.838 [0.788, 0.881] | 0.817 [0.759, 0.873] (0.50) | 0.510 [0.413, 0.601] | 20 TPE trials (10 random start), hidden<=600, one grouped 80/20 inner split; ensemble 5 | confounded |
| evidence-source prior (no molecule) | evidence_group (3 levels) | 0.831 [0.779, 0.880] | 0.876 [0.838, 0.913] (0.50) | 0.747 [0.683, 0.813] | none |  |
| kNN similarity (nested) | panel (inner-selected) | 0.825 [0.778, 0.869] | 0.816 [0.767, 0.865] (0.50) | 0.462 [0.366, 0.555] | 16 fingerprint configs x 4 k = 64 candidates, 5-fold inner CV | confounded |
| D-MPNN graph only | graph only | 0.825 [0.776, 0.870] | 0.807 [0.748, 0.866] (0.50) | 0.500 [0.401, 0.597] | 20 TPE trials (10 random start), hidden<=600, one grouped 80/20 inner split; ensemble 5 | confounded |
| L2 logistic, RDKit 2D | rdkit2d | 0.821 [0.768, 0.865] | 0.782 [0.723, 0.843] (0.50) | 0.520 [0.420, 0.615] | 20 configs, inner grouped 5-fold CV | confounded |
| LightGBM, ECFP4 | ecfp4 | 0.817 [0.766, 0.864] | 0.803 [0.754, 0.854] (0.50) | 0.524 [0.425, 0.618] | 20 configs, inner grouped 5-fold CV | confounded |
| evidence-source prior, 2-level | evidence_group (2 levels) | 0.742 [0.684, 0.796] | 0.801 [0.756, 0.846] (0.50) | 0.607 [0.538, 0.676] | none |  |
| 1-NN label copy | ecfp4__achiral | 0.730 [0.676, 0.782] | 0.670 [0.620, 0.724] (0.50) | 0.467 [0.363, 0.568] | k fixed at 1 | **below no-molecule prior** |
| majority class | none | 0.491 [0.459, 0.524] | 0.490 [0.475, 0.511] (0.50) | -0.014 [-0.069, 0.039] | none | no signal |

> **5 AutoGluon row(s) withheld from this table** (AutoGluon, 2D + 3D, AutoGluon, 3D neutral species, AutoGluon, Morfeus 3D, AutoGluon, RDKit 2D, AutoGluon, nested rung). The ladder scores 3 on reproducibility (`RUBRIC_SCORES.md`, "The adversarial re-score"): `13_automl_ladder.fit_ag` never used the seed it was passed, so these fits cannot be reproduced from the recorded seed. Rubric §5 bars a deliverable below 4 from the manuscript and §3.3 forbids re-presenting one with a caveat, so the values are not quoted here. They remain in `out/metrics_all_models.v2.csv` with their intervals, and return once the seeded re-run of the 200 cells (ADR-040) has been re-scored.

> **Not in this table: 16 fixed-configuration kNN rows** (one per fingerprint x chirality setting), the best of which, `knn_ecfp6__chiral`, reaches 0.8515 [0.804, 0.894] — the highest structural AUROC in this cell. It is **not** a comparator: it is the maximum of a panel scored on the outer test folds, so quoting it would be selection on test. The comparator is `knn_nested_best` (0.8254), whose fingerprint, chirality and k are chosen on inner folds only. Every panel row is in `out/metrics_all_models.v2.csv` and in `fig_similarity_floor`; their `tuning_budget` column describes the panel the nested model selects from, not the single fixed configuration each row runs.

> **The tuning budgets are not matched across arms, and the D-MPNN's is the most constrained.** `dmpnn_rdkit`: 20 TPE trials (10 random start), hidden<=600, one grouped 80/20 inner split; ensemble 5; `knn_nested_best`: 16 fingerprint configs x 4 k = 64 candidates, 5-fold inner CV. The D-MPNN's selection is therefore the noisiest of the arms compared here, and limitation 8 records that most of its outer folds chose a configuration at the edge of the pre-registered search space. Feature budgets *are* matched for the RDKit-2D arms (ADR-024).

> **Stereo-blind ceiling for this table: AUROC 0.9978** (6 stereo groups carry conflicting labels after deduplication). Every row above that uses an achiral fingerprint or a 2D-descriptor set is bounded by it; see the Stereochemistry section for the pair-level behaviour.

## biolog_only (n = 172, prevalence 0.302) — random stratified group split (primary split; pre-registered secondary variant)

| model | features | AUROC (95% CI) | AUPRC (95% CI) (prevalence) | MCC (95% CI) | tuning budget |  |
|---|---|---|---|---|---|---|
| D-MPNN + RDKit 2D | graph + rdkit_2d_normalized (200) | 0.714 [0.643, 0.783] | 0.500 [0.430, 0.596] (0.30) | 0.177 [0.069, 0.282] | 20 TPE trials (10 random start), hidden<=600, one grouped 80/20 inner split; ensemble 5 |  |
| L2 logistic, RDKit 2D | rdkit2d | 0.697 [0.625, 0.767] | 0.445 [0.386, 0.547] (0.30) | 0.081 [-0.015, 0.173] | 20 configs, inner grouped 5-fold CV |  |
| D-MPNN graph only | graph only | 0.677 [0.609, 0.745] | 0.440 [0.383, 0.533] (0.30) | 0.111 [0.011, 0.213] | 20 TPE trials (10 random start), hidden<=600, one grouped 80/20 inner split; ensemble 5 |  |
| LightGBM, ECFP4 | ecfp4 | 0.674 [0.598, 0.748] | 0.458 [0.393, 0.560] (0.30) | 0.194 [0.075, 0.319] | 20 configs, inner grouped 5-fold CV |  |
| kNN similarity (nested) | panel (inner-selected) | 0.656 [0.586, 0.726] | 0.426 [0.365, 0.526] (0.30) | 0.162 [0.048, 0.278] | 16 fingerprint configs x 4 k = 64 candidates, 5-fold inner CV |  |
| 1-NN label copy | ecfp4__achiral | 0.579 [0.503, 0.652] | 0.354 [0.310, 0.417] (0.30) | 0.195 [0.062, 0.330] | k fixed at 1 |  |
| majority class | none | 0.484 [0.441, 0.528] | 0.295 [0.280, 0.322] (0.30) | 0.000 [0.000, 0.000] | none | no signal |
| evidence-source prior (no molecule) | evidence_group (3 levels) | 0.484 [0.441, 0.528] | 0.295 [0.280, 0.322] (0.30) | 0.000 [0.000, 0.000] | none | no signal |
| evidence-source prior, 2-level | evidence_group (2 levels) | 0.484 [0.441, 0.528] | 0.295 [0.280, 0.322] (0.30) | 0.000 [0.000, 0.000] | none | no signal |

> **5 AutoGluon row(s) withheld from this table** (AutoGluon, 2D + 3D, AutoGluon, 3D neutral species, AutoGluon, Morfeus 3D, AutoGluon, RDKit 2D, AutoGluon, nested rung). The ladder scores 3 on reproducibility (`RUBRIC_SCORES.md`, "The adversarial re-score"): `13_automl_ladder.fit_ag` never used the seed it was passed, so these fits cannot be reproduced from the recorded seed. Rubric §5 bars a deliverable below 4 from the manuscript and §3.3 forbids re-presenting one with a caveat, so the values are not quoted here. They remain in `out/metrics_all_models.v2.csv` with their intervals, and return once the seeded re-run of the 200 cells (ADR-040) has been re-scored.

> **Not in this table: 16 fixed-configuration kNN rows** (one per fingerprint x chirality setting), the best of which, `knn_rdkit_path__achiral`, reaches 0.7035 [0.630, 0.774] — the highest structural AUROC in this cell. It is **not** a comparator: it is the maximum of a panel scored on the outer test folds, so quoting it would be selection on test. The comparator is `knn_nested_best` (0.6562), whose fingerprint, chirality and k are chosen on inner folds only. Every panel row is in `out/metrics_all_models.v2.csv` and in `fig_similarity_floor`; their `tuning_budget` column describes the panel the nested model selects from, not the single fixed configuration each row runs.

> **The tuning budgets are not matched across arms, and the D-MPNN's is the most constrained.** `dmpnn_rdkit`: 20 TPE trials (10 random start), hidden<=600, one grouped 80/20 inner split; ensemble 5; `knn_nested_best`: 16 fingerprint configs x 4 k = 64 candidates, 5-fold inner CV. The D-MPNN's selection is therefore the noisiest of the arms compared here, and limitation 8 records that most of its outer folds chose a configuration at the edge of the pre-registered search space. Feature budgets *are* matched for the RDKit-2D arms (ADR-024).

> **Stereo-blind ceiling for this table: AUROC 0.9955** (6 stereo groups carry conflicting labels after deduplication). Every row above that uses an achiral fingerprint or a 2D-descriptor set is bounded by it; see the Stereochemistry section for the pair-level behaviour.

## Other split types

| variant | split | model | AUROC (95% CI) | AUPRC (95% CI) (prevalence) | MCC (95% CI) |  |
|---|---|---|---|---|---|---|
| biolog_only | class_holdout | LightGBM, ECFP4 | 0.731 [0.646, 0.804] | 0.496 [0.417, 0.628] (0.30) | 0.251 [0.124, 0.390] |  |
| biolog_only | class_holdout | kNN similarity (nested) | 0.676 [0.597, 0.750] | 0.440 [0.366, 0.548] (0.30) | 0.166 [0.033, 0.299] |  |
| biolog_only | class_holdout | L2 logistic, RDKit 2D | 0.654 [0.582, 0.723] | 0.434 [0.373, 0.530] (0.30) | 0.149 [0.030, 0.260] |  |
| biolog_only | class_holdout | evidence-source prior (no molecule) | 0.316 [0.237, 0.398] | 0.239 [0.230, 0.264] (0.30) | 0.000 [0.000, 0.000] |  |
| biolog_only | scaffold | D-MPNN + RDKit 2D | 0.704 [0.631, 0.772] | 0.460 [0.391, 0.573] (0.30) | 0.122 [-0.015, 0.257] |  |
| biolog_only | scaffold | kNN similarity (nested) | 0.697 [0.628, 0.761] | 0.452 [0.395, 0.537] (0.30) | 0.228 [0.118, 0.329] |  |
| biolog_only | scaffold | LightGBM, ECFP4 | 0.687 [0.610, 0.763] | 0.477 [0.397, 0.600] (0.30) | 0.263 [0.126, 0.403] |  |
| biolog_only | scaffold | L2 logistic, RDKit 2D | 0.576 [0.489, 0.665] | 0.373 [0.306, 0.480] (0.30) | 0.073 [-0.084, 0.222] | no signal |
| biolog_only | scaffold | evidence-source prior (no molecule) | 0.424 [0.351, 0.493] | 0.274 [0.269, 0.297] (0.30) | 0.000 [0.000, 0.000] |  |
| biolog_only | tanimoto_cluster | D-MPNN + RDKit 2D | 0.709 [0.643, 0.771] | 0.498 [0.432, 0.594] (0.30) | 0.196 [0.090, 0.300] |  |
| biolog_only | tanimoto_cluster | L2 logistic, RDKit 2D | 0.705 [0.637, 0.769] | 0.479 [0.414, 0.575] (0.30) | 0.113 [0.018, 0.194] |  |
| biolog_only | tanimoto_cluster | kNN similarity (nested) | 0.677 [0.608, 0.746] | 0.490 [0.423, 0.587] (0.30) | 0.278 [0.165, 0.398] |  |
| biolog_only | tanimoto_cluster | LightGBM, ECFP4 | 0.652 [0.570, 0.732] | 0.444 [0.377, 0.559] (0.30) | 0.155 [0.025, 0.290] |  |
| biolog_only | tanimoto_cluster | evidence-source prior (no molecule) | 0.420 [0.351, 0.497] | 0.267 [0.248, 0.303] (0.30) | 0.000 [0.000, 0.000] |  |
| combined | class_holdout | kNN similarity (nested) | 0.811 [0.758, 0.859] | 0.777 [0.715, 0.841] (0.50) | 0.478 [0.378, 0.574] | confounded |
| combined | class_holdout | evidence-source prior (no molecule) | 0.809 [0.744, 0.869] | 0.871 [0.828, 0.910] (0.50) | 0.747 [0.683, 0.813] |  |
| combined | class_holdout | LightGBM, ECFP4 | 0.794 [0.736, 0.845] | 0.785 [0.722, 0.848] (0.50) | 0.498 [0.397, 0.590] | confounded |
| combined | class_holdout | L2 logistic, RDKit 2D | 0.774 [0.715, 0.827] | 0.741 [0.679, 0.809] (0.50) | 0.440 [0.344, 0.530] | confounded |
| combined | scaffold | evidence-source prior (no molecule) | 0.833 [0.776, 0.884] | 0.872 [0.831, 0.911] (0.50) | 0.747 [0.683, 0.813] |  |
| combined | scaffold | kNN similarity (nested) | 0.770 [0.712, 0.823] | 0.706 [0.648, 0.768] (0.50) | 0.443 [0.343, 0.537] | **below no-molecule prior** |
| combined | scaffold | D-MPNN + RDKit 2D | 0.758 [0.693, 0.817] | 0.697 [0.631, 0.771] (0.50) | 0.343 [0.241, 0.445] | **below no-molecule prior** |
| combined | scaffold | LightGBM, ECFP4 | 0.720 [0.653, 0.784] | 0.635 [0.574, 0.723] (0.50) | 0.372 [0.261, 0.477] | **below no-molecule prior** |
| combined | scaffold | L2 logistic, RDKit 2D | 0.693 [0.623, 0.761] | 0.616 [0.552, 0.699] (0.50) | 0.377 [0.258, 0.490] | **below no-molecule prior** |
| combined | tanimoto_cluster | D-MPNN + RDKit 2D | 0.838 [0.787, 0.881] | 0.823 [0.761, 0.878] (0.50) | 0.525 [0.429, 0.617] | confounded |
| combined | tanimoto_cluster | evidence-source prior (no molecule) | 0.829 [0.770, 0.881] | 0.877 [0.838, 0.915] (0.50) | 0.747 [0.683, 0.813] |  |
| combined | tanimoto_cluster | L2 logistic, RDKit 2D | 0.823 [0.770, 0.868] | 0.809 [0.754, 0.863] (0.50) | 0.513 [0.407, 0.613] | confounded |
| combined | tanimoto_cluster | kNN similarity (nested) | 0.822 [0.777, 0.865] | 0.821 [0.773, 0.870] (0.50) | 0.450 [0.360, 0.540] | confounded |
| combined | tanimoto_cluster | LightGBM, ECFP4 | 0.794 [0.738, 0.845] | 0.778 [0.722, 0.840] (0.50) | 0.517 [0.419, 0.613] | confounded |

> **Absent rows are scope decisions, not failures:** the 5 AutoGluon arms ran on the primary split only (ADR-025: the full portfolio on every split was infeasible on this hardware); `dmpnn_graph` was not run on class_holdout, scaffold, tanimoto_cluster; `dmpnn_rdkit` was not run on class_holdout (ADR-024).
>
> **One rung is absent because it failed, not because it was descoped:** `ag_morfeus3d_minconf` (Boltzmann ensemble vs lowest conformer) was attempted and every one of its cells raised `KeyError` on the single-conformer table's missing ensemble-SD columns (`runs/logs/13_ag_ablations.log`). It produced no metrics, is dropped rather than repaired (ADR-028), and is listed in `VERDICT.md`'s comparison grid with that cause.

Scaffold = ring vs no-ring partition (67% of combined compounds are acyclic); Tanimoto cluster = the leakage stress test. **confounded** = the model's point estimate lies inside the evidence-source prior's 95% CI on the same cell. **below no-molecule prior** = it is lower than the prior *and* outside that interval, i.e. knowing only which assay reported the compound beats knowing the structure.

## Stereochemistry

Stereo-blind Bayes-optimal ceiling: AUROC 0.9978 (combined), 0.9955 (Biolog-only) — 6 conflicting stereo groups after deduplication. That ceiling is well above the best **scored** pre-registered arm (0.838, D-MPNN + RDKit 2D; the nested AutoGluon arm is not counted and its value is not quoted — it scores 3 on reproducibility (ADR-040), and rubric §5 keeps a sub-4 deliverable's numbers out of manuscript-bound text), so the ceiling is not what limits these models. (The fixed kNN panel's maximum, 0.852 for `knn_ecfp6__chiral`, is higher still, but it is selected on the outer folds and is an upper envelope, not a model's performance).

> **The activity-cliff analysis is withheld from this report.** Rubric loop 1 scored it **3** on 2026-11-29 (`RUBRIC_SCORES.md`, "The adversarial re-score"): all of its rows rest on the same 14 stereo pairs, so counting how many clear 0.5 counts restatements of one small pair set rather than separate findings, and the intervals are uncorrected across the 18 pre-registered rows. Loop 2 gave each row its own bootstrap draw and recorded that the rows are not independent, but rubric §4 wants an adversarial re-score of that fix before the bar lifts, and none is recorded (ADR-041). No pair accuracy from it is quoted here — including the AutoGluon rungs, which are barred on their own ladder's score as well. Every value, for all 30 models scored, is in `out/activity_cliff_performance.v2.csv`; the stereo-blind ceiling above is unaffected, because it comes from the label audit.

## D-MPNN diagnostics

- Selected configurations at a search-space boundary: 180/200 outer folds (most often depth 6 or hidden 600, the caps). The search space is the pre-registered one; it was not widened.
- Seed vs repeat variance and calibration are **diagnostics without intervals**, so no value from them is quoted in this report: no bootstrap CI was computed for an SD or for ECE/Brier. The tables are `out/dmpnn_seed_variance.csv` and `out/calibration_dmpnn_summary.csv`.
- Calibration: Platt scaling fitted on ~36 inner-validation compounds shows no demonstrated benefit: its ECE point estimate is above the raw one in 4 of 4 primary-split cells, but no bootstrap interval was computed for ECE, so this is no detectable difference rather than a measured effect in either direction.
- Label-shuffle null for the D-MPNN (rubric loop 2, ADR-031): combined: observed 0.8386, null mean 0.4916 (SD 0.0529, 50 shuffles), p 0.0196; biolog_only: observed 0.7043, null mean 0.4990 (SD 0.0738, 50 shuffles), p 0.0392. Loop 2 changed the method in the two ways loop 1 was marked down for: the manifest is now written **during** the run rather than after it, and each outer fold re-runs **its own** selected configuration instead of one modal configuration pooled across folds — a null closer to the pipeline it stands in for. The search is still not repeated inside each shuffle (ADR-024), so p stays mildly anti-conservative. **The observed score here is not the headline AUROC.** It is the *reduced* pipeline the shuffles run: repeat-0 folds only and one model per fold, against the headline's 5x5 repeats and 5-member ensemble. Headline combined: 0.8384 vs reduced 0.8386 (-0.0002); biolog_only: 0.7140 vs reduced 0.7043 (+0.0097). The null is a test of the reduced pipeline against itself under shuffled labels; both arms use the same reduction, so the p-value is unaffected by the gap. These p-values come from a single repeat (fold_r0, not the full 5x5) with 50 shuffles, so p is discrete with a floor of 1/51 = 0.0196 and moves only in steps of that size. **combined sits exactly on that floor**, so its p means "the smallest this design can report", not a measured value; a smaller p would need more shuffles.

## Descriptor model diagnostics

- AutoGluon internal `score_val` vs outer AUROC (FR-020): [not quoted: the AutoGluon descriptor ladder scores 3 on reproducibility (RUBRIC_SCORES.md, "The adversarial re-score"; the AutoGluon fit ignored its seed), and rubric §5 bars a deliverable below 4 from the manuscript] The 10 gap values are in `out/automl_optimism_gap.v2.csv`.
- Importance agreement, TreeSHAP vs LOCO (top-10 cluster overlap): morfeus3d/combined: 7/10, ρ 0.4692; morfeus3d/biolog_only: 7/10, ρ 0.4617; combined/combined: 5/10, ρ 0.5429; combined/biolog_only: 2/10, ρ -0.1782
- Label-shuffle nulls: combined lr_rdkit2d: p 0.010 (100 shuffles; at the design floor 1/101, so the true p may be smaller); combined lgbm_combined: p 0.010 (100 shuffles; at the design floor 1/101, so the true p may be smaller); biolog_only lr_rdkit2d: p 0.010 (100 shuffles; at the design floor 1/101, so the true p may be smaller); biolog_only lgbm_combined: p 0.010 (100 shuffles; at the design floor 1/101, so the true p may be smaller)

## Similarity floor and chemical space (spec 029)

- Random-fingerprint (scrambled-structure) control — structure-independent count vectors through the same nested pipeline, so it asks whether the *molecule* carries signal rather than whether the labels do: combined 0.512 [0.470, 0.556]; biolog_only 0.495 [0.449, 0.543]. Every interval contains 0.5 (`out/scrambled_control.csv`).
- Within-class feature-permutation null (FR-042; a modified, fit-point-only version of Ojala & Garriga 2010's test 2) — **reported**. combined: observed 0.8263, null mean 0.7701 (SD 0.0195, 200 shuffles), p 0.010; biolog-only: observed 0.6924, null mean 0.6961 (SD 0.0217, 200 shuffles), p 0.587. The permutation is rebuilt at every point where rows are fitted — each inner split and each outer fold — and touches only the rows being fitted on, using only their labels; outer test rows and inner-validation rows keep their own features. Rebuilding per inner split matters because the inner AUROC chooses fingerprint, chirality and k, so a permutation shared across the outer training fold would leak into that choice. That construction is ADR-030's specified fix, run after the first implementation was withdrawn for permuting over the whole dataset. It is **not** test 2 itself, which permutes every row before CV: here held-out rows keep their real features, and that train/test mismatch can lower the null on its own, so a rejection leans towards 'observed exceeds null' and is read with that caveat (ADR-035); a non-rejection is not weakened by it. p is discrete with a floor of 0.0050. Run for spec 029 FR-042: within-class feature permutation, fit-point-correct construction, 200 shuffles on the fold_r0 outer folds of the random split, seed 20261011. Reading, per variant: combined: observed AUROC 0.8263 exceeds the within-class null (mean 0.7701, p 0.0100): the kNN exploits joint fingerprint structure beyond per-feature class-conditional frequencies (modified, fit-point-only version of Ojala & Garriga 2010 test 2; the train/test mismatch it creates can lower the null, so this rejection carries that caveat); biolog-only: observed AUROC 0.6924 lies inside the within-class null distribution (mean 0.6961, p 0.5871): on this data the pipeline's advantage is not distinguishable from what per-feature class-conditional frequencies alone would give. This control tests the kNN similarity floor only; it says nothing about the descriptor or D-MPNN models, which have their own label-permutation nulls.
- kNN label-permutation null (1,000 shuffles, whole pipeline): combined observed 0.8263, p 0.001; biolog_only observed 0.6924, p 0.001
- PERMANOVA on the full fingerprint-distance matrix: combined R² 0.0439 (p 0.0001; PERMDISP p 0.031), Biolog-only R² 0.0256 (p 0.0001; PERMDISP p 0.119). Growth and no-growth compounds differ in location in fingerprint space, but the effect explains 2.6%–4.4% of the variation.

Citations: 29/29 verified against primary records (`out/citation_check.md`).

