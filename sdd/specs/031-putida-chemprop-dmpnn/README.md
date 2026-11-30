# 031-putida-chemprop-dmpnn

> Phase **P.3** · Size **L** · Status **specified, not built** · Last updated 2026-10-11

## Mission

Re-run the chemprop D-MPNN — the manuscript's headline model — under the project's evaluation
protocol: identical committed folds, hyperparameters tuned on inner folds only, a seed ensemble,
calibration and uncertainty reported as results rather than withheld.

## Why now

The headline number, **AUROC 0.868 / AUPRC 0.871**, rests on a **52-compound test set from a
single unseeded split**. At n=52 the bootstrap 95% CI is roughly ±0.10. Three specific defects
must be cleared before the number can be quoted:

1. **The split cannot be regenerated.** The published partition came from an unseeded shuffle
   (`tech-stack.md` §7.17 — the same defect found in the *S. cerevisiae* notebooks).
2. **Leakage is unmeasured.** 28 of 261 rows are duplicate structures and 40 stereo-groups
   collapse (ADR-017); the *S. cerevisiae* run placed an identical structure in training for 37%
   of its test set, and this run has never been checked.
3. **Tuning provenance is unknown.** The methods section describes Bayesian hyperparameter
   optimisation and a 2,000-seed robustness scan, but whether tuning saw the test set is not
   recorded.

## Serves

- mission **M1**, **M2** (the headline claim survives or is corrected), **M3** (reproducibility)
- ADR-018; `tech-stack.md` §7.3, §7.4, §7.8, §7.9, §7.11, §7.16, §7.17
- **Blocked by:** 029 · **Blocks:** 032

## Environment

`chemprop 1.7.1` with RDKit is installed and importable (conda env `chemprop`, Python 3.11).
The vendored source tree, `hyperparameters.json` and the trained checkpoints from the published
run are in `pipeline/putida/biolog_data_V10_trained_on_all_data/`, so the published run is
inspectable rather than only reported.

## What this spec is for

The manuscript argues the GNN approach is meaningful and successful (ADR-020). This spec's job is
to give the D-MPNN its **strongest fair shot** and to produce a number a reviewer cannot
dismantle. Per-fold tuning, a seed ensemble, RDKit features and calibration are not hedges
against the thesis — an undertuned, uncalibrated model on an unseeded split understates the claim
and loses it at review.

Two honest caveats that shape the design rather than oppose it. At n≈233 the literature does not
automatically favour a D-MPNN over tuned descriptor baselines, so the margin has to be earned on
the folds rather than assumed. And the spec is not executed as a reproduction of 0.868: that
number came from 52 compounds on an unseeded split, so it is not the target to hit — it is the
claim being put on a defensible footing. If the controlled margin turns out smaller, the
manuscript's claim is narrowed to what holds (mission principle 1).

## Documents

| File | Holds |
|---|---|
| `requirements.md` | EARS acceptance criteria, NFRs, constraints, edge cases, non-goals, open questions |
| `plan.md` | approach, rejected alternatives, task groups, coverage check, risks |
| `validation.md` | traceability matrix, exact commands, real pasted output, sign-off |
| `tasks.md` | every task group with its blocker |

## Next action

Blocked on 029 TG-03 (committed folds).
