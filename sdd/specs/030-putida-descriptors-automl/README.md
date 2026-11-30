# 030-putida-descriptors-automl

> Phase **P.2** · Size **L** · Status **specified, not built** · Last updated 2026-10-11

## Mission

Test whether *computed molecular properties* — 3D steric and electronic descriptors from Morfeus,
plus RDKit 2D descriptors and ECFP counts — predict *P. putida* carbon-source utilization when
handed to a tuned AutoML ensemble, and determine which properties carry the signal.

## Why now

This is the manuscript's middle method (published AUROC 0.77) and the one the GNN claim is argued
against. Two problems make the published number unusable as a comparator:

1. **Feature-budget mismatch.** The D-MPNN received ~200 RDKit 2D features on top of the learned
   graph representation; the AutoML model received 21 Morfeus descriptors. `tech-stack.md` §7.5
   forbids comparing them without stating this, and the honest fix is to give the descriptor model
   the same ~200 features and report both.
2. **The validation estimate is optimistic.** AutoGluon's internal validation score is produced by
   the same bagged/stacked procedure it uses to select models, so it is not an unbiased estimate
   of generalization. An outer CV loop is required.

## Serves

- mission **M4** (confound-free comparison), principle 4 (baselines get equal effort)
- ADR-018 (one protocol); `tech-stack.md` §7.5, §7.6
- **Blocked by:** 029 (label table and folds) · **Blocks:** 032

## Known environment gap

**AutoGluon is not installed in any conda environment on this machine** (checked 2026-10-11).
TG-01 is an environment build, and `tech-stack.md` §1 pins Python 3.12 for the model environment.

## Descriptor status

`compound_features_morfeus.csv` holds 261 rows × 21 descriptors: mass, radius, charge,
SASA area/volume, dispersion (area, volume, p_int, p_max, p_min), IP, EA, HOMO, LUMO,
electrophilicity, nucleophilicity, electrofugality, nucleofugality, and the dipole vector.
**5 rows carry missing values.**

Two unresolved issues, both inherited from the published run:

- **The methods section claims descriptors that are not in the file** — no Sterimol, buried
  volume, cone angle or Fukui indices are present (open question, mission §Open questions).
- **`raw_putida_smiles_with_activity_with_SMILES_morfeus_descriptors.csv` has
  `status = xtb_failed` on its rows**, meaning its electronic descriptors were never computed;
  the sibling `pipeline/putida/tanimoto/compound.csv` has `status = ok`. Which file produced the
  published 0.77 is not yet established, and the descriptors must be regenerated under a recorded
  protocol regardless (conformer generation, protonation state and xTB settings are all
  unrecorded).

## Documents

| File | Holds |
|---|---|
| `requirements.md` | EARS acceptance criteria, NFRs, constraints, edge cases, non-goals, open questions |
| `plan.md` | approach, rejected alternatives, task groups, coverage check, risks |
| `validation.md` | traceability matrix, exact commands, real pasted output, sign-off |
| `tasks.md` | every task group with its blocker |

## Next action

Blocked on 029 TG-01. TG-01 here (build the Python 3.12 + AutoGluon environment) can start now.
