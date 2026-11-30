# Plan — 031-putida-chemprop-dmpnn

> Status: draft · Last updated: 2026-10-11

## 1. Approach

Drive chemprop 1.7.1 from an external harness that owns the folds, rather than letting chemprop
do its own splitting. This is not a stylistic preference: reading `cross_validate.py` in the
installed source shows `--num_folds` **re-splits the data at `seed + fold`**, so its "folds" are
overlapping random draws, not a partition. A model evaluated that way has test compounds that
appeared in other folds' training sets, and the resulting metric is not a cross-validation
estimate. The harness therefore supplies spec 029's committed folds through
`--split_type predetermined --folds_file`, verifies the manifest hash before each fit, and treats
chemprop as a train/predict executable.

Hyperparameter search runs **inside** each outer fold on inner folds only. The published run's
tuning provenance is unknown (FR-032), so this spec establishes its own rather than inheriting it.

Begin with TG-01, the forensic reconstruction, because it is cheap, it is not blocked on spec 029,
and it determines what the manuscript's methods section can honestly claim about the published run.

### Rejected alternatives

- **`--num_folds 5`.** Prohibited; see above. This is the single most consequential finding from
  reading the installed source.
- **One global hyperparameter search, then CV with the winner.** Standard practice in much of the
  applied literature and straightforwardly test leakage at this sample size.
- **Copy the MIT antibiotic-discovery protocol.** Their single random 80/10/10 holdout would give
  ~26 test molecules here; their AUPRC-primary metric choice follows from 1–5% prevalence, not
  this dataset's ~50%; their 20-model ensembles serve screening 10⁷ compounds. Copying it would
  import decisions whose premises do not hold.
- **`--class_balance`.** In v1.7.1 it sets epoch length to `2 × min(n_pos, n_neg)`, discarding
  majority-class data. At ~50% prevalence it has no benefit and it distorts the probabilities the
  calibration analysis depends on.
- **Scaffold split as primary.** ~65% of these compounds are acyclic and share the empty Murcko
  scaffold, so the "scaffold split" is a ring/no-ring partition. Reported, with the caveat, but
  the Tanimoto-cluster split is the real leakage stress test.
- **GPU for the final record.** chemprop v1 sets no deterministic algorithms and CUDA scatter in
  message passing is nondeterministic; the archived record is CPU.

## 2. Files to touch

| Path | Purpose |
|---|---|
| `analysis/putida/scripts/20_published_run_forensics.py` | TG-01 |
| `analysis/putida/scripts/21_dmpnn_harness.py` | TG-03…TG-05 — fold loop, hyperopt, train, predict |
| `analysis/putida/scripts/22_dmpnn_calibration.py` | TG-06 |
| `analysis/putida/scripts/23_dmpnn_uncertainty.py` | TG-07 |
| `analysis/putida/scripts/24_dmpnn_controls.py` | TG-08 |
| `analysis/putida/scripts/25_dmpnn_interpret.py` | TG-09 |
| `environment/chemprop171.lock` | TG-02 |

Read-only: `pipeline/putida/biolog_data_V10_trained_on_all_data/**` (forensics only).

## 3. Task groups

### TG-01 — forensic reconstruction of the published run *(not blocked; start now)*
- **Objective.** Establish from the stored artefacts how AUROC 0.868 was produced: the split, the
  seed, the hyperparameters, the ensemble size, whether tuning saw the test set.
- **Outputs.** `out/published_run_forensics.md`.
- **Acceptance.** Each of those six questions answered or **explicitly recorded as
  undeterminable**. "Undeterminable" is an acceptable outcome; an invented reconstruction is not.
- **Satisfies.** FR-032.

### TG-02 — environment *(not blocked)*
- **Objective.** Pin chemprop 1.7.1 + descriptastorus; confirm the
  `rdkit_2d_normalized` / `--no_features_scaling` requirement holds in this build.
- **Acceptance.** Lockfile committed; a smoke train/predict completes on a toy split.
- **Satisfies.** FR-009, FR-031, CON-001.

### TG-03 — the nested harness *(blocked on 029 TG-03)*
- **Objective.** Outer fold loop over spec 029's committed folds, hash-verified.
- **Acceptance.** `--num_folds` absent from every invocation; fold assignment byte-matches the
  manifest; a deliberate manifest mismatch aborts the run (negative test).
- **Satisfies.** FR-001…FR-003, NFR-001, NFR-002.

### TG-04 — per-fold hyperparameter search
- **Objective.** `chemprop_hyperopt`, 20 trials, basic space, hidden size capped at 600, inner
  folds only.
- **Acceptance.** A recorded winning configuration per outer fold; no search ever sees an outer
  test fold; budget recorded and equal to spec 030's.
- **Satisfies.** FR-004…FR-006, NFR-003, NFR-004.

### TG-05 — training and prediction
- **Objective.** Four arms — {+RDKit features, graph-only} × {combined, biolog_only} — ensemble
  size 5, seeds varied across repeats.
- **Acceptance.** No `--class_balance`; both seeds recorded; out-of-fold predictions emitted per
  compound; per-split metrics with bootstrap CIs.
- **Satisfies.** FR-007, FR-008, FR-010…FR-012, FR-016…FR-018, NFR-005, NFR-006.

### TG-06 — calibration
- **Objective.** Platt scaling fitted on inner-fold data only; reliability, ECE, Brier.
- **Acceptance.** No calibration parameter fitted on an evaluation fold.
- **Satisfies.** FR-019, FR-020.

### TG-07 — uncertainty and seed variance
- **Objective.** Ensemble variance per compound; seed SD per headline metric; AD reused from 029.
- **Acceptance.** Seed SD present for every headline metric; the UQ-literature caveat stated.
- **Satisfies.** FR-021…FR-024, NFR-007.

### TG-08 — controls and archival
- **Objective.** Label-shuffle null; per-fold archive.
- **Acceptance.** Archive holds `args.json`, checkpoints, `--save_smiles_splits` output, the
  hyperopt config and `pip freeze` for every fold.
- **Satisfies.** FR-027…FR-030, NFR-009.

### TG-09 — interpretation *(optional, gated on the user)*
- **Objective.** `chemprop_interpret`, labelled hypothesis-generating only.
- **Acceptance.** Empty-rationale rate reported; `MIN_ATOMS=15` caveat stated; no mechanistic
  claim made; the threshold is **not** lowered to manufacture rationales.
- **Satisfies.** FR-025, FR-026.

## 4. Sequencing

```
TG-01 ─┐
TG-02 ─┴─► TG-03 ──► TG-04 ──► TG-05 ──► TG-06 ──► TG-07 ──► TG-08 ──► TG-09?
            ▲
029 TG-03 ──┘
```

## 5. Coverage matrix

| Task group | Requirement IDs |
|---|---|
| TG-01 | FR-032, FR-033 |
| TG-02 | FR-009, FR-031, CON-001 |
| TG-03 | FR-001…FR-003, NFR-001, NFR-002 |
| TG-04 | FR-004…FR-006, NFR-003, NFR-004 |
| TG-05 | FR-007, FR-008, FR-010…FR-012, FR-013…FR-018, NFR-005, NFR-006 |
| TG-06 | FR-019, FR-020 |
| TG-07 | FR-021…FR-024, NFR-007 |
| TG-08 | FR-027…FR-030, NFR-009 |
| TG-09 | FR-025, FR-026 |
| TG-09 | FR-034 (citation verification) |

## 6. Risks

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| Nested CV (25 outer folds × 20 trials × 5 ensemble members) exceeds 24 h CPU | **High** | High | Checkpoint per fold; reduce repeats before trials and record it; tuning parity with 030 is the harder constraint |
| Seed variance swamps the difference from the baselines | **Likely at this n** | High for the narrative, zero for the spec | FR-023 and FR-033 make it the reported result |
| The published checkpoints will not load under the installed build | Medium | Low | FR-032's "undeterminable" path |
| descriptastorus fails on some metabolites | Medium | Low | Graph-only arm still scores them; report differing row counts |
| Hyperopt picks boundary configurations | Medium | Low | Report; do not widen the space mid-run |
| A reviewer expects the MIT protocol and reads deviation as weakness | Medium | Medium | CON-007 states why each deviation is required; put it in the methods, not a footnote |

## 7. Pre-registration note

This spec does **not** choose which D-MPNN arm enters spec 032's headline comparison after seeing
the baselines. The arm is fixed as the `+RDKit features` model on the primary (`random`
stratified) split of the `combined` variant, matching the published configuration as closely as
the corrected protocol allows.
