# 024-sacc-honest-rebenchmark

> Phase **S.4** · Size **L** · Status **RUN COMPLETE, polish open** · Last updated 2026-09-08

## Mission

Re-run the evaluation so the number can be believed: every model on the identical committed folds, a feature-matched baseline against the D-MPNN, the confound probe and the similarity floor as first-class comparators, and a bootstrap 95% CI plus chance level on every metric.

## Why now

The published comparison used a different internal split per seed, no leakage control, no CI, and no comparator that shared the D-MPNN's feature budget.

## Serves

- mission M1, M2, M4; principles P4 (baselines get equal effort), P7 (intervals at small n)

- **Blocks:** 026

## Outcome so far

60 metric rows, 7 models x 3 splits x 3 variants, all with CIs. 45 chemprop folds re-run at 21-29 s each. The plate prior beats the D-MPNN on all three splits of the merged target; on carbon-only, ECFP4 + logistic holds ~0.74 across every split and Tanimoto 1-NN overlaps every learned model.

## Documents

| File | Holds |
|---|---|
| `requirements.md` | the **what & why** — EARS acceptance criteria, NFRs with numbers, constraints, edge cases, non-goals, open questions |
| `plan.md` | the **how & in what order** — approach, rejected alternatives, files to touch, task groups, coverage check, risks |
| `validation.md` | **how we know it's done** — traceability matrix, the exact commands, real pasted output, sign-off |
| `tasks.md` | the **to-do list** — every task group with its blocker, at a glance |


## Next action

TG-07 is the decision that determines whether the D-MPNN can appear in a model-ranking claim at all.
