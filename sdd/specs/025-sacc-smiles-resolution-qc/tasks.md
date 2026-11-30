# To-do — 025-sacc-smiles-resolution-qc

> Status **SPECIFIED, not built** · Last updated 2026-09-08

> Task-group detail lives in `plan.md`; evidence lives in `validation.md`.

## Done

- [x] **—** — shared-structure check (as audit check A2) and the 15-row work list
- [x] **—** — cross-organism blast radius measured: E. coli 28 contradictory of 211, P. putida 7 of 233

## Open

- [ ] **TG-01** — implement all four checks in `07_resolution_qc.py` — shared-structure, InChIKey-skeleton, formula, stereo-loss
      - the InChIKey-skeleton check is the highest-value item: `Resolved_InChIKey` is already in the table, so it is nearly free and detects the same errors independently
- [ ] **TG-02** — errata layer in the build, with an empty-errata no-op proof
- [ ] **TG-03** — measure resolver confidence against observed error rate
      - expected finding: uninformative — every error is at 0.9
- [ ] **TG-04** — extend to E. coli and P. putida
- [ ] **TG-05** — adjudicate the flagged structures against PubChem/ChEBI
      - BLOCKED on user: who adjudicates? This is the ONLY step in Phase S that cannot be automated
- [ ] **TG-06** — wire the 2% error-rate gate into the pre-merge sequence

## Blocked on the user

- **TG-05** — BLOCKED on user: who adjudicates? This is the ONLY step in Phase S that cannot be automated

## Next action

TG-01 then TG-04, to put the full cross-organism work list in front of the adjudicator as early as possible — TG-05 is human-bound and is the long pole.
