# Supplementary file guide

What every table, figure and document in this repository contains. Row counts exclude the
header. Files are grouped by what they are for rather than alphabetically.

**Reading the common columns.** Most result tables share a key:

| Column | Meaning |
|---|---|
| `model` | model id, e.g. `dmpnn_rdkit`, `ag_morfeus3d`, `lr_rdkit2d`, `knn_ecfp4__chiral` |
| `variant` | dataset: `combined` (226 compounds, Biolog + Fitness Browser) or `biolog_only` (172) |
| `split_type` | `random` (primary), `scaffold`, `class_holdout`, `tanimoto_cluster` |
| `repeat`, `fold` | 5 repeats × 5 folds; seeds 20261011–20261015 |
| `auroc`, `auprc` | pooled within a repeat, then averaged across repeats |
| `*_ci_low`, `*_ci_high` | 95% percentile bootstrap, 2,000 class-stratified compound resamples |
| `auroc_fold_mean` | the same metric computed per fold and averaged; used by the significance tests |

**`.v2` files supersede their unsuffixed counterparts.** Both are kept so the revision is
auditable. Quote the `.v2` version.

---

## 1. Dataset and labels

| File | Rows | Cols | Contents |
|---|---|---|---|
| `analysis/putida/out/dataset_combined.csv` | 226 | 8 | **The primary dataset.** One row per compound: InChIKey, canonical SMILES, flat structure key, name, binary activity. 112 positive, prevalence 0.496 |
| `analysis/putida/out/dataset_biolog_only.csv` | 172 | 8 | Biolog-only subset, 52 positive, prevalence 0.302 |
| `analysis/putida/out/labels_putida.csv` | 261 | 9 | All resolved labels before deduplication and conflict resolution |
| `analysis/putida/out/annotations_putida.csv` | 398 | 14 | Per-compound annotation: chemical class, evidence source, plate provenance |
| `analysis/putida/out/attrition_putida.csv` | 11 | 6 | Compound counts lost at each build stage, with the reason |
| `analysis/putida/out/audit_label_conflicts.csv` | 15 | 8 | Compounds where sources disagree on activity, and how each was resolved |
| `analysis/putida/out/audit_stereo_groups.csv` | 40 | 10 | Stereoisomer groups sharing a flat structure, with per-group positive counts |
| `analysis/putida/out/class_prevalence.csv` | 28 | 5 | Growth-positive fraction by chemical class — the source of manuscript Table 1 |
| `analysis/putida/out/pm_panel_scope.csv` | 190 | 10 | Biolog PM plate and well for each panel compound |

## 2. Splits

One file per dataset × scheme. Each gives every compound's fold assignment across all 25
folds, plus its group key, so any split can be reconstructed exactly.

| File | Rows | Contents |
|---|---|---|
| `splits_combined_random.csv` | 226 | Primary split |
| `splits_combined_tanimoto_cluster.csv` | 226 | ECFP4 average-linkage cluster holdout |
| `splits_combined_scaffold.csv` | 226 | Bemis–Murcko scaffold holdout |
| `splits_combined_class_holdout.csv` | 226 | SMARTS chemical-class holdout |
| `splits_biolog_only_*.csv` | 172 each | The same four schemes on the Biolog-only dataset |
| `analysis/putida/out/leakage_report.csv` | 200 | Per-fold train/test similarity: maximum and median ECFP4 Tanimoto, count of near-duplicate pairs |

## 3. Features

| File | Rows | Cols | Contents |
|---|---|---|---|
| `features_morfeus3d.csv` | 232 | 40 | **21 MORFEUS descriptors**: 18 Boltzmann-averaged conformer properties with their weighted SDs, plus 3 charge-state features. SASA, dispersion (P_int/P_max/P_min), buried volume, HOMO/LUMO, gap, IP, EA, electrophilicity, nucleophilicity, electrofugality, nucleofugality, dipole magnitude |
| `features_rdkit2d.csv` | 232 | 202 | 200 normalised RDKit 2D descriptors via descriptastorus |
| `features_ecfp4.csv` | 232 | 2049 | ECFP4 count fingerprints, 2048 bits, achiral |
| `features_combined.csv` | 232 | 240 | MORFEUS 3D and RDKit 2D concatenated |
| `descriptors_morfeus_v2.csv` | 233 | 64 | Full MORFEUS output including intermediate conformer fields, before feature selection |
| `descriptors_manifest.json` | — | — | **The protocol record.** Package versions, pH, ETKDGv3 settings, MMFF and xTB parameters, Boltzmann temperature, and the reason each excluded descriptor was excluded |
| `morfeus_correlation.csv` | 39 | 40 | Descriptor–descriptor correlation matrix |
| `morfeus_clusters.csv` | 39 | 3 | Descriptor clusters used for grouped importance |
| `fingerprint_stats.csv` | 16 | 14 | Bit density and chirality support for each fingerprint in the kNN panel |

### Descriptor ablations

| File | Rows | Contents |
|---|---|---|
| `descriptors_minconf_ablation.csv` | 233 | Single lowest-energy conformer instead of the Boltzmann ensemble |
| `descriptors_neutral_ablation.csv` | 233 | Neutral species instead of the pH 7.0 protonation microstate |
| `descriptors_cap_sensitivity.csv` | 144 | Sensitivity to the 50-conformer xTB cap |

## 4. Model performance — the main results

| File | Rows | Cols | Contents |
|---|---|---|---|
| **`metrics_all_models.v2.csv`** | 202 | 58 | **The master results table.** Every model × variant × split, with AUROC, AUPRC, MCC, F1, precision, recall, balanced accuracy, each with 95% CI and repeat SD, plus n, prevalence, bootstrap settings and the pooled-versus-per-fold gap. **Manuscript Table 2 comes from here** |
| `metrics_descriptors.v2.csv` | 42 | 46 | Descriptor-model subset across all four splits |
| `metrics_dmpnn.csv` | 8 | 46 | D-MPNN subset |
| `metrics_baselines.csv` | 168 | 46 | kNN fingerprint panel, majority class, 1-NN label copy, source-prior confound probes |
| `oof_dmpnn.csv` | 7,960 | 12 | Out-of-fold predictions, one row per compound × repeat × fold |
| `oof_descriptors.v2.csv` | 25,870 | 10 | The same for the descriptor models |
| `oof_baselines.csv` | 167,160 | 10 | The same for the baseline panel |
| **`pairwise_tests.v2.csv`** | 46 | 35 | **Manuscript Table S4.** Every model-pair comparison: mean per-fold difference, corrected paired *t*-test, Wilcoxon, Holm-adjusted *p* within split and across all comparisons |

## 5. Generalisation analyses

| File | Rows | Contents |
|---|---|---|
| **`stratified_by_similarity.v2.csv`** | 760 | **Manuscript Table S8.** AUROC per model, split and nearest-neighbour similarity bin ([0,0.3), [0.3,0.5), [0.5,0.7), [0.7,1]). The clearest evidence of how performance tracks distance from training |
| `subgroup_performance.v2.csv` | 2,424 | AUROC by chemical class and other subgroups |
| `subgroup_deltas.v2.csv` | 42 | Paired model differences within each subgroup |
| `dmpnn_subgroup_performance.csv` | 46 | D-MPNN subgroup breakdown |
| `class_performance_baselines.csv` | 48 | Baseline performance per chemical class |
| `ad_report.csv` | 7,960 | Applicability domain: each prediction's distance to the training set |
| **`activity_cliff_performance.v2.csv`** | 202 | **Stereoisomer discrimination.** Pair-ranking accuracy on 14 activity-cliff pairs, split by enantiomer, diastereomer and unspecified, with the stereo-blind ceiling |
| `activity_cliffs.csv` | 28 | The cliff pairs themselves: both SMILES, both names, both labels |
| `activity_cliffs_classified.csv` | 28 | The same, classified by stereochemical relationship |
| `stereo_blind_ceiling.json` | — | Maximum achievable AUROC for a model that cannot see stereochemistry |
| `chirality_check.json` | — | Whether chirality-aware fingerprints change the baseline. They do not |

## 6. Null and confound controls

| File | Rows | Contents |
|---|---|---|
| `permutation_null_descriptors.csv` | 400 | 20 label shuffles per descriptor model and split |
| `permutation_null_dmpnn.csv` | 102 | Label shuffles for the D-MPNN |
| `permutation_null.csv` | 2,000 | Pooled null distribution |
| `null_controls_summary.v2.json` | — | Observed value, null mean and empirical *p* for each cell — **manuscript Table S7** |
| `within_class_null.v2.csv` | 400 | Labels shuffled within chemical class, so class prevalence alone cannot explain the score |
| `scrambled_control.csv` | 2 | Structure-scrambled control |
| `separation_test.json` | — | Whether the two label classes are separable at all in feature space |

## 7. AutoML diagnostics

| File | Rows | Contents |
|---|---|---|
| `automl_optimism_gap.v2.csv` | 10 | AutoGluon's internal validation score against its outer test score — the optimism gap |
| `descriptor_fold_selection.v2.csv` | 600 | Which model AutoGluon chose in each fold, and its ensemble weights |
| `knn_selection.csv` | 200 | Fingerprint and *k* chosen by the inner loop in each fold |
| `dmpnn_hyperparams_per_fold.csv` | 200 | D-MPNN hyperparameters selected per fold |
| `dmpnn_seed_variance.csv` | 8 | Seed-to-seed variation at fixed folds, separating seed noise from fold noise |

## 8. Calibration, uncertainty and interpretation

| File | Rows | Contents |
|---|---|---|
| `calibration_dmpnn.csv` | 800 | Reliability-diagram bins, raw and after calibration |
| `calibration_dmpnn_summary.csv` | 8 | Expected calibration error before and after |
| `calibration_descriptors.csv` | 100 | The same for the descriptor models |
| `uncertainty_dmpnn.csv` | 7,960 | Per-prediction ensemble SD |
| `uncertainty_dmpnn_summary.csv` | 8 | Whether predicted SD correlates with absolute error |
| `importance_shap.csv` | 295 | SHAP values by descriptor cluster |
| `importance_loco.csv` | 295 | Leave-one-cluster-out importance |
| `importance_agreement.csv` | 4 | Overlap between the two importance rankings |

## 9. Chemical space

| File | Rows | Contents |
|---|---|---|
| `lcmc_trace.csv` | 6,698 | Local continuity meta-criterion against neighbourhood size, per embedding |
| `lcmc_pointwise.csv` | 6,766 | The same per compound |
| `shepard.csv` | 18,000 | Shepard diagram points: full-space against embedded distance |
| `embedding_quality.csv` | 34 | Embedding quality summary and determinism checks |
| `similarity_minmax.npz` | — | The MinMax (generalised Tanimoto) similarity matrix |
| `fingerprints.npz` | — | Precomputed fingerprint matrices |

## 10. Forensics on the previously published run

| File | Rows | Contents |
|---|---|---|
| `published_run_forensics.md` | — | Narrative audit of the earlier published numbers against the artefacts |
| `published_run_forensics_v9_runs.csv` | 10 | Recovered arguments and seeds for each v9 run |
| `published_run_forensics_v10_runs.csv` | 10 | The same for v10 |
| `published_run_evidence/` | 20 files | Preserved args and logs from the published checkpoints |
| `descriptor_forensics.md` | — | Which descriptors the earlier manuscript claimed against those actually present |
| `withdrawn_artefacts.json` | — | Artefacts withdrawn from the record, with reasons |

## 11. Cross-organism (`analysis/sacc/`)

| File | Contents |
|---|---|
| **`cross_organism_verdict.csv`** | **The confound audit.** Per organism: published AUROC/AUPRC, the group-prior score, the gap, and a `confounded` flag. *S. cerevisiae* is flagged `True` |
| `cross_organism_probe.csv` | Compound counts and prevalence per organism per PM plate category — the source of the yeast confound |
| `labels_sacc.csv` | Resolved *S. cerevisiae* labels with plate provenance |
| `dataset_merged_as_published.csv` | The merged four-plate target as originally published |
| `dataset_carbon_only.csv` | Carbon sources only, 191 compounds, prevalence 0.147 — the clean target for a future rerun |
| `dataset_carbon_only_strict.csv` | A stricter carbon-only definition |
| `metrics_all_models.csv` | Model performance on the yeast datasets |
| `leakage_report.csv` | Train/test similarity, including the 37% Tanimoto-1.00 twin rate |
| `VERDICT.md` | **The decision: the published yeast numbers are superseded as evidence** |

## 12. Figures (`analysis/putida/figures/`)

PNG and PDF for each. `.v2` supersedes unsuffixed.

| Figure | Shows |
|---|---|
| `fig_model_comparison.v2` | AUROC by model and split — the headline comparison |
| `fig_roc_pr.v2` | ROC and precision–recall curves |
| `fig_dataset_composition.v2` | Chemical classes and their growth frequencies |
| `fig_chemical_space_pca.v2` | Compounds in descriptor space, coloured by activity |
| `fig_similarity_stratified.v2` | Performance against nearest-neighbour similarity |
| `fig_similarity_floor.v2` | The similarity floor imposed by each split |
| `fig_confound.v2` | Source-prior confound probe |
| `fig_pairwise.v2` | Pairwise model differences with corrected intervals |
| `fig_calibration` | Reliability diagrams |
| `fig_importance` | Descriptor-cluster importance |
| `fig_subgroup_deltas` | Model differences by chemical class |
| `si_nulls.v2`, `si_null_controls.v2` | Permutation null distributions |
| `si_leakage.v2` | Train/test similarity per split |
| `si_shepard.v2`, `si_lcmc_trace.v2` | Embedding faithfulness |
| `figure_manifest.v2.json` | Which script and data file produced each figure |
| `figure_legends.v2.md` | Draft legends |

## 13. Source data (`Data/`, `PM data/`)

Phenotype data compiled from published sources. Data tables are included; the articles
themselves are not, and are cited by DOI in `manuscript/literature/ALL_CITATIONS.md`.

| File | Source |
|---|---|
| `Data/Sacromyces/41467_2019_11581_MOESM4_ESM (1).xlsx` | Supplementary data, *Nat Commun* 10 (2019), doi:10.1038/s41467-019-11581-3 |
| `Data/ecoli/Table S2…xlsx`, `Table S3…xlsx` | *E. coli* Nissle 1917 phenotype comparison supplements |
| `Data/msystems.00923-24-s0007*.xlsx` | *mSystems* supplementary table |
| `Data/S3_Table.xls`, `Data/pcbi.1000210.s008.xls` | *PLoS Comput Biol* supplementary tables |
| `Data/Data with SMILES/` | The same tables after name-to-SMILES resolution |
| `PM data/` | Biolog PM plate layouts and the ingest script |

### `tools/name_to_smiles/` — name resolution

A standalone resolver that turns compound names into SMILES through OPSIN → PubChem → NCI
CACTUS, and carries them through to MORFEUS/xTB descriptors. Vendored from
<https://github.com/saadnaseem/IUPAC_to_SMILES>.

| File | Rows | Cols | Contents |
|---|---|---|---|
| `raw_putida.csv` | 272 | 2 | Compound name and activity label, as entered |
| `raw_putida_smiles.csv` | 244 | 4 | Distinct names; `smiles`, `source`, `error`. 217 resolved, 27 empty |
| `raw_putida_smiles_with_activity.csv` | 243 | 5 | The above with `activity` merged back |
| `raw_putida_smiles_with_activity_with_SMILES.csv` | 244 | 5 | After the 27 unresolved names were filled in; `source` stays empty for those |
| `…_morfeus_descriptors.csv` | 244 | — | Plus MORFEUS geometric descriptors |
| `…_morfeus_descriptors_with_xtb.csv` | 244 | 27 | Plus xTB electronic terms. `status`: 241 `ok`, 2 `skip_multifragment`, 1 `conformer_failed` |
| `other_identifiers/` | — | — | A typed PubChem resolver with RDKit validation and a pytest suite |

**This is not the provenance of the committed descriptor table.** The study's own resolution
path is `template_biolog/scripts/02_resolve.py` and `03_compounds.py`, which query PubChem by
name, CAS, KEGG and ChEBI and adjudicate between the routes. Canonicalizing both sets with
RDKit, 193 of the 236 parseable structures here also appear in `compound_features_morfeus.csv`;
the remaining ~40 differ, and the difference has not been characterised compound by compound.
Treat these files as an inspectable, rerunnable version of the name-to-structure step, not as
the audit trail for the manuscript's numbers. `tools/name_to_smiles/README.md` has the detail.

## 14. Documents

| File | Contents |
|---|---|
| `analysis/putida/RESULTS.md` | Narrative results |
| `analysis/putida/REPRODUCE.md` | Script order, runtimes, manifest checks |
| `analysis/putida/LIMITATIONS.md` | Numbered list of what is not established |
| `analysis/putida/VERDICT.md` | Primary-claim adjudication |
| `analysis/putida/RUBRIC_SCORES.md` | Deliverable scoring against the project rubric |
| `analysis/putida/REVIEWER_RESPONSE.md` | Responses to technical review |
| `analysis/putida/MANUSCRIPT_CHANGES.md` | Manuscript claims that changed, and why |
| `sdd/` | Specifications: requirements, plans, acceptance criteria, architecture decisions |
| `manuscript/literature/` | Manuscript working documents: verified bibliography, section drafts, table captions, citation audits |
| `environment/README.md` | Which lockfile to use for which stage |

### Manuscript working documents worth knowing about

| File | Contents |
|---|---|
| `manuscript_refs.bib` | 54 references, each verified against PubMed, each carrying its PMID and any caveat in a `note` field |
| `ALL_CITATIONS.md` | Every reference with resolvable DOI and PubMed links |
| `results_discussion_v3_condensed.md` | Current Results and Discussion draft |
| `abstract_draft.md` | Current abstract |
| `conclusion.md` | Conclusion, long and short versions |
| `table2_caption.md`, `table_s8_caption.md` | Table captions, with every parameter traced to its source file |
| `cross_organism_para.md` | The cross-organism passage and the yeast confound it has to report |
| `methods_morfeus_para.md` | Methods text for the descriptor pipeline, filled from `descriptors_manifest.json` |

---

## Manifests

Every script writes `analysis/putida/out/manifest_NN_<name>.json` recording its git commit,
whether the tree was dirty, the producer script's own SHA-256, its parameters, and the
SHA-256 of every input and output. To check that a rerun reproduced an artefact, compare
hashes rather than inspecting values.
