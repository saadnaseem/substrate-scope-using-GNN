# 032-putida-model-comparison

> Phase **P.4** · Size **L** · Status **specified, not built** · Last updated 2026-10-11

## Mission

Put all three model families in one table on identical folds with honest intervals, decide by
statistical test rather than by point estimate whether the manuscript's "GNNs outperform
descriptor-based approaches" claim survives, and produce the manuscript's figures and tables from
committed artefacts by script.

## Why now

The manuscript's core claim rests on 0.868 vs 0.77 vs 0.72 — three numbers from three datasets,
three splits and three feature budgets, each from a single unseeded 80/20 split whose 95% CI at
this sample size is roughly ±0.10, wider than the differences claimed (ADR-018).

## Serves

- mission **M1**, **M2** (claim survives or is corrected), **M4** (feature-budget parity)
- `tech-stack.md` §7.3 (identical committed folds), §7.5 (feature parity), §7.6 (equal tuning)
- **Blocked by:** 029, 030, 031

## The question this spec answers

> Does structure predict *P. putida* carbon-source utilization better than (a) knowing nothing
> but the compound's nearest neighbour, and (b) knowing nothing but which assay reported it —
> and is the D-MPNN's margin over the descriptor baselines larger than the noise?

Three outcomes are equally publishable, and the spec is written so none is privileged:
**upheld** · **weakened** (real but smaller, or inside the CI) · **withdrawn**.

## Documents

| File | Holds |
|---|---|
| `requirements.md` | EARS acceptance criteria, NFRs, constraints, edge cases, non-goals, open questions |
| `plan.md` | approach, rejected alternatives, task groups, coverage check, risks |
| `validation.md` | traceability matrix, exact commands, real pasted output, sign-off |
| `tasks.md` | every task group with its blocker |

## Next action

Blocked on 029–031. Write `plan.md` task groups for the statistics harness in parallel.
