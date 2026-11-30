# To-do — 030-putida-descriptors-automl

> Status **specified, not built** · Last updated 2026-10-11
> Task-group detail lives in `plan.md`; evidence lives in `validation.md`.

## Can start now (not blocked on 029)

- [ ] **TG-01** — build the Python 3.12 model environment with AutoGluon
      - AutoGluon is NOT installed in any environment on this machine. Record the resolved
        version in an ADR if 3.12 does not work.
- [ ] **TG-02** — descriptor regeneration: protonation at pH 7 → ETKDGv3 conformers → GFN2-xTB
        with aqueous solvation → Boltzmann-weighted descriptors + ensemble SD
      - The published descriptors were computed on NEUTRAL species. Carboxylates are anionic and
        amino acids zwitterionic at assay pH — 41% of this dataset. Checkpointed; ~8 h CPU.
- [ ] **TG-03** — neutral-form and lowest-conformer ablations
      - Quantifies how much the published 0.77 was affected by the protonation error.

## Blocked on 029 (label table + folds)

- [ ] **TG-04** — build the four feature sets (Morfeus 3D, RDKit 2D, ECFP4, 2D+3D)
- [ ] **TG-05** — the five-rung model ladder, outer 5×5 CV wrapping every AutoGluon fit
      - L2-logistic on RDKit 2D is MANDATORY, not courtesy: it matches AutoML on most
        datasets under 500 samples.
- [ ] **TG-06** — report the outer estimate, AutoGluon's internal score, and the GAP between them
- [ ] **TG-07** — feature importance by correlation cluster: interventional TreeSHAP + LOCO
      - Naive permutation importance on collinear descriptors is unreliable and is not reported alone.
- [ ] **TG-08** — calibration, label-shuffle null, applicability domain, out-of-fold predictions

## Blocked on the user

- Actual pH of the Biolog PM1/PM2A inoculating fluid — sets the protonation reference.
- Correct the manuscript's Morfeus methods text (it claims Sterimol/buried volume/cone
  angle/Fukui; the file has none of them), or locate the run that computed them.
- Is ~8 h CPU acceptable? Is a GPU available?
- If the neutral-form ablation shows the published number was materially affected: reported
  finding or silent correction? Recommendation: reported.
