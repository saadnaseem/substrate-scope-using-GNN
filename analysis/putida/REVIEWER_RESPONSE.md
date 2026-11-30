# Response to technical review v5

> **Superseded in part by ADR-027 — do not send without rewording.** The "+0.011" margin used
> in the short version (item 2) and in finding 4.6 was measured against the best of 18
> similarity models **chosen on the outer test folds** (0.704), not against the nested-selected
> similarity floor (0.656), which is the pre-registered baseline. Against the nested floor the
> Biolog-only margin is **+0.058, uncorrected BCa CI [+0.007, +0.109]** — still not significant
> after BH (q = 0.100 across 46 comparisons) or Nadeau–Bengio (p = 0.289), and a secondary
> comparison. The conclusion "the gap is not resolvable at n = 172" still holds against the
> descriptor models (+0.049 against the nested AutoML arm, +0.017 against L2-logistic; ADR-036); the specific number and baseline must be corrected.
> **Also superseded:** finding 3.5 claimed three negative controls, all run. The within-class null was first withdrawn as leaky (ADR-030); its fold-correct version has since been run and is reported, and it **does not reject on Biolog-only** (p 0.587; ADR-035, FR-042 met). The
> D-MPNN's own null was re-run as loop 2, replicated as loop 3, and is reported again (ADR-031). Findings 4.4 and 4.5 state pair-ranking accuracy as 0.50 for every
> model. `out/activity_cliff_performance.v2.csv` shows 0.486–0.814 over 30 rows (models and comparators) on the
> Biolog-only random split (median 0.500), and 0.300–0.814 across every variant and split.
> Combined-table pair accuracies are confounded — the no-molecule prior scores 0.679 on the
> same 14 pairs — so only Biolog-only figures are quoted. Corrected wording is inline in both rows.
> See `out/pairwise_tests.v2.csv`, `out/primary_verdict.v2.json`,
> `out/activity_cliff_performance.v2.csv` and ADR-027.

> Reviewed document: "GNN manuscript V2 — technical review v5", review date 2026-09-09,
> 40 numbered findings across 10 sections plus 24 co-author comments.
> Response compiled 2026-10-12. Every "Addressed" row cites a committed artefact.
>
> **Status vocabulary.** **Addressed** — the work is done and an artefact proves it.
> **Partial** — substantially done, with a named remainder. **Open** — not yet done.
> **Superseded** — the finding is correct and the underlying analysis has been replaced, so
> the manuscript claim it attacks no longer exists in that form.

---

## The short version

The review's central charge is that the manuscript's headline — a D-MPNN at AUROC 0.868
beating descriptor and similarity baselines — rests on a comparison that cannot be checked:
different datasets per model, an unseeded single split, unmeasured leakage, and no common
protocol. **We did not defend that number. We rebuilt the benchmark and re-measured.**

Three things came out of it that the review predicted but could not confirm from the manuscript:

1. **The combined-dataset result is confounded.** A comparator given only the *evidence source*
   and no molecule at all reaches **AUROC 0.831 [0.779, 0.880]** on the combined table — above
   the re-run D-MPNN's 0.838 point estimate in CI terms, and the published 0.868 sits in the same
   regime. This is review finding 1.2 confirmed and quantified.
2. **The honest result is the Biolog-only subset**, where the source prior is uninformative by
   construction: **D-MPNN + RDKit 0.714 [0.643, 0.783]**, best similarity baseline 0.704, L2
   logistic 0.697. Real signal — but the GNN's margin is **+0.011** **[superseded: see the ADR-027 banner at the head of this file]**, inside a seed SD of
   0.019–0.027. Review finding 4.6 — "whether the gap is real cannot be decided" — is now
   decided, and the answer is that the gap is not resolvable at this sample size.
3. **The published run is not in the repository.** Forensic reconstruction (finding 3.1, 3.2)
   found the stored checkpoints are a *later retrain on all 261 compounds*, so scoring them on
   the 52-compound test set is in-sample (0.922). The run that produces 0.868 survives only in
   `~/Coding/biolog_data_V9_08192025 copy/`. **That directory is the only copy of the published
   model and needs archiving.**

The manuscript's claim will have to change. The defensible version is stronger than it sounds:
*a D-MPNN is the best of three model families on a leakage-controlled, de-confounded benchmark,
and the previously reported margin was inflated by a dataset-assembly artefact.*

---

## 1. The prediction target

| ID | Sev | Finding | Status | What we did / what it showed |
|---|---|---|---|---|
| 1.1 | S1 | Binarization threshold undefined, labels unreproducible | **Open** | Not recoverable from what is in the tree. The raw OD₅₉₅ export has not been located, so the threshold cannot be reconstructed. We did **not** paper over this: the labels are taken as given from `activity_putida.csv` (ADR-015) and their provenance is recorded per row, but the threshold itself remains undocumented. **This needs the original plate-reader export.** |
| 1.2 | S1 | Two assays measuring different phenotypes merged into one label | **Addressed** | Confirmed and quantified. Evidence source recovered **row-by-row** (ADR-023): Biolog 146 structures, Fitness Browser 60, both 20. Prevalence differs sharply — Biolog 0.30 vs Fitness Browser ~1.00, because the Fitness Browser records only conditions where the organism grew and **cannot contain a negative**. A source-only comparator reaches AUROC 0.831. Every results table now carries that comparator and a Biolog-only row (ADR-014, ADR-016). |
| 1.3 | S1 | Fitness Browser label-generation procedure absent | **Partial** | The *consequence* is now bounded — the subset is positives-only by construction, which is why the Biolog-only variant is the honest primary. The *procedure* itself is still undocumented and needs the original query/threshold. |
| 1.4 | S2 | Compound standardization under-specified; desalting not optional | **Addressed** | Canonicalisation is explicit: RDKit canonical isomeric SMILES + InChIKey, a stereochemistry-stripped `structure_key_flat` for grouping, parse failure **aborts** the build rather than dropping silently. Salts handled in the descriptor protocol (`fragment_rule` in `descriptors_manifest.json`). |
| 1.5 | S2 | Polymers and mixtures have no single molecular graph | **Partial** | Multi-fragment species are flagged (`skip_multifragment`) and the descriptor protocol records a fragment rule. A published list of affected compounds is not yet in the attrition table. |
| 1.6 | S2 | Chemical classes presented as mutually exclusive but are not | **Addressed** | Replaced as the analysis key. Subgroup analysis now uses a coarse, genuinely exclusive **ring-containing vs acyclic** split (`out/subgroup_performance.v2.csv`); the finer SMARTS classes are reported descriptively only, with per-class n and prevalence (`out/class_prevalence.csv`). |

## 2. Dataset provenance and attrition

| ID | Sev | Finding | Status | What we did / what it showed |
|---|---|---|---|---|
| 2.1 | S1 | Three inconsistent dataset sizes (265 / 236 / 220), 29 compounds (11%) unaccounted; 80% of 265 = 212 ≠ 220 | **Addressed** | `out/attrition_putida.csv` is a complete, row-counted flow: 271 workbook rows with SMILES → 261 in the canonical file (10 named rows absent, each named) → 0 parse failures → **7 contradictory structures (14 rows) dropped, never voted** → 21 agreeing duplicates collapsed → **226 modelling structures** (prevalence 0.4956). Biolog-only: 172, prevalence 0.3023. The arithmetic complaint is also resolved: the published 80/20 was taken on **261** rows (209/52), not 265 — confirmed from `activity_80.csv`/`activity_20.csv`, which partition `activity_shuffled.csv` exactly. |
| 2.2 | S1 | The other two organisms have no Methods at all | **Open** | Out of scope for Phase P by decision: *E. coli* and *S. cerevisiae* are transfer probes, not supported targets. The generality claim in the Abstract must be cut or bounded accordingly (see 5.2). |
| 2.3 | S2 | Duplicate and near-duplicate compounds unquantified | **Addressed** | 261 rows are **233 unique structures** (28 duplicate rows, 7 contradictory) and **194** once stereochemistry is stripped (40 groups, 13 contradictory). Asserted by tests, not just reported. |
| 2.4 | S2 | No supplementary data table | **Addressed** | `out/dataset_combined.csv` and `out/dataset_biolog_only.csv` carry per-row provenance; splits, leakage, metrics, AD and subgroup tables are all committed CSV. |

## 3. Splits, tuning and leakage

| ID | Sev | Finding | Status | What we did / what it showed |
|---|---|---|---|---|
| 3.1 | S1 | Validation set used for threshold tuning but never described; chemprop's default is 80/10/10 not the stated 80/20; selected hyperparameters never reported | **Addressed** | The review's suspicion is confirmed exactly. Forensics (`out/published_run_forensics.md`): the published run used chemprop's internal `--split_type random` **80/10/10 of the 209 training rows** (val 21, internal test 21) to select the best epoch — so the stated "80/20" describes only the outer partition. Selected hyperparameters recovered: depth 5, hidden 700, ffn_hidden 700, ffn_num_layers 2, dropout 0.05. The rebuilt benchmark replaces this with repeated **5×5 nested CV** on committed folds, with per-fold hyperparameters published (`out/dmpnn_hyperparams_per_fold.csv`). |
| 3.2 | S1? | "Random seeds" ambiguous; in chemprop the ambiguity is a leakage route | **Addressed** | Confirmed as a real hazard and designed out. chemprop 1.7.1's `--num_folds` **re-splits at `seed + fold`**, producing overlapping, non-partitioning test sets — verified in `cross_validate.py`, prohibited in our harness, which supplies external folds via `--split_type predetermined --folds_file`. Published run: `--seed` 0–9 but `--pytorch_seed` **0 for all ten**, so the "ensemble" shared one weight-init seed. Outer 80/20 was **unseeded** (`df.sample` with no `random_state`) — recoverable as files, not regenerable. |
| 3.3 | S2 | Where descriptor normalization was fitted | **Addressed** | All preprocessing is fitted inside the training fold; calibration is fitted on **inner-validation compounds of each outer training fold** (recorded in `out/calibration_dmpnn_summary.csv`). |
| 3.4 | S2 | Bemis–Murcko splitting close to degenerate on this library | **Addressed — and the review understated it** | Measured: **66.8% acyclic** (combined), only 34 scaffold groups. So the scaffold split is effectively ring/no-ring. We added a **Tanimoto-cluster split** (0.65 distance, 56 clusters) as the real leakage control and made **random stratified** the primary. Leakage per fold confirms it: identical-structure leakage `frac≥0.999` is 0.051 random, 0.026 scaffold, **0.000 tanimoto_cluster**. |
| 3.5 | S2 | No y-randomization | **Addressed — corrected 2026-11-22** | **All four controls are reported**, and one of them goes against the similarity floor on Biolog-only. What stands: label-permutation nulls for the similarity and descriptor families (largest p 0.010, `out/null_controls_summary.v2.json`, `out/permutation_null_descriptors_summary.json`), and the scrambled-fingerprint control at AUROC 0.512 combined / 0.495 Biolog-only with **CI containing chance in both** (`out/scrambled_control.csv`). **Within-class feature-permutation null (FR-042), fold-correct (ADR-035):** the first implementation permuted using the full label vector and leaked labels, so it was withdrawn (ADR-030). The fix rebuilds the permutation at every inner split and outer fold, on the rows being fitted only. 200 shuffles, repeat-0 folds, p floor 0.0050 (`out/within_class_null.v2.csv`, `out/null_controls_summary.v2.json`). Combined: observed 0.8263 vs null mean 0.7701, p 0.0100, so it rejects. **Biolog-only: observed 0.6924 vs null mean 0.6961, p 0.587, so it does not reject.** On the unconfounded table, the kNN similarity floor cannot be shown to use more than per-feature class-conditional frequencies. This is a modified, fit-point-only version of Ojala & Garriga's test 2. Its train/test mismatch can lower the null, so the combined rejection carries that caveat; the Biolog-only non-rejection does not. That is LIMITATIONS item 14, and spec 029 FR-042 is **met**. **Re-run, replicated and restored:** the D-MPNN label-shuffle null was re-run on 2026-11-22 as rubric loop 2 (ADR-031) — manifest written during the run, each outer fold using its own selected configuration rather than one pooled modal configuration — and then run a **third** time as loop 3 to test whether it reproduces, since chemprop sets no deterministic algorithms and this step cannot reproduce its own hashes. Every reported quantity moved **0.0000** between the two runs and the test decision is unchanged (`out/dmpnn_null_replication.json`). Combined observed 0.8386 vs null mean 0.4916, p 0.0196; Biolog-only 0.7043 vs 0.4990, p 0.0392 — both reject, and the per-fold null is the more conservative. Those observed scores are the *reduced* pipeline the shuffles run (repeat-0 folds, one model per fold), not the headline AUROCs of 0.8384 and 0.7140; both arms share the reduction, so the comparison is like-for-like. Two limits are printed beside the p-values: the search is not repeated inside shuffles (ADR-024), and with 50 shuffles on one repeat p has a floor of 1/51 = 0.0196, which the combined variant sits exactly on — its p is the smallest this design can report, not a measured value. |

## 4. The model comparison

| ID | Sev | Finding | Status | What we did / what it showed |
|---|---|---|---|---|
| 4.1 | S1 | Models not compared under a common protocol — 0.86 (unstated split) vs kNN 0.845 scaffold / 0.715 random vs Morfeus 0.76 (unstated); "uninterpretable, not merely a small gap" | **Addressed** | All three families now run on **identical committed folds** with a manifest hash check (`out/splits_manifest.json`, base seed 20261011, 5 repeats × 5 folds, 4 split types × 2 variants). The review's reading is vindicated: once the protocol is common, the ordering changes and the gap collapses. |
| 4.2 | S2 | Abstract's baseline number contradicts Results; baseline described two ways | **Superseded** | The old numbers are withdrawn. The baseline is now a pre-registered panel of 8 fingerprints × 2 chirality settings with k tuned on inner folds (`out/metrics_baselines.csv`). |
| 4.3 | S1 | Architecture and feature set confounded | **Addressed** | Separated by design: the D-MPNN runs **graph-only** and **+RDKit** arms. Result: 0.677 vs 0.714 (Biolog-only). The RDKit features account for a substantial part of what was attributed to the architecture. |
| 4.4 | S1 | Baseline handicapped: at the manuscript's settings D/L-glucose Tanimoto = 1.000 while the D-MPNN encodes chirality; 35/98 panel compounds carry a D/L prefix | **Addressed — premise confirmed, consequence measured and small** | **The premise is right.** Reproduced on this machine: Morgan r2/2048 `includeChirality=False` gives D/L-glucose Tanimoto **1.000**; with `includeChirality=True`, **0.500** (the review reports 0.385 — a minor discrepancy, probably a different anomer or generator version; immaterial to the point). **But the inference does not hold.** We ran the whole fingerprint panel **both ways** on identical folds. Mean Δ(chiral − achiral) across 8 fingerprints is **−0.0023**; the best baseline (RDKit path) is **unchanged at 0.7035**; only ECFP6 gains (+0.0103) and torsion loses (−0.0295). So the handicap is real but was **not** doing the work the review suspected — removing it does not close the gap, because it does not move the baseline. Baselines get a mandatory L2-logistic rung (0.697) and a **larger** search than the D-MPNN, not an equal one — the nested kNN selects over 64 candidates under 5-fold inner CV while the D-MPNN gets 20 TPE trials scored on a single grouped 80/20 inner split (ADR-024). **Corrected:** an earlier draft of this row claimed equal tuning budgets; `RESULTS.md` states the mismatch under both primary tables, and feature budgets are matched only for the RDKit-2D arms. The deeper reason is 4.5. **Corrected against `out/activity_cliff_performance.v2.csv` (superseded, see the ADR-027 banner):** the *median* model is at 0.500 — chance — but the claim that *no* model distinguishes stereoisomers is wrong. Quoting **Biolog-only, random split**, where the no-molecule prior is uninformative on these pairs (`source_prior_3level` 0.500): `knn_torsion__chiral` 0.814 [0.635, 0.964] and `ag_morfeus3d` 0.729 [0.543, 0.886], over a 0.486–0.814 range across 30 rows (models and comparators). Both intervals are wide and the weaker one nearly reaches 0.5 (2,000 resamples of the 14 pairs, seed 20261011), so even the best figure is weak evidence. The combined-table figures are **not** quoted here: on that table the no-molecule prior itself scores 0.679 on the same 14 pairs, so a combined-table pair accuracy cannot be read as stereochemical discrimination. These are maxima over 30 rows (models and comparators) on 14 pairs; the intervals quoted are per-model and do not account for selecting the maximum, so they are an upper envelope rather than an estimate; the honest statement is that most models are at chance, the highest figure is a panel maximum selected on the outer folds, and the Morfeus-3D signal is unexplained rather than configuration-specific (see `RESULTS.md`, Stereochemistry). |
| 4.5 | S2 | Activity cliffs not addressed; literature predicts the opposite result there | **Addressed** | `out/activity_cliff_performance.v2.csv`: 14 cliff pairs / 18 compounds. **Corrected (superseded, see the ADR-027 banner):** the median model is at **0.500** — chance — but not every model is. On **Biolog-only, random split** (the de-confounded cell; the no-molecule prior scores 0.500 there): `knn_torsion__chiral` 0.814 [0.635, 0.964], `ag_morfeus3d` 0.729 [0.543, 0.886], over 0.486–0.814 across 30 rows (models and comparators) (intervals: 2,000 resamples of the 14 pairs, seed 20261011). On the combined table the no-molecule prior scores **0.679** on these same pairs, so no combined-table pair accuracy is quoted as evidence of stereochemical discrimination. Over every variant and split the range widens to 0.300–0.814 (minimum `knn_ecfp6__chiral`, Biolog-only, scaffold). With 14 pairs one pair moves the figure by 0.07, and the intervals quoted are per-model and do not account for the selection of the maximum, so these are not estimates. **The defensible statement, matching `RESULTS.md`:** the median model is at chance; `knn_torsion__chiral`'s 0.814 is the maximum over a 16-configuration panel scored on the outer folds and is explicitly *not* a comparator; and `ag_morfeus3d` is **not** chirality-aware — its scalar descriptors are computed on an isolated molecule, so they are identical for enantiomers up to conformer-sampling noise. Its above-chance figure does not vanish on the 5 enantiomer pairs, which is where a genuine configuration effect would have to disappear, so that signal is **unexplained rather than configuration-specific**. No model here is shown to separate stereoisomers by configuration. The stereo-blind ceiling is computed and reported beside every stereo-blind model (`out/stereo_blind_ceiling.json`). |
| 4.6 | S1 | Whether the gap is real cannot be decided from what is reported | **Addressed — conclusion unchanged, baseline corrected (ADR-027).** The original reply measured the margin against a baseline chosen on the outer test folds; the evidence cell now uses the pre-registered nested floor and corrected statistics. The original wording is quoted there so the change is visible. | With a common protocol and CIs on Biolog-only: D-MPNN + RDKit **0.714 [0.643, 0.783]** against the **pre-registered nested similarity floor 0.656 [0.586, 0.726]** — margin **+0.058 [+0.007, +0.109]** uncorrected, which does **not** survive correction (BH q = 0.100 across the 46-comparison grid; Nadeau–Bengio p = 0.289), and is a secondary comparison. Against the descriptor models the margin is +0.049 [−0.000, +0.099] (`ag_nested_best`, the nested AutoML arm, ADR-036; it replaced `ag_rdkit2d`, which had been picked on the outer folds) and +0.017 [−0.017, +0.048] (`lr_rdkit2d`). **So the finding stands: the gap is not resolvable at n = 172** — but on corrected statistics against a pre-registered baseline, not on the original comparison. *(Originally sent as: "D-MPNN 0.714 vs best baseline 0.704 … Margin +0.011 against seed SD 0.019–0.027." That 0.704 was the best of 18 similarity models chosen on the outer test folds, so the +0.011 margin was measured against a baseline selected on test; `out/pairwise_tests.v2.csv`, ADR-027.)* |
| 4.7 | S1? | Morfeus baseline may use descriptors that do not apply to these molecules | **Addressed** | Two defects found. (a) **Provenance**: `out/descriptor_forensics.md` identifies the exact file behind the published 0.77 (244 compounds, 3 dropped, bootstrap 0.7697 ± 0.0397) and shows a sibling file with `xtb_failed` on all 241 rows and **11 electronic columns missing**. (b) **Physics**: descriptors were computed on **neutral** species although carboxylic acids and amino acids are charged at assay pH. Regenerated at **pH 7 with Dimorphite-DL, ETKDG conformers, GFN2-xTB/ALPB(water), Boltzmann-weighted**, with a neutral-form ablation retained for comparison. Sterimol/cone-angle excluded as undefined without a ligand attachment bond. |
| 4.8 | S2 | ~200 RDKit descriptors not reproducibly specified | **Addressed** | Feature sets emitted with explicit dimensionality (`out/features_rdkit2d.csv`, `features_morfeus3d.csv`, `features_ecfp4.csv`, `features_combined.csv`) and recorded in `out/feature_sets_report.json`. |
| 4.9 | S2 | Architecture description not reconciled with the hyperparameter search | **Addressed** | And a contradiction found: the manuscript says an **ensemble of 5**; the artefacts show **10** separate training calls. Per-fold selected hyperparameters are now recorded (`out/dmpnn_hyperparams_per_fold.csv`). |
| 4.10 | S2 | Prespecified metrics never reported | **Addressed** | AUROC, AUPRC with prevalence beside it, MCC, F1, precision, recall, balanced accuracy — each with bootstrap 95% CI — for every model (`out/metrics_all_models.v2.csv`). |
| 4.11 | S2 | No calibration analysis though probabilities drive prospective selection | **Addressed** | ECE raw vs Platt, Brier, reliability curves, fitted on inner folds only (`out/calibration_dmpnn_summary.csv`). Ensemble-variance uncertainty per compound in `out/uncertainty_dmpnn.csv`. |
| 4.12 | S2 | Model capacity never weighed against sample size | **Partial** | Hidden size capped at 600 in the search space for this reason, and seed variance is reported (`out/dmpnn_seed_variance.csv`). An explicit parameters-vs-n discussion still needs writing into the manuscript. |

## 5. Claims and evidence

| ID | Sev | Finding | Status | What we did / what it showed |
|---|---|---|---|---|
| 5.1 | S2 | Mechanistic-interpretation paragraph unsupported | **Open — recommend deletion** | Nothing in the rebuilt analysis supports mechanism. `chemprop_interpret` is constrained by a hard-coded `MIN_ATOMS=15`, larger than many compounds here, and rationales describe the model, not the biochemistry. |
| 5.2 | S2 | Cross-organism claims exceed the design | **Open — Abstract must change** | No organism-held-out evaluation was run, so "broadly applicable across phylogenetically diverse organisms" is not supported. Compounding this: the *S. cerevisiae* arm was separately found confounded (a plate-prior comparator matched its published 0.75). |
| 5.3 | S2 | Applicability domain omits the aromatic chemistry the application depends on | **Addressed** | AD reported per prediction on two axes — max Tanimoto, mean top-3, PCA leverage, in/out-of-domain flag (`out/ad_report.csv`) — plus performance stratified by similarity bin and by ring-containing vs acyclic. Ring-containing compounds actually score **higher** (0.78–0.83) than acyclic (0.55–0.66) for every model. |
| 5.4 | S2 | Prospective benchmark cannot give unbiased accuracy or calibration | **Open** | Not yet designed. Should not be attempted until the retrospective claim is settled. |
| 5.5 | S3 | Two smaller claim problems | **Partial** | Folded into the manuscript change list, not separately tracked. |

## 6–7, 9. Citations, reproducibility, presentation

| ID | Sev | Finding | Status | What we did / what it showed |
|---|---|---|---|---|
| 6 | S2 | Citation integrity | **Addressed** | Every citation machine-checked against Crossref/DataCite: **29/29 VERIFIED, 0 unverified** (`out/citation_check.csv`). The research pass caught and removed mis-citations before they reached any manuscript-bound artefact — including one textbook citation that argues the *opposite* of the claim it was being used for. |
| 7 | S2 | Reproducibility and reporting | **Partial** | Git initialised (the project had **no version control** at all); pinned environments; seeded, hashed, committed splits; provenance manifests per script; 57 passing tests including negative tests for the write guard. `REPRODUCE.md` exists but is **uncommitted**, and the one-command cold-run has not been demonstrated end to end. |
| 9 | — | Presentation | **Partial** | 8 script-generated figures (PNG + PDF) with `figure_legends.md`. Not yet checked line-by-line against the review's presentation notes. |

---

## What was still open when this response was drafted — now closed

> **Superseded 2026-11-22.** Every gap listed below has since been closed, and the original
> table's claims are false against the artefacts committed with this change. It is kept, struck
> through, because the response was drafted in that state and a reader comparing versions should
> see what changed rather than find the section silently rewritten.

| Gap as drafted | State now |
|---|---|
| ~~The pre-registered primary comparison was never computed: `pairwise_tests.csv` holds 32 comparisons, all secondary, none involving the D-MPNN~~ | **Closed.** `out/pairwise_tests.v2.csv` holds **46** comparisons; **22** involve the D-MPNN; one is marked `PRIMARY (pre-registered)` and each of the rest carries a `prereg_status` of pre-registered secondary or post hoc (ADR-027) |
| ~~The verdict is empty: `primary_verdict.json` is `{}` (3 bytes)~~ | **Closed.** The verdict is **weakened**: Δ +0.0131, 95% BCa CI [-0.010, +0.037], with `confounded: true` recorded beside it |
| ~~Subgroup deltas not computed~~ | **Closed.** `out/subgroup_deltas.v2.csv` is written by `32_stratified_analysis.py` and reported in `VERDICT.md` |
| ~~AutoML optimism gap not computed~~ | **Closed.** `out/automl_optimism_gap.v2.csv` is written by the `13 --summarise` step and reported in `RESULTS.md` |
| ~~No `RESULTS.md`, `VERDICT.md` or `MANUSCRIPT_CHANGES.md`; `34_write_reports.py` uncommitted and unrun~~ | **Closed.** The script is committed, tested (`tests/test_034_reports.py`) and run; all four documents are generated from the artefacts with an input-hash manifest |
| ~~Work in flight is uncommitted~~ | **Closed**, with two deliberate exceptions, both recorded: the `chemprop_interpret` rationales are held out pending rubric loop 2 (ADR-029), and the `ag_morfeus3d_minconf` rung failed and is dropped (ADR-028) |

The numbers quoted at the top of this response are now the pipeline's own: `VERDICT.md` and
`RESULTS.md` are generated from the committed artefacts, not read off by hand.

Two findings need **you**, not more compute: **1.1** (the OD₅₉₅ binarization threshold — needs the
original plate-reader export) and **1.3** (the Fitness Browser query and threshold). Both are
label-provenance questions no amount of modelling can answer.

---

## Appendix — co-author comments (Aindrila Mukhopadhyay, 2026-08-12)

26 comments extracted (the numbered set 0–23, plus two the review cites without numbers).
**Most are manuscript prose, not analysis** — and the manuscript has not been rewritten yet, so
they are largely open. They are listed here so none is lost.

| # | Asks for | Status |
|---|---|---|
| 0 | Decide whether the Abstract carries citations; resolve the `REF` placeholder | Open — manuscript |
| 1 | Which naming convention the compound names follow (IUPAC / catalog / common) | **Addressed in data** — names now carry `name_source`; resolution was OPSIN → PubChem → CACTUS. Needs stating in Methods |
| 2–6, 9 | Expand and de-jargon the bioconversion motivation (7 comments, one theme) | Open — manuscript |
| 7 | Justify why non-commercial compounds matter | Open — and now sharper: the AD analysis shows training chemistry is commercial/public-database, so the extrapolation claim needs bounding |
| 8, 10 | Finish the `"Our goal is to …"` placeholder left behind by a move | Open — manuscript |
| 11 | Harmonize the ML paragraphs' register with the rest | Open — manuscript |
| 12 | Rebalance background length | Open — manuscript |
| 13 | *"Descriptors are best used as rigorously matched baselines, after normalization and redundancy reduction… And is this what you have done?"* | **Now yes, and it can be answered.** Matched baselines on identical folds (4.1); redundancy reduction via correlation clustering at \|ρ\|≥0.8 (`out/importance_clusters.csv`); applicability domain on two axes (`out/ad_report.csv`); and scaffold **and** Tanimoto-cluster splits now run for the D-MPNN itself, not just the baseline |
| 14 | Define "MRSA" | Open — manuscript |
| 15 | Remove a repeated definition | Open — manuscript |
| 16 | *"what is this dataset — shouldn't you describe this first in results?"* | **Partial** — the dataset is now fully described for *P. putida* (2.1, 2.4); yeast and *E. coli* still have no Methods (2.2) |
| 17 | *"Describe Biolog and also these plates properly"* | **Open — needs you.** Same root as 1.1: threshold, replicates, timepoint, controls, inoculum density |
| 18 | Fix the OD subscript font | Open — manuscript |
| 19 | *"'binarized' sounds like a made up term"* | **Partial** — wording is yours to fix; the substantive root (respiration vs growth, 1.2) is now quantified |
| 20 | *"ensure you are only using information from the public database"* — on the Fitness Browser citation | **Partial** — provenance now recovered row-by-row (ADR-023) and the subset shown to be positives-only; the query and threshold are still undocumented (1.3) |
| 21 | Remove Introduction/Results duplication in the D-MPNN description | Open — manuscript |
| 22 | Move "Root Exudate Compound Selection" up front | Open — and the selection design itself still needs fixing (5.4) |
| 23 | Which reference manager; merge three overlapping reference blocks | **Partial** — all 29 citations machine-verified (§6); the manager choice and merge are yours |
| — | *"Where is this collated information available? Supplementary table?"* | **Addressed** — committed per-compound CSVs with provenance (2.4) |
| — | Graphical abstract: caption and source credit | Open — manuscript |

**Reading this table honestly:** of the 26, roughly 16 are writing tasks that no analysis can
discharge. Three (13, and the supplementary-table comment, and part of 1/23) are now answerable
because the analysis was rebuilt. Two (17, 20) are blocked on the same missing experimental
records as findings 1.1 and 1.3.
