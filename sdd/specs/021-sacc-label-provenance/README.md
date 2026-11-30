# 021-sacc-label-provenance

> Phase **S.1** · Size **M** · Status **DONE (1 task blocked on user)** · Last updated 2026-09-08

## Mission

Rebuild the S. cerevisiae label table so every activity value carries the (plate, well, nutrient category, source) provenance it was stripped of, and publish the attrition flow from 384 wells to the compounds actually modelled.

## Why now

The flat `SMILES,Activity` table hides that its four source plates measure three different phenotypes. Nothing downstream can honour the carbon-only scope without this key.

## Serves

- mission M5 (label auditability), principle P2 (provenance beats convenience)

- **Blocks:** 022, 023, 024, 026, 027

## Outcome so far

`labels_sacc.csv` — 383 rows, 100% provenance-complete, 99.7% name agreement against the raw workbook. Attrition published: 384 wells → 191 carbon → 20 positives.

## Documents

| File | Holds |
|---|---|
| `requirements.md` | the **what & why** — EARS acceptance criteria, NFRs with numbers, constraints, edge cases, non-goals, open questions |
| `plan.md` | the **how & in what order** — approach, rejected alternatives, files to touch, task groups, coverage check, risks |
| `validation.md` | **how we know it's done** — traceability matrix, the exact commands, real pasted output, sign-off |
| `tasks.md` | the **to-do list** — every task group with its blocker, at a glance |


## Next action

Answer the errata question, then this spec closes.
