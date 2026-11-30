# 022-sacc-target-definition

> Phase **S.2** · Size **M** · Status **CORE DONE, gate open** · Last updated 2026-09-08

## Mission

Define what the model is actually predicting. Restrict the target to carbon-source utilization, drop structures whose label contradicts itself, and make the plate-prior confound probe a mandatory comparator beside every reported metric.

## Why now

Prevalence runs 0.135 (PM2A carbon) to 0.698 (PM4A P/S), so plate identity — readable from structure — carries most of the label signal. 25 structures carry both labels at once.

## Serves

- mission M1, M4, M5; non-goal §9 (carbon sources only)

- **Blocks:** 023, 024, 026

## Outcome so far

Three variants emitted: merged_as_published (271 structures, prev 0.365), carbon_only (156, 0.128, 20 positives), carbon_only_strict (144, 0.125). The confound probe reaches AUROC 0.767 [0.703, 0.823] — containing the published 0.753.

## Documents

| File | Holds |
|---|---|
| `requirements.md` | the **what & why** — EARS acceptance criteria, NFRs with numbers, constraints, edge cases, non-goals, open questions |
| `plan.md` | the **how & in what order** — approach, rejected alternatives, files to touch, task groups, coverage check, risks |
| `validation.md` | **how we know it's done** — traceability matrix, the exact commands, real pasted output, sign-off |
| `tasks.md` | the **to-do list** — every task group with its blocker, at a glance |


## Next action

TG-06 is two hours of work and closes the spec. TG-07 Q1 is the one question only the user can answer.
