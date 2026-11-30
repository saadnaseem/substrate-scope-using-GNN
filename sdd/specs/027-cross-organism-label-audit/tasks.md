# To-do — 027-cross-organism-label-audit

> Status **GO/NO-GO ANSWERED, exact work open** · Last updated 2026-09-08

> Task-group detail lives in `plan.md`; evidence lives in `validation.md`.

## Done

- [x] **TG-01** — cross-organism group-prior probe — the go/no-go answer, deliberately front-loaded so the headline decision did not wait on days of parsing

## Open

- [ ] **TG-02** — positional (plate, well) provenance for E. coli and P. putida
      - HIGHEST PRIORITY. The interim name-based assignment reaches only 73% (putida) and 82% (ecoli) coverage, and 83 Biolog names appear on more than one plate — so current off-scope counts are LOWER BOUNDS. Both sources do carry compound-name columns, so this is feasible.
- [ ] **TG-03** — carbon-only variants for the other two organisms
      - E. coli's 53 nitrogen rows must go before any E. coli number is reported
- [ ] **TG-04** — Biolog <-> RB-TnSeq evidence probe for P. putida
      - MOST CONSEQUENTIAL UNRUN CHECK ON THE HEADLINE. P. putida's 73 RB-TnSeq compounds sit at 0.849 prevalence against 0.419 for its Biolog carbon wells — a 2x evidence-type gap on 27% of rows, the same family of confound
- [ ] **TG-05** — reconcile the compound count: 220 (Table 3) vs 261 (file) vs 233 (unique) vs 272 (raw workbook) vs 265 (earlier text)
      - BLOCKED on user: five values, none agreeing
- [ ] **TG-06** — E. coli strain attribution — Table S2 is a Nissle-1917-vs-K-12 comparison
      - BLOCKED on user

## Blocked on the user

- **TG-05** — BLOCKED on user: five values, none agreeing
- **TG-06** — BLOCKED on user

## Next action

TG-04 first. It is one script and it is the last confound question hanging over the paper's central claim.
