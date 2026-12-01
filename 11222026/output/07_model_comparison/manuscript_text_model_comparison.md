# Model comparison — manuscript text (Methods, Results and Discussion, captions)

> Numbering: Figure 2 (AUROC; `Figure_2_model_comparison_auroc.pdf`), Figure S1 (AUPRC;
> `Figure_S1_model_comparison_auprc.pdf`), Table 1 (chemical-class composition, from the
> chemical-space section), Table 2 (`Table_2_model_performance.csv`), Tables S1–S8 (`si_tables/`;
> described in `SUPPLEMENTARY_tables.md`). Every number comes from those files. Spec 002; ADR-008, ADR-010; TRACE T-009…T-012.
> Citations are author–year in the text; full references with links are listed at the end. Every DOI
> was checked against Crossref and resolves at doi.org (2026-11-29). Holm (1979) has no working DOI
> (JSTOR link given). Import into Sciwheel by DOI.

---

## Materials and Methods

### Dataset and endpoint
Growth of *Pseudomonas putida* KT2440 on 226 carbon sources was treated as a binary endpoint:
112 compounds supported growth and 114 did not (prevalence 0.496); their chemical classes are
summarised in Table 1. Labels came from Biolog
phenotype microarrays and RB-TnSeq fitness experiments (Bochner et al., 2001; Wetmore et al., 2015; Price et al., 2018; Thompson et al., 2019). Each
compound appears once, keyed by InChIKey; stereoisomers are kept as separate compounds.

### Molecular representations
*MORFEUS 3D descriptors.* For each compound, the dominant microstate at pH 7.0 was assigned with
Dimorphite-DL 2.1.0 after keeping the largest organic fragment (Ropp et al., 2019).
- Conformers: up to 200 (300 for molecules with ≥ 5 rotatable bonds) were embedded with RDKit
  ETKDGv3, pruned at 0.5 Å RMSD, and optimised with MMFF94 (distance-dependent dielectric, ε = 4)
  (Riniker & Landrum, 2015; Wang et al., 2020; Halgren, 1996).
- xTB: the lowest-energy, mutually distinct conformers within 10 kcal mol⁻¹ (at most 50) were
  re-optimised with GFN2-xTB 6.7.1 in ALPB water at the species' formal charge (Bannwarth et al., 2019; Ehlert et al., 2021). Conformers whose bond topology changed were discarded, and near-duplicates were merged.
- Descriptors: MORFEUS 0.8.0 computed 18 descriptors per conformer (MORFEUS, https://github.com/digital-chemistry-laboratory/morfeus; dispersion descriptors, Pollice & Chen, 2019; buried volume, Falivene et al., 2019). Steric: solvent-
  accessible surface area and volume, dispersion area, volume and P_int / P_max / P_min, and buried
  volume fraction. Electronic (xTB): HOMO, LUMO, gap, ionisation potential, electron affinity,
  global electrophilicity, nucleophilicity, electrofugality, nucleofugality and dipole magnitude.
- Each descriptor was Boltzmann-weighted (298.15 K) over the conformer ensemble.
- The model input was 39 features: the 18 weighted descriptors, the 18 conformer standard
  deviations of the same descriptors, and three charge-state features (net charge, number of
  charged atoms, zwitterion flag).

*Molecular graphs and RDKit 2D descriptors.* Chemprop builds its graph from the canonical SMILES.
Where used, 200 normalised RDKit 2D descriptors (Chemprop's `rdkit_2d_normalized` generator) were
added to the learned representation (Heid et al., 2024; descriptastorus, https://github.com/bp-kelley/descriptastorus).

### Cross-validation splits
Each model was evaluated by 5 × 5 repeated cross-validation (StratifiedGroupKFold; repeat seeds
20261011–20261015). The same folds were used for every model. Two grouping schemes were compared:
- **Random split:** stereoisomers (same structure ignoring stereochemistry) are kept in the same
  fold; 188 groups.
- **Tanimoto-cluster split:** compounds were clustered by average linkage on the Tanimoto distance
  of ECFP4 fingerprints (radius 2, 2,048 bits, chirality ignored), cut at a distance of 0.65 to give
  56 clusters. Each cluster is kept within one fold, so test compounds come from chemotypes absent
  from training (Sheridan, 2013; Wu et al., 2018).

For each test compound we computed the similarity to its nearest training neighbour (ECFP4 count
vectors, MinMax similarity). The mean was 0.59 on the random split and 0.44 on the
Tanimoto-cluster split. On the random split 25% of test compounds had a training neighbour with
similarity ≥ 0.7; on the cluster split none did. Fold sizes, prevalence and similarities are
listed per fold in Table S1.

### Models
All hyperparameters were selected inside each outer training fold; test folds were never used for
tuning or model selection. Each model was given a budget of about 20 configurations.
- **Support vector machine (SVM).** RBF kernel, after median imputation and standardisation
  (scikit-learn 1.9.1; Pedregosa et al., 2011). C (10⁻²–10³) and γ (10⁻⁴–1) were tuned by a 20-draw log-uniform random
  search scored by AUROC, using 5-fold inner CV grouped by stereoisomer. Probabilities were
  obtained by Platt scaling on the same inner folds.
- **Random forest (RF).** 20-draw random search over the number of trees (300, 500, 1,000),
  max_features (√p, 0.3, 0.5, 0.8, 1.0), minimum leaf size (1–10), maximum depth (5, 10, 20,
  unlimited) and class weighting, with the same inner CV.
- **AutoML.** AutoGluon-Tabular 1.6.4 with a fixed portfolio of 20 configurations: LightGBM ×4,
  CatBoost ×3, XGBoost ×3, random forest ×3, extremely randomised trees ×3, k-nearest neighbours ×2
  and L1/L2 logistic regression (Erickson et al., 2020).
  - Each configuration was bagged with 10 folds × 3 repeats, without stacking. A greedy weighted
    ensemble was then fitted on the bagged out-of-fold predictions.
  - AutoGluon's internal bagging folds were not grouped.
  - The model AutoGluon selected by its internal validation score (in every fold, the weighted
    ensemble) gave the AutoML prediction.
  - Model seeds were set explicitly per outer fold; refitting a fold from scratch reproduced its
    predictions exactly.
- **Chemprop.** A directed message-passing neural network (Chemprop 1.7.1) on the graph alone, or
  with the 200 RDKit 2D descriptors (Yang et al., 2019; Heid et al., 2024). In each outer training fold, one
  stratified 80/20 split grouped by stereoisomer served as inner training and validation sets.
  - 20 tree-structured Parzen estimator trials (the first 10 random) (Bergstra et al., 2011, 2013) searched
    depth (2–6), feed-forward layers (1–3), dropout (0–0.4) and hidden size (300–600). Each trial
    trained for 30 epochs and was scored by inner-validation AUROC.
  - The best configuration was retrained as a 5-model ensemble, with the inner validation set used
    for checkpoint selection.
  - PyTorch seeds were fixed per trial and per ensemble member. Training ran on CPU.

The hyperparameters selected in every outer fold, for every model, are listed in Table S8.

### Evaluation and statistics
For each model and split we computed AUROC on each of the 25 outer test folds (shown in the
figures). We also computed a pooled AUROC: the mean over the five repeats of the out-of-fold AUROC
across all 226 compounds, with a 95% confidence interval from 2,000 stratified bootstrap resamples.
AUPRC, Matthews correlation coefficient (MCC) and balanced accuracy at a 0.5 threshold were
computed the same way (Table 2; all metrics in Table S2). A majority-class predictor served as the
chance baseline.

To compare models, per-fold AUROC differences were tested with the Nadeau–Bengio corrected
resampled t-test (variance × (1/25 + n_test/n_train), 24 degrees of freedom), which corrects for
overlapping training sets in repeated cross-validation (Nadeau & Bengio, 2003; Bouckaert & Frank, 2004). Wilcoxon signed-rank tests are reported as a secondary analysis. P-values were
Holm-corrected (Holm, 1979), both within each split (10 pairs) and across both splits (20 pairs); all tests
are in Table S4.

*Permuted-label control.* For SVM, RF and AutoML, the training labels of each fold were shuffled 20
times. The whole pipeline, hyperparameter search included, was re-run on the shuffled labels and
scored against the true test labels. The statistic was the mean outer-fold AUROC over the five
folds of the first repeat; p = (1 + number of shuffles ≥ observed) / 21. For Chemprop + RDKit we
used an existing 50-shuffle control on the random split, in which hyperparameters were fixed per
fold rather than re-searched. Results are in Table S7.

### Software and reproducibility
Python 3.12.15 (SVM, RF, AutoGluon) and 3.11 (Chemprop 1.7.1); RDKit 2026.09.1; scikit-learn 1.9.1;
AutoGluon 1.6.4.dev0. Every fold's fit was saved as soon as it finished, with a record holding the
SHA-256 hashes of its outputs. Folds, inputs, producers and environments are hashed in the run
manifests. [Code and data availability statement: REF repository/DOI.]

---

## Results and Discussion

### Graph-based models keep their performance on new chemotypes; descriptor-based models do not
On the random split all five models performed similarly (Fig. 2a; Table 2). Pooled AUROC was:
SVM 0.759 (95% CI 0.706–0.807), random forest 0.811 (0.759–0.860), AutoML 0.805 (0.753–0.854),
Chemprop 0.825 (0.776–0.870) and Chemprop + RDKit 0.838 (0.788–0.881). The five models fell within
0.08 of each other (0.76–0.84). After correcting for overlapping training sets, no pair differed (smallest
Holm-adjusted p = 0.15). The Wilcoxon test, which does not make that correction, placed SVM below
the other four models.

Holding out whole Tanimoto clusters separated the two model families:
- The three MORFEUS-descriptor models lost 0.07–0.10 in pooled AUROC: SVM 0.690 (0.628–0.746),
  random forest 0.713 (0.650–0.770), AutoML 0.706 (0.641–0.766). Their per-fold AUROC spread widely,
  with individual folds near 0.5 (Fig. 2a; per-fold values in Table S3).
- Both Chemprop variants changed by less than 0.01: Chemprop 0.834 (0.784–0.880), Chemprop + RDKit
  0.838 (0.787–0.881).
- On this split, Chemprop + RDKit exceeded SVM, random forest and AutoML by 0.138, 0.133 and 0.126
  in mean per-fold AUROC (Holm-adjusted p = 0.042, 0.039 and 0.014 within the split). Across all 20
  comparisons on both splits, only the difference from AutoML remained significant (p = 0.028;
  Table S4).
- The ranking held for AUPRC (Fig. S1; Table 2), MCC and balanced accuracy (Table 2; Table S2).

The two splits differ mainly in how close test compounds are to training compounds. On the random
split, a quarter of test compounds had a training neighbour with ECFP4 similarity ≥ 0.7; on the
cluster split, none did (Table S1). One reading of the drop is that the conformer-averaged steric
and electronic descriptors, used with standard learners, separate growth from no-growth mainly by
similarity to training compounds. A representation learned from the molecular graph appears to
transfer better between chemotypes. This agrees with reports that learned graph representations
can outperform fixed descriptors under structure-based splits (Yang et al., 2019), although that is not universal, and comparisons on small datasets often find
descriptor models competitive (Jiang et al., 2021). Here, Chemprop's margin on the cluster split was 0.11–0.14
AUROC, but only one comparison survived correction across all 20 tests. The advantage should be
read as consistent rather than definitive.

### Neither 2D nor 3D descriptors added to the graph model
Adding RDKit 2D descriptors to Chemprop did not measurably help: Δ = 0.013 on the random split and
0.014 on the cluster split, p ≥ 0.34 (Table S4). The MORFEUS models did not match Chemprop on the
cluster split either. Within this dataset, the extra cost of conformer generation and
semi-empirical calculations did not improve prediction over a graph model. We did not test Chemprop
with the MORFEUS descriptors as added features, which is the direct test of whether 3D information
adds to the graph.

### The models carry label signal
In the permuted-label control (Table S7), every observed SVM, random-forest and AutoML value
exceeded all 20 of its shuffles:
- SVM: observed 0.751 (random) and 0.690 (cluster), against null means of 0.474 and 0.489.
- Random forest: observed 0.797 and 0.683, against null means of 0.489 and 0.498.
- AutoML: observed 0.778 and 0.684, against null means of 0.487 and 0.492.
- All six comparisons have p = 0.048, the smallest value possible with 20 shuffles. The largest
  single shuffle reached 0.617 (random forest, cluster split).
- For Chemprop + RDKit on the random split, an existing 50-shuffle control gave p = 0.020 (observed
  0.839, null mean 0.492).

So even the descriptor models' reduced cluster-split performance is well above what they reach
with the molecule–label link broken.

### A 20-model AutoML search gave no gain over a single tuned random forest, and its internal model selection was misleading
AutoML and the standalone random forest differed by less than 0.01 AUROC on both splits (corrected
t p ≥ 0.66). The 95% CI of the difference on the cluster split was −0.052 to 0.038 (random forest
minus AutoML).

AutoGluon's internal validation chose the weighted ensemble as its best model in all 25 folds on
both splits. On the outer test folds, though, the ensemble was not the best model (Fig. 2b;
Table S5):
- Its median AUROC ranked 11th–12th of 21 on the random split (0.815) and 15th on the cluster split
  (0.676).
- The best single portfolio models on the cluster split were extremely randomised trees (entropy
  criterion; median 0.736) and CatBoost (0.726–0.732).
- The ensemble gave the tree-bagging models almost no weight (mean ≤ 0.004; Fig. 2c). It weighted
  gradient-boosting models instead: LightGBM-Large 0.23 on the cluster split, LightGBM with extra
  trees 0.24 on the random split.
- Distance-weighted k-nearest neighbours entered the ensemble in 80% of cluster-split folds (mean
  weight 0.09), although it was one of the two weakest models there (median AUROC 0.56). Weights
  for every fold are in Table S6.

A likely cause is that AutoGluon's internal bagging folds are not grouped. Stereoisomers and close
analogues can therefore fall on both sides of an internal validation split, which rewards models
that copy their nearest neighbours. That is consistent with k-nearest neighbours carrying ensemble
weight while performing worst on held-out chemotypes (Fig. 2b, c; Tables S5, S6). We did not test this hypothesis by refitting
with grouped internal bagging. The practical point stands either way: with a few hundred compounds,
an AutoML system's internal leaderboard is not a reliable guide to performance on new chemistry
unless its internal validation respects the same grouping as the evaluation.

### Limitations
- **Single organism, small dataset.** The study covers one organism and 226 compounds, and the
  confidence intervals are correspondingly wide.
- **Unequal tuning.** Chemprop was tuned on a single inner split of about 33 compounds and its
  final ensemble trained on about 80% of each outer training fold. For Chemprop, the selected
  configuration often sat at an edge of its search space (Table S8). SVM and random forest used
  5-fold inner CV and were refit on the full fold. AutoGluon's internal folds were ungrouped.
- **Inner CV grouping.** Inner cross-validation was grouped by stereoisomer, not by Tanimoto
  cluster, so tuning for the cluster split used easier inner folds than the test.
- **How the labels were collected.** All compounds labelled only by RB-TnSeq fitness data are
  growth-positive, while Biolog compounds include both outcomes. A model can partly exploit
  structural features that distinguish the two compound sets, and these combined-set scores do not
  separate that from chemistry that predicts growth.
- **Permuted-label control not run for Chemprop.** No control was run for graph-only Chemprop, or
  for either Chemprop variant on the cluster split.
- **No prospective test.** No compounds were tested experimentally to validate the predictions.

---

## Figure and table captions

**Figure 2. Performance of five classifiers for *P. putida* growth on 226 carbon sources under
random and structure-grouped cross-validation.** (a) AUROC on each outer test fold, for the random
split (gray, plain; stereoisomers kept together, 188 groups) and the Tanimoto-cluster split (blue,
hatched; ECFP4 clusters cut at Tanimoto distance 0.65, 56 groups). N = 25 folds per box (5 repeats
× 5 folds), with the same folds for every model.
- SVM, random forest (RF) and AutoML (AutoGluon; 20-model portfolio with a weighted ensemble) use 39
  MORFEUS/xTB 3D descriptors.
- Chemprop is a directed message-passing neural network on the molecular graph, alone or with 200
  RDKit 2D descriptors.
- Hyperparameters were tuned within each outer training fold (about 20 configurations per model).
- Boxes show the 25th–75th percentiles, the line the median and whiskers the minimum and maximum;
  dots are individual folds. Dotted line, AUROC = 0.5.

(b) Outer-fold AUROC of each model in the AutoML portfolio and of its weighted ensemble (bold) on
both splits (N = 25 folds per box; colours, hatching and box elements as in a), sorted by median on
the Tanimoto-cluster split. Numerical values: Table 2 and Table S3 (a), Table S5 (b). Each
portfolio model's mean ensemble weight is in Table S5 and its per-fold weights in Table S6.

**Figure S1. AUPRC of the five classifiers on the random and Tanimoto-cluster splits.** As
Figure 2a, with AUPRC in place of AUROC. N = 25 folds per box. Dotted line, prevalence (0.496).
Per-fold values in Table S3.

**Table 2. Cross-validated performance of five classifiers on the random and Tanimoto-cluster
splits.** Pooled AUROC and AUPRC are the mean over five repeats of the out-of-fold value computed
on all 226 compounds, with stratified bootstrap 95% CIs (2,000 resamples). MCC and balanced
accuracy use a 0.5 threshold. Per-fold AUROC gives the median and interquartile range over the 25
outer test folds plotted in Figure 2a. All metrics, with repeat SDs and CIs, are in Table S2. The majority-class predictor assigns each test fold the
training fold's majority label. Its pooled AUROC falls below 0.5 because training-fold and
test-fold prevalence are anti-correlated, not because of any signal.

---

## References

- Bannwarth C, Ehlert S, Grimme S (2019). GFN2-xTB—An accurate and broadly parametrized self-consistent tight-binding quantum chemical method with multipole electrostatics and density-dependent dispersion contributions. *J. Chem. Theory Comput.* 15, 1652–1671. https://doi.org/10.1021/acs.jctc.8b01176
- Bergstra J, Bardenet R, Bengio Y, Kégl B (2011). Algorithms for hyper-parameter optimization. *Advances in Neural Information Processing Systems* 24. https://papers.nips.cc/paper/2011/hash/86e8f7ab32cfd12577bc2619bc635690-Abstract.html
- Bergstra J, Yamins D, Cox DD (2013). Making a science of model search: hyperparameter optimization in hundreds of dimensions for vision architectures. *Proceedings of the 30th International Conference on Machine Learning*, PMLR 28, 115–123. https://proceedings.mlr.press/v28/bergstra13.html
- Bochner BR, Gadzinski P, Panomitros E (2001). Phenotype MicroArrays for high-throughput phenotypic testing and assay of gene function. *Genome Res.* 11, 1246–1255. https://doi.org/10.1101/gr.186501
- Bouckaert RR, Frank E (2004). Evaluating the replicability of significance tests for comparing learning algorithms. In *Advances in Knowledge Discovery and Data Mining (PAKDD 2004)*, Lecture Notes in Computer Science 3056, 3–12. https://doi.org/10.1007/978-3-540-24775-3_3
- Ehlert S, Stahn M, Spicher S, Grimme S (2021). Robust and efficient implicit solvation model for fast semiempirical methods. *J. Chem. Theory Comput.* 17, 4250–4261. https://doi.org/10.1021/acs.jctc.1c00471
- Erickson N, Mueller J, Shirkov A, Zhang H, Larroy P, Li M, Smola A (2020). AutoGluon-Tabular: robust and accurate AutoML for structured data. *arXiv* 2003.06505. https://arxiv.org/abs/2003.06505
- Falivene L, Cao Z, Petta A, Serra L, Poater A, Oliva R, Scarano V, Cavallo L (2019). Towards the online computer-aided design of catalytic pockets. *Nat. Chem.* 11, 872–879. https://doi.org/10.1038/s41557-019-0319-5
- Halgren TA (1996). Merck molecular force field. I. Basis, form, scope, parameterization, and performance of MMFF94. *J. Comput. Chem.* 17, 490–519. https://doi.org/10.1002/(SICI)1096-987X(199604)17:5/6<490::AID-JCC1>3.0.CO;2-P
- Heid E, Greenman KP, Chung Y, Li SC, Graff DE, Vermeire FH, et al. (2024). Chemprop: a machine learning package for chemical property prediction. *J. Chem. Inf. Model.* 64, 9–17. https://doi.org/10.1021/acs.jcim.3c01250
- Holm S (1979). A simple sequentially rejective multiple test procedure. *Scand. J. Stat.* 6, 65–70. https://www.jstor.org/stable/4615733
- Jiang D, Wu Z, Hsieh CY, Chen G, Liao B, Wang Z, et al. (2021). Could graph neural networks learn better molecular representation for drug discovery? A comparison study of descriptor-based and graph-based models. *J. Cheminform.* 13, 12. https://doi.org/10.1186/s13321-020-00479-8
- Nadeau C, Bengio Y (2003). Inference for the generalization error. *Mach. Learn.* 52, 239–281. https://doi.org/10.1023/A:1024068626366
- Pedregosa F, Varoquaux G, Gramfort A, Michel V, Thirion B, Grisel O, et al. (2011). Scikit-learn: machine learning in Python. *J. Mach. Learn. Res.* 12, 2825–2830. https://jmlr.org/papers/v12/pedregosa11a.html
- Pollice R, Chen P (2019). A universal quantitative descriptor of the dispersion interaction potential. *Angew. Chem. Int. Ed.* 58, 9758–9769. https://doi.org/10.1002/anie.201905439
- Price MN, Wetmore KM, Waters RJ, Callaghan M, Ray J, Liu H, et al. (2018). Mutant phenotypes for thousands of bacterial genes of unknown function. *Nature* 557, 503–509. https://doi.org/10.1038/s41586-018-0124-0
- Riniker S, Landrum GA (2015). Better informed distance geometry: using what we know to improve conformation generation. *J. Chem. Inf. Model.* 55, 2562–2574. https://doi.org/10.1021/acs.jcim.5b00654
- Ropp PJ, Kaminsky JC, Yablonski S, Durrant JD (2019). Dimorphite-DL: an open-source program for enumerating the ionization states of drug-like small molecules. *J. Cheminform.* 11, 14. https://doi.org/10.1186/s13321-019-0336-9
- Sheridan RP (2013). Time-split cross-validation as a method for estimating the goodness of prospective prediction. *J. Chem. Inf. Model.* 53, 783–790. https://doi.org/10.1021/ci400084k
- Thompson MG, Blake-Hedges JM, Cruz-Morales P, Barajas JF, Curran SC, Eiben CB, et al. (2019). Massively parallel fitness profiling reveals multiple novel enzymes in *Pseudomonas putida* lysine metabolism. *mBio* 10, e02577-18. https://doi.org/10.1128/mBio.02577-18
- Wang S, Witek J, Landrum GA, Riniker S (2020). Improving conformer generation for small rings and macrocycles based on distance geometry and experimental torsional-angle preferences. *J. Chem. Inf. Model.* 60, 2044–2058. https://doi.org/10.1021/acs.jcim.0c00025
- Wetmore KM, Price MN, Waters RJ, Lamson JS, He J, Hoover CA, et al. (2015). Rapid quantification of mutant fitness in diverse bacteria by sequencing randomly bar-coded transposons. *mBio* 6, e00306-15. https://doi.org/10.1128/mBio.00306-15
- Wu Z, Ramsundar B, Feinberg EN, Gomes J, Geniesse C, Pappu AS, Leswing K, Pande V (2018). MoleculeNet: a benchmark for molecular machine learning. *Chem. Sci.* 9, 513–530. https://doi.org/10.1039/C7SC02664A
- Yang K, Swanson K, Jin W, Coley C, Eiden P, Gao H, et al. (2019). Analyzing learned molecular representations for property prediction. *J. Chem. Inf. Model.* 59, 3370–3388. https://doi.org/10.1021/acs.jcim.9b00237

Software without a paper: MORFEUS 0.8.0, https://github.com/digital-chemistry-laboratory/morfeus; descriptastorus, https://github.com/bp-kelley/descriptastorus; RDKit 2026.09.1, https://www.rdkit.org.
