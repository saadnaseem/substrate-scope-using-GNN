# Mission — putida-morfeus-automl

> Status: approved (user, 2026-11-29) · Last updated: 2026-11-29
> The **why**. Amend by appending to `sdd/product/decisions.md`, never by silent rewrite.
> Scope: a standalone paper, "MORFEUS 3D descriptors → AutoML → *P. putida* growth prediction".
> Separate from the GNN manuscript governed by `../../sdd/` (ADR-001).

## 1. Pitch
A reproducible descriptors-to-AutoML study that predicts whether *Pseudomonas putida* KT2440 grows
on a compound as sole carbon source from its MORFEUS 3D steric and electronic descriptors, and
shows honestly where that prediction can and cannot be trusted.

## 2. Problem
- **Pain:** deciding whether *P. putida* can use a candidate feedstock compound currently means
  testing it on a plate, and many hydrolysate compounds cannot be bought.
- **Who has it:** metabolic engineers choosing feedstocks; chemists asking which molecular
  properties govern uptake and catabolism.
- **Current workaround:** Biolog Phenotype MicroArrays and RB-TnSeq fitness data, or genome-scale
  models that need the pathway to already be annotated.
- **Why that's inadequate:** wet assays cannot test unavailable compounds, and published ML
  models rarely show out-of-fold performance under a non-random split, a permutation baseline,
  or whether costly 3D descriptors beat free 2D ones.

## 3. Target users
### Reader / reviewer (J. Chem. Inf. Model., Digital Discovery, ACS Synth. Biol.) — primary
- Cares about: OOF metrics with spread, a named non-random split, null and trivial baselines,
  an applicability-domain statement, and proof that 3D descriptors add something.
- Will not tolerate: in-sample numbers, random splits on analogue series, undisclosed choices.

### Metabolic engineer — secondary
- Cares about: a calibrated grow / no-grow probability, and knowing when a compound is outside
  the training chemistry.

## 4. Jobs to be done (ranked)
1. As a reviewer, I need every reported metric to be out-of-fold with spread under a justified
   grouped split, so that the performance claim is credible.
2. As a reviewer, I need the MORFEUS descriptors compared against cheap 2D descriptors on the
   same folds, so that the 3D computation is justified (or shown not to be).
3. As a chemist, I need the descriptors that drive the prediction and their direction of effect,
   so that the model tells a structure–activity story.
4. As an engineer, I need to know where the model is trustworthy, so that I don't act on an
   extrapolation.
5. As the author, I need every figure and table regenerable from traced inputs, so that the paper
   survives review and deposit.

## 5. Differentiators
- **Better at:** honesty of evaluation — grouped OOF metrics, permutation null, 2D-vs-3D ablation,
  conformer-aware descriptors with per-descriptor conformer SD.
- **Deliberately worse at:** breadth — one organism, one binary endpoint, no deep-learning
  comparator.
- **Closest alternative:** generic QSAR/AutoML papers on random splits with in-sample importance.

## 6. Success metrics
| ID | Metric | Target | How measured |
|---|---|---|---|
| M1 | Reproducibility | every main and SI figure and table rebuilt by one command from a cold clone | `run_all` exits 0; output hashes match `TRACE.md` |
| M2 | Honest headline | ROC-AUC, PR-AUC, MCC, balanced accuracy reported OOF, mean ± SD across folds, grouped split | metrics table T3 |
| M3 | Null separation | permuted-label model reported beside the real one, with a permutation p-value | Fig 4c |
| M4 | 3D question answered | "MORFEUS adds X (95% CI) over RDKit 2D" stated, whichever sign X has | ablation figure |
| M5 | Trust boundary | performance vs distance-to-training reported; AD statement in text | Fig 6a |

## 7. Product principles (tie-breakers)
1. Out-of-fold or held-out numbers only, always with spread.
2. The honest split wins over the flattering one; random splits appear only as a comparison.
3. Baselines get the same folds and the same care as the headline model.
4. Unfavourable results are reported with equal prominence.
5. Every step is logged in `TRACE.md`: inputs, command, outputs, hashes.
6. Ask the user before making a scientific decision; record it in `decisions.md`.
7. One figure style everywhere: colourblind-safe palette, vector PDF/SVG, fonts ≥ 7 pt at
   final column width.

## 8. Constraints
- **Data:** 226 compounds, binary label, no replicates, no growth curves (ADR-002, ADR-004).
- **Descriptors:** reuse the existing multi-conformer MORFEUS v2 table; no recomputation (ADR-003).
- **Write isolation:** all new files live under `11222026/`; upstream files are read only.
- **Timeline / team:** [ASSUMED: one author with Claude; no fixed deadline yet].

## 9. Non-goals (mandatory)
- No continuous growth regression: the label is binary.
- No noise-ceiling panel, growth curves, plate-QC figure, or prospective wet-lab validation;
  no replicate or kinetic data exists for this set (ADR-004). Listed as limitations.
- No Biolog-only analysis; the combined set is used throughout (ADR-002).
- No GNN / D-MPNN comparison; that belongs to the GNN manuscript. [ASSUMED]
- No new descriptor computation (e.g. Sterimol B1/B5, not present in v2). [ASSUMED]
- No other organisms.

## 10. Glossary
| Term | Means |
|---|---|
| activity | binary label: 1 = grows on the compound as sole carbon source, 0 = does not |
| evidence_group | label source: `biolog`, `fitness_browser`, or `both` |
| MORFEUS v2 | `descriptors_morfeus_v2.csv`: medium-pH species, conformer ensemble, Boltzmann-weighted means with SD |
| RDKit 2D | the 200 `rd_*` descriptors in `features_combined.csv`; the cheap comparator |
| OOF | out-of-fold: a prediction made by a model that never saw that compound |
| grouped split | CV folds built so structurally similar compounds share a fold |
| AD | applicability domain: the region of chemical space where predictions are trusted |

## Assumptions
- [ASSUMED: AutoGluon is the AutoML engine, as in the prior work (`../../environment/README.md`).]
- [ASSUMED: the GNN comparison and new descriptors are out of scope.]
- [ASSUMED: no fixed submission deadline.]

## Open questions
| Question | Owner | Needed by |
|---|---|---|
| Grouped split definition: Tanimoto clusters, scaffolds, or leave-one-class-out as primary? | user | spec for the splits feature |
| Hold out an untouched test set (Fig 6b) from 226 compounds, and how large? | user | spec for the splits feature |
| Reuse the spec-029 folds from `analysis/putida/` or build new ones here? | user | spec for the splits feature |
| Target journal (sets figure dimensions)? | user | figure-style feature |

## Changelog
- 2026-11-22 — created (thin constitution, fast path).
