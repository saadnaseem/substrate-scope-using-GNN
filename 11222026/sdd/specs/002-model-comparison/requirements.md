# Requirements — 002-model-comparison (roadmap F12)

> Status: approved · Approved by: user, 2026-11-29 · Last updated: 2026-11-29
> The **what & why**. Decisions behind it: ADR-007, ADR-008.

## 1. Summary
One figure and one table that compare five models on the same 226 compounds and the same folds:
SVM, random forest and AutoML (AutoGluon) on the MORFEUS v2 descriptors, against Chemprop
(D-MPNN, graph only) and Chemprop + RDKit 2D features. Each model is scored on a random split and
on the Tanimoto-cluster (grouped) split, 25 outer folds each. The figure follows Sci. Transl. Med.
ads4699 Fig. 1: per-fold AUROC as box plots, gray = random, blue = grouped. A second and third
panel open up the AutoML model: how every model in its portfolio did on the same outer folds, and
how the weighted ensemble combined them.

## 2. Mission & roadmap link
- M2 (honest headline on a grouped split) and M4 (do 3D descriptors carry signal beyond the graph).
- Roadmap F12. Depends on F2 (spec 001: `input/folds.csv`, `input/classes_clusters.csv`).

## 3. User stories
### US-001 — Five models, two splits, one plot
As the author I want every model's per-fold AUROC on both splits in one box plot, so that a reader
sees the spread, not just a mean.
### US-002 — Inside the AutoML
As the author I want each AutoML portfolio model's outer-fold AUROC and its weight in the final
ensemble, so that I can say which model families carry the AutoML result and whether combining
them helps.
### US-003 — Survive interruptions
As the author I want a run that stops (sleep, crash, reboot) to resume from the last finished
fold, so that no finished work is lost or redone.

## 4. Functional requirements
**Models and data**
- FR-001: THE comparison SHALL contain five arms: `svm_morfeus`, `rf_morfeus`, `automl_morfeus`,
  `chemprop_graph`, `chemprop_rdkit`.
- FR-002: The three MORFEUS arms SHALL use the 39 MORFEUS v2 columns of `input/analysis_table.csv`
  (3 charge-state, 18 Boltzmann-weighted descriptors, 18 conformer SDs), the same set as the
  upstream `ag_morfeus3d` rung. `evidence_group` SHALL never be a feature.
- FR-003: Every arm SHALL be scored on split types `random` and `grouped`, 5 repeats × 5 folds,
  read from `input/folds.csv` after a hash check against `output/manifest_06_classes_splits.json`.
- FR-004: Every data-dependent step (imputation, scaling, tuning, AutoGluon preprocessing,
  Chemprop feature scaling) SHALL be fitted inside the outer training fold only.
**Tuning (equal budget, ~20 configurations per arm)**
- FR-005: SVM: RBF-kernel SVC with median imputation and standard scaling; C and gamma by
  20-draw random search, inner 5-fold CV grouped by stereo group; Platt probabilities for scoring.
- FR-006: RF: 20-draw random search over n_estimators, max_features, min_samples_leaf, max_depth
  and class_weight, same inner CV.
- FR-007: AutoML: AutoGluon with the upstream 20-model portfolio and fit settings (bag 10×3,
  stack 0, one CPU per fit), with an explicit model seed per cell.
- FR-008: Chemprop: the upstream spec-031 harness unchanged (20 TPE trials, hidden ≤ 600,
  5-member ensemble, 30 epochs, explicit PyTorch seeds).
- FR-009: Inner-CV seeds SHALL follow the upstream rule `30030 + 100·repeat + fold` (SVM, RF,
  AutoML) and the spec-031 rule (Chemprop), and be recorded per cell.
**Reuse**
- FR-010: Existing upstream Chemprop cells SHALL be reused: `chemprop_rdkit` on both splits and
  `chemprop_graph` on random, read from a pinned copy of `oof_dmpnn.csv`. `chemprop_graph` on the
  grouped split SHALL be run with the same harness, on the pinned fold file in upstream row order.
- FR-011: The unseeded upstream AutoML cells SHALL NOT be used (upstream ADR-040).
**AutoML internals**
- FR-012: Each AutoML cell SHALL save the outer-test predictions of every portfolio model and of
  the weighted ensemble, the internal validation score of each, and the ensemble weights.
**Outputs**
- FR-013: A per-fold table: arm × split × repeat × fold → AUROC, AUPRC, n_test, test prevalence.
- FR-014: A pooled table: arm × split → repeat-mean AUROC, AUPRC, MCC, balanced accuracy with
  stratified-bootstrap 95% CIs (upstream `_metrics.summarise`, 2,000 resamples).
- FR-015: Paired comparison: for each pair of arms on a split, the per-fold AUROC difference:
  mean, 95% CI and p from the Nadeau–Bengio corrected resampled t-test (repeated-CV folds share
  training data, so the plain t is anti-conservative), Wilcoxon signed-rank p as a secondary,
  Holm-corrected within a split (10 pairs) and across the grid (20 pairs). Each arm is also
  tested against the no-molecule prior on the same folds (a separate 10-test Holm family).
- FR-016: An AutoML leaderboard table: portfolio model × split → per-fold outer AUROC
  (median, IQR, min, max) and mean ensemble weight.
- FR-017: Figure: (a) box plot of per-fold AUROC, five arms × two splits, boxes 25th–75th
  percentile, whiskers min–max, every fold drawn as a point, N stated in the legend;
  the no-molecule evidence-source prior drawn as its own pair of boxes on the same folds (shaded,
  left), and a dotted line at 0.5;
  (b) AutoML portfolio models' per-fold outer AUROC, grouped split, ensemble highlighted.
  SI: the same as (a) for AUPRC.
  **Amended 2026-11-30 (user):** the former panel (c), mean ensemble weight per portfolio model,
  is dropped from the figure — it reports which member AutoGluon leaned on, a tuning detail that
  carries no claim. The numbers are unchanged and still required: mean weight in Table S5,
  per-fold weights in Table S6. `figure(..., with_weights=True)` redraws the three-panel version.
- FR-019 (added 2026-11-29 after rubric round 1; user chose scope): a permuted-label null for
  SVM, RF and AutoML on both splits: 20 shuffles of the training labels × the 5 folds of repeat 0,
  full pipeline (tuning included) re-run per shuffle, scored on the true test labels; statistic =
  mean outer-fold AUROC; p = (1 + #null ≥ observed)/(N + 1). Chemprop: the upstream 50-shuffle null
  (Chemprop + RDKit, random split, hyperparameters fixed) is reused. Chemprop graph-only and Chemprop
  on the grouped split have no null: a stated reduction (about 8 h of compute).
- FR-020 (ADR-009; NOT RUN — after ADR-010 the user did not ask for it): a second null for SVM and RF that permutes training labels only within each
  evidence source (biolog, fitness_browser, both), same shuffles, folds and statistic as FR-019, so
  the evidence-source confound cannot pass it. AutoML: stated reduction.
- FR-018: THE no-molecule evidence-source prior and majority-class baseline SHALL appear in the
  pooled table on the same folds (ADR-007).

## 5. Non-functional requirements
- NFR-001 Checkpointing: each cell (arm, split, repeat, fold) SHALL be written as soon as it
  finishes, atomically (temporary file, then rename), with its record file written last. A rerun
  of the same command SHALL skip finished cells, discard partial ones and continue.
- NFR-002 Single runner: a second launch while one is running SHALL refuse to start (lock file
  holding the PID; a stale lock from a dead PID is cleared).
- NFR-003 Keep-awake: the launch script SHALL run under `caffeinate` so the Mac does not idle-
  or system-sleep during the run.
- NFR-004 Determinism: re-running a finished SVM, RF or AutoML cell from scratch SHALL reproduce
  its predictions (AutoML checked on one cell; tolerance 1e-6).
- NFR-005 Drive hygiene: model binaries and scratch go to local disk (`~/gnn_runs/11222026/`),
  not to the Google Drive folder; only small cell records are written to Drive.
- NFR-006 Traceability: `TRACE.md` entries for the run and the summary, with hashes.

## 6. Constraints
- CON-001 `analysis/putida/` is read-only; its harness code is imported, never edited.
- CON-002 No new folds (spec 001 CON-002).
- CON-003 No dependency added: SVM/RF/AutoML in `substrate-gnn`, Chemprop in `chemprop` (ADR-008).

## 7. Interfaces & data
- `output/07_model_comparison/cells/<arm>/<cell>.json` (record, written last), `<cell>.oof.csv`,
  and for AutoML `<cell>.members.csv` (every portfolio model's outer-test scores).
- `output/07_model_comparison/per_fold.csv`, `pooled.csv`, `paired.csv`, `automl_leaderboard.csv`.
- `output/07_model_comparison/fig_model_comparison.{png,pdf}`, `si_model_comparison_auprc.{png,pdf}`.
- `output/manifest_08_model_comparison.json` (inputs, every cell record, producer and upstream-module hashes, environment versions, the AutoML portfolio as imported).

## 8. Edge cases
- EC-1 Machine sleeps or reboots mid-cell: the cell has no record file, so the rerun redoes it.
- EC-2 A record exists but a companion file is missing or its hash differs: the cell is redone.
- EC-3 A Chemprop cell finished locally but was not copied to Drive: the copy is made on resume
  without re-training.
- EC-4 A fold with one label class: cannot happen on these splits (split_summary: 0 such folds);
  the harness still aborts that cell with a message.

## 9. Out of scope
- New split types, scaffold split, leave-one-class-out (not requested for this figure).
- ChemBERTa, Attentive FP, FFN (in the reference figure; not requested).
- Interpretation (F7) and applicability domain (F8).

## 10. Decisions
- D-1 Grouped = Tanimoto clusters (ADR-008).
- D-2 Inner CV grouped by stereo group, not by Tanimoto cluster, for SVM, RF and Chemprop, as
  upstream and the Chemprop harness do; changing it for SVM/RF only would make tuning unequal
  across arms. AutoGluon's internal bagging is NOT grouped (upstream design: passing groups would
  give ~180 bag folds); its outer folds are grouped, so outer estimates are unaffected, but its
  internal selection and ensemble weights are not protected from analogue leakage.
- D-3 Pooled AUROC (repeat mean of out-of-fold AUROC) is the headline number; per-fold AUROC is
  what the box plot shows.
