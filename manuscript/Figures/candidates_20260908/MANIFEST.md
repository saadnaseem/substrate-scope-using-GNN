# Manuscript figure candidates — staged 2026-09-08

Every file here is a **copy**. Originals are untouched; the `source` column is the path of record.
Nothing here has been re-rendered or edited. Caveats are flagged so a figure is not shipped
with a claim it cannot support.

Paths are relative to the project root
(`<HOME>/.../My Drive/GNN`).

---

## F1 — Dataset and chemical space

| File | Source | Proposed caption | Caveat |
|---|---|---|---|
| `fig_chemical_space_pca_umap.png` | `pipeline/putida/tanimoto/results/figures/` | PCA and UMAP projection of the *P. putida* compound library (ECFP4, Jaccard metric), coloured by growth label. PC1+PC2 explain 21.8% of variance. | n = 236 (tanimoto cleaning), **not** the 260 used for the GNN. |
| `fig_chemical_space_by_class.png` | same | Same projection coloured by chemical class; confirms ECFP4 + Jaccard recovers chemical taxonomy. | as above |
| `fig_physicochemical_distribution.png` | same | MW / LogP distributions by growth label; neither property alone discriminates. | as above |
| `pca_2d.png` | `pipeline/putida/molecular descriptors/morfeus/putida/DR_10112025/reports/figures/pca/` | PCA of the 21 Morfeus 3D descriptors. Answers the descriptor-space question that ECFP PCA cannot. | Descriptor space, not fingerprint space — label the axes clearly to avoid confusion with the panel above. |
| `variance_spectrum.png` | same | Scree plot for the Morfeus descriptor PCA. | Supplementary-grade. |

**Recommended main-text figure:** `fig_chemical_space_pca_umap.png` + `fig_chemical_space_by_class.png` as a 2-panel Figure 1, with Table 1 (class distribution) alongside. Table 1 as written in the manuscript already matches this n = 236 dataset exactly.

---

## F2 — Chemical diversity (the leakage argument)

| File | Source | Proposed caption | Caveat |
|---|---|---|---|
| `fig_pairwise_tanimoto_hist.png` | `pipeline/putida/tanimoto/results/figures/` | Distribution of all 27,730 pairwise ECFP4 Tanimoto similarities. Mean 0.136, median 0.107; 3.2% of pairs > 0.4, 0.3% > 0.7. | None. This is the single most defensible figure in the set. |
| `fig_tanimoto_distribution.png` | same | Max-Tanimoto-to-training distribution split by prediction correctness. | Applies to the k-NN baseline only, not the GNN. |

**Why this matters:** this figure pre-empts the reviewer's leakage objection (C2) by showing the library is genuinely diverse rather than congeneric. Put it in the main text, not the SI.

---

## F3 — Model performance (headline)

| File | Source | Proposed caption | Caveat |
|---|---|---|---|
| `GNN_putida_performance_curves.png` | `pipeline/putida/biolog_data_V10_trained_on_all_data/performance_curves.png` | Chemprop D-MPNN + RDKit features on *P. putida*: AUPRC 0.871, AUROC 0.868 on a held-out test set (n = 52). | **Single random 80/20 split, no CI.** Matches manuscript Table 3 (0.87 / 0.86). Split type is exactly what reviewer finding C2 attacks. |
| `AutoML_morfeus_roc_pr_curves.png` | `pipeline/putida/automl/substrate_prediction_results/figures/roc_pr_curves.png` | AutoGluon on 21 Morfeus descriptors: AUROC 0.745, PR-AUC 0.734 (baseline prevalence 0.490). | This single fold reads 0.745, while the bootstrap mean is 0.770 and manuscript Table 2 says 0.76. **Pick one number and state which.** |
| `kNN_tanimoto_roc_curves.png` | `pipeline/putida/tanimoto/results/figures/fig_roc_curves.png` | Tanimoto k-NN baseline ROC, random vs scaffold split, 7 fingerprint/k configurations. | Scaffold split scores *higher* than random (0.845 vs 0.718) — an artefact, see caveat note below. |
| `kNN_tanimoto_pr_curves.png` | same | Matching PR curves. | as above |

**Feature-budget confound (reviewer C2):** the GNN sees ~200 RDKit descriptors and the AutoML comparator sees 21 Morfeus descriptors. Any "GNN substantially outperforms" claim built on F3 as it stands is confounded. Either state the asymmetry in the caption or wait for the feature-matched rerun.

**Scaffold-split artefact:** 154 of 236 compounds (65%) are acyclic and map to an empty Bemis-Murcko scaffold; all 154 were assigned to train, so the scaffold "test set" is exclusively ring-containing and accidentally easier. The scaffold number is **not** a valid leakage control as currently computed. Do not present it as one.

---

## F4 — Cross-organism transfer

| File | Source | Test n | AUPRC / AUROC |
|---|---|---|---|
| `putida_performance_curves.png` | `pipeline/putida/biolog_data_V10_trained_on_all_data/` | 52 | 0.871 / 0.868 |
| `ecoli_performance_curves.png` | `pipeline/biolog_data_V9_ecoli_09242025/` | 57 | 0.788 / 0.760 |
| `saccharomyces_performance_curves.png` | `pipeline/biolog_data_V9_saccromyces_09242025 copy/` | 73 | 0.605 / 0.753 |

Proposed caption: PR and ROC curves for the D-MPNN trained independently per organism. Assemble as a 3-column panel.

**Caveat:** *S. cerevisiae* AUPRC 0.605 against a prevalence of 0.37 is a modest lift, and *E. coli* AUROC 0.760 is well below *P. putida*. Reviewer finding C5 flags the "broadly applicable across phylogenetically diverse organisms" claim as contradicted by these very numbers. This figure is honest — the abstract wording is what needs to change.

---

## F5 — Uncertainty and calibration

| File | Source | Proposed caption | Caveat |
|---|---|---|---|
| `metrics_distributions.png` | `pipeline/putida/automl/substrate_prediction_results/figures/` | Bootstrap distributions with 95% CIs for 8 metrics (AutoML/Morfeus). AUROC 0.770 [0.705, 0.826]; MCC 0.397 [0.252, 0.515]. | **Bootstrap N = 10 only.** Ten resamples cannot support a 95% CI. Rerun at N ≥ 1000 before this goes in. |
| `calibration_plot.png` | same | Reliability diagram for the AutoML model. | Same N = 10 provenance. |
| `ecoli_calibration_curves.png` | `pipeline/biolog_data_V9_ecoli_09242025/calibration_curves.png` | D-MPNN calibration on *E. coli*. | No matching *P. putida* calibration curve exists yet — generate one for symmetry. |

This section directly answers reviewer finding C4 ("CIs computed but not shown"). It is the cheapest high-value addition to the paper — but only after the bootstrap N is fixed.

---

## F6 — Feature importance

| File | Source | Proposed caption | Caveat |
|---|---|---|---|
| `feature_importance.png` | `pipeline/putida/automl/substrate_prediction_results/figures/` | Permutation importance over Morfeus descriptors. Top: mass (0.051, p = 0.0004), LUMO (0.048, p = 0.0010), radius (0.041, p = 0.0003), dipole_y (0.036), HOMO (0.034). | Descriptors are the **actual** Morfeus columns (mass, radius, HOMO/LUMO, IP/EA, dipole, SASA, dispersion). The methods section claims Sterimol / buried volume / cone angle / Fukui, **which are not in `compound_features_morfeus.csv`.** Fix the methods text before publishing this figure. |

---

## F7 — Error analysis and applicability domain

| File | Source | Proposed caption | Caveat |
|---|---|---|---|
| `fig_applicability_domain.png` | `pipeline/putida/tanimoto/results/figures/` | Max Tanimoto to training vs predicted probability, coloured by correctness. 12 of 18 k-NN errors occur at max T > 0.5. | k-NN only. |
| `fig_confusion_matrix.png` | same | Confusion matrices for the best random- and scaffold-split k-NN models. | |
| `fig_umap_errors_random.png` / `fig_umap_errors_scaffold.png` | same | Where errors fall in chemical space under each split. | Scaffold-split panel inherits the artefact in F3. |
| `compound_analysis.png` | `pipeline/putida/automl/substrate_prediction_results/figures/` | Per-compound prediction consistency: 62.4% always correct, 17.1% variable, 20.5% always wrong. | Built on the N = 10 bootstrap. |

**Best scientific content in the paper.** The stereochemistry failures (D-Asp scored as growth because L-Asp grows at T = 0.55), positional isomers (*p*- vs *m*-hydroxyphenylacetic acid), and Glycerol predicted at P = 0.000 despite being a textbook substrate are exactly the "small structural difference flips catabolism" argument that motivates a graph model over a similarity baseline. `_tables/misclassified_compounds.csv` has all 18 with notes.

---

## Supplementary

| File | Use |
|---|---|
| `fig_k_sensitivity.png` | k-NN hyperparameter sensitivity (k = 1/3/5). |
| `fig_fp_comparison.png` | ECFP2/4/6 vs MACCS at k = 1. |
| `fig_metrics_heatmap.png` | All 14 k-NN evaluations × 8 metrics. Good SI table replacement. |
| `fig_uncertain_predictions.png` | Top-20 most uncertain compounds — the experimental-validation shortlist. |
| `correlation_matrix.png` | Morfeus descriptor collinearity. Justifies dimensionality reduction. |
| `umap_cosine_nn30_md0.1_labels.png`, `tsne_perp30_ee12_labels.png` | Representative slices of the ~90-figure DR parameter sweep in `DR_10112025/reports/figures/`. Pick these two; the rest are exploratory. |

---

## Tables

| File | Contents |
|---|---|
| `manuscript_table.csv` | 14 k-NN configs + random baselines, publication-formatted. **Bug: the `Random baseline` AUPRC rows read 0.203 / 0.182. Prevalence is ~0.48, so these should be ≈0.48 — as the report text itself states. Fix before use.** |
| `knn_all_results.csv` | Same, with all 18 metrics including TP/TN/FP/FN. |
| `misclassified_compounds.csv` | All 18 k-NN errors with nearest-neighbour label and notes. |
| `automl_metrics_summary.csv` | Bootstrap mean/std/median/CI for 18 metrics (N = 10 — see F5). |
| `automl_compound_analysis.csv` | Per-compound consistency for all 210 compounds. |
| `pca_variance.csv`, `pca_loadings_top5.csv` | Morfeus PCA variance and loadings. |
| `random_train/test.csv`, `scaffold_train/test.csv` | The committed split definitions. Deposit these. |

---

## Blocking data inconsistency

The dataset size is not consistent across the artefacts. Resolve before any figure is captioned.

| n | Where |
|---|---|
| 265 | manuscript prose |
| 260 | `Data/Data with SMILES/activity_putida.csv` and `pipeline/putida/biolog_data_V10_trained_on_all_data/activity.csv` (identical files) — and consistent with the GNN test n = 52 at 80/20 |
| 244 | `pipeline/putida/tanimoto/compound.csv` and `pipeline/putida/automl/output.csv` (rows with Morfeus descriptors) |
| 236 | tanimoto post-cleaning: 244 − 8 duplicate SMILES. **Manuscript Table 1 sums to 236.** |
| 220 | manuscript Tables 2 and 3, "Training data" |
| 210 | `automl_compound_analysis.csv` row count |

So Table 1 describes 236 compounds while Tables 2–3 claim 220 and the GNN actually trained on 260. **These three tables currently describe three different datasets.** This is the 265-vs-220 discrepancy the reviewer flagged, and it is the one thing that must be fixed before the figures mean anything.

Cross-organism counts are cleaner: *E. coli* `ecoli_activity.csv` = 285 rows (manuscript says 286); *S. cerevisiae* `sacc_activity.csv` = 382 rows (manuscript says 363 — check).
