# Plan — 030-putida-descriptors-automl

> Status: draft · Last updated: 2026-10-11

## 1. Approach

Two independent tracks that join at TG-04.

- **Track A (TG-01…TG-03) — descriptors.** Rebuild the Morfeus descriptors under a recorded,
  physically defensible protocol: protonation at assay pH, conformer ensemble, aqueous xTB,
  Boltzmann weighting. Not blocked on spec 029, so it starts immediately — it is also the
  longest-running step in Phase P and belongs on the critical path early.
- **Track B (TG-04…TG-08) — modelling.** The five-rung ladder under an outer CV loop on spec
  029's folds.

**Rationale.** The published descriptors were computed on neutral species. For a dataset that is
41% organic acids and amino acids — anionic and zwitterionic respectively at assay pH — the
electronic descriptors (HOMO, LUMO, IP, EA, electrophilicity, dipole) describe a species that is
not present in the experiment. This is a physical error, not a tuning choice, and it cannot be
corrected after the fact. The neutral-form ablation (TG-03) exists so the size of the published
error is reported rather than quietly fixed.

### Rejected alternatives

- **Reuse `compound.csv`'s descriptors.** They carry no record of protonation, conformer
  treatment or solvation, and the sibling file's rows are marked `xtb_failed`. An unreproducible
  feature matrix cannot support a reported number.
- **Lowest-energy conformer only.** Cheaper, and the standard shortcut, but 3D steric descriptors
  vary substantially across conformers; Boltzmann weighting is the documented best practice and
  the ensemble SD is itself a useful feature. The lowest-conformer ablation (TG-03) keeps the
  comparison available.
- **Skip the 2D arm.** It is the whole point: without a matched 2D budget there is no way to say
  what the expensive 3D descriptors bought.
- **Trust AutoGluon's `score_val`.** It is a model-selection score produced by the same bagged
  procedure that chose the model. Reporting it as generalization performance is the defect this
  spec exists to remove.
- **Use stacking (`num_stack_levels≥1`).** At n≈233 a stacker layer trains on too few out-of-fold
  rows; it is the principal overfitting route at this sample size.

## 2. Files to touch

| Path | Purpose |
|---|---|
| `analysis/putida/scripts/10_descriptors.py` | TG-02 — protonation → conformers → xTB → Boltzmann |
| `analysis/putida/scripts/11_descriptor_ablations.py` | TG-03 — neutral-form, lowest-conformer |
| `analysis/putida/scripts/12_feature_sets.py` | TG-04 — the four feature matrices |
| `analysis/putida/scripts/13_automl_ladder.py` | TG-05, TG-06 — outer CV + the five rungs |
| `analysis/putida/scripts/14_importance.py` | TG-07 — clusters, TreeSHAP, LOCO |
| `analysis/putida/scripts/15_descriptor_controls.py` | TG-08 — calibration, null, AD |
| `environment/model-py312.lock` | TG-01 — the pinned environment |

Read-only: `compound_features_morfeus.csv`, `pipeline/putida/tanimoto/compound.csv`,
`pipeline/putida/SMILES/*morfeus_descriptors.csv` — for the FR-011 forensic comparison only.

## 3. Task groups

### TG-01 — the model environment *(not blocked; start now)*
- **Objective.** Python 3.12 with AutoGluon, RDKit, xtb, morfeus, a protonation tool, pinned.
- **Acceptance.** `import autogluon.tabular` succeeds; lockfile committed; versions recorded.
  If AutoGluon will not install on 3.12, record the resolved interpreter in an ADR rather than
  silently using another.
- **Satisfies.** CON-001, CON-002, NFR-008.

### TG-02 — descriptor regeneration *(not blocked; the long pole)*
- **Objective.** The full protocol, checkpointed and resumable.
- **Acceptance.** Every compound carries protonation state, net charge, Boltzmann-weighted
  descriptors and ensemble SD; failures recorded with reasons; manifest holds every version and
  non-default parameter; ≥95% completeness or the shortfall named.
- **Satisfies.** FR-001…FR-010, NFR-001, NFR-006.

### TG-03 — ablations
- **Objective.** Neutral-form and lowest-conformer descriptor sets for comparison.
- **Acceptance.** Both emitted on identical rows; the downstream metric delta is reported.
- **Satisfies.** FR-003, FR-007.

### TG-04 — feature sets *(blocked on 029 TG-01)*
- **Objective.** Morfeus 3D, RDKit 2D, ECFP4 counts, 2D+3D — every data-dependent step inside the
  outer loop.
- **Acceptance.** No scaler, imputer or selector is fitted outside a training fold; correlation
  clusters at |ρ| ≥ 0.8 emitted; the 5 missing-value rows named.
- **Satisfies.** FR-013…FR-016.

### TG-05 — the ladder *(blocked on 029 TG-03)*
- **Objective.** Five rungs, outer 5×5 CV on committed folds, both variants.
- **Acceptance.** L2-logistic present; AutoGluon configured per FR-018; fold-manifest hash
  verified before every fit; tuning budget recorded and equal to spec 031's.
- **Satisfies.** FR-017…FR-019, FR-021…FR-024.

### TG-06 — the optimism gap
- **Objective.** Report the outer estimate, `score_val`, and the gap.
- **Acceptance.** All three present per rung. A large gap is a **result**, not a defect to tune away.
- **Satisfies.** FR-020.

### TG-07 — importance
- **Objective.** Per-cluster importance by interventional TreeSHAP plus LOCO drop-column refits.
- **Acceptance.** No raw-descriptor permutation importance reported alone; TreeSHAP/LOCO
  disagreements reported rather than resolved in favour of the nicer story.
- **Satisfies.** FR-025…FR-027.

### TG-08 — controls
- **Objective.** Calibration, label-shuffle null, applicability domain, out-of-fold predictions.
- **Acceptance.** Reliability curve and ECE present; ≥100 shuffles with the pipeline inside each;
  AD reused from spec 029; every metric names split, seed, folds and feature budget.
- **Satisfies.** FR-028…FR-032, NFR-007.

## 4. Sequencing

```
TG-01 ──► TG-02 ──► TG-03 ──┐
                            ├──► TG-04 ──► TG-05 ──► TG-06 ──► TG-07 ──► TG-08
029 TG-01 + TG-03 ──────────┘
```

## 5. Coverage matrix

| Task group | Requirement IDs |
|---|---|
| TG-01 | CON-001, CON-002, NFR-008 |
| TG-02 | FR-001…FR-002, FR-004…FR-006, FR-008…FR-011, NFR-001, NFR-006 |
| TG-03 | FR-003, FR-007 |
| TG-04 | FR-013…FR-016 |
| TG-05 | FR-017…FR-019, FR-021…FR-024, FR-012, NFR-002…NFR-005 |
| TG-06 | FR-020 |
| TG-07 | FR-025…FR-027 |
| TG-08 | FR-028…FR-033, NFR-007 |

## 6. Risks

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| xTB with solvation on ~233 × 200 conformers exceeds the 8 h budget | Medium-high | Medium | Checkpointed and resumable; reduce conformer count for rigid molecules first and record the change |
| Protonation assignment is wrong because the assay pH is unknown | Medium | High — it is the premise of the correction | Open question to the user; run at pH 7.0 with the neutral ablation as the bound |
| AutoGluon will not install on Python 3.12 | Medium | Low | ADR the resolved version; do not switch interpreters silently |
| The 3D descriptors add nothing over 2D | **Likely** | Low for the spec, high for the narrative | That is the measurement FR-013 exists to make; report the delta with its CI |
| TreeSHAP and LOCO disagree | Medium | Low | FR-027 requires reporting the disagreement |
| Descriptor failures leave feature sets with different row counts | Medium | Medium | Edge-case rule: report on the intersection and on each set's own rows |

## 7. Pre-registration note

The rung that becomes "the descriptor model" in spec 032's headline comparison is fixed as the
best rung **by outer-fold performance within this spec**, chosen without reference to spec 031's
results.
