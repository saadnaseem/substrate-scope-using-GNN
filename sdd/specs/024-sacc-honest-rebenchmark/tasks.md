# To-do — 024-sacc-honest-rebenchmark

> Status **RUN COMPLETE, polish open** · Last updated 2026-09-08

> Task-group detail lives in `plan.md`; evidence lives in `validation.md`.

## Done

- [x] **TG-01** — six baselines, pooled OOF, 2000-sample bootstrap CIs
- [x] **TG-02** — D-MPNN on the committed splits, original hyperparameters verbatim, 45 folds

## Open

- [ ] **TG-03** — add `feature_set` / `tuning_budget` / `underpowered` columns to the metrics table
      - FR-010/011 are ⬜
- [ ] **TG-04** — emit `applicability_domain.csv` as a standalone table (currently only inside figures F7/F8)
- [ ] **TG-05** — finalise `VERDICT.md`
- [ ] **TG-06** — re-run reproducibility check (+-0.01 AUROC at the same seed)
      - NFR-005 unmeasured
- [ ] **TG-07** — reproduce the 10-seed ensemble, or accept single-seed as a stated limitation
      - BLOCKED on user, ~10 h CPU. Until then the D-MPNN cannot be fairly ranked — it swings 0.571 to 0.769 across split types

## Blocked on the user

- **TG-07** — BLOCKED on user, ~10 h CPU. Until then the D-MPNN cannot be fairly ranked — it swings 0.571 to 0.769 across split types

## Next action

TG-07 is the decision that determines whether the D-MPNN can appear in a model-ranking claim at all.
