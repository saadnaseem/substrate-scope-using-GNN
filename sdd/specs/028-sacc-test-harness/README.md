# 028-sacc-test-harness

> Phase **S.8** · Size **M** · Status **SPECIFIED, not built** · Last updated 2026-09-08

## Mission

Add a pytest harness with a small fixture, a negative test for every abort path, and a golden-metric regression test, plus a pinned environment so a cold clone reproduces the numbers.

## Why now

Two real defects in Phase S were caught by eye, not by a test: the comma-shredded SMARTS list, and `chemprop_predict` rejecting an argument `chemprop_train` accepts. Both are exactly what a negative test catches automatically. 0 of 11 guards in the eight scripts is currently exercised.

## Serves

- mission M3 (cold-clone reproducibility); principle P5

- **Blocks:** M3 sign-off and the Zenodo deposit

## Outcome so far

The abort-path inventory is enumerated (11 guards, 2 of which do not exist yet). The working environment's versions are recorded for pinning. The pipeline command sequence is verified end to end.

## Documents

| File | Holds |
|---|---|
| `requirements.md` | the **what & why** — EARS acceptance criteria, NFRs with numbers, constraints, edge cases, non-goals, open questions |
| `plan.md` | the **how & in what order** — approach, rejected alternatives, files to touch, task groups, coverage check, risks |
| `validation.md` | **how we know it's done** — traceability matrix, the exact commands, real pasted output, sign-off |
| `tasks.md` | the **to-do list** — every task group with its blocker, at a glance |


## Next action

**`git init`.** Nothing in this spec — and no golden baseline, CI, or cold-clone reproduction anywhere in the project — is possible without it. Phase S currently exists only in a Google Drive folder with no history.
