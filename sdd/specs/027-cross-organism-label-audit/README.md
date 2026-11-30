# 027-cross-organism-label-audit

> Phase **S.7** · Size **L** · Status **GO/NO-GO ANSWERED, exact work open** · Last updated 2026-09-08

## Mission

Apply the provenance recovery and the confound probe to all three organisms, so the manuscript's headline P. putida result is not corrected in one row while the identical defect sits in another.

## Why now

The S. cerevisiae defect was only found because the raw workbook was re-parsed. E. coli has 286 rows (~3x96 wells) at 50.7% prevalence with 28 contradictory structures; P. putida has 261 rows at 53.3% with 7. Neither had ever been re-parsed.

## Serves

- mission M2, M5; non-goal §9 for every organism

- **Blocks:** reporting any P. putida or E. coli metric, and therefore the manuscript

## Outcome so far

**The confound is specific to S. cerevisiae.** Group-prior AUROC: P. putida 0.684 vs published 0.86 (gap +0.176); E. coli 0.537 vs 0.75 (+0.213); S. cerevisiae 0.766 vs 0.75 (-0.016, CONFOUNDED). The manuscript's headline organism is not affected by this failure mode.

## Documents

| File | Holds |
|---|---|
| `requirements.md` | the **what & why** — EARS acceptance criteria, NFRs with numbers, constraints, edge cases, non-goals, open questions |
| `plan.md` | the **how & in what order** — approach, rejected alternatives, files to touch, task groups, coverage check, risks |
| `validation.md` | **how we know it's done** — traceability matrix, the exact commands, real pasted output, sign-off |
| `tasks.md` | the **to-do list** — every task group with its blocker, at a glance |


## Next action

TG-04 first. It is one script and it is the last confound question hanging over the paper's central claim.
