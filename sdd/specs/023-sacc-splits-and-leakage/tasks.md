# To-do — 023-sacc-splits-and-leakage

> Status **DONE (2 tasks open)** · Last updated 2026-09-08

> Task-group detail lives in `plan.md`; evidence lives in `validation.md`.

## Done

- [x] **TG-01** — split builder, 3 types x 3 variants, hashed
- [x] **TG-02** — acyclic scaffold keying (112 groups over 156 mostly-acyclic compounds)
- [x] **TG-03** — 12-class SMARTS assignment — after a defect fix, see below
- [x] **TG-04** — per-fold max-Tanimoto leakage report
- [x] **TG-05** — row-alignment assertion in both benchmarks; chemprop never splits internally

## Open

- [ ] **TG-06** — move the fold-balance check into the script (ratio <= 2.0, no empty-positive fold)
      - HIGH VALUE — this is the check that would have caught TG-03's defect automatically instead of by eye
- [ ] **TG-07** — 10 repeats x 5 folds to put an interval on the split choice itself
      - BLOCKED on user: cheap for baselines, ~10x for the D-MPNN

## Blocked on the user

- **TG-07** — BLOCKED on user: cheap for baselines, ~10x for the D-MPNN

## Next action

TG-06. It is a ten-line assertion and it closes a real hole in the process.
