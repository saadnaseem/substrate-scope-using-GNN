# Model comparison — internal analysis record (spec 002, T-009…T-011)

> **Not the manuscript text.** This is the full analysis record, which still includes the
> evidence-source baseline. Since ADR-010 the paper-facing text, figure and table leave it out:
> see `manuscript_text_model_comparison.md`, `Figure_2_model_comparison_auroc.*` and
> `Table_2_model_performance.csv` and `si_tables/`. The caption in §5 below is superseded by the one in the
> manuscript text.

All numbers come from `pooled.csv`, `paired.csv`, `automl_leaderboard.csv` and `per_fold.csv` in
this folder. n = 226 compounds (112 grow, prevalence 0.496); 5 repeats × 5 outer folds = 25 test
folds per model and split (fold seeds 20261011–20261015); identical folds for every model
(`input/folds.csv`). Pooled AUROC = repeat mean of out-of-fold AUROC with a stratified-bootstrap 95%
CI (2,000 resamples, seed 20261011).

## 1. Headline table (pooled AUROC, 95% CI)

| Model | Random split | Tanimoto-cluster split | Change |
|---|---|---|---|
| No-molecule prior (evidence source only) | 0.831 (0.779–0.880) | 0.829 (0.770–0.881) | −0.003 |
| SVM · MORFEUS | 0.759 (0.706–0.807) | 0.690 (0.628–0.746) | −0.069 |
| RF · MORFEUS | 0.811 (0.760–0.860) | 0.713 (0.651–0.770) | −0.098 |
| AutoML · MORFEUS | 0.805 (0.753–0.854) | 0.706 (0.641–0.766) | −0.100 |
| Chemprop (graph only) | 0.825 (0.776–0.870) | 0.834 (0.784–0.880) | +0.009 |
| Chemprop + RDKit | 0.838 (0.788–0.881) | 0.838 (0.787–0.881) | 0.000 |
| Majority class | 0.492 | 0.435 | — |

The majority-class AUROC below 0.5 is an artefact of pooling, not signal. Its score is constant
within a fold and equals the training-fold prevalence, which is anti-correlated with the test-fold
prevalence. So, pooled across folds, higher scores land on folds with fewer positives.

Leakage per split (`output/tables/split_summary.csv`): a test compound's nearest training neighbour
(ECFP4 MinMax) has a mean similarity of 0.59 on the random split and 0.44 on the grouped split. The
share of test compounds with a neighbour ≥ 0.7 is 25% on the random split and 0% on the grouped
split; with a neighbour ≥ 0.999, 0% on both.

## 2. Tests

Primary test: the Nadeau–Bengio corrected resampled t on the 25 per-fold AUROC differences.
Secondary: Wilcoxon signed-rank, which ignores that CV training sets overlap and is therefore
anti-conservative. Holm correction in two families for model-vs-model comparisons: within a split
(10 pairs) and across the grid (20 pairs). Model-vs-prior comparisons are a third family (10 tests).

## 3. What the comparison shows

1. **Random split: no difference survives the primary test.** The smallest Holm-adjusted p
   (within split) is 0.15. Wilcoxon does separate them: SVM is below every other model, and
   Chemprop + RDKit is above RF (Δ = 0.035, Holm-grid p = 0.048), AutoML (0.042, p = 0.005) and
   graph-only Chemprop (0.013, p = 0.048). We treat these as suggestive only, because Wilcoxon does
   not correct for overlapping training sets.
2. **Tanimoto-cluster split: the MORFEUS models drop 0.07–0.10 AUROC; Chemprop does not.**
   Per-fold differences against Chemprop + RDKit: SVM −0.138, RF −0.133, AutoML −0.126 (Holm within
   split p = 0.042, 0.039, 0.014). Chemprop graph-only vs AutoML: −0.112 (p = 0.041); vs SVM and RF
   about −0.12 (p = 0.098). **Over the 20-pair grid, only Chemprop + RDKit > AutoML survives
   (p = 0.028)**; the next are RF (0.083) and Chemprop graph vs AutoML (0.092).
3. **RDKit features on top of the graph: no clear gain.** Chemprop vs Chemprop + RDKit: Δ = 0.013
   on the random split (corrected t p = 0.34; Wilcoxon Holm-grid p = 0.048) and 0.014 on the grouped
   split (p = 0.54).
4. **Against the no-molecule prior, the two ways of scoring disagree for Chemprop, and the MORFEUS
   models are clearly below the prior on the grouped split.**
   - *Pooled AUROC* (the table): Chemprop + RDKit (0.838 / 0.838) and graph-only Chemprop on the
     grouped split (0.834) are slightly **above** the prior (0.831 / 0.829); their CIs overlap it
     (`auroc_within_prior_ci` = True in `pooled.csv`).
   - *Per fold* (the boxes, and the paired tests): the prior is ahead of every model. Its per-fold
     mean AUROC is 0.857 / 0.859 against 0.849 / 0.835 for Chemprop + RDKit. Paired differences for
     Chemprop are −0.008 to −0.037 and not significant (corrected t p ≥ 0.36).
   - Why they disagree: within a fold the prior takes only three values, so pooling folds costs it
     more (0.026 random, 0.030 grouped) than it costs Chemprop + RDKit (0.011 random; on the grouped
     split its pooled value is 0.003 higher than its per-fold mean). Neither view separates Chemprop from the
     prior.
   - On the grouped split, the pooled CIs of SVM, RF and AutoML lie below the prior's (upper ends
     0.746, 0.770, 0.766 vs the prior's lower end 0.770; RF's interval ends just below it). Their
     per-fold differences from the prior are −0.15 to −0.16 (corrected t unadjusted p = 0.010,
     0.031, 0.017; Holm over the 10 model-vs-prior tests p = 0.10–0.21; Wilcoxon Holm p ≤ 0.0001).
   - On MCC and AUPRC, the prior leads every model on both splits: MCC 0.747 vs at most 0.539;
     AUPRC 0.877 / 0.877 vs at most 0.826.
   - **So on the combined set, no model is distinguishable from what the evidence source alone
     predicts.** This combined-set comparison cannot say whether any model has chemistry signal
     *beyond* the source (a within-source readout was not done, ADR-007, ADR-009).
5. **AutoML vs a tuned random forest: no detectable gain.** Δ = −0.007 on the grouped split and
   +0.007 on the random split (RF − AutoML); corrected t p ≥ 0.66 on both. On the grouped split the
   95% CI of RF − AutoML is −0.052 to 0.038. An AutoML gain of up to 0.052, or an RF gain of up to
   0.038, cannot be excluded.

## 4. Inside the AutoML (panels b, c)

- AutoGluon picked the weighted ensemble as its best model in **25 / 25 folds on both splits**,
  based on its internal (bagged) validation score. On the outer test folds it ranked **12th of 21**
  by median AUROC on the random split (0.815, tied with LightGBM, so 11th–12th) and **15th of 21**
  on the grouped split (0.676). Its
  median rank within a fold was 11th on both splits. Against the best single model of each fold,
  picked *on that same test fold*, it matched or did better in 1 / 25 random-split folds and
  0 / 25 grouped folds. That comparison uses an oracle, so it is biased against the ensemble. The
  fair, pre-specified comparison is AutoML vs the standalone tuned RF (§3.5): no detectable
  difference.
- The best single models on the outer folds were ExtraTrees (entropy) (median 0.834 random, 0.736
  grouped) and the CatBoost variants (about 0.73 grouped). The ensemble gave ExtraTrees and the
  random forests almost no weight (mean ≤ 0.004). Most weight went to LightGBM-XT, LightGBM-Large,
  XGBoost and CatBoost.
- **Distance-weighted k-NN was in the ensemble in 80% of grouped folds (mean weight 0.09) although
  it was one of the two weakest single models there (median 0.56; uniform k-NN 0.53).** A likely
  cause: AutoGluon's internal bagging is not grouped (upstream design: passing groups would give
  about 180 bag folds). Stereoisomers and close analogues can then sit on both sides of an internal
  split, and the internal score rewards models that copy neighbours. This is a hypothesis. A
  refit with grouped internal bagging would test it (not done).

## 4a. Permuted-label control (FR-019; `perm_null.csv`)

For each shuffle the training labels were permuted and the whole pipeline, tuning included, was
re-run on the 5 folds of repeat 0, then scored against the true test labels. Statistic: mean
outer-fold AUROC over those 5 folds. With 20 shuffles the smallest possible p is 1/21 = 0.048.

| Model | Split | Observed | Null mean (95th pct) | p |
|---|---|---|---|---|
| SVM · MORFEUS | random | 0.751 | 0.474 (0.588) | 0.048 (floor) |
| SVM · MORFEUS | grouped | 0.690 | 0.489 (0.578) | 0.048 (floor) |
| RF · MORFEUS | random | 0.797 | 0.489 (0.582) | 0.048 (floor) |
| RF · MORFEUS | grouped | 0.683 | 0.498 (0.596) | 0.048 (floor) |
| AutoML · MORFEUS | random | 0.778 | 0.487 (0.560) | 0.048 (floor) |
| AutoML · MORFEUS | grouped | 0.684 | 0.492 (0.584) | 0.048 (floor) |
| Chemprop + RDKit | random | 0.839 | 0.492 (0.579), 50 shuffles, upstream | 0.020 |

Every observed value (SVM, RF and AutoML, both splits) is above all of its null shuffles, so the models carry label signal; the
p-values are capped by the number of shuffles, not by the effect. This control says nothing
about *which* signal: the source confound (§3.4) would pass it too. Chemprop graph-only, and
Chemprop on the grouped split, have no null (stated reduction, FR-019). The upstream Chemprop null
fixed the hyperparameters per fold rather than re-searching them in each shuffle.

## 5. Figure caption (draft)

**Figure X. Performance of five classifiers for *P. putida* growth on 226 carbon sources
(112 grow), under random and structure-grouped cross-validation.** (a) AUROC on each outer test
fold for the random split (gray, plain; stereoisomers kept together, 188 groups) and the
Tanimoto-cluster split (blue, hatched; ECFP4 clusters cut at Tanimoto distance 0.65, 56 groups). N = 25 folds per box: 5
repeats × 5 folds, the same folds for every model (fold seeds 20261011–20261015).
- SVM, random forest (RF) and AutoML (AutoGluon; 20-model portfolio plus a weighted ensemble) use
  39 MORFEUS/xTB 3D descriptors.
- Chemprop is a directed message-passing neural network on the molecular graph, alone or with 200
  RDKit 2D descriptors.
- The shaded "No-molecule prior" predicts growth from the evidence source alone and marks the
  confound in the combined label set.

Hyperparameters were tuned inside each outer training fold, with about 20 configurations per model.
SVM and RF used 5-fold inner CV grouped by stereoisomer and were refit on the full outer training
fold (about 180 compounds). AutoML's internal 10-fold bagging was not grouped. Chemprop used 20 TPE trials on one 80/20 inner split (about 146 / 33 compounds); its
final 5-model ensemble trained on the 80% part. Boxes show the 25th–75th percentiles, the line the
median and whiskers the minimum and maximum; dots are individual folds. Dotted line, AUROC = 0.5.
(b) Outer-fold AUROC (N = 25 per box) of each model in the AutoML portfolio and of its weighted
ensemble (bold), for both splits (gray plain, blue hatched), sorted by median on the
Tanimoto-cluster split; boxes and whiskers as in (a). Ensemble weights are not drawn: they are a
tuning detail rather than a result, and are tabulated as a mean per model in Table S5 and per
fold in Table S6.

SI: `Figure_S1_model_comparison_auprc.{png,pdf}`, the same as (a) for AUPRC (dotted line = prevalence).

## 6. Limitations specific to this comparison

- One organism, 226 compounds. Folds share training data, so per-fold AUROCs are not independent;
  the corrected t-test accounts for that only approximately.
- **Unequal tuning and training data across families** (see caption). Chemprop's final models see
  about 20% fewer compounds than SVM/RF/AutoML, and are tuned on a single 33-compound inner split.
  The selected Chemprop configuration sat on an edge of its search space in 23 / 25 new cells and in
  96% / 96% / 76% of the reused graph-random / RDKit-grouped / RDKit-random cells (upstream
  `dmpnn_hyperparams_per_fold.csv`). Most of these edges are `ffn_num_layers`, whose range has only
  three values. Wider Chemprop search spaces were not tried.
- Inner validation is not equally strict across models. SVM, RF and Chemprop tune on inner folds
  grouped by stereo group, not by Tanimoto cluster (spec 002 D-2), so tuning for the grouped split
  runs on easier inner folds than the outer test. AutoGluon's internal bagging is not grouped at
  all (§4), so its internal model selection and ensemble weights can be inflated by stereoisomers
  and close analogues sitting on both sides of an internal split.
- Permuted-label control: 20 shuffles for the MORFEUS arms (p floor 0.048); none for Chemprop
  graph-only or for Chemprop on the grouped split (§4a).
- Pooled AUROC (table) and per-fold AUROC (boxes) differ by design. For example, Chemprop
  graph-only on the grouped split has a pooled AUROC of 0.834 and a per-fold median of 0.813.
- **Reused Chemprop cells.** Chemprop + RDKit (both splits) and Chemprop graph-only on the random
  split come from upstream spec 031. Every reused prediction sits in its `input/folds.csv` fold
  (checked per row), and all 75 reused cell records carry the protocol this run used: 20 trials,
  5-member ensemble, 30 epochs, the seed rules `1000·r + 10·k + 500` and `31031 + 100·r + k`. The
  upstream cells do not record a harness hash. The harness file is unmodified since upstream commit
  13a088b, and its current hash is in `manifest_08`.
