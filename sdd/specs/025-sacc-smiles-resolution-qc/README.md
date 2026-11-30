# 025-sacc-smiles-resolution-qc

> Phase **S.5** · Size **M** · Status **SPECIFIED, not built** · Last updated 2026-09-08

## Mission

Add a deterministic structural QC gate over the LLM-generated SMILES, re-resolve the failures against an authoritative identifier, and record every correction in a versioned errata file.

## Why now

15 of 296 structures (5.1%) are shared by chemically distinct compounds — D-ribose with L-sorbose, L-leucine with L-valine, D-galactose with L-glucose, three different pentitols collapsed into one. The resolver reported confidence 0.9 for every one of them.

## Serves

- mission M5; principle P2. Guards M1/M2 — a metric computed on wrong structures is not a result.

- **Blocks:** the `carbon_only_strict` headline; applies to all three organisms so it is upstream of 027

## Outcome so far

The problem is quantified and the work list exists (`audit_resolver_errors.csv`, 15 rows). `carbon_only_strict` already excludes the flagged structures, so a headline can be reported without waiting for adjudication — at the cost of dropping to 18 positives.

## Documents

| File | Holds |
|---|---|
| `requirements.md` | the **what & why** — EARS acceptance criteria, NFRs with numbers, constraints, edge cases, non-goals, open questions |
| `plan.md` | the **how & in what order** — approach, rejected alternatives, files to touch, task groups, coverage check, risks |
| `validation.md` | **how we know it's done** — traceability matrix, the exact commands, real pasted output, sign-off |
| `tasks.md` | the **to-do list** — every task group with its blocker, at a glance |


## Next action

TG-01 then TG-04, to put the full cross-organism work list in front of the adjudicator as early as possible — TG-05 is human-bound and is the long pole.
