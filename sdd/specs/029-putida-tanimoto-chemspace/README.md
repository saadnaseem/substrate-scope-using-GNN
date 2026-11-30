# 029-putida-tanimoto-chemspace

> Phase **P.1** · Size **M** · Status **specified, not built** · Last updated 2026-10-11

## Mission

Build the canonical *P. putida* label table and the committed folds every other model will use,
then establish the **similarity floor**: how far can you get on this dataset knowing nothing but
"which training compound does this most resemble?" — and does the chemical space show any
structure that separates growth from no-growth at all?

## Why now

This is the floor under the manuscript's central claim. A D-MPNN at AUROC 0.868 is only
interesting if a nearest-neighbour lookup cannot match it. The published comparison does not
settle that, because the baseline (AUROC 0.72) and the D-MPNN (0.868) were measured on
**different datasets with 7 contradictory labels between them** (ADR-015) and on different,
unseeded splits.

This spec also owns **FP.0**, the shared foundation: the provenance-carrying label table, the
dedup and conflict-removal pass, and the seeded, hashed, committed splits. Specs 030–032 consume
those artefacts and must not re-derive them.

## Serves

- mission **M1** (leakage-controlled result), **M4** (confound-free comparison), **M5** (label
  auditability); principle 4 (baselines get equal effort)
- ADR-015 (canonical table), ADR-016 (source prior), ADR-017 (dedup and stereochemistry)
- **Blocks:** 030, 031 and 032 — all three consume this spec's label table and folds

## Key facts established before specification

| Fact | Value | Source |
|---|---|---|
| Canonical rows | 261 | `activity_putida.csv` |
| Evidence source recovered | 261/261 | join to raw workbook; boundary cross-checked against the PM1/PM2A catalogue |
| Biolog PM1/PM2A | 204 rows @ prevalence 0.402 | ADR-016 |
| Fitness Browser (RB-TnSeq) | 57 rows @ prevalence **1.000** | ADR-016 |
| Evidence-source prior AUROC | **≈0.70** — range 0.687–0.709 over plausible boundaries, 0.7045 by independent plate assignment (vs published 0.868) | ADR-016, **verified** |
| Unique exact structures | 233 (28 duplicate rows, 7 conflicting) | ADR-017 |
| Unique stereo-collapsed structures | 194 (40 groups, 13 conflicting) | ADR-017 |
| Acyclic fraction (empty Bemis-Murcko scaffold) | ~65% | `pipeline/putida/tanimoto/results/report.md` |

The acyclic fraction is why the existing scaffold split is really a ring/no-ring split with all
154 acyclic compounds forced into training — and why it scored *higher* than random, which the
previous report flagged as an artefact rather than generalization.

## Documents

| File | Holds |
|---|---|
| `requirements.md` | the **what & why** — EARS acceptance criteria, NFRs with numbers, constraints, edge cases, non-goals, open questions |
| `plan.md` | the **how & in what order** — approach, rejected alternatives, files to touch, task groups, coverage check, risks |
| `validation.md` | **how we know it's done** — traceability matrix, exact commands, real pasted output, sign-off |
| `tasks.md` | the **to-do list** — every task group with its blocker, at a glance |

## Next action

TG-01 — build the canonical label table. Everything in Phase P is blocked on it.
