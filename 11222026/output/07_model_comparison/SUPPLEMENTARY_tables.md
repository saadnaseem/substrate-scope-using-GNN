# Supplementary Information — model comparison

Supplementary Figure S1 and Supplementary Tables S1–S8 accompany Figure 2 and Table 2 of the main
text. Each table is provided as a CSV file in `si_tables/`. Every value was computed from the
saved out-of-fold predictions of the cross-validation runs, and nothing was edited by hand.

**Shared conventions**
- **Data.** 226 compounds (112 grow, 114 no growth; prevalence 0.496).
- **Splits.** Random split: stereoisomers kept in the same fold, 188 groups. Tanimoto-cluster split:
  ECFP4 clusters cut at Tanimoto distance 0.65, 56 groups.
- **Folds.** Each split was evaluated by 5 repeats × 5 outer folds (repeat seeds
  20261011–20261015), and the same folds were used for every model.
- **Model names.**
  - SVM (MORFEUS), Random forest (MORFEUS) and AutoML (MORFEUS) use 39 MORFEUS/xTB 3D descriptors.
  - Chemprop (graph) is a directed message-passing neural network on the molecular graph.
  - Chemprop + RDKit 2D adds 200 normalised RDKit 2D descriptors to the graph model.
- **Indices.** `repeat` and `fold` are 0-based.
- **AUROC and AUPRC.** These are areas under the ROC and precision–recall curves.

---

## Supplementary Figure S1. AUPRC of the five classifiers on the random and Tanimoto-cluster splits

As Figure 2a, with AUPRC in place of AUROC. N = 25 outer folds per box. Boxes show the 25th–75th
percentiles, the line the median and whiskers the minimum and maximum; dots are individual folds.
Gray, plain: random split. Blue, hatched: Tanimoto-cluster split. Dotted line: prevalence (0.496).
Per-fold values are in Table S3. File: `Figure_S1_model_comparison_auprc.pdf` / `.png`.

---

## Table S1. Cross-validation folds: size, prevalence and similarity to the training set
**File:** `Table_S1_folds_and_similarity.csv` · 50 rows (2 splits × 5 repeats × 5 folds)

**What it shows.** How hard each test fold is. For every test compound we found its most similar
training compound (ECFP4 count fingerprints, radius 2, 2,048 bits, chirality ignored; MinMax
similarity). The table summarises those nearest-neighbour similarities per fold. Lower values mean
the test compounds are less like anything in training.

**Result in brief.** Mean nearest-neighbour similarity is 0.59 on the random split and 0.44 on the
Tanimoto-cluster split. On average, 25% of a random-split test fold has a training neighbour with
similarity ≥ 0.7; on the Tanimoto-cluster split, no test compound does. No test compound in either
split has a near-identical (≥ 0.999) neighbour in training.

| Column | Meaning |
|---|---|
| split_type | Random split or Tanimoto-cluster split |
| repeat, fold | Repeat (0–4) and outer fold (0–4) |
| n_train, n_test | Number of training and test compounds in this fold |
| test_prevalence | Fraction of test compounds that grow |
| nn_sim_mean / nn_sim_median / nn_sim_max | Mean, median and maximum nearest-training-neighbour similarity over the test compounds |
| frac_nn_ge_07 | Fraction of test compounds whose nearest training neighbour has similarity ≥ 0.7 |
| frac_nn_ge_0999 | Fraction with a near-identical neighbour (similarity ≥ 0.999) |

---

## Table S2. Pooled cross-validated performance, all metrics
**File:** `Table_S2_pooled_metrics.csv` · 12 rows (5 models + majority-class baseline × 2 splits)

**What it shows.** The complete version of Table 2. For each repeat, the out-of-fold predictions of
all 226 compounds were pooled and each metric computed once. The value reported is the mean over
the five repeats. Confidence intervals come from 2,000 stratified bootstrap resamples of compounds
(seed 20261011). Threshold-based metrics use a 0.5 probability threshold.

| Column | Meaning |
|---|---|
| model, split_type | Model and split |
| n, n_pos, prevalence | Compounds scored, growth-positive compounds, and their fraction |
| n_repeats | Number of repeats averaged (5) |
| threshold | Probability threshold for the threshold-based metrics (0.5) |
| auroc, auprc, mcc, f1, precision, recall, balanced_accuracy | Metric value (mean over repeats). MCC = Matthews correlation coefficient |
| *metric*_repeat_sd | Standard deviation of the metric over the five repeats |
| *metric*_ci_low, *metric*_ci_high | 95% bootstrap confidence interval |

The majority-class baseline predicts each test fold's training-fold majority label. Its pooled
AUROC is below 0.5 (0.435 on the Tanimoto-cluster split) because training-fold and test-fold
prevalence are anti-correlated, not because of any signal; within each fold it scores 0.5.

---

## Table S3. AUROC and AUPRC on every outer test fold
**File:** `Table_S3_per_fold_metrics.csv` · 250 rows (5 models × 2 splits × 25 folds)

**What it shows.** The values plotted in Figure 2a (AUROC) and Figure S1 (AUPRC): one row per model,
split and outer test fold. These per-fold values are also the inputs to the pairwise tests in
Table S4.

| Column | Meaning |
|---|---|
| model, split_type, repeat, fold | Model, split and outer fold |
| n_test | Number of compounds in the test fold |
| test_prevalence | Fraction of test compounds that grow |
| auroc, auprc | AUROC and AUPRC on that test fold |

---

## Table S4. Pairwise comparisons between models
**File:** `Table_S4_pairwise_tests.csv` · 20 rows (10 model pairs × 2 splits)

**What it shows.** For every pair of models on the same split: the difference in per-fold AUROC
(model A − model B), averaged over the 25 paired folds, and whether it is statistically significant.
- **Primary test.** The Nadeau–Bengio corrected resampled t-test. It inflates the variance by
  (1/25 + n_test/n_train) because the training sets of repeated cross-validation folds overlap; 24
  degrees of freedom.
- **Secondary test.** The Wilcoxon signed-rank test. It ignores that overlap and is therefore less
  conservative.
- **Holm correction.** Applied in two families: within each split (10 pairs) and across both splits
  (20 pairs).

| Column | Meaning |
|---|---|
| split_type | Split on which the two models are compared |
| model_a, model_b | The two models; differences are A − B |
| n_folds | Paired folds (25) |
| mean_diff | Mean per-fold AUROC difference (A − B) |
| ci_low, ci_high | 95% confidence interval of the mean difference (corrected t) |
| p_corrected_t | Two-sided p, Nadeau–Bengio corrected t-test |
| p_wilcoxon | Two-sided p, Wilcoxon signed-rank test |
| folds_a_higher | Number of folds in which model A scored higher |
| p_corrected_t_holm_split, p_wilcoxon_holm_split | Holm-adjusted within the split (10 tests) |
| p_corrected_t_holm_grid, p_wilcoxon_holm_grid | Holm-adjusted across both splits (20 tests) |

---

## Table S5. Performance of each model in the AutoML portfolio
**File:** `Table_S5_automl_portfolio.csv` · 42 rows (21 models × 2 splits)

**What it shows.** AutoGluon trained 20 model configurations plus a weighted ensemble in every
outer fold. Each of these 21 models was also scored on the outer test fold, which AutoGluon never
saw. The table summarises those scores over the 25 folds, together with how AutoGluon itself used
each model. This is the numerical basis of Figure 2b and 2c. Model names follow AutoGluon's
conventions:
- LightGBM / LightGBMXT (extra-trees mode) / LightGBMLarge / LightGBMSmall
- CatBoost / CatBoostD4 / CatBoostD8 (tree depth 4 / 8)
- XGBoost / XGBoostD3 / XGBoostD10
- RandomForest / ExtraTrees with Gini or entropy (Entr) criteria; "50" = max_features 0.5
- KNeighbors uniform (Unif) or distance-weighted (Dist)
- LinearModel L1 / L2 (regularised logistic regression)
- Weighted ensemble

| Column | Meaning |
|---|---|
| model, split_type | Portfolio model and split |
| median, q25, q75, min, max | Median, quartiles and range of outer-fold AUROC over the 25 folds |
| n_folds | Folds scored (25) |
| mean_weight | Mean weight in the weighted ensemble across the 25 folds (0 when left out) |
| share_of_folds_in_ensemble | Fraction of folds in which the model received non-zero weight |
| times_selected_best | Folds in which AutoGluon's internal validation chose this model as its final model |

---

## Table S6. AutoML ensemble weights in every outer fold
**File:** `Table_S6_automl_ensemble_weights.csv` · 174 rows (one per model with non-zero weight per fold)

**What it shows.** The composition of AutoGluon's greedy weighted ensemble in each of the 50 outer
folds (2 splits × 25). Weights sum to 1 within a fold, and models absent from a fold had weight 0.
Figure 2c plots the mean ± s.e.m. of these weights.

| Column | Meaning |
|---|---|
| split_type, repeat, fold | Split and outer fold |
| model | Portfolio model included in the ensemble |
| weight | Its weight in that fold's ensemble |

---

## Table S7. Permuted-label control
**File:** `Table_S7_permuted_label_control.csv` · 7 rows

**What it shows.** Whether each model's performance exceeds what it achieves when the link between
molecules and labels is broken.
- **What was shuffled.** For SVM, random forest and AutoML, the training labels of each outer fold
  were shuffled 20 times. The full pipeline, including hyperparameter search, was re-run on the
  shuffled labels, and predictions were scored against the true test labels.
- **Statistic.** Mean outer-fold AUROC over the five folds of the first repeat, for both the real
  (observed) and the shuffled runs.
- **p-value.** p = (1 + number of shuffles ≥ observed) / (number of shuffles + 1). With 20 shuffles
  the smallest attainable p is 1/21 = 0.048.
- **Chemprop + RDKit.** The row reports an earlier 50-shuffle control on the random split, in which
  hyperparameters were fixed per fold rather than re-searched.
- **Not covered.** No control was run for Chemprop (graph), or for either Chemprop model on the
  Tanimoto-cluster split.

**Result in brief.** Every SVM, random-forest and AutoML observed value exceeds all 20 of its
shuffles on both splits. The null means are 0.47–0.50.

| Column | Meaning |
|---|---|
| model, split_type | Model and split |
| statistic | The statistic compared |
| observed | Statistic for the real labels |
| n_shuffles | Number of label shuffles |
| null_mean, null_sd, null_q95, null_max | Mean, standard deviation, 95th percentile and maximum of the statistic over the shuffles (null_max not available for the earlier Chemprop control) |
| p | Permutation p-value |
| tuning_inside_shuffle | True if the hyperparameter search was repeated for each shuffle |
| source | Where the control was run |

---

## Table S8. Hyperparameters selected in every outer fold
**File:** `Table_S8_selected_hyperparameters.csv` · 250 rows (5 models × 2 splits × 25 folds)

**What it shows.** The configuration each model's inner tuning selected in each outer training
fold, and the inner-validation AUROC it was selected on. The search used only the outer training
fold.
- **SVM:** C and γ of the RBF kernel (scikit-learn names `svc__C`, `svc__gamma`).
- **Random forest:** number of trees, max_features, minimum leaf size, maximum depth and class
  weighting.
- **Chemprop:** message-passing depth, number of feed-forward layers, dropout and hidden size.
- **AutoML:** the model AutoGluon chose by internal validation (the weighted ensemble in every
  fold).

Inner-validation scores are optimistic relative to outer-fold performance, and are not comparable
across model families. SVM and random forest use 5-fold inner CV grouped by stereoisomer. Chemprop
uses one grouped 80/20 inner split. AutoGluon uses ungrouped internal bagging.

| Column | Meaning |
|---|---|
| model, split_type, repeat, fold | Model, split and outer fold |
| selected | Selected configuration (JSON) |
| inner_auroc | Inner-validation AUROC of the selected configuration (AutoGluon: its internal bagged validation score) |

---

# Cross-organism evaluation (*S. cerevisiae* and *E. coli* Nissle 1917)

Supplementary Figures S2–S3 and Tables S9–S11 accompany Table 3. The files are in
`output/10_cross_organism/` (figures) and `output/10_cross_organism/si_tables/` (tables). Datasets:
`S_cerevisiae_merged` and `E_coli_merged` (all plates), `S_cerevisiae_carbon` and `E_coli_carbon`
(carbon plates only). Folds, models and metrics follow the conventions above; each dataset has its
own folds, shared by every model. The descriptor models score 266 of the 271 `S_cerevisiae_merged`
structures, because five failed MORFEUS/xTB descriptor calculation
(`output/tables/cross_organism_descriptor_failures.csv`).

## Supplementary Figure S2. Per-fold AUROC for *S. cerevisiae* and *E. coli* Nissle 1917
Four panels: (a, b) *S. cerevisiae*, all plates and carbon plates only; (c, d) *E. coli*, likewise.
Each panel shows the five models and, right of the divider, the plate prior. Gray, plain: random
split. Blue, hatched: Tanimoto-cluster split. N = 25 outer folds per box. Dotted line: AUROC = 0.5.
File: `Figure_S2_cross_organism_auroc.pdf` / `.png`.

## Supplementary Figure S3. Per-fold AUPRC for *S. cerevisiae* and *E. coli* Nissle 1917
As Figure S2, with AUPRC in place of AUROC. Dotted line: the dataset's growth prevalence. File:
`Figure_S3_cross_organism_auprc.pdf` / `.png`.

**V2 versions (models only).** `Figure_S2_cross_organism_auroc_v2` and `Figure_S3_cross_organism_auprc_v2`
(`.pdf` / `.png`) show the same five models without the plate prior; the baselines remain in Table 3
and Table S10. Use either version in the paper, not both.

---

## Table S9. Cross-organism datasets and splits
**File:** `Table_S9_cross_organism_datasets.csv` · 8 rows (4 datasets × 2 splits)

**What it shows.** The size and composition of each dataset, and how similar each test fold is to
its training set.

| Column | Meaning |
|---|---|
| dataset, organism, view, split | Dataset, organism, label set (merged or carbon) and split |
| n, positives, prevalence | Structures, growth-positive structures, and their fraction |
| conflicts_dropped | Structures removed because their growth calls contradicted each other |
| n_groups | Groups used by StratifiedGroupKFold (stereoisomer groups or Tanimoto clusters) |
| single_label_test_folds | Test folds containing only one class (0 everywhere) |
| nn_tanimoto_mean | Mean ECFP4 Tanimoto similarity of each test compound to its nearest training compound |
| frac_nn_ge_07, frac_nn_eq_1 | Fraction of test compounds whose nearest training neighbour has similarity ≥ 0.7, or = 1 |
| categories | Number of structures per nutrient category (JSON) |

---

## Table S10. Pooled cross-validated performance, all metrics
**File:** `Table_S10_cross_organism_pooled.csv` · 56 rows (5 models + plate prior + majority class ×
4 datasets × 2 splits)

**What it shows.** The complete version of Table 3, with the same columns as Table S2. Values are
the mean over five repeats of the pooled out-of-fold metric, with 95% stratified-bootstrap CIs.
Threshold-based metrics use a 0.5 probability threshold.
- **Plate prior.** Each test compound receives the training-fold prevalence of its nutrient category
  (merged sets) or plate (carbon sets).
- **Majority class.** Each test compound receives the training-fold prevalence.

Both baselines can fall below 0.5 because training-fold and test-fold prevalence are anti-correlated.

---

## Table S11. AUROC and AUPRC on every outer test fold
**File:** `Table_S11_cross_organism_per_fold.csv` · 1,400 rows (7 entries × 4 datasets × 2 splits ×
25 folds)

**What it shows.** The values plotted in Figures S2 and S3. For *S. cerevisiae* carbon plates only,
a test fold holds about four growth-positive compounds, so per-fold values vary widely.

| Column | Meaning |
|---|---|
| model, dataset, split_type, repeat, fold | Model, dataset, split and outer fold |
| n_test | Number of compounds in the test fold |
| test_prevalence | Fraction of test compounds that grow |
| auroc, auprc | AUROC and AUPRC on that test fold |
