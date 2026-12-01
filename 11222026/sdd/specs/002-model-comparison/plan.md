# Plan — 002-model-comparison

> Status: approved (user, 2026-11-29) · Last updated: 2026-11-29

## 1. Approach
Cell-level runners write one checkpoint per (arm, split, repeat, fold). The MORFEUS arms run in
`substrate-gnn` (`analysis/07_model_comparison.py`). The missing Chemprop cells run in `chemprop`
through the upstream harness, imported unchanged with its writes redirected
(`analysis/07b_chemprop_cells.py`). One zsh launcher runs everything under `caffeinate`
(`analysis/run_model_comparison.sh`). A summary script then joins the new cells with the reused
upstream Chemprop OOF predictions and the no-molecule baselines, and draws the figure
(`analysis/08_model_comparison_summary.py`).
- Rationale: smallest unit of lost work is one fold; no new protocol for Chemprop.
- Rejected: trial-level Chemprop checkpoints (resuming TPE mid-search changes its random
  stream, so a resumed cell would differ from an uninterrupted one).

## 2. Constitution compliance
- Conforms to tech-stack §7 (identical folds, OOF metrics with CIs, seeds recorded, baselines).
- Deviation: second environment `chemprop` (ADR-008).

## 3. Files
| Action | Path | Reason |
|---|---|---|
| create | analysis/06_classes_splits.py | spec 001 folds (dependency) |
| create | analysis/_ckpt.py | atomic writes, cell records, lock, fold check |
| create | analysis/07_model_comparison.py | SVM, RF, AutoML cells |
| create | analysis/07b_chemprop_cells.py | Chemprop graph-only grouped cells |
| create | analysis/run_model_comparison.sh | keep-awake, resumable launcher |
| create | analysis/08_model_comparison_summary.py | tables, paired tests, figure |
| create | input/upstream/oof_dmpnn.csv, oof_baselines.csv | pinned reused predictions |

## 5. Task groups
### TG-01 — Folds (spec 001)   [S]   [satisfies: FR-003]
- Verify: `python analysis/06_classes_splits.py` twice → identical hashes. ☑ done 2026-11-29.
### TG-02 — Checkpointed MORFEUS runner   [M]   [FR-001,002,004–007,009,011–012; NFR-001,002,004,005]
- Verify: smoke run killed mid-way and resumed; corrupted cell redone; AutoML determinism check.
### TG-03 — Chemprop runner   [S]   [FR-008, FR-010; NFR-001, NFR-005]
- Verify: smoke (2 trials) for 2 cells; record deleted → copy-only resume.
### TG-04 — Launcher   [S]   [NFR-003]
- Verify: `zsh -n`; `pmset -g assertions` shows caffeinate during the run.
### TG-05 — Full run   [M]   [all FR]
- Verify: `07_model_comparison.py status` and `07b … --status` show 25/25 for every arm × split.
### TG-06 — Summary and figure   [M]   [FR-013–FR-018; NFR-006]
- Verify: tables and figure written; TRACE entry; rubric score ≥ 4.

## 7. Parallelization
TG-02 and TG-03 independent; the full run is sequential to avoid oversubscribing 10 cores.

## 8. Risks
| Risk | Mitigation |
|---|---|
| Mac sleeps (lid closed, battery) | caffeinate + "plugged in, lid open"; resume is one command |
| Drive sync of many files | binaries and scratch on local disk; ~4 small files per cell on Drive |
| AutoGluon not deterministic despite seed | NFR-004 check on one cell before the full run |
