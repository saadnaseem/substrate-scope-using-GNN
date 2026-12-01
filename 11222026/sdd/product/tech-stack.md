# Tech stack & standards — putida-morfeus-automl

> Status: approved (user, 2026-11-29) · Last updated: 2026-11-29
> The **how**. Entries marked (derived) cite the file that proves them. Authority for every
> `plan.md`; deviations need an ADR in `decisions.md`. Thin version (fast path).

## 1. Language & runtime
- Python 3.12.15, conda env `substrate-gnn` (derived: `../../environment/README.md`).
- Pinned lock: `../../environment/model-py312.lock` (derived).

## 2. Libraries
- AutoML: AutoGluon tabular 1.6.4.dev0, editable from `../../vendor/autogluon` (derived: lock).
- Chemistry: rdkit 2026.9.1; morfeus-ml 0.8.0 and xtb 6.7.1 only to *read* provenance —
  descriptors are not recomputed (ADR-003) (derived: lock).
- ML / stats: scikit-learn 1.9.1 (baselines, metrics, folds); shap 0.53.0 (derived: lock).
- Plots: matplotlib 3.11.2, umap-learn 0.5.12 (derived: lock).

## 3. Data layer
- Flat CSV files only. No database.
- **Upstream inputs (read only)**, pinned by SHA-256 in `TRACE.md`:
  `../analysis/putida/out/dataset_combined.csv`, `../analysis/putida/out/descriptors_morfeus_v2.csv`,
  `../analysis/putida/out/features_combined.csv`.
- Upstream files are copied into `input/` with their hash recorded, so later upstream edits
  cannot silently change results. [ASSUMED]

## 4. Folder layout (this workspace)
```
11222026/
  TRACE.md        append-only log: inputs, command, outputs, hashes per step
  sdd/            mission, tech-stack, roadmap, decisions, specs
  input/          pinned copies of upstream files + the joined analysis table
  analysis/       numbered scripts (01_build_table.py, 02_splits.py, …) and shared helpers
  output/
    tables/       T1–T3 and every metric CSV
    figures/      PDF + PNG per figure, plus legends
  tests/          pytest checks named after requirement IDs
```

## 5. External services
| Service | Purpose | Failure posture |
|---|---|---|
| none at run time | all inputs local | — |
| Zenodo / GitHub | deposit at the end (F11) | manual step, user-approved |

## 6. Build & dependencies
- No new dependency without asking the user first. [ASSUMED]
- Every script runs with `~/miniconda3/envs/substrate-gnn/bin/python`.

## 7. Evaluation standards (authority for every NFR)
- Out-of-fold or held-out metrics only, reported as mean ± SD across folds, with 95% CIs where
  compared.
- Binary metrics: ROC-AUC, PR-AUC, MCC, balanced accuracy; never raw accuracy alone.
- Primary split is grouped (definition decided in F2's spec); random splits appear only as a
  comparison.
- Every model comparison uses identical folds.
- Every headline model is reported beside a majority-class baseline and a permuted-label model.
- Seeds fixed, passed explicitly, and recorded in each step's manifest and `TRACE.md`.

## 8. Testing strategy
- pytest 9.1.1 (derived: lock); tests in `tests/`, named `test_<REQ-ID>_*.py`.
- Always tested: the join (row count, no duplicate keys, no label leakage into features), fold
  integrity (no compound in two folds, group constraint holds), metric code on known inputs.
- Run: `~/miniconda3/envs/substrate-gnn/bin/python -m pytest tests -q`

## 9. Code conventions
- One numbered script per step; each writes a JSON manifest (inputs + hashes, params, seed,
  outputs + hashes) next to its outputs and appends a `TRACE.md` entry.
- Relative paths only; no absolute `/Users/...` paths; no notebooks in the run path.
- Docstrings state *why* a choice was made.

## 10. Scientific-integrity bar
- No test-set peeking: feature selection, scaling, and tuning happen inside each training fold.
- No in-place overwrite of a reported artefact without a TRACE entry saying why.
- Unfavourable results are written up, not dropped.

## 11. Figure standard
- Colourblind-safe palette (Okabe–Ito) used identically across figures.
- Vector PDF plus 300-dpi PNG; fonts ≥ 7 pt at final column width.
- One shared style module; no per-figure ad-hoc styling.

## 12. Performance budgets
| Surface | Budget | Measured by |
|---|---|---|
| full `run_all` | [ASSUMED: < 4 h on the local machine] | wall clock in TRACE |

## 13. Delivery
- Commits only when the user asks.

## Pre-merge gate
```bash
~/miniconda3/envs/substrate-gnn/bin/python -m pytest tests -q && bash analysis/run_all.sh
```

## Assumptions
- [ASSUMED: upstream inputs are copied into `input/` rather than read in place.]
- [ASSUMED: new dependencies need the user's approval.]
- [ASSUMED: run-all budget < 4 h.]

## Changelog
- 2026-11-22 — created.
