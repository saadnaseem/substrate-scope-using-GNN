# Validation — 030-putida-descriptors-automl

> Status: draft · Last updated: 2026-10-11
> **Nothing in this spec has been run.** Every verdict below is ⬜ and is filled in only
> from pasted real output, never from expectation.

Verdict symbols: ⬜ not run · ✅ pass · ❌ fail · ⚠ partial or accepted exception.

## 1. Definition of done

- [ ] The Python 3.12 + AutoGluon environment exists and is pinned.
- [ ] Descriptors regenerated with protonation at assay pH, conformer ensemble, aqueous xTB and Boltzmann weighting.
- [ ] Neutral-form and lowest-conformer ablations reported, quantifying the published run's protonation error.
- [ ] Four feature sets built, every data-dependent step inside the outer loop.
- [ ] The five-rung ladder run on spec 029's committed folds, both variants.
- [ ] The outer estimate, AutoGluon's `score_val`, and the gap between them all reported.
- [ ] Importance reported per correlation cluster by TreeSHAP and LOCO; no naive permutation importance alone.
- [ ] Calibration, label-shuffle null and applicability domain reported.
- [ ] Every metric names its split, seed, fold count and feature budget.

## 2. Traceability matrix

| ID | Requirement (short) | Task group | Check | Type | Verdict | Evidence |
|---|---|---|---|---|---|---|
| FR-001 | protonation at pH 7 before embedding | TG-02 | CK-01 | automated | ⬜ | |
| FR-002 | protonation state and net charge recorded | TG-02 | CK-01 | automated | ⬜ | |
| FR-003 | neutral-form ablation | TG-03 | CK-02 | automated | ✅ | Run 2026-11-22. Descriptors recomputed on neutral species (`out/descriptors_neutral_ablation.csv`); downstream change reported as the paired `ag_morfeus3d` vs `ag_morfeus3d_neutral` rows of `out/pairwise_tests.v2.csv` (random split, 5x5, BCa, B = 2,000, seed 20261011): ΔAUROC (pH 7 − neutral) −0.016 [−0.054, +0.021] combined, −0.047 [−0.108, +0.012] Biolog-only. Neither interval excludes 0. Labelled post hoc in VERDICT.md. |
| FR-004 | ETKDGv3 conformers, pruned, MMFF then xTB | TG-02 | CK-03 | automated | ⬜ | |
| FR-005 | aqueous implicit solvation | TG-02 | CK-03 | automated | ⬜ | |
| FR-006 | Boltzmann weighting + ensemble SD | TG-02 | CK-04 | automated | ⬜ | |
| FR-007 | lowest-conformer ablation | TG-03 | CK-02 | automated | ❌ | **Not met.** The lowest-conformer descriptor table exists (`out/descriptors_minconf_ablation.csv`), but the model-level ablation (`ag_morfeus3d_minconf`) failed in all 50 cells with `KeyError` on the ensemble-SD columns (`runs/logs/13_ag_ablations.log`) and produced no metric. ADR-028 dropped the rung rather than repairing it, so conformer-treatment sensitivity is **unreported**. This is a must that is not discharged, recorded here and not caveated (ADR-028 says the question is unanswered). |
| FR-008 | Sterimol/cone angle excluded or axis rule documented | TG-02 | CK-05 | automated | ⬜ | |
| FR-009 | versions and parameters in a manifest | TG-02 | CK-06 | automated | ⬜ | |
| FR-010 | failures recorded; no partial rows | TG-02 | CK-07 | automated | ⬜ | |
| FR-011 | which file produced the published 0.77 | TG-02 | CK-08 | automated | ⬜ | |
| FR-012 | methods text corrected to descriptors actually computed | TG-02 | CK-08 | automated | ⬜ | |
| FR-013 | four feature sets | TG-04 | CK-09 | automated | ⬜ | |
| FR-014 | data-dependent steps inside the outer loop | TG-04 | CK-10 | automated | ⬜ | |
| FR-015 | correlation clusters at |rho|>=0.8 | TG-04 | CK-11 | automated | ⬜ | |
| FR-016 | imputation inside the loop; 5 rows named | TG-04 | CK-10 | automated | ⬜ | |
| FR-017 | five-rung ladder incl. mandatory L2-logistic | TG-05 | CK-12 | automated | ⬜ | |
| FR-018 | num_stack_levels=0, bagging config | TG-05 | CK-13 | automated | ⬜ | |
| FR-019 | outer 5x5 CV wrapping every fit | TG-05 | CK-14 | automated | ⬜ | |
| FR-020 | outer estimate, score_val, and the gap | TG-06 | CK-15 | automated | ⬜ | |
| FR-021 | tuning budget recorded, equal to spec 031 | TG-05 | CK-16 | automated | ⬜ | |
| FR-022 | both dataset variants | TG-05 | CK-14 | automated | ⬜ | |
| FR-023 | evidence-source prior in every table | TG-05 | CK-17 | automated | ⬜ | |
| FR-024 | out-of-fold predictions emitted | TG-05 | CK-18 | automated | ⬜ | |
| FR-025 | importance per correlation cluster | TG-07 | CK-19 | automated | ⬜ | |
| FR-026 | interventional TreeSHAP + LOCO | TG-07 | CK-19 | automated | ⬜ | |
| FR-027 | TreeSHAP/LOCO disagreement reported | TG-07 | CK-20 | automated | ⬜ | |
| FR-028 | calibration: reliability + ECE | TG-08 | CK-21 | automated | ⬜ | |
| FR-029 | label-shuffle null, >=100 runs | TG-08 | CK-22 | automated | ⬜ | |
| FR-030 | applicability domain per prediction | TG-08 | CK-23 | automated | ⬜ | |
| FR-031 | every metric names split/seed/folds/budget | TG-08 | CK-24 | automated | ⬜ | |
| FR-032 | full metric set with bootstrap CIs | TG-05 | CK-25 | automated | ⬜ | |
| FR-033 | citations verified | TG-08 | CK-26 | automated | ⬜ | |
| NFR-001 | descriptor completeness >=95%, failures named | — | CK-07 | automated | ⬜ | |
| NFR-002 | fold agreement with spec 029 manifest | — | CK-14 | automated | ⬜ | |
| NFR-003 | outer loop is 5x5 repeated stratified | — | CK-14 | automated | ⬜ | |
| NFR-004 | >=2,000 bootstrap resamples | — | CK-25 | automated | ⬜ | |
| NFR-005 | tuning-budget parity with spec 031 | — | CK-16 | automated | ⬜ | |
| NFR-006 | descriptor regeneration <= 8 h, resumable | — | CK-27 | automated | ⬜ | |
| NFR-007 | >=100 label-shuffle runs | — | CK-22 | automated | ⬜ | |
| NFR-008 | pinned lockfile, Python 3.12 | — | CK-28 | automated | ⬜ | |

Every FR and NFR appears in at least one check. No check exists without a requirement.

## 3. Checks

| ID | Command / procedure | Pass condition |
|---|---|---|
| CK-01 | inspect `descriptors_morfeus_v2.csv` | `protonation_state` and `net_charge` non-null for every row; charged species present for carboxylic acids |
| CK-02 | inspect the two ablation files | both emitted on identical rows; the downstream metric delta reported with a CI |
| CK-03 | inspect `descriptors_manifest.json` | conformer method, count, prune RMSD, optimiser and solvation model all recorded |
| CK-04 | inspect `descriptors_morfeus_v2.csv` | a `*_sd` column per descriptor; effective ensemble size recorded |
| CK-05 | schema check | no Sterimol or cone-angle column, or an axis-definition rule is present in the manifest |
| CK-06 | inspect manifest | morfeus, rdkit, xtb and protonation-tool versions pinned |
| CK-07 | inspect manifest failure list | every failure has a reason; completeness >= 95% or the shortfall is named |
| CK-08 | inspect `descriptors_manifest.json` provenance section | states which published file produced 0.77, or records it as undeterminable; methods-text correction noted |
| CK-09 | inspect `features_*.csv` | four sets present with dimensionality recorded |
| CK-10 | code inspection of `12_feature_sets.py` + `13_automl_ladder.py` | no scaler, imputer or selector fitted outside a training fold; the 5 missing-value rows named |
| CK-11 | inspect `importance_clusters.csv` | clusters formed at |rho| >= 0.8; membership listed |
| CK-12 | inspect `metrics_descriptors.csv` | all five rungs present, L2-logistic among them |
| CK-13 | inspect the AutoGluon fit config | num_stack_levels=0, num_bag_folds=10, num_bag_sets=3, dynamic_stacking=True |
| CK-14 | run `13_automl_ladder.py` | fold-manifest hash verified before each fit; 5x5 outer folds; both variants |
| CK-15 | inspect `metrics_descriptors.csv` | outer estimate, score_val and the gap all present per rung |
| CK-16 | compare budget fields in the 030 and 031 manifests | equal, and both recorded |
| CK-17 | inspect `metrics_descriptors.csv` | evidence-source prior row present |
| CK-18 | inspect `oof_descriptors.csv` | one prediction per compound per repeat per rung |
| CK-19 | inspect `importance_shap.csv` and `importance_loco.csv` | both present and reported per cluster; no raw-descriptor permutation importance reported alone |
| CK-20 | inspect the importance section of the report | any TreeSHAP/LOCO disagreement on top features is stated |
| CK-21 | inspect `calibration_descriptors.csv` | reliability curve bins and ECE present |
| CK-22 | run `15_descriptor_controls.py` | >= 100 shuffles with the whole pipeline inside each; null distribution emitted |
| CK-23 | inspect AD output | reuses spec 029 metrics; fingerprint named |
| CK-24 | schema check on every metrics CSV | split, seed, fold count and feature budget non-null in every row |
| CK-25 | inspect `metrics_descriptors.csv` | AUROC, AUPRC+prevalence, MCC, F1, precision, recall, balanced accuracy, each with a CI and B recorded |
| CK-26 | citation verification pass | every citation resolves to a primary record |
| CK-27 | `time python 10_descriptors.py` | <= 8 h; a killed run resumes from checkpoint without recomputation |
| CK-28 | `pip freeze` against the lockfile | matches; Python 3.12 or the ADR-recorded alternative |

## 4. Manual verification script

1. Open `descriptors_morfeus_v2.csv`. Pick three carboxylic acids and confirm the net charge is -1, not 0. This single check is what distinguishes the corrected descriptors from the published ones.
2. Compare the headline metric between the corrected and neutral-form ablations. Whatever the delta, it belongs in the manuscript (requirements SS11).
3. Open the importance report. Confirm you can state what each top cluster means chemically; a cluster you cannot name is not an interpretable result.
4. Confirm the L2-logistic rung is present and was not quietly dropped for underperforming.

## 5. Non-functional checks

| NFR | How verified | Verdict |
|---|---|---|
| NFR-001 | CK-07 | ⬜ |
| NFR-002 | CK-14 | ⬜ |
| NFR-003 | CK-14 | ⬜ |
| NFR-004 | CK-25 | ⬜ |
| NFR-005 | CK-16 | ⬜ |
| NFR-006 | CK-27 | ⬜ |
| NFR-007 | CK-22 | ⬜ |
| NFR-008 | CK-28 | ⬜ |

## 5b. Rubric scores (ADR-019 · `sdd/standards/rubric.md`)

Every deliverable in this spec is scored 1–5 on validity, rigour, reproducibility, honesty and
communication. **The score is the minimum across dimensions.** Below 4 on any dimension triggers
the improvement loop: diagnose, change the method, re-run, re-score. Scores are appended, never
overwritten, so the trajectory stays visible. After three failed loops the shortfall is declared
irreducible and published as a named limitation.

| Deliverable | Loop | Validity | Rigour | Reproducibility | Honesty | Communication | Score (min) | Verdict |
|---|---|---|---|---|---|---|---|---|
| _(one row per experiment, analysis and figure; filled at execution)_ | 1 | ⬜ | ⬜ | ⬜ | ⬜ | ⬜ | ⬜ | ⬜ |
| AutoGluon descriptor ladder (`13`), incl. `ag_morfeus3d_neutral` and the added `ag_rdkit2d` Biolog-only cells | 1 | ⬜ | ⬜ | ⬜ | ⬜ | ⬜ | ⬜ | **unscored (2026-11-22)**: run, but not yet scored by its author and a reviewer (rubric §4). Barred from the manuscript until scored; see `analysis/putida/RUBRIC_SCORES.md` "Deliverables not yet scored". |
| AutoGluon descriptor ladder (`13`), incl. `ag_morfeus3d_neutral` and the added `ag_rdkit2d` Biolog-only cells — **author score, 2026-11-29** | 1 | 4 | 4 | 4 | 4 | 4 | **4** | Supersedes the unscored row above. **D1 = 4**: the evidence-source confounder is measured by a comparator in the same table (`source_prior_3level`), not merely argued — but on the combined table that prior *explains* the ladder's result (its CI contains every AutoGluon point), so the ladder's valid reading is the Biolog-only one, and that restriction is stated in prose rather than enforced by the design. **D2 = 4**: 5×5 repeated CV on the committed folds, the nested rung selects on inner folds only, bootstrap CIs, leakage measured per fold — with **two** reductions, both recorded: the ladder has no label-permutation null of its own (a fixed-configuration LightGBM on the same features stands in, ADR-025) and it ran on the primary split only, so it has no leakage-stress split. Rubric D2 = 4 allows *one* reduced element; a stricter reading of two gives 3, and that disagreement is recorded here rather than resolved in the ladder's favour. **D3 = 4**: one command from committed inputs with seeds and an input-hash manifest, but second-run output-hash equality is not demonstrated for a bagged portfolio. **D4 = 4**: the `ag_morfeus3d_minconf` rung that failed in all 50 cells is reported as FR-007 ❌, and the ladder's higher unscored value is disclosed rather than hidden. **D5 = 4**: split, folds, seed, n and prevalence are in the metrics table and the legends; the tuning-budget mismatch is in the `tuning_budget` column and in two figure legends. |
| AutoGluon descriptor ladder (`13`) — **adversarial re-score, 2026-11-29 · this is the score that stands** | 1 | 4 | 4 | **3** | 4 | 4 | **3** | **Fails D3 (rubric §4: the lower of author and re-score stands).** `fit_ag` (`13_automl_ladder.py`) took a `seed` argument and **never used it**, while every one of the 200 cell JSONs recorded `inner_seed` as though it governed the fit — verified by reading the function, not taken on the reviewer's word. The cells therefore cannot be reproduced by seed, and the recorded seed was misleading. `manifest_13_automl_ladder.v2.json` also hashes only `splits_manifest.json`, not the feature tables, so a stale feature table would be invisible, and no replication artefact exists for the AutoGluon cells (contrast `dmpnn_null_replication.json`, which is exactly what the D-MPNN null had to produce to leave 3). **Fixed in code:** the misleading parameter is gone and each cell now records `ag_fit_seeded: False` plus a note that `n_models_trained` counts the weighted ensemble (21, against a "20-model portfolio"). **Not fixed:** seeding AutoGluon needs a re-run of all 200 cells (~10 h, owner `USER`, ADR-040), so **this deliverable stays below the bar and out of the manuscript** — `UNSCORED_MODELS` in `34_write_reports.py` keeps every AutoGluon number out of `MANUSCRIPT_CHANGES.md` and marks every RESULTS/VERDICT row. |

## 6. Review checklist

- [ ] No descriptor was computed on a species absent from the assay.
- [ ] No preprocessing step was fitted outside a training fold.
- [ ] AutoGluon's internal score is never presented as generalization performance.
- [ ] The feature budget is stated for every row of every table.
- [ ] The evidence-source prior and the biolog_only variant appear everywhere.
- [ ] No naive permutation importance is reported on collinear descriptors.

## 7. Merge criteria

- Every check in §3 passes, with real pasted output.
- The traceability matrix has no ⬜ and no ❌.
- The manual verification script has been walked by a human.
- Every deliverable scores ≥ 4 on all five rubric dimensions, or carries a published irreducible-limitation note after three loops (ADR-019).

## 8. Sign-off

| Role | Name | Date | Verdict |
|---|---|---|---|
| Author | — | — | — |
| Reviewer | — | — | — |
