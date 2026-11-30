# Requirements — 030-putida-descriptors-automl

> Status: draft · Approved by: — · Last updated: 2026-10-11
> Consumes spec 029's label table and committed folds. Does not re-derive either.

## 1. Summary
Regenerate the Morfeus 3D steric and electronic descriptors under a recorded, physically
defensible protocol, then test how well computed molecular properties predict *P. putida*
carbon-source utilization when handed to a tuned AutoGluon ensemble — against a five-rung
baseline ladder on the identical folds, with an honest outer-loop estimate and a feature-importance
analysis that survives collinearity.

Three defects in the published version must be cleared, one of them physical:

1. **The descriptors were computed on the wrong chemical species.** At the pH of a growth medium,
   carboxylic acids are anionic and amino acids zwitterionic. Computing xTB electronic descriptors
   (HOMO, LUMO, IP, EA, electrophilicity, dipole) on the neutral form is a physical error, and it
   falls hardest on organic acids and amino acids — 41% of this dataset.
2. **The AutoGluon validation score is a selection score, not a generalization estimate.** It is
   produced by the same bagged procedure that chose the model. An outer CV loop is required.
3. **The feature budget was unmatched** — 21 descriptors against the D-MPNN's ~200 RDKit features
   (`tech-stack.md` §7.5).

## 2. Mission & roadmap link
- Serves **M4** (confound-free comparison); mission principle 4 (baselines get equal effort).
- Roadmap **Phase P, FP.2**.
- Depends on: 029 (label table, folds, leakage report); ADR-018 (one protocol).
- **Blocks: 032.**

## 3. User stories

### US-001 — the descriptor model is a fair comparator, not a straw man
As the `author` I need the descriptor model to receive the same feature budget and the same tuning
effort as the D-MPNN, so that "the GNN wins" is a claim about representation rather than about
how much each model was given.
Acceptance:
- THE comparison SHALL include a descriptor model with a feature budget matched to the D-MPNN's.
- THE tuning budget SHALL be recorded for both and SHALL be equal.

### US-002 — the 3D claim is measured, not asserted
As a `reviewer` I need to know what the expensive 3D/quantum descriptors add over cheap 2D ones,
so that the cost is justified.
Acceptance:
- THE spec SHALL report 3D-only, 2D-only and 2D+3D feature sets under the identical protocol.
- THE reported claim SHALL take the form "3D adds X (95% CI) over a matched 2D budget".

### US-003 — the reported number is not the model-selection score
As a `reviewer` I need an estimate that was never used to choose a model.
Acceptance:
- THE headline metric SHALL come from an outer CV loop wrapping the entire AutoGluon fit.
- THE spec SHALL report the outer estimate, AutoGluon's internal validation score, and the gap.

### US-004 — feature importance survives collinearity
As an `engineer` I want to know which molecular properties matter, without being misled by
correlated descriptors sharing credit.
Acceptance:
- THE importance analysis SHALL cluster correlated descriptors before attributing importance.

## 4. Functional requirements

### Group A — descriptor regeneration

| ID | Requirement | Priority |
|---|---|---|
| FR-001 | THE descriptor pipeline SHALL assign a protonation state at pH 7.0 (range 6.9–7.1) before 3D embedding, using a documented tool, and SHALL set the xTB total charge accordingly. | must |
| FR-002 | THE pipeline SHALL record, per compound, the assigned protonation state and net charge in the output table. | must |
| FR-003 | THE pipeline SHALL run a **neutral-form ablation** — the full descriptor set recomputed on neutral species — and SHALL report how much the downstream metric changes, so the published run's error is quantified rather than merely corrected. | must |
| FR-004 | THE pipeline SHALL generate conformers with RDKit ETKDGv3, ≥ 200 conformers (≥ 300 for compounds with ≥ 5 rotatable bonds), RMSD-pruned at 0.5 Å, MMFF-optimised, then optimised with GFN2-xTB. | must |
| FR-005 | THE pipeline SHALL use implicit aqueous solvation (ALPB water) for the xTB step; gas-phase descriptors for charged species SHALL NOT be reported. | must |
| FR-006 | THE pipeline SHALL **Boltzmann-weight** descriptors across the conformer ensemble rather than taking the lowest-energy conformer, and SHALL emit the ensemble standard deviation of every descriptor as both an additional feature and an uncertainty estimate. | must |
| FR-007 | THE pipeline SHALL additionally emit a lowest-energy-conformer ablation so conformer-treatment sensitivity is reported. | must |
| FR-008 | THE descriptor set SHALL be restricted to descriptors defensible for compounds with no ligand attachment bond: SASA, dispersion, buried volume, pyramidalization and the xTB electronic set. Sterimol and cone angle SHALL be excluded unless an axis-definition rule is documented and published. | must |
| FR-009 | THE pipeline SHALL record the exact Morfeus, RDKit and xTB versions and every non-default parameter into a manifest. | must |
| FR-010 | WHERE a compound fails conformer generation or xTB convergence THE pipeline SHALL record the failure reason and exclude the compound from descriptor-based models **with a published count**, never emitting a partially-computed row as if complete. | must |
| FR-011 | THE spec SHALL establish, and record in the manifest, which descriptor file produced the published AUROC 0.77 — `compound.csv` (`status=ok`) or `..._morfeus_descriptors.csv` (`status=xtb_failed`) — or SHALL record that this is undeterminable. | must |
| FR-012 | THE methods text SHALL describe the descriptors actually computed; the manuscript's current claim of Sterimol, buried volume, cone angle and Fukui indices SHALL be corrected to match the emitted file. | must |

### Group B — the feature sets

| ID | Requirement | Priority |
|---|---|---|
| FR-013 | THE spec SHALL build four feature sets on the identical rows: **(a) Morfeus 3D-only**, **(b) RDKit 2D (~200)**, **(c) ECFP4 counts**, **(d) 2D + 3D combined**. | must |
| FR-014 | EVERY feature set SHALL be built inside the outer CV loop where it involves any data-dependent step (scaling, imputation, variance or collinearity filtering, feature selection). | must |
| FR-015 | THE spec SHALL report the pairwise correlation structure of the Morfeus descriptors and SHALL cluster them at |ρ| ≥ 0.8 for the importance analysis. | must |
| FR-016 | Missing descriptor values SHALL be imputed inside the outer loop only, with the strategy recorded; the 5 rows currently carrying missing values SHALL be named. | must |

### Group C — the model ladder

| ID | Requirement | Priority |
|---|---|---|
| FR-017 | THE spec SHALL run a five-rung ladder under the identical protocol and folds: **L2-regularised logistic regression on RDKit 2D** (mandatory, not courtesy), AutoGluon on RDKit 2D, gradient boosting on ECFP4, AutoGluon on Morfeus 3D, AutoGluon on 2D+3D. | must |
| FR-018 | AutoGluon SHALL be configured with `num_stack_levels=0`, `num_bag_folds=10`, `num_bag_sets=3` and `dynamic_stacking=True`, because at n≈233 a stacker layer trains on too few out-of-fold rows and is the principal overfitting route. | must |
| FR-019 | THE entire AutoGluon `fit()` SHALL be wrapped in a 5×5 repeated stratified **outer** CV using spec 029's committed folds; the outer-fold mean ± bootstrap 95% CI is the headline metric. | must |
| FR-020 | THE spec SHALL report the outer-loop estimate, AutoGluon's internal `score_val`, and the **gap between them**, as evidence of the optimism of the internal score. | must |
| FR-021 | THE tuning budget (time limit, presets, trials) SHALL be recorded and SHALL equal the budget given to the D-MPNN in spec 031 (`tech-stack.md` §7.6). | must |
| FR-022 | THE spec SHALL run on both the `combined` and `biolog_only` variants (ADR-016). | must |
| FR-023 | THE evidence-source prior comparator SHALL appear in every results table (ADR-014, ADR-016). | must |
| FR-024 | THE spec SHALL emit per-compound out-of-fold predictions for spec 032's paired statistics. | must |

### Group D — importance, calibration, honesty controls

| ID | Requirement | Priority |
|---|---|---|
| FR-025 | Feature importance SHALL be reported **per correlation cluster**, not per raw descriptor. | must |
| FR-026 | Importance SHALL use interventional TreeSHAP with an explicit background set, corroborated by leave-one-covariate-out drop-column refits; naive permutation importance SHALL NOT be reported alone. | must |
| FR-027 | WHERE TreeSHAP and drop-column refits disagree on the top features THE spec SHALL report the disagreement rather than choosing the more favourable. | must |
| FR-028 | THE spec SHALL report calibration — reliability curve and expected calibration error — for the best descriptor model (`tech-stack.md` §7.8). | must |
| FR-029 | THE spec SHALL run a label-shuffle null of ≥ 100 runs with the whole pipeline inside each shuffle, and SHALL report the null distribution. | must |
| FR-030 | THE spec SHALL report applicability domain per prediction, reusing spec 029's metrics (`tech-stack.md` §7.10). | must |
| FR-031 | EVERY metric SHALL name its split type, seed, fold count and feature budget (`tech-stack.md` §7.1, §7.5). | must |
| FR-032 | THE spec SHALL report AUROC, AUPRC with prevalence beside it, MCC, F1, precision, recall and balanced accuracy, each with a bootstrap 95% CI (B ≥ 2,000). | must |
| FR-033 | EVERY citation SHALL be verified against a primary record before entering a manuscript-bound artefact. | must |

## 5. Non-functional requirements

| ID | Requirement | Threshold | Measured by |
|---|---|---|---|
| NFR-001 | Descriptor completeness on the modelling table | ≥ 95% of rows, failures named | descriptor manifest |
| NFR-002 | Fold agreement with spec 029's manifest | 100% | hash check at fit time |
| NFR-003 | Outer-loop CV | 5×5 repeated stratified | metrics CSV |
| NFR-004 | Bootstrap resamples per CI | ≥ 2,000 | metrics CSV |
| NFR-005 | Tuning-budget parity with spec 031 | equal, both recorded | both manifests |
| NFR-006 | Descriptor regeneration runtime | ≤ 8 h CPU | `time`; checkpointed and resumable |
| NFR-007 | Label-shuffle null runs | ≥ 100 | null CSV |
| NFR-008 | Model-environment reproducibility | pinned lockfile, Python 3.12 | `requirements.lock` |

## 6. Constraints

| ID | Constraint | Source |
|---|---|---|
| CON-001 | **AutoGluon is not installed in any environment on this machine** (checked 2026-10-11). An environment build is a task of this spec. | observed |
| CON-002 | Python 3.12 for the model environment. | `tech-stack.md` §1, ADR-005 |
| CON-003 | Labels and folds come from spec 029 and are never re-derived. | ADR-018 |
| CON-004 | Feature-budget parity, or the difference is stated in the table caption. | `tech-stack.md` §7.5 |
| CON-005 | Equal tuning effort to the favoured model, with the budget reported. | `tech-stack.md` §7.6 |
| CON-006 | CPU-only, laptop-scale. The conformer + xTB step is the project's single largest compute cost and must checkpoint. | mission §8 |
| CON-007 | Raw inputs read-only. | `tech-stack.md` §3 |
| CON-008 | **Writes are confined to `analysis/putida/`.** Every other path — `Data/`, `GNN_manuscript `, `pipeline/`, `analysis/sacc/`, `compound_features_morfeus.csv` — is read-only. A path guard raises on any write outside the Phase P tree. Regenerated artefacts take new names; nothing is replaced in place. | ADR-021 (`USER`) |

## 7. Interfaces & data shapes

**Inputs**
- `analysis/putida/out/dataset_{combined,biolog_only}.csv` — from spec 029
- `analysis/putida/out/splits_*.csv`, `splits_manifest.json` — from spec 029
- `compound_features_morfeus.csv`, `pipeline/putida/tanimoto/compound.csv` — the **published**
  descriptors, read only for the reproduction comparison in FR-011, never as the new input

**Outputs (under `analysis/putida/out/`)**
- `descriptors_morfeus_v2.csv` — regenerated, with protonation state, charge, ensemble SD
- `descriptors_manifest.json` — versions, parameters, failures
- `descriptors_neutral_ablation.csv`, `descriptors_minconf_ablation.csv`
- `features_{rdkit2d,ecfp4,combined}.csv`
- `metrics_descriptors.csv`, `oof_descriptors.csv`
- `importance_clusters.csv`, `importance_shap.csv`, `importance_loco.csv`
- `calibration_descriptors.csv`, `permutation_null_descriptors.csv`
- `figures/` — importance, calibration, 2D-vs-3D comparison, correlation heatmap

## 8. Edge cases

| Case | Expected behaviour |
|---|---|
| Dimorphite-DL returns several microstates at pH 7 | Take the dominant microstate; record that alternatives existed and how many. |
| A zwitterion's net charge is 0 but it is not neutral | Record the zwitterionic form explicitly; `charge=0` must not be read as "neutral form used". |
| xTB fails to converge | Record, exclude from descriptor models with a published count; never emit a partial row. |
| A compound has 0 rotatable bonds | One conformer suffices; record that the ensemble SD is 0 by construction, not by measurement. |
| Boltzmann weights collapse onto one conformer | Report the effective ensemble size so a degenerate ensemble is visible. |
| AutoGluon's internal score exceeds the outer estimate by a wide margin | That gap is a **reportable result** (FR-020), not a bug to tune away. |
| A feature set leaves fewer rows than another after descriptor failures | Report metrics on the intersection **and** on each set's own rows; never compare across different row sets silently. |
| The outer CV's class balance breaks in a fold | Abort that fold and report, as in spec 029. |
| AutoGluon cannot be installed for Python 3.12 | Record the actual version in an ADR; do not silently use a different interpreter. |

## 9. Out of scope (non-goals)

- **Not the GNN.** That is spec 031.
- **Not the cross-model statistical comparison.** That is spec 032.
- **Not new descriptor families** — no Mordred, no ChemBERTa embeddings, no quantum DFT. The
  mission defers learned embeddings until n > 2,000.
- **Not Sterimol/cone angle** unless an axis rule is documented (FR-008).
- **Not bioactive-conformer selection.** The literature disputes whether the Boltzmann mean is the
  right summary for recognition endpoints; that dispute is reported as a limitation, not resolved.
- **Not descriptor-based mechanism claims.** A high-importance descriptor is a correlate, never a
  transporter or enzyme attribution (mission §9).
- **Not hyperparameter tuning of the logistic baseline beyond its one regularisation parameter.**

## 10. Decisions & assumptions

- `[DECIDED — ADR-018]` One protocol, identical folds, equal tuning budget.
- `[DECIDED — FR-008]` Sterimol and cone angle excluded by default; they require a ligand
  attachment bond these metabolites do not have.
- `[ASSUMED]` pH 7.0 is the right protonation reference. The Biolog assay's actual medium pH
  should be confirmed from the plate documentation — if it differs materially the assignment is
  rerun. Recorded as an open question, not a blocker.
- `[ASSUMED]` 200 conformers is adequate for this size range. The ensemble-SD output makes
  inadequate sampling visible; revisit if SD is large relative to between-compound variance.
- `[ASSUMED]` AutoGluon installs cleanly on Python 3.12. If not, ADR and record the real version.
- `[ASSUMED]` ≤ 8 h CPU for descriptor regeneration, extrapolated from ~233 compounds × ~200
  conformers × GFN2-xTB. Unverified until TG-02 runs; the step is checkpointed for this reason.

## 11. Open questions

| Question | Blocks | Owner |
|---|---|---|
| What is the actual pH of the Biolog PM1/PM2A inoculating fluid? It sets the protonation reference for every electronic descriptor. | FR-001's parameter, not the design | user |
| Should the manuscript's Morfeus methods text be corrected to the descriptors actually computed, or were Sterimol/buried-volume/Fukui descriptors computed in some other run not in this tree? | FR-012, and the methods section | user |
| Is ≤ 8 h CPU for descriptor regeneration acceptable, and is a GPU available? | NFR-006 scheduling | user |
| If the neutral-form ablation shows the published 0.77 was materially affected by the protonation error, does that become a reported finding in the manuscript or a silent correction? Recommendation: reported, per mission principle 1. | the manuscript's framing | user |

## 12. Changelog
- 2026-10-11 — created.
