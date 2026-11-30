# 023-sacc-splits-and-leakage

> Phase **S.3** · Size **M** · Status **DONE (2 tasks open)** · Last updated 2026-09-08

## Mission

Replace the unseeded, unrecoverable 80/20 partition with seeded, hashed, committed fold definitions in three flavours — random, Bemis-Murcko scaffold, chemical-class holdout — and publish a leakage measurement beside every one.

## Why now

The published split was made with `df.sample(frac=0.8)` and no `random_state`, so it cannot be regenerated; 37% of its test compounds have a structurally identical training neighbour.

## Serves

- mission M1, M3, M4; principle P5 (reproducible from cold)

- **Blocks:** 024, 026

## Outcome so far

9 hashed split files, seed 20260908. Identical-structure leakage driven to 0.000 on every scaffold and class fold, against 0.370 in the published partition.

## Defect found and fixed in this spec

**A defect in this spec's own code was found and fixed mid-run.** `CLASS_SMARTS` joined alternative patterns with commas and `class_of` split on `,` — but SMARTS uses commas as in-bracket OR, so `[OX1H0-,OX2H1]` was shredded into two unparseable patterns that silently never matched. Only 5 of 12 classes fired; `polyol` + `alcohol` absorbed 130 of 156 compounds; the class split degenerated to fold sizes 4-67 with three folds holding zero positives, producing a near-chance class-split AUROC that looked like a finding. Fixed by storing a list of SMARTS per class and asserting all compile at import. Post-fix: 12 classes, fold ratio 1.8, no empty folds. Random and scaffold fold vectors were verified byte-identical across the fix, so only class-split numbers were recomputed.

## Documents

| File | Holds |
|---|---|
| `requirements.md` | the **what & why** — EARS acceptance criteria, NFRs with numbers, constraints, edge cases, non-goals, open questions |
| `plan.md` | the **how & in what order** — approach, rejected alternatives, files to touch, task groups, coverage check, risks |
| `validation.md` | **how we know it's done** — traceability matrix, the exact commands, real pasted output, sign-off |
| `tasks.md` | the **to-do list** — every task group with its blocker, at a glance |


## Next action

TG-06. It is a ten-line assertion and it closes a real hole in the process.
