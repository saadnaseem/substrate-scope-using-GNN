# 033-putida-label-concordance

> **Status: draft, pending ADR-026 sign-off.** This spec exists because ADR-026 concluded that
> literature mining cannot relieve the label constraint for *P. putida* and redirected `pm_mining`
> to inter-lab concordance. ADR-026 is still marked **proposed — needs `USER` sign-off**, so
> nothing here is approved work: the scaffold is committed so the decision can be reviewed
> against a concrete plan, and no task in it starts before that sign-off is recorded.


> Phase **P.5** (proposed, ADR-026) · Size **S–M** · Status **requirements drafted, not approved** · Last updated 2026-10-26

## Mission

Measure whether the canonical *P. putida* KT2440 Biolog labels reproduce in two independent
laboratories, and score the models' committed out-of-fold predictions against labels they were
never trained on.

## Why now

The Biolog-only D-MPNN gap to the descriptor models (+0.049 vs the nested AutoML arm, +0.017 vs L2 logistic; `out/pairwise_tests.v2.csv`) is unresolvable, and the labels' binarization
threshold is unrecoverable (review finding 1.1, S1). PM1 + PM2A is a fixed 190-compound panel that
the dataset already ~90% covers, so more literature data cannot add chemistry — but two independent
KT2440 replicates of the same wells are already in the pm_mining cache.

## Serves

- mission **M5** (label auditability); informs **M2** via a measured label-noise ceiling
- review finding **1.1** (S1, open); spec 032 `LIMITATIONS.md` / `VERDICT.md`
- **Blocked by:** nothing · **Blocks:** nothing (CON-004)

## The question this spec answers

> Do the canonical KT2440 Biolog labels agree with two independent labs beyond chance — and do the
> models rank compounds the same way against independent labels as against their own?

## Sources

| Source | Table | What it is | Use |
|---|---|---|---|
| PMC13098254 (*mSystems* 2026) | S3 — "Metabolic data from the Biolog experiment" | 24 strains × PM1/PM2A, 0/1 calls | KT2440 column |
| PMC13098254 | S5 — "Metabolic prediction by 24 strain-specific GEMs" | **model output, same shape as S3** | **excluded** (FR-002) |
| PMC10790481 (*BMC Genomics* 2024) | S5 — phenotypic comparison | Rep1/Rep2 + Decision, by well, PM1–PM20 | KT2440 PM1/PM2 rows |
| PMC10790481 | S6 | `PM growth` beside `iSH1474 growth` (a GEM) | not used |
