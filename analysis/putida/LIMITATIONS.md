# Limitations — *P. putida* Phase P (spec 032 FR-034)

1. **The Fitness Browser cannot supply negatives.** 86 of 261 label rows (80 of 226 modelled structures) come
   from a source that records growth only. A no-molecule prior reaches AUROC 0.831 on the
   combined table. Every combined-table result must be read beside it; the Biolog-only subset (n = 172,
   prevalence 0.302) is the unconfounded test. Treating absent Fitness-Browser negatives as censored
   (PU learning) would change the estimand and was not attempted.
2. **Small n, wide intervals.** n = 226 / 172. AUROC CIs are ±0.04–0.08 (10th–90th
   percentile of the primary-split half-widths); the corrected resampled t-test inflates the fold-level SE
   by ≈2.7× at 5×5 (median `nb_se_inflation`). Differences of a few AUROC points are not resolvable.
3. **Stereochemistry.** 6 stereo groups carry conflicting labels after deduplication
   (13 before, of 40 multi-member groups; `out/dataset_facts.json`); the stereo-blind
   ceiling is AUROC 0.9978, well above the best **scored** pre-registered arm (0.838, D-MPNN + RDKit 2D; the nested AutoGluon arm is not counted and its value is not quoted — it scores 3 on reproducibility (ADR-040), and rubric §5 keeps a sub-4 deliverable's numbers out of manuscript-bound text), so the ceiling is not what limits these models. (The fixed kNN panel's maximum, 0.852 for `knn_ecfp6__chiral`, is higher still, but it is selected on the outer folds and is an upper envelope, not a model's performance). Whether those conflicts are real
   D/L discrimination or resolution errors is not established.
4. **Scaffold split is a ring/no-ring split.** 67% of compounds are acyclic and share the empty Bemis-Murcko
   scaffold; the scaffold split is not evidence of scaffold generalization. The Tanimoto-cluster split is
   the leakage stress test.
5. **Single organism.** Nothing here supports transfer to other organisms; no organism-held-out
   evaluation was run.
6. **Labels are taken as given.** The 48 h OD₅₉₅ binarisation threshold is not recoverable; the
   7 inter-file label conflicts (6 of them Biolog-negative vs
   Fitness-Browser-positive) are reported, not adjudicated; α- and β-hydroxybutyrate share one (α) SMILES.
7. **Reduced inner loops, recorded (ADR-024, ADR-025).** The D-MPNN's 20 trials were scored on one grouped
   80/20 inner split, not inner CV; AutoGluon ran on the primary split only and its internal bagging is not
   stereo-grouped; the AutoGluon and D-MPNN label-shuffle nulls used a proxy / a fixed configuration.
8. **Search-space boundary.** 180/200 D-MPNN folds selected a configuration at the
   pre-registered space's edge (hidden ≤ 600 cap or depth 6); a wider space might change the D-MPNN number.
9. **Pooled out-of-fold AUROC** depresses scores that are constant, or nearly constant, within a fold
   (Forman & Scholz 2010). On the random split the effect is small — the majority-class row scores
   0.4842–0.4915 rather than 0.50 — but on the Biolog-only subset, where the evidence-source
   prior is nearly constant, it is **large**: that prior scores 0.3157 [0.237, 0.398]
   on class_holdout and 0.316–0.424 across the non-random splits, i.e. up to
   0.18 AUROC below the 0.50 a constant score should give. Two consequences: the
   comparator is penalised, which errs *against* finding confounding and so does not inflate the
   confound claim; but every non-random-split number in this report carries the same pooling
   distortion, so the class-holdout and scaffold AUROCs should be read as within-split comparisons
   and not against 0.50. The unbiased companion is now published: `out/metrics_all_models.v2.csv`
   carries `auroc_fold_mean` (with `auroc_fold_mean_ci_low/high`, a percentile bootstrap over the
   25 scored folds) beside the pooled `auroc`, and `auroc_pooling_gap` is their
   difference. For this prior the per-fold mean is exactly 0.500 on every split —
   it is constant within a fold, so pooling alone produces the apparent anti-prediction. Paired
   differences have the same companion in `nb_mean_fold_diff` (`out/pairwise_tests.v2.csv`).
10. **Protonation reference.** Descriptors assume pH 7.0; the assay medium pH is unconfirmed. HOMO
    correlates only r = -0.62 between neutral and pH 7 species for charged compounds
    (`out/descriptors_neutral_ablation.csv`).
11. **Embeddings.** UMAP preserved local structure better than PCA (LCMC@10 0.59 for the pre-specified
    cell nn15_md0.1, at most 0.62 over the 15-cell sweep, vs 0.35 for PCA); PCA is shown in
    the main text by the pre-registered rule and is better on global structure. Neither embedding is
    evidence of separation; the separation tests were run in full fingerprint space.
12. **Calibration.** Platt scaling on the small inner validation fold shows no demonstrated benefit: its ECE point estimate is above the raw one in 4 of 4 primary-split cells, but no bootstrap interval was computed for ECE, so this is no detectable difference rather than a measured effect in either direction. Raw ensemble
    probabilities are reported because Platt has no demonstrated benefit, not because they are shown
    to be better calibrated.
13. **More data is not available for this panel.** PM1 + PM2A define 190 test wells; the Biolog-only table already covers 173 of them, so even a perfect mine of published KT2440 PM1/PM2A data adds at most 17 compounds (`out/pm_panel_scope.json`; an upper bound, since an unmatched well may be a naming variant). 9 of the 17 are polymers or mixtures with no single structure, so they are not modellable at all; 3 are cyclodextrins and 5 are other single compounds, which have defined structures and could be modelled. Enlarging n means a different panel or a different organism, not more literature.
14. **The within-class feature-permutation null does not reject on biolog-only.** Spec 029 FR-042's control was run with the fold-correct construction (ADR-030's specified fix, ADR-035): each fingerprint column is permuted within class among the rows being fitted on, at every inner split and outer fold, so held-out rows keep their own features. This is a modified version of Ojala & Garriga's test 2, not test 2 itself: the train/test mismatch it creates can lower the null, which biases it towards rejecting, so the combined rejection carries that caveat. combined: observed 0.8263 against a null mean of 0.7701 (SD 0.0195), p 0.010; biolog-only: observed 0.6924 against a null mean of 0.6961 (SD 0.0217), p 0.587. Where it does not reject (biolog-only), the similarity floor's AUROC is not distinguishable from what per-feature class-conditional frequencies alone give: on that table the kNN cannot be shown to use joint fingerprint structure, so its score there should not be read as evidence of structural similarity. The test is reduced: one repeat (fold_r0) with 200 shuffles, so p is discrete with a floor of 1/201; and it concerns the kNN similarity floor only, not the descriptor or D-MPNN models. The first implementation leaked labels and was withdrawn (ADR-030); no number from it is used anywhere.
15. **One required descriptor ablation is unmet (spec 030 FR-007).** The lowest-energy-conformer
    ablation (`ag_morfeus3d_minconf`) failed in all 50 cells with `KeyError` on the ensemble-SD columns
    (`runs/logs/13_ag_ablations.log`) and produced no metric. It was dropped rather than repaired
    (ADR-028), so what the Boltzmann ensemble buys over a single conformer is **unanswered**.
