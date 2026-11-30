# Requirements — 031-putida-chemprop-dmpnn

> Status: draft · Approved by: — · Last updated: 2026-10-11
> Consumes spec 029's label table and committed folds. Does not re-derive either.

## 1. Summary
Re-run the chemprop D-MPNN — the manuscript's headline model, published at AUROC 0.868 / AUPRC
0.871 — under the project's evaluation protocol: identical committed folds, hyperparameters tuned
inside each outer fold only, a seed ensemble, and calibration and uncertainty reported as results.

The published number rests on a **52-compound test set from a single unseeded split**, where the
bootstrap 95% CI is roughly ±0.10. Three defects must be cleared: the split cannot be regenerated;
leakage was never measured despite 28 duplicate structures and 40 collapsing stereo-groups
(ADR-017); and whether hyperparameter tuning saw the test set is not recorded.

Two findings from reading the installed chemprop 1.7.1 source change how this is run:

- **`--num_folds` does not partition the data.** `cross_validate.py` re-splits at `seed + fold`,
  producing overlapping, non-disjoint test sets. Using it would silently invalidate the CV. Folds
  must be supplied externally via `--split_type predetermined --folds_file`.
- **`--class_balance` discards majority-class data**, setting epoch length to
  `2 × min(n_pos, n_neg)`. At ~50% prevalence it buys nothing and it distorts the predicted
  probabilities that the calibration analysis depends on.

## 2. Mission & roadmap link
- Serves **M1**, **M2** (the headline claim survives or is corrected), **M3** (reproducibility).
- Roadmap **Phase P, FP.3**.
- Depends on: 029 (label table, folds, leakage report); ADR-018 (one protocol).
- **Blocks: 032**, and therefore the manuscript's central claim.

## 3. User stories

### US-001 — the headline number is regenerable
As a `reproducer` I need the reported D-MPNN metric to come from a seeded, committed partition, so
that it can be regenerated from a cold clone.
Acceptance:
- THE run SHALL consume spec 029's committed folds and SHALL record both chemprop seeds.
- THE run SHALL abort if its fold assignment does not match the committed manifest.

### US-002 — tuning never sees the test fold
As a `reviewer` I need to know the hyperparameters were not chosen using the data they are
evaluated on.
Acceptance:
- Hyperparameter search SHALL run inside each outer fold, on inner folds only.
- THE per-fold selected configuration SHALL be recorded and published.

### US-003 — the D-MPNN is not privileged over the baselines
As the `author` I need the GNN and the descriptor models to receive equal tuning budget and a
comparable feature budget, so the comparison tests representation rather than effort.
Acceptance:
- THE tuning budget SHALL equal spec 030's, and both SHALL be recorded.

### US-004 — uncertainty and calibration are results, not internals
As an `engineer` I need a probability I can act on and a flag when the compound is out of domain.
Acceptance:
- THE spec SHALL report a reliability curve, ECE and Brier score.
- Calibration SHALL be fitted on inner-fold data only.

## 4. Functional requirements

### Group A — the protocol

| ID | Requirement | Priority |
|---|---|---|
| FR-001 | THE run SHALL consume spec 029's committed folds via `--split_type predetermined --folds_file`, and SHALL NOT use `--num_folds`, whose `cross_validate.py` re-splits at `seed + fold` and produces overlapping, non-partitioning test sets. | must |
| FR-002 | THE run SHALL verify the fold-manifest hash before training and SHALL abort on mismatch (`tech-stack.md` §7.3). | must |
| FR-003 | THE evaluation SHALL be 5×5 repeated stratified cross-validation on those folds, matching specs 029 and 030 exactly. | must |
| FR-004 | Hyperparameter search SHALL run **inside each outer fold** on inner folds only, via `chemprop_hyperopt`, with the per-fold winning configuration recorded. A single global search over all data is prohibited as test leakage. | must |
| FR-005 | THE search budget SHALL be `--num_iters 20` (half random, then TPE), SHALL be recorded, and SHALL equal spec 030's budget (`tech-stack.md` §7.6). | must |
| FR-006 | THE search space SHALL be the `basic` space — depth 2–6, `ffn_num_layers` 1–3, dropout 0–0.4, hidden size 300–2400 — **capped at hidden size ≤ 600**, because the upper range is disproportionate to n≈233. | must |
| FR-007 | THE run SHALL use `--ensemble_size 5` within each fold and SHALL vary seeds across repeats, reporting mean ± SD across repeats. | must |
| FR-008 | THE run SHALL NOT use `--class_balance`: in v1.7.1 it sets epoch length to `2 × min(n_pos, n_neg)`, discarding majority-class data, and it distorts the predicted probabilities the calibration analysis depends on. At ~50% prevalence it has no rationale. | must |
| FR-009 | THE run SHALL use `--features_generator rdkit_2d_normalized` together with `--no_features_scaling`, which v1.7.1 requires (it raises `ValueError` otherwise), and SHALL record the `descriptastorus` version. | must |
| FR-010 | THE run SHALL additionally report a **graph-only** arm without RDKit features, so the contribution of the ~200 descriptors to the D-MPNN is measured rather than assumed. | must |
| FR-011 | THE run SHALL execute on both the `combined` and `biolog_only` variants (ADR-016). | must |
| FR-012 | THE run SHALL emit per-compound out-of-fold predictions for spec 032's paired statistics. | must |

### Group B — splits, and the scaffold caveat

| ID | Requirement | Priority |
|---|---|---|
| FR-013 | THE primary split SHALL be **random stratified**, because Bemis-Murcko scaffolds are degenerate on this chemotype — ~65% of compounds are acyclic and share the empty scaffold (spec 029 FR-019). | must |
| FR-014 | THE scaffold split SHALL still be reported alongside, as `tech-stack.md` §7.2 requires, **with** the artefact stating that it is effectively a ring/no-ring partition and is not evidence of scaffold generalization. | must |
| FR-015 | THE spec SHALL additionally report a **Tanimoto-cluster split** as the substantive leakage stress test, since it partitions this chemotype meaningfully where Murcko scaffolds do not. | must |
| FR-016 | EVERY reported metric SHALL name its split type, seed, fold count and feature budget. | must |

### Group C — metrics, calibration, uncertainty

| ID | Requirement | Priority |
|---|---|---|
| FR-017 | THE run SHALL use `--metric auc` with `--extra_metrics prc-auc balanced_accuracy mcc f1`, and SHALL report AUROC and MCC as the lead metrics; AUPRC SHALL be reported with its prevalence baseline stated, which is ≈0.5 here and therefore **not** the informative metric it is in the 1–5%-prevalence antibiotic literature. | must |
| FR-018 | EVERY metric SHALL carry a bootstrap 95% CI (B ≥ 2,000, seed recorded). | must |
| FR-019 | THE spec SHALL report calibration — reliability curve, ECE and Brier score — for the final model (`tech-stack.md` §7.8). | must |
| FR-020 | Calibration SHALL be fitted on **inner-fold data only**, using `--uncertainty_method classification` or `ensemble` with `--calibration_method platt`, never on the evaluation fold. | must |
| FR-021 | THE spec SHALL report ensemble-variance uncertainty per compound as a figure, not as an internal artefact (`tech-stack.md` §7.9). | must |
| FR-022 | THE spec SHALL state, with a citation, that no uncertainty-quantification method is established as consistently superior, and that the principal comparative study was regression-only. | must |
| FR-023 | THE spec SHALL report seed variance explicitly; AUROC seed SD of 0.03–0.08 is expected at this sample size, and a point estimate quoted without it is a defect. | must |
| FR-024 | THE spec SHALL report applicability domain per prediction, reusing spec 029's metrics. | must |

### Group D — interpretation, controls, reproducibility

| ID | Requirement | Priority |
|---|---|---|
| FR-025 | IF `chemprop_interpret` is run THEN its output SHALL be labelled hypothesis-generating only, and the artefact SHALL state that v1.7.1 hard-codes `MIN_ATOMS=15` — larger than many compounds in this dataset — so empty or whole-molecule rationales are expected, and that rationales are produced only for positive predictions. | must |
| FR-026 | Rationales SHALL NOT be presented as biochemical mechanism; they describe the model (mission §9). | must |
| FR-027 | THE spec SHALL run a label-shuffle null with the whole pipeline inside each shuffle, at a run count recorded in `plan.md`. | must |
| FR-028 | THE spec SHALL record both `--seed` and `--pytorch_seed` (independent in v1.7.1, both defaulting to 0). | must |
| FR-029 | THE spec SHALL archive per fold: `args.json`, all checkpoints, `--save_smiles_splits` output, the selected hyperparameter configuration, and `pip freeze`. | must |
| FR-030 | THE final record SHALL be produced on **CPU**, because chemprop v1 does not set deterministic algorithms and CUDA message-passing scatter is nondeterministic. | must |
| FR-031 | THE environment SHALL be pinned to chemprop 1.7.1; v2 is a rewrite with changed defaults and incompatible checkpoints, and SHALL NOT be substituted silently. | must |
| FR-032 | THE spec SHALL attempt to establish, from `pipeline/putida/biolog_data_V10_trained_on_all_data/` (`hyperparameters.json`, `args.json`, the checkpoints), how the published 0.868 was produced, and SHALL record what cannot be determined. | must |
| FR-033 | THE spec SHALL NOT be executed as a reproduction of 0.868, and SHALL NOT be tuned toward any target value. The published number rests on 52 compounds from an unseeded split; this spec replaces it with a defensible one, whatever its magnitude (mission principle 1, ADR-020). | must |
| FR-033a | THE spec SHALL report D-MPNN performance **by chemical subgroup** (ring-containing versus acyclic) and by similarity-to-training bin, on the identical folds, so that any representation-learning advantage can be located rather than averaged away (ADR-020, spec 032 FR-009a). | must |
| FR-034 | EVERY citation SHALL be verified against a primary record before entering a manuscript-bound artefact. | must |

## 5. Non-functional requirements

| ID | Requirement | Threshold | Measured by |
|---|---|---|---|
| NFR-001 | Fold agreement with spec 029's manifest | 100% | hash check before training |
| NFR-002 | Outer evaluation | 5×5 repeated stratified | metrics CSV |
| NFR-003 | Hyperparameter trials per outer fold | 20, recorded | per-fold hyperopt log |
| NFR-004 | Tuning-budget parity with spec 030 | equal, both recorded | both manifests |
| NFR-005 | Ensemble size within fold | 5 | `args.json` |
| NFR-006 | Bootstrap resamples per CI | ≥ 2,000 | metrics CSV |
| NFR-007 | Seed SD reported for every headline metric | present | metrics CSV |
| NFR-008 | Runtime, full nested CV on CPU | ≤ 24 h, checkpointed and resumable | `time` |
| NFR-009 | Archived artefacts per fold | args, checkpoints, splits, config, freeze | archive listing |

## 6. Constraints

| ID | Constraint | Source |
|---|---|---|
| CON-001 | chemprop 1.7.1, Python 3.11, CPU. Installed and importable. | observed; ADR-013 |
| CON-002 | `--num_folds` is prohibited; folds come from spec 029 via `--folds_file`. | FR-001 |
| CON-003 | `--class_balance` is prohibited at this prevalence. | FR-008 |
| CON-004 | Labels and folds from spec 029; never re-derived. | ADR-018 |
| CON-005 | Equal tuning budget to spec 030. | `tech-stack.md` §7.6 |
| CON-006 | CPU-only, laptop-scale; nested CV with 20 trials × 25 outer folds is the project's largest compute item and must checkpoint. | mission §8 |
| CON-007 | The MIT antibiotic-discovery protocol is a reference, not a template: its single random holdout, AUPRC-primary metric, 20-model ensembles and experimentally-validated rationales all rest on datasets 10–150× larger. Copying it here would be a defect. | research brief |
| CON-008 | **Writes are confined to `analysis/putida/`.** Every other path — `Data/`, `GNN_manuscript `, `pipeline/`, `analysis/sacc/`, `compound_features_morfeus.csv` — is read-only. A path guard raises on any write outside the Phase P tree. Regenerated artefacts take new names; nothing is replaced in place. | ADR-021 (`USER`) |

## 7. Interfaces & data shapes

**Inputs** — `analysis/putida/out/dataset_{combined,biolog_only}.csv`, `splits_*.csv`,
`splits_manifest.json` (all spec 029); `pipeline/putida/biolog_data_V10_trained_on_all_data/`
(read-only, for the FR-032 forensic reconstruction).

**Outputs (under `analysis/putida/`)**
- `out/metrics_dmpnn.csv`, `out/oof_dmpnn.csv`
- `out/dmpnn_hyperparams_per_fold.csv`, `out/dmpnn_seed_variance.csv`
- `out/calibration_dmpnn.csv`, `out/uncertainty_dmpnn.csv`
- `out/permutation_null_dmpnn.csv`, `out/published_run_forensics.md`
- `runs/{variant}__{split}__fold{k}/` — args.json, checkpoints, splits, hyperopt log
- `figures/` — calibration, uncertainty, seed variance, graph-only vs. +RDKit

## 8. Edge cases

| Case | Expected behaviour |
|---|---|
| A fold's training set has one class only after grouping | Abort that fold and report; never train on a degenerate fold. |
| `descriptastorus` fails on a compound | Record, and exclude it from the `+RDKit features` arm only — the graph-only arm still scores it. Report the differing row counts. |
| Hyperopt returns the same configuration for every fold | Report it; it is evidence the search space is uninformative at this n, which is a finding. |
| A fold's best configuration sits at a search-space boundary | Report; do not silently widen the space mid-run. |
| Seed SD exceeds the gap to the baseline | That is the headline result (FR-033) and goes to spec 032 as such. |
| `chemprop_interpret` returns empty rationales | Expected, given `MIN_ATOMS=15`. Report the empty rate; do not lower the threshold to manufacture rationales. |
| The forensic reconstruction cannot determine how 0.868 was produced | Record precisely what is undeterminable (FR-032). That is an acceptable outcome and a reportable one. |
| CPU runtime exceeds the budget | Reduce repeats before reducing trials, and record the change; tuning parity with spec 030 is the harder constraint. |

## 9. Out of scope (non-goals)

- **Not chemprop v2.** Pinned to 1.7.1 (FR-031).
- **Not pretrained or foundation-model embeddings.** Mission defers them until n > 2,000.
- **Not multi-task or multi-organism training.** Single-organism, single-task.
- **Not a 2,000-seed robustness scan.** The published methods describe one; its compute cost is
  not justified until the fold protocol is correct. Revisit after spec 032.
- **Not 20-model ensembles.** That is a deployment choice for screening 10⁷ compounds, not an
  evaluation choice at n≈233.
- **Not mechanism from rationales** (FR-026).
- **Not the cross-model comparison.** That is spec 032.

## 10. Decisions & assumptions

- `[DECIDED — FR-001]` External folds only; `--num_folds` is prohibited on source inspection.
- `[DECIDED — FR-008]` No `--class_balance` at ~50% prevalence.
- `[DECIDED — FR-013]` Random stratified is primary; scaffold is reported with its caveat;
  Tanimoto-cluster is the substantive leakage stress test.
- `[ASSUMED]` ≤ 24 h CPU for the full nested run. Unverified; the run is checkpointed because of
  it, and NFR-008 names the reduction order if the budget is exceeded.
- `[ASSUMED]` `--ensemble_size 5` is adequate. Seed variance (FR-023) makes inadequacy visible.
- `[ASSUMED]` The published checkpoints are loadable under the installed 1.7.1 and the forensic
  reconstruction is feasible. If not, FR-032's "undeterminable" path applies.

## 11. Open questions

| Question | Blocks | Owner |
|---|---|---|
| Is ~24 h CPU acceptable for the full nested run, and is a GPU available? If a GPU is used, FR-030 forces the final record back to CPU anyway. | NFR-008 scheduling | user |
| The methods section describes Bayesian hyperparameter optimisation and 2,000 seed-scan models. Was tuning done on the test split in the published run? If it cannot be established (FR-032), the manuscript's methods text must be corrected to what is actually recoverable. | the methods section | user |
| Should `chemprop_interpret` be run at all, given `MIN_ATOMS=15` exceeds many compounds in this dataset? Recommendation: run it, report the empty rate, and present nothing from it as mechanism. | FR-025, a results subsection | user |
| If the D-MPNN's controlled AUROC lands near the Tanimoto baseline, is the manuscript reframed or held for more data? Same question as spec 032's. | the manuscript's framing | user |

## 12. Changelog
- 2026-10-11 — created.
- 2026-10-11 — ADR-024: FR-004 inner loop is one grouped 80/20 split; FR-006 cap enforced by a Python TPE
  driver (CLI range is hard-coded); FR-025 corrected (`--min_atoms` default 8 overrides `MIN_ATOMS=15`);
  FR-027 null = 50 shuffles without re-tuning; secondary splits run for the `+RDKit` arm only.
