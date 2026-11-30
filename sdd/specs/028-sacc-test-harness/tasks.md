# To-do — 028-sacc-test-harness

> Status **SPECIFIED, not built** · Last updated 2026-09-08

> Task-group detail lives in `plan.md`; evidence lives in `validation.md`.

## Done

- [x] **—** — abort-path inventory
- [x] **—** — the two motivating defects documented with their mechanism
- [x] **—** — working environment identified: Python 3.12, rdkit 2025.3.3, torch 2.14.0, numpy 1.26.4, chemprop 1.7.1 (chemprop does NOT support the system's Python 3.13, so the pin is load-bearing)

## Open

- [ ] **TG-01** — ~20-compound fixture + conftest, runnable without the Google Drive tree
- [ ] **TG-02** — one negative test per guard
      - HIGHEST PRIORITY: FR-002 (SMARTS compile + no class > 40%) and FR-003 (split row alignment) are the two that would have caught this session's defects
- [ ] **TG-03** — move the fold-balance and class-degeneracy guards into the scripts
      - same work as 023 TG-06
- [ ] **TG-04** — golden-metric test, +-0.01, over the five deterministic baseline rows
      - the D-MPNN cannot be golden-tested at one seed per fold
- [ ] **TG-05** — `requirements.lock` + `REPRODUCE.md`
- [ ] **TG-06** — CI on every push
      - BLOCKED: there is no repository

## Blocked on the user

- **TG-06** — BLOCKED: there is no repository

## Next action

**`git init`.** Nothing in this spec — and no golden baseline, CI, or cold-clone reproduction anywhere in the project — is possible without it. Phase S currently exists only in a Google Drive folder with no history.
