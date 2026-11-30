# Plan — 026-sacc-figures-and-report

> Status: draft · Last updated: 2026-09-08

## 1. Approach
One figure script reads only committed CSVs and emits ten figures plus a caption manifest.
Two prose artefacts sit beside it: `RESULTS.md` (what was found) and `VERDICT.md` (what the
manuscript must now say). The manuscript itself is not edited by this spec; the spec produces
the exact sentence-level change list.

- **Rationale.** Separating figure generation from prose means a re-run after any upstream
  correction refreshes every panel without touching narrative text, and the narrative cites
  figure slugs rather than restating numbers.
- **Rejected alternative — figures in a notebook.** That is how the current results were made,
  and it is why `performance_curves.png` cannot be traced to an input revision.
- **Rejected alternative — edit the manuscript directly.** The manuscript is a Google Doc; an
  in-place edit would be invisible to review. A sentence-level change list is reviewable.

## 2. Constitution compliance
- Conforms to `tech-stack.md` (script-generated figures, headless `Agg`, run manifests),
  mission M3, P1, P6 (claims bounded by the applicability domain).
- Deviation: **none.**

## 3. What the manuscript currently claims — **resolved, no longer an open question**

Read from `GNN_manuscript /June2026/GNN manuscript.md`:

| Location | Current text | Problem |
|---|---|---|
| Abstract, line 10 | "Initial testing on *Saccharomyces cerevisiae* (AUROC 0.75) and *Escherichia coli* Nissle 1917 (AUROC 0.75) indicates that the framework is **broadly applicable across phylogenetically diverse organisms**." | The 0.75 is measured on the four-plate merged target and is inside the plate-prior comparator's CI. It does not evidence carbon-source prediction, so it cannot support "broadly applicable". |
| Table 3, *S. cerevisiae* column | Training data **363** · Average activity **0.37** · AUPRC **0.60** · AUROC **0.75** | **363 and 0.37 are exactly the four-plate merged row count and prevalence** — this confirms the reported column is the merged carbon + nitrogen + P/S target, not carbon-source utilization. |
| Methods, Evaluation Metrics, line 89 | "as observed for *S. cerevisiae*, average activity = 0.37" | Same confound, stated as a dataset property. |
| Methods, Evaluation Metrics | "Confidence intervals were estimated via bootstrapping (n = 1,000 resamples)." | **No CI appears anywhere in Table 3.** The method is described but not reported. |
| Methods, Training Procedure | "An ensemble of **5** models trained with different random seeds" | The shipped checkpoints are seeds **0–9**, i.e. **10** models (`checkpoints_rdkit/0…9`). |
| Methods, Training Procedure | "All models were trained using an 80/20 train/test split." | The split is unseeded (`df.sample(frac=0.8)` with no `random_state`) and 37% of its test compounds have a structurally identical training neighbour. |
| Table 3, *P. putida* column | Training data **220** | `activity_putida.csv` has 261 rows / 233 unique structures. The 265-vs-220 discrepancy the reviewer flagged is still unreconciled (roadmap F2.6). |
| Table 3, *E. coli* column | Training data **286** · Average activity **0.50** | 286 ≈ 3 × 96 wells; prevalence 0.50 is implausible for carbon sources alone. Very likely the same multi-plate merge — spec 027. |

## 4. Files to touch

| Action | Path | Reason |
|---|---|---|
| create | `analysis/sacc/scripts/06_figures.py` | FR-001…FR-007, FR-013 |
| create | `analysis/sacc/figures/F1…F10.{png,pdf}` | outputs |
| create | `analysis/sacc/figures/figure_manifest.json` | FR-003 |
| create | `analysis/sacc/RESULTS.md` | the results summary |
| create | `analysis/sacc/VERDICT.md` | FR-009, FR-011, FR-012 |
| create | `analysis/sacc/out/metrics_all_models.csv` | FR-008 |
| modify | `sdd/product/roadmap.md`, `decisions.md` | Phase S, ADRs |
| read only | `pipeline/biolog_data_V9_saccromyces_09242025 copy/*` | FR-013 |

## 5. Data & contract changes
- **Schema delta:** `metrics_all_models.csv` merges baseline and D-MPNN rows into the single
  table the manuscript quotes from.
- **Migration plan:** `performance_curves.png` and `performance_results.txt` stay in place as
  the superseded artefacts, with digests recorded per FR-012.
- **Rollback plan:** delete `analysis/sacc/figures/`.

## 6. Task groups

### TG-01 — figure script   [size: L]   [satisfies: FR-001…FR-007, FR-013, NFR-001…NFR-005]
- **Objective:** ten figures, PNG + PDF, colourblind-safe, CIs and chance levels everywhere.
- **Inputs:** `analysis/sacc/out/*`; the published prediction files.
- **Outputs:** `06_figures.py`, the figure set, the manifest.
- **Acceptance:** all ten written; manifest has ten captions; F4 places the published 0.753
  inside the plate-prior CI.
- **Verify:** `python analysis/sacc/scripts/06_figures.py`
- **Depends on:** 024 TG-01
- [~] **written, not yet executed against the complete metric set.** It degrades gracefully
  when `oof_dmpnn.csv` is absent (F4/F5 render the six baselines and the manifest records the
  D-MPNN as pending), so it can run now and be re-run when 024 TG-02 lands.

### TG-02 — results summary   [size: M]   [satisfies: FR-008, FR-010]
- **Objective:** `RESULTS.md` — what was run, what was found, what it means, bounded to scope.
- **Acceptance:** every number cites the CSV it came from; no claim exceeds carbon sources on
  PM1+PM2A for S288c.
- **Depends on:** TG-01
- [~] **in progress**

### TG-03 — verdict memo and manuscript change list   [size: M]   [satisfies: FR-009, FR-011, FR-012]
- **Objective:** upheld / superseded / withdrawn, plus the sentence-level change list in §3.
- **Inputs:** §3 of this plan (the manuscript audit, now complete).
- **Acceptance:** each row of §3 maps to a concrete replacement or a stated decision.
- **Depends on:** TG-02, 024 TG-02
- [~] **partial** — the manuscript audit is done and the baseline half of the verdict is
  decisive; final wording awaits the D-MPNN numbers.

### TG-04 — main-text vs supplementary selection   [size: S]
- **Objective:** decide which of F1–F10 go in the main text.
- **Recommendation:** main text F1, F4, F5; supplementary F2, F3, F6–F10.
- **Depends on:** user (requirements §14 Q2)
- [ ] complete — **blocked on user input**

### TG-05 — reconcile the ensemble-size and CI discrepancies   [size: S]   [satisfies: FR-011]
- **Objective:** correct "5 models" to 10 (or explain), and either report the bootstrap CIs the
  methods promise or remove the sentence.
- **Inputs:** §3 rows 4 and 5; `checkpoints_rdkit/0…9`.
- **Acceptance:** the methods text matches what the checkpoints show, and every Table 3 cell
  carries a CI.
- **Depends on:** TG-03
- [ ] complete — **not started**

### TG-06 — copy the selected figures into the manuscript directory   [size: S]
- **Objective:** place the chosen figures under `GNN_manuscript /Figures/` with their captions.
- **Depends on:** TG-04
- [ ] complete — **not started**

## 7. Coverage check

| Requirement | Task group(s) |
|---|---|
| FR-001…FR-007, FR-013 | TG-01 |
| FR-008, FR-010 | TG-02 |
| FR-009, FR-012 | TG-03 |
| FR-011 | TG-03, TG-05 |
| NFR-001…NFR-005 | TG-01 |
| CON-003 | TG-03 |
| CON-004 | TG-02 |
| FR-002 | TG-01 |
| FR-004 | TG-01 |
| FR-006 | TG-01 |
| NFR-002 | TG-01 |
| NFR-003 | TG-01 |
| NFR-004 | TG-01 |
| CON-001 | TG-01 |
| CON-002 | TG-01 |

Orphan requirements: none · Orphan task groups: TG-04, TG-06 serve delivery rather than a
requirement ID, and are marked as such.

## 8. Parallelization
- Independent: TG-01 can run now; TG-05 is documentation-only.
- Strictly sequential: TG-01 → TG-02 → TG-03; TG-04 → TG-06.

## 9. Risks

| Risk | Likelihood | Impact | Mitigation | Early signal |
|---|---|---|---|---|
| The correction reads as the whole paper collapsing | **high** | high | `VERDICT.md` scopes it: *S. cerevisiae* is a transfer probe, the carbon-only signal survives leakage control, and the *P. putida* headline is separately audited | — |
| The *E. coli* column has the same defect, so two of three organisms need correcting | **high** | high | spec 027 measures it before the manuscript is revised; do not revise one organism's row in isolation | 286 rows ≈ 3 plates; prevalence 0.50 |
| Figures drift from the metrics after an upstream fix | medium | medium | figures read only committed CSVs; re-running is ~1 min | manifest timestamps older than the metric CSVs |
| Table 3 is quoted elsewhere (slides, seminars) | **certain** — three seminar decks exist in the repo root | low | note in `VERDICT.md` that `GNN_Substrate_Prediction_Seminar*.pptx` carry the superseded numbers | — |
| Reviewers ask for the 2,000-seed robustness figure the methods promise | medium | medium | it is roadmap F2.5; the seed scan is not reproduced in Phase S and that is stated | — |

## 10. Rollout
- Feature flag: n/a.
- Staged enablement: `RESULTS.md` and `VERDICT.md` are the review artefacts; the manuscript is
  edited only after the user signs off the verdict.
- Monitor: figure manifest count equals ten; figure mtimes newer than their input CSVs.
- Rollback trigger: an upstream correction changes a headline number — re-run TG-01, revise
  TG-02/TG-03.
