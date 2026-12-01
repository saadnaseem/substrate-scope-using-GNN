# Cross-organism evaluation: manuscript text

> Spec 003; ADR-011, ADR-012; TRACE T-018 to T-022. Every number comes from
> `Table_3_cross_organism.csv`, `si_tables/Table_S9_cross_organism_datasets.csv`,
> `si_tables/Table_S10_cross_organism_pooled.csv` and `si_tables/Table_S11_cross_organism_per_fold.csv`
> (final run, 2026-11-30). The *P. putida* comparisons come from Table 2
> (`output/07_model_comparison/Table_2_model_performance.csv`). References use the main manuscript's
> list; new references are listed at the end.
>
> Two figure versions are provided:
> - Figures S2 and S3 include the plate prior.
> - Figures S2 V2 and S3 V2 (`*_v2.png` / `.pdf`) show the five models only.
>
> The plate prior stays in Table 3 in both cases. Use one version in the paper.

---

## Concise version (for the paper; follow-up to the *P. putida* analysis)

### Materials and Methods: models and cross-validation
Each organism was analysed with the same models and protocol as *P. putida* (Table 2). Three
classifiers (SVM, random forest and AutoML) were trained on the MORFEUS descriptors. Two Chemprop
models were trained on the molecular graph, alone or with RDKit 2D descriptors. Code,
hyperparameter searches and seeds were unchanged.

Performance was estimated by 5 × 5 repeated cross-validation on two splits:
- a random split, which keeps stereoisomers together;
- a Tanimoto-cluster split, which places structurally similar compounds in the same fold, so that
  test compounds are unlike those seen in training.

All models used the same folds, and hyperparameters were tuned within each training fold only.

For reference, a plate prior that sees no molecule predicted each compound's growth from the
training-fold growth rate of its plate. For the merged set, it used the compound's nutrient
category instead of the plate.

### Abstract (cross-organism sentences)
The advantage is therefore specific to extrapolation beyond trained chemotypes. The pipeline
transfers unchanged to *Saccharomyces cerevisiae* and *Escherichia coli* Nissle 1917 (cross-validated
AUROC up to 0.74). There, a plate-only baseline shows how much of the apparent accuracy comes from
plate membership rather than chemistry. Applied to new organisms, the approach can rank rhizosphere
and waste-stream compounds before any bench work. An end-to-end pipeline from compound name to
prediction is released.

### Results and Discussion
The pipeline ran unchanged on *S. cerevisiae* and *E. coli* Nissle 1917: 1,000 model fits, with
descriptors for 422 of 427 structures. Molecular models predicted growth above chance in every
dataset. The best model reached AUROC 0.68–0.74 on the random split and 0.66–0.72 on the
Tanimoto-cluster split (Table 3; Figures S2 and S3).

How much the molecule added depended on how much the plate already explained. Where plates had
similar growth rates, the plate prior was at chance and all models beat it. Models reached AUROC
0.60–0.68 on yeast carbon plates and up to 0.72 on *E. coli* all plates. Where growth rates differed
strongly between plates, the plate prior matched the best model:
- **Yeast, all plates:** 0.77 against 0.74. Here 70% of phosphorus and sulfur sources support growth,
  but only 12–17% of carbon sources.
- ***E. coli* carbon plates:** 0.73 against 0.69. Here 71% of PM1 compounds support growth, but only
  19% of PM2 compounds.

The earlier single-split yeast estimate (AUROC 0.75) is thus explained by plate membership alone.

As for *P. putida*, graph models generalised best. Chemprop + RDKit 2D was best or joint-best in three
of four datasets, and it lost at most 0.04 AUROC on the cluster split, against up to 0.10 for the
descriptor models. Performance was lower than for *P. putida* (0.66–0.74 against 0.84). Likely
reasons are fewer growth-positive compounds, labels from other laboratories, and, in the merged sets,
nitrogen, phosphorus and sulfur sources.

The only organism-specific input is a table of growth calls. Descriptors are computed once per
Biolog compound; 84 of the structures here were reused from *P. putida*. The approach therefore
extends directly to:
- other microbes and engineered strains;
- other nutrient phenotypes;
- non-Biolog substrate screens.

Such studies should report a plate-membership baseline and evaluate on a structure-grouped split.
Whether trained models transfer between organisms remains to be tested.

---

## Materials and Methods

### Cross-organism datasets
To test whether the approach transfers to other organisms, we applied it unchanged to published
Biolog phenotype microarray data (Bochner et al., 2001) for two further organisms:
- ***Saccharomyces cerevisiae* S288c:** plates PM1, PM2A, PM3B and PM4A (Lu et al., 2019).
- ***Escherichia coli* Nissle 1917:** plates PM1, PM2 and PM3. These are the Nissle 1917 calls from a
  phenotypic comparison with K-12 MG1655 (Kim et al., 2021).
  - Each growth call was assigned to its plate and well by aligning the activity table, which follows
    Biolog plate order, with the source table.
  - All 286 calls agreed with the source table's Nissle 1917 calls. They differ from the K-12 calls
    at 31 wells.

Compound structures were resolved from the Biolog well names. One *E. coli* structure was corrected:
well PM2 H11, 2,3-butanedione, had been resolved as butanone.

Two label sets were built for each organism:
- **All plates (merged):** every plate, treated as one grows / no-growth label.
  - *S. cerevisiae*: carbon (PM1, PM2A), nitrogen (PM3B), and phosphorus and sulfur (PM4A).
  - *E. coli*: carbon (PM1, PM2) and nitrogen (PM3).
- **Carbon plates only:** PM1 and PM2A, or PM1 and PM2. This asks the same carbon-source question as
  the *P. putida* analysis.

The same curation rules as for *P. putida* were applied to all four datasets:
- negative-control wells were removed;
- compounds were collapsed to one entry per structure (RDKit canonical isomeric SMILES);
- structures with contradictory growth calls were removed rather than given a majority label (for
  example, a compound used as a nitrogen source but not as a carbon source).

The resulting datasets were:

| Organism | Label set | Structures | Grow |
|---|---|---|---|
| *S. cerevisiae* | All plates | 271 | 99 |
| *S. cerevisiae* | Carbon only | 156 | 20 |
| *E. coli* Nissle 1917 | All plates | 182 | 86 |
| *E. coli* Nissle 1917 | Carbon only | 149 | 64 |

Table S9 gives the structures removed for contradictory calls, the composition by nutrient category,
and the similarity of each test fold to its training set.

### Molecular representations
Each structure was represented in two ways, as for *P. putida*.

**MORFEUS/xTB descriptors.** These were computed with the *P. putida* code and settings unchanged:
- the dominant species at pH 7 (Dimorphite-DL);
- conformers generated with RDKit ETKDGv3 and optimised with MMFF94;
- GFN2-xTB with implicit water (ALPB) on the conformers within 10 kcal/mol of the lowest, at most 50;
- 18 MORFEUS descriptors per conformer, combined into Boltzmann-weighted means and standard deviations;
- three charge features: net charge, number of charged atoms, and whether the species is a zwitterion.

This gives the same 39 features as in Table 2.

Each structure's result was saved as it finished. A structure already computed for *P. putida* was
reused only if its pH-7 species was identical (84 of 427 structures).

Five of the 427 structures failed. They were left out of the descriptor models only and were not
imputed:
- phosphate and pyrophosphate, for which the xTB calculation did not converge;
- a polythionate, whose bonding changed during optimisation in every conformer;
- two fused heterocycles, for which no conformer could be embedded.

All five belong to the *S. cerevisiae* all-plates set, so the descriptor models scored 266 of its
271 structures.

**Molecular graph.** Chemprop 1.7.1 (Yang et al., 2019; Heid et al., 2024) used the molecular graph
alone, and the graph with 200 normalised RDKit 2D descriptors.

### Models and cross-validation
Five models were evaluated on each dataset:
- **SVM, random forest and AutoML** on the MORFEUS descriptors.
  - Code, hyperparameter search space, tuning budget and seed rule were identical to those in
    Table 2.
  - The SVM used an RBF kernel with 20 random-search configurations and Platt calibration.
  - AutoML used AutoGluon with the same model portfolio and settings as in Table 2.
- **Chemprop (graph) and Chemprop + RDKit 2D.**
  - Settings: 20 TPE trials on an inner 80/20 split grouped by stereoisomer, a five-model final
    ensemble and 30 epochs, with fixed seeds.

Every dataset was evaluated by 5 × 5 repeated cross-validation (StratifiedGroupKFold; repeat seeds
20261011–20261015) on two splits:
- **Random split:** stereoisomers kept in the same fold.
- **Tanimoto-cluster split:** structures grouped into clusters (ECFP4, 2,048 bits, chirality
  ignored; average linkage cut at a Tanimoto distance of 0.65), so that test compounds are
  structurally distant from training compounds.

All models used the same folds within a dataset, and no test fold contained only one class.
Hyperparameters were tuned within each outer training fold only.

### Baselines
Two baselines that use no molecular input were scored on the same folds.
- **Majority class:** every test compound receives the training-fold prevalence.
- **Plate prior:** every test compound receives the training-fold prevalence of its plate group.
  The group is the nutrient category (carbon, nitrogen, phosphorus/sulfur) for the merged label set,
  and the plate for the carbon-only set.

The plate prior measures how much performance can be obtained from knowing which plate a compound
came from. A model that does not exceed it has not shown that it learned growth chemistry beyond
plate membership.

### Metrics and statistics
Metrics follow the *P. putida* analysis.
- **Pooled values.** For each repeat, the out-of-fold predictions of all compounds were pooled and
  AUROC and AUPRC computed once. The values reported are the mean over the five repeats.
- **Confidence intervals.** 95% CIs come from 2,000 stratified bootstrap resamples of compounds.
- **Per-fold values.** AUROC and AUPRC were also computed on each of the 25 outer test folds; these
  are the values plotted in Figures S2 and S3.
- **Threshold metrics.** MCC, F1, precision, recall and balanced accuracy use a probability
  threshold of 0.5 (Table S10).

For reference, earlier single-split results were re-scored from their stored predictions. Each came
from one unseeded 80/20 split of the merged table:
- *S. cerevisiae*: AUROC 0.753 and AUPRC 0.605, on 73 test compounds.
- *E. coli*: AUROC 0.760 and AUPRC 0.788, on 57 test compounds.

### Reproducibility
Every model fit on every fold was saved with its predictions, inputs and code version, so an
interrupted run resumes from the last finished fold. Tables and figures are regenerated from these
saved predictions by one script (`analysis/11_cross_organism_summary.py`), and nothing was edited by
hand.

---

## Results and Discussion

### The approach transfers to two further organisms without changes
The full pipeline ran unchanged on *S. cerevisiae* and *E. coli* Nissle 1917: curation, descriptor
calculation, five models and two splits. It was applied to all plates and to carbon plates only
(Table 3; Figures S2 and S3).
- 1,000 model fits completed (5 models × 4 datasets × 2 splits × 25 folds).
- 422 of 427 structures received descriptors.
- Molecular models predicted growth above chance in all four datasets. The best model reached
  AUROC 0.68–0.74 on the random split and 0.66–0.72 on the Tanimoto-cluster split (Table 3).

### How much the molecule adds depends on how much the plate already explains
The informative comparison is with the plate prior, which uses no molecular input.

**The plate explains little: every molecular model beats the plate prior.**
- ***S. cerevisiae*, carbon plates only.** PM1 and PM2A have similar growth rates (11% and 15%), and
  the plate prior scored at chance (AUROC 0.46 and 0.39). It falls below 0.5 for the same reason as
  the majority-class baseline: training-fold and test-fold prevalence are anti-correlated.
  - All five models reached AUROC 0.60–0.68 on both splits.
  - AUPRC was 0.18–0.27, against a growth prevalence of 0.13.
  - With only 20 growth-positive compounds (about four per test fold), the intervals are wide and the
    models cannot be told apart.
- ***E. coli*, all plates.** Carbon and nitrogen sources support growth at similar rates, and the
  plate prior was at chance (0.52 and 0.46).
  - Chemprop + RDKit 2D was the best model: AUROC 0.72 (95% CI 0.65–0.78) on the random split and
    0.69 (0.62–0.76) on the Tanimoto-cluster split.
  - Chemprop (graph) and the descriptor models reached 0.62–0.68 and 0.57–0.63.

**The plate explains much of the signal: no model beats the plate prior.**
- ***S. cerevisiae*, all plates.** Growth rates differ sharply by nutrient category: 70% of
  phosphorus/sulfur sources, 44% of nitrogen sources and 12–17% of carbon sources support growth.
  - The plate prior reached AUROC 0.77 (0.71–0.82) and 0.76 (0.71–0.82).
  - The Chemprop models reached 0.74 and 0.71–0.72; the descriptor models 0.66–0.70 and 0.63–0.65.
  - Chemprop's AUPRC (0.65–0.67 and 0.61–0.63) was somewhat above the plate prior's (0.60 and 0.59),
    but the intervals overlap.
- ***E. coli*, carbon plates only.** PM1 and PM2 hold different compound collections: 71% of PM1
  compounds support growth, but only 19% of PM2 compounds.
  - The plate prior reached 0.73 (0.65–0.80) and 0.69 (0.61–0.78).
  - Chemprop + RDKit 2D matched it (0.69 and 0.66).
  - The descriptor models fell close to chance on the Tanimoto-cluster split (0.51–0.53).

Carbon-only and merged label sets therefore rank models differently, for different reasons.
- **Merged set:** the plates measure different phenotypes (carbon, nitrogen, phosphorus and sulfur
  use), and a model can score well by learning which kind of nutrient a compound is.
- **Carbon-only set:** the plates measure one phenotype, but the plates hold different collections of
  compounds; on *E. coli*, most PM1 compounds support growth and most PM2 compounds do not.

The earlier single-split estimates (AUROC 0.753 for *S. cerevisiae* and 0.760 for *E. coli*) used
the merged tables without this baseline. Repeated cross-validation gives a similar value for
*S. cerevisiae* (Chemprop, 0.74), but a no-molecule plate prior does as well. For *E. coli* it gives
a lower value (0.67–0.72), which does exceed the plate prior.

### Graph models generalise to new chemotypes better than descriptor models
The pattern seen for *P. putida* (Table 2) recurs in both organisms.
- **Graph models were the most accurate.** Chemprop + RDKit 2D was the best or joint-best model on
  both splits in three of the four datasets.
- **Graph models held up on new chemotypes.** Moving from the random to the Tanimoto-cluster split
  lowered the Chemprop models' AUROC by at most 0.04.
- **Descriptor models dropped more.** The same move lowered SVM, random forest and AutoML by up to
  0.10; on *E. coli* carbon plates they fell close to chance.
- **The same split behaviour as *P. putida*.** For *P. putida*, Chemprop + RDKit 2D scored 0.838 on
  both splits, while the descriptor models fell from 0.76–0.81 to 0.69–0.71.

Absolute performance was lower than for *P. putida*: the best models reached AUROC 0.66–0.74 here,
against 0.83–0.84. Likely contributors:
- **Fewer positives:** 20–99 growth-positive compounds per dataset, against 112 for *P. putida*.
- **Different label sources:** the yeast and *E. coli* growth calls come from different laboratories
  and calling thresholds.
- **Different chemistry:** the merged tables include nitrogen, phosphorus and sulfur sources, which
  the *P. putida* models were not designed around.

### Use for other organisms and systems
Nothing in the pipeline is specific to *P. putida*, yeast or *E. coli*. Its only organism-specific
input is a table of growth calls per Biolog well. The same steps then run unchanged:
- curation;
- one structure per compound;
- removal of contradictory calls;
- grouped cross-validation on random and Tanimoto-cluster splits;
- five model families;
- the two no-molecule baselines.

**Descriptors are a one-time cost.** Biolog plates hold the same compounds for every organism, and
descriptors are computed and stored once per structure (84 of the 427 structures here were reused
from *P. putida*). A new organism profiled on PM1–PM4 therefore needs no new quantum-chemistry
calculations, only its growth calls; the graph models need no precomputation at all.

**Other organisms and phenotypes.** The same workflow applies to:
- other bacteria, yeasts and fungi;
- engineered or evolved strains of the same species, to compare substrate ranges;
- nitrogen, phosphorus and sulfur phenotypes, which are already covered by the merged label sets;
- non-Biolog substrate screens, given a list of compounds with structures and a binary or graded
  growth readout.

Because all organisms are evaluated on matched folds, models and metrics, the results are directly
comparable across organisms. That makes the pipeline a way to benchmark how predictable an organism's
substrate range is from chemical structure.

**Recommendations from this study.** Two practices are needed to interpret such models:
- **Report a plate-membership baseline.** On two of our four datasets, a prior that knows only the
  plate matched every model. Merging plates that measure different phenotypes, or that hold different
  compound collections, can produce a respectable AUROC without any chemistry. Without this baseline,
  that AUROC would have been read as evidence of learned growth chemistry.
- **Evaluate on a structure-grouped split.** The random split overstates how well descriptor models
  predict growth on unfamiliar chemotypes.

### Limitations
- **Each organism was modelled separately.** We did not test whether a model trained on one organism
  predicts another. "Cross-organism" here means that the approach transfers, not the trained models.
- **The datasets are small.** The *S. cerevisiae* carbon-only set has only 20 growth-positive
  compounds, so its confidence intervals are wide and the models cannot be ranked.
- **Labels come from single published studies.** Each organism's growth calls come from one study,
  with its own calling thresholds; label noise could not be estimated.
- **The plate prior is coarse.** It uses only plate or nutrient category. Finer confounds, such as
  the position of a compound on the plate, were not modelled.
- **The *E. coli* source needs confirmation.** The source of the *E. coli* Nissle 1917 data is still
  to be confirmed (see References).

---

## Table 3 (caption)

**Table 3. Model performance for *S. cerevisiae* and *E. coli* Nissle 1917 under 5 × 5
cross-validation.**
- **Models.** SVM, random forest and AutoML on MORFEUS descriptors; Chemprop on the molecular graph
  alone and with RDKit 2D descriptors.
- **Splits.** Random split and Tanimoto-cluster split.
- **Label sets.** For each organism, all plates of the original growth table (merged carbon, nitrogen
  and, for *S. cerevisiae*, phosphorus/sulfur sources), and carbon-source plates only.
- **Compounds.** Unique structures after removal of negative controls and contradictory growth calls.
- **Metrics.** Pooled AUROC and AUPRC are the mean over five repeats of the out-of-fold value, with 95%
  stratified-bootstrap CIs (2,000 resamples).
- **Plate prior.** It uses no molecular input: it predicts each compound's growth from the
  training-fold prevalence of its plate group. A model whose performance does not exceed the plate
  prior cannot be said to have learned growth chemistry beyond plate membership.
- **Compounds scored.** The descriptor models score 266 of the 271 *S. cerevisiae* all-plates
  structures, because five failed descriptor calculation; every other entry scores all compounds.

All metrics, including the majority-class baseline, are in Table S10 and per-fold values in
Table S11; *P. putida* results are in Table 2.

## Figure S2 (caption): version with the plate prior

**Figure S2. Per-fold AUROC for *S. cerevisiae* and *E. coli* Nissle 1917.**
- **Panels.** (a, b) *S. cerevisiae*, all plates and carbon plates only; (c, d) *E. coli* Nissle
  1917, likewise.
- **Boxes in each panel.** SVM, random forest and AutoML on MORFEUS descriptors, Chemprop (graph),
  Chemprop + RDKit 2D and, right of the divider, the no-molecule plate prior.
- **Splits.** Random split: gray, plain. Tanimoto-cluster split: blue, hatched.
- **Box style.** N = 25 outer folds per box. Boxes show the 25th–75th percentiles, the line the median,
  and the whiskers the minimum and maximum; dots are folds.
- **Reference line.** Dotted line, AUROC = 0.5.

## Figure S3 (caption): version with the plate prior

**Figure S3. Per-fold AUPRC for *S. cerevisiae* and *E. coli* Nissle 1917.** As Figure S2, with
AUPRC in place of AUROC. Dotted line, the dataset's growth prevalence (the AUPRC of a random ranking).

## Figure S2 V2 (caption): models only

**Figure S2. Per-fold AUROC of five models for *S. cerevisiae* and *E. coli* Nissle 1917.**
- **Panels.** (a, b) *S. cerevisiae*, all plates and carbon plates only; (c, d) *E. coli* Nissle
  1917, likewise.
- **Boxes in each panel.** SVM, random forest and AutoML on MORFEUS descriptors, Chemprop (graph) and
  Chemprop + RDKit 2D.
- **Splits.** Random split: gray, plain. Tanimoto-cluster split: blue, hatched.
- **Box style.** N = 25 outer folds per box. Boxes show the 25th–75th percentiles, the line the median,
  and the whiskers the minimum and maximum; dots are folds.
- **Reference line.** Dotted line, AUROC = 0.5.
- **Baselines.** The no-molecule plate prior and majority-class baseline are reported in Table 3 and
  Table S10.

File: `Figure_S2_cross_organism_auroc_v2.pdf` / `.png`.

## Figure S3 V2 (caption): models only

**Figure S3. Per-fold AUPRC of five models for *S. cerevisiae* and *E. coli* Nissle 1917.** As
Figure S2 (V2), with AUPRC in place of AUROC. Dotted line, the dataset's growth prevalence (the
AUPRC of a random ranking). File: `Figure_S3_cross_organism_auprc_v2.pdf` / `.png`.

---

## New references for this section
- Kim D, et al. (2021). Development of a genome-scale metabolic model and phenome analysis of the
  probiotic *Escherichia coli* strain Nissle 1917. *Int. J. Mol. Sci.* 22, 2122.
  https://doi.org/10.3390/ijms22042122.
  - **Confirm** that its Table S2 is the source of the Nissle 1917 vs K-12 data: the file name and
    content match, but the supplement was not opened.
- Lu H, Li F, Sánchez BJ, Zhu Z, Li G, Domenzain I, et al. (2019). A consensus *S. cerevisiae*
  metabolic model Yeast8 and its ecosystem for comprehensively probing cellular metabolism.
  *Nat. Commun.* 10, 3586. https://doi.org/10.1038/s41467-019-11581-3.
  - Recorded as the source in the label table; the source workbook is its Supplementary Data 4.
- Already in the main reference list: Bochner et al. (2001), Yang et al. (2019), Heid et al. (2024).
- Dimorphite-DL, RDKit, MORFEUS, xTB and AutoGluon: cite as in the main Methods.
