# Validation — 002-model-comparison

> Status: approved (user, 2026-11-29) · Last updated: 2026-11-29

## 2. Traceability matrix
| ID | Check | Verdict | Evidence |
|---|---|---|---|
| FR-002 | MORFEUS columns = upstream features_morfeus3d (39), max rel. diff < 1e-5 | ✅ | 4.9e-6 (rounding to 6 s.f.) |
| FR-003 | folds hash-checked against manifest_06 in every cell | ✅ | `verify_folds()`; 07b `folds_frame()` |
| FR-005/006 | SVM, RF smoke cells finish with recorded selection | ✅ | smoke 2026-11-29 |
| FR-007/012 | AutoML cell writes members.csv and ensemble weights | ✅ | smoke grouped r0f0: 21 models, 4 with weight > 0 |
| FR-008/010 | Chemprop wrapper runs upstream harness on pinned folds | ✅ | smoke, 2 cells |
| FR-013–018 | tables, paired tests, leaderboard, figure, SI | ✅ | output/07_model_comparison/, manifest_08 (partial=false, 175 cell records) |
| NFR-001 | kill -9 mid-run → finished cells kept, partial redone | ✅ | 8/25 kept, rerun ran 18 incl. 1 corrupted |
| NFR-002 | stale lock from killed PID cleared; live lock refuses | ✅ | stale cleared in smoke |
| NFR-003 | caffeinate assertion present during run | ✅ | `caffeinate -ims -w 38140` listed by pgrep at launch |
| NFR-004 | RF cell refit identical; AutoML cell refit ≤ 1e-6 | ✅ | RF r0f0 0.929 both fits; AutoML r0f0 max diff 0 |
| NFR-005 | no model binaries under the Drive folder | ✅ | cells/ = 2.9 MB, 0 .pt/.pkl files |
| EC-3 | Chemprop record deleted, local archive complete → copy only | ✅ | smoke |

## 9. Out-of-scope confirmation
- [x] No scaffold or leave-one-class-out results produced for this figure.
- [x] No ChemBERTa / Attentive FP / FFN arms.

## 11. Guard tests
`~/miniconda3/envs/substrate-gnn/bin/python -m pytest -q tests/test_spec002_guards.py` — 10 tests
(finished / torn / missing / unparseable cell, clear_cell, live and stale lock, fold-hash mismatch,
real folds match, single-class abort). 10 passed, 2026-11-29.

## 12. Rubric (sdd/standards/rubric.md; adversarial reviewer, 2026-11-29)
| Round | D1 Validity | D2 Rigour | D3 Reproducibility | D4 Honesty | D5 Communication | Score |
|---|---|---|---|---|---|---|
| 1 (T-009) | 4 | 3 | 3 | 3 | 4 | **3 — fails** |
| 2 (T-011, fresh reviewer) | 4 | 4 (provisional on AutoML null) | 3 | 3 | 4 | **3 — fails** |
| 3 (after T-011 fixes) | pending | | | | | |

Round-1 defects and their state:
| # | Defect | State |
|---|---|---|
| 1 | "every CI overlaps the prior" false; no model-vs-prior test | fixed: sentence corrected; model-vs-prior rows in paired.csv |
| 2 | k-NN called "the worst" | fixed |
| 3 | Wilcoxon results under-reported; RDKit claim too strong | fixed |
| 4 | tuning/training-size difference and reused-cell provenance not disclosed | fixed in caption and limitations; reused-cell protocol checked (75/75) |
| 5 | no permuted-label control | open — needs user decision (T-010) |
| 6 | 11222026/ not committed; producer hashes and envs not in manifest | manifest fixed; commit needs user decision |
| 7 | Holm only within split | fixed: grid family added |
| 8 | "adds nothing" overclaims | fixed: "no detectable gain", CI stated |
| 9 | no tests of guards | fixed: 10 tests |
| 10 | spec drift (manifest name); rubric not recorded; majority 0.435 unexplained | fixed |

Round-2 defects (fresh reviewer, T-011) and their state:
| # | Defect | State |
|---|---|---|
| 1 | "no model's pooled AUROC is above the prior's" false | fixed: pooled vs per-fold both reported, pooling artefact explained |
| 2 | spec/RESULTS said all inner CV grouped; AutoGluon bagging is not | fixed: D-2, caption, limitations |
| 3 | RF−AutoML bound misstated | fixed: AutoML gain up to 0.052 not excluded |
| 4 | no within-Biolog readout (contradicts "beyond source" claim) | claim withdrawn; readout declined by user (ADR-009) |
| 5 | ensemble vs best-single uses a test-fold oracle | fixed: stated; pre-specified comparison = AutoML vs RF |
| 6 | null permutes across sources | within-source null for SVM and RF (ADR-009), run after the AutoML null |
| 7 | provenance gaps (AutoGluon version, _common, perm launcher) | fixed in manifest_08; 07 code changed after production run (perm mode only); reviewer refits reproduce cells exactly |
| 8 | no known-input tests for stats | fixed: tests/test_spec002_stats.py (4 tests) |
| 9 | no confounded label; MCC/AUPRC not discussed | fixed: auroc_within_prior_ci column; MCC/AUPRC in text |
| 10 | panel c no intervals; colour-only split encoding; caption (b) | fixed: mean ± SE, hatching, caption |
| 11 | no paired bootstrap on pooled OOF (nit) | not done: FR-015 pre-specified corrected t |
