# Roadmap — putida-morfeus-automl

> Status: approved (user, 2026-11-29) · Last updated: 2026-11-29
> The **when**. Sizes: S (<1 day) / M (1–3 days) / L (>3 days, likely split).
> Each feature becomes one spec in `sdd/specs/NNN-slug/`. Figure numbers follow the user's
> figure plan, binary-endpoint variant (ADR-004).

## Current phase
Phase 0 — constitution drafted; no analysis run yet in `11222026/`.

## Phase 1 — Data foundation
Goal: one traced analysis table and the folds every later figure uses.
Exit criterion: `input/analysis_table.csv` and the fold file exist, are hashed in `TRACE.md`,
and pass their validation checks.

| # | Feature | Size | Serves | Depends on | Status |
|---|---|---|---|---|---|
| F1 | **Analysis table**: join `dataset_combined.csv` (name, SMILES, activity, evidence_group) with MORFEUS v2 (18 descriptors + charge state + conformer SDs) and the RDKit 2D set on `inchikey`; one row per compound (226); pinned input hashes. Also produces T1 (compound list) and T2 (descriptor definitions and settings). | S | M1, M2 | — | planned |
| F2 | **Classes and splits**: chemical-class annotation, structural clusters, grouped CV folds (primary), random folds and leave-one-class-out (comparison), optional untouched test set. | M | M2, M5 | F1 | planned |

## Phase 2 — Descriptive figures
Goal: show the data and the descriptor signal before any model.
Exit criterion: Figs 1–3 rendered from traced inputs.

| # | Feature | Size | Serves | Depends on | Status |
|---|---|---|---|---|---|
| F3 | **Fig 2 — dataset**: (a) composition by chemical class; (b) grow / no-grow balance overall and by class and evidence source; (d) chemical space PCA/UMAP of MORFEUS v2, coloured by growth, hulls per class. Panel 2c (replicates) dropped. | M | M2 | F1, F2 | planned |
| F4 | **Fig 3 — descriptor landscape**: (a) Spearman clustermap with dendrogram; (b) top descriptors vs growth (binary variant: violin/strip by class with per-descriptor AUC); (c) distributions by growth class. | M | M4 | F1 | planned |

## Phase 3 — Modelling (the core)
Goal: the headline result, its baselines, and the 2D-vs-3D answer.
Exit criterion: T3 and Fig 4 complete; ablation reported with CIs.

| # | Feature | Size | Serves | Depends on | Status |
|---|---|---|---|---|---|
| F5 | **Fig 4 — AutoML performance**: AutoGluon in an outer grouped-CV loop; OOF ROC + PR curves, confusion matrix at a stated threshold, calibration curve; leaderboard by model family with fold spread; baselines (majority class, logistic regression on 2–3 descriptors, permuted-label model); learning curve. Produces T3. | L | M2, M3 | F2 | planned |
| F6 | **Ablation and split comparison**: MORFEUS-only vs RDKit 2D vs both, same folds, with CIs; grouped vs random vs leave-one-class-out side by side. Candidate main-text panel. | M | M4, M2 | F5 | planned |

| F12 | **Model comparison** (ADR-008): SVM, RF and AutoML on MORFEUS vs Chemprop and Chemprop + RDKit; random vs Tanimoto-cluster split; 25 folds each; per-model AutoML leaderboard and ensemble weights. Spec 002. | M | M2, M4 | F2 | run complete; under review |

## Phase 4 — Interpretation and trust
Goal: turn "the model works" into a structure–activity story with a stated trust boundary.
Exit criterion: Figs 5–6 and the SI interpretation figures rendered.

| # | Feature | Size | Serves | Depends on | Status |
|---|---|---|---|---|---|
| F7 | **Fig 5 — interpretation**: SHAP beeswarm of top 10–15 descriptors (correlated descriptors handled); PDP/ICE for the top 2–3 with a data rug; 2D interaction panel only if a real interaction exists; 2–3 extreme structures annotated with measured and predicted growth. | M | M4 | F5 | planned |
| F8 | **Fig 6 — applicability domain**: OOF error vs distance to training set (descriptor kNN and Tanimoto); held-out test-set performance if F2 creates one. Panel 6c (prospective) dropped. | M | M5 | F5 | planned |
| F9 | **SI set**: conformer sensitivity (descriptor SD across conformers, from v2 `_sd` columns); AutoML search summary and runtime; per-class error breakdown. | M | M1, M5 | F5 | planned |

## Phase 5 — Packaging
Goal: a submittable figure set and deposit.
Exit criterion: one command rebuilds everything; deposit bundle ready.

| # | Feature | Size | Serves | Depends on | Status |
|---|---|---|---|---|---|
| F10 | **Fig 1 — workflow schematic** with the real counts (compounds, descriptors, conformers, models trained). Drawn last so the numbers are final. | S | M1 | F1–F9 | planned |
| F11 | **Style, run-all, deposit**: shared figure style module, `run_all` script, figure legends, data + code bundle for Zenodo/GitHub. | M | M1 | F1–F10 | planned |

## Sequencing notes
- F1 → F2 → everything: every figure reads the same table and folds.
- F5 before F6–F9: they reuse its OOF predictions and fitted models.
- The figure style (part of F11) is set up as a small shared module during F3 so all figures
  match from the start; F11 finalises it.
- F10 last: its numbers come from the finished pipeline.

## Milestones
| Date | Milestone | Hard? |
|---|---|---|
| — | none set | — |

## Not now (deferred)
| Feature | Why deferred | Revive when |
|---|---|---|
| Fig 2c noise ceiling, SI growth curves, SI plate QC | no replicate or kinetic data (ADR-004) | raw Biolog kinetics found |
| Fig 6c prospective validation | no new compounds tested | a wet-lab test of 8–12 compounds is planned |
| Biolog-only analysis | user chose combined only (ADR-002) | a reviewer asks about the source confound |
| Sterimol / new descriptors | not in MORFEUS v2 | ablation shows 3D descriptors carry signal worth extending |

## Open product questions
| Question | Blocks | Owner |
|---|---|---|
| Grouped split definition (Tanimoto clusters / scaffolds / leave-one-class-out) | F2 | user |
| Untouched test set: yes/no, size | F2, F8 | user |
| Reuse spec-029 folds or build new | F2 | user |
| Target journal (figure widths) | F11 | user |

## Changelog
- 2026-11-22 — created.
- 2026-11-29 — F12 added; GNN comparison moved out of not-now (ADR-008).
