# To-do — 022-sacc-target-definition

> Status **CORE DONE, gate open** · Last updated 2026-09-08

> Task-group detail lives in `plan.md`; evidence lives in `validation.md`.

## Done

- [x] **TG-01** — variant builder; 25/3/0 conflicted structures dropped and counted
- [x] **TG-02** — `plate_prior` as a first-class comparator on every split
- [x] **TG-03** — scope guard (audit check A4)

## Open

- [ ] **TG-04** — promote `VERDICT.md` from provisional to final
      - needs the 10-seed D-MPNN decision (024 TG-07)
- [ ] **TG-05** — under-power flag for variants with < 20 positives
- [ ] **TG-06** — point the audit at the emitted variant, not just the raw table — `02_audit_labels.py --table dataset_carbon_only.csv` must exit 0
      - THIS IS THE GATE that closes the spec
- [ ] **TG-07** — answer the 4 open questions in requirements §14
      - BLOCKED on user; Q1 — was the four-plate merge deliberate? — blocks approval

## Blocked on the user

- **TG-07** — BLOCKED on user; Q1 — was the four-plate merge deliberate? — blocks approval

## Next action

TG-06 is two hours of work and closes the spec. TG-07 Q1 is the one question only the user can answer.
