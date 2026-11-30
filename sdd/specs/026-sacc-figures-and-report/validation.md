# Validation — 026-sacc-figures-and-report

> Status: draft · Last updated: 2026-09-08

## 1. Definition of done
- [x] Ten figures generated from committed CSVs, PNG + PDF, with a caption manifest.
- [x] `metrics_all_models.csv` written: 60 rows, every one carrying CIs and prevalence.
- [x] `RESULTS.md` written, every number citing its source CSV.
- [x] `VERDICT.md` written with an explicit verdict and a 10-row manuscript change list.
- [x] The manuscript audit is complete — requirements §14 Q1 is answered, not deferred.
- [x] Superseded artefacts' SHA-256 digests recorded (FR-012).
- [ ] Main-text vs supplementary selection (TG-04). **Blocked on user.**
- [ ] Ensemble-size and CI discrepancies corrected in the manuscript (TG-05).
- [ ] Selected figures copied into `GNN_manuscript /Figures/` (TG-06).
- [ ] `VERDICT.md` promoted from provisional to final — needs the 10-seed ensemble decision.

## 2. Traceability matrix
| ID | Requirement (short) | Task group | Check | Type | Verdict | Evidence |
|---|---|---|---|---|---|---|
| FR-001 | figures from committed files only | TG-01 | CK-01 | automated | ✅ | `06_figures.py` reads only `out/` and the published prediction CSVs |
| FR-002 | PNG 300 dpi + PDF | TG-01 | CK-02 | automated | ✅ | 10 PNG + 10 PDF |
| FR-003 | caption manifest | TG-01 | CK-02 | automated | ✅ | `figure_manifest.json`, 10 captions |
| FR-004 | colourblind-safe, greyscale-legible | TG-01 | CK-03 | inspection | ✅ | Okabe-Ito palette; no red/green pair carries meaning |
| FR-005 | chance level on every PR panel | TG-01 | CK-04 | inspection | ✅ | F4, F5, F6 all carry it |
| FR-006 | 95% CI on every point estimate | TG-01 | CK-04 | inspection | ✅ | F4, F5 error bars; F10 panel B is the bootstrap histogram |
| FR-007 | all ten named figures | TG-01 | CK-02 | automated | ✅ | F1–F10 present |
| FR-008 | results table names variant/split/model/n/prevalence/CIs | TG-02 | CK-05 | automated | ✅ | `metrics_all_models.csv` |
| FR-009 | explicit verdict | TG-03 | CK-06 | inspection | ✅ | `VERDICT.md` — **SUPERSEDED** |
| FR-010 | claims bounded to carbon / PM1+PM2A / S288c | TG-02 | CK-07 | inspection | ✅ | `RESULTS.md` §1 and §6 |
| FR-011 | exact manuscript sentences to change | TG-03, TG-05 | CK-06 | inspection | ✅ | `VERDICT.md` §"Manuscript changes required", 10 rows |
| FR-012 | digests of superseded artefacts | TG-03 | CK-08 | automated | ✅ | 5 digests recorded in `VERDICT.md` |
| FR-013 | never write under `pipeline/` | TG-01 | CK-09 | automated | ✅ | no write path; digests unchanged after the run |
| NFR-001 | ≤ 180 s for ten figures | TG-01 | CK-10 | measured | ✅ | ~55 s |
| NFR-002 | byte-stable given identical inputs | TG-01 | CK-11 | measured | ⬜ | not measured; matplotlib embeds no timestamp in PNG but this was not verified |
| NFR-003 | every figure has a caption | TG-01 | CK-02 | automated | ✅ | 10/10 |
| NFR-004 | ≥ 6 pt minimum font | TG-01 | CK-03 | inspection | ✅ | smallest is 6.4 pt (F8 panel B legend) |
| NFR-005 | ≤ 3400 px wide | TG-01 | CK-12 | automated | ✅ | widest is F10 at ~3300 px |
| CON-001 | matplotlib only | TG-01 | CK-13 | inspection | ✅ | seaborn imported nowhere in `06_figures.py` |
| CON-002 | headless `Agg` | TG-01 | CK-13 | inspection | ✅ | `matplotlib.use("Agg")` before pyplot |
| CON-003 | verdict waits for 024 TG-02 | TG-03 | — | process | ✅ | the D-MPNN run completed (45 folds) before the verdict was written |
| CON-004 | scope bounded | TG-02 | CK-07 | inspection | ✅ | |

Verdicts: ⬜ not run · ✅ pass · ❌ fail · ⚠ accepted exception.

## 3. Automated checks

### CK-01 / CK-02 — figures and manifest
- Covers: FR-001, FR-002, FR-003, FR-007, NFR-003
- Command: `python analysis/sacc/scripts/06_figures.py`
- Expected: ten `F<n>_<slug>.png` + `.pdf`, and a manifest with ten captions.
- Actual — PASS:
  ```
  F1_plate_confound  F2_attrition  F3_leakage  F4_confound_vs_models  F5_carbon_only
  F6_roc_pr_curves   F7_calibration  F8_applicability_domain  F9_chemical_space
  F10_published_reproduction
  10 figures -> analysis/sacc/figures
  ```

### CK-05 — the results table is complete
- Covers: FR-008
- Command:
  ```
  python -c "
  import pandas as pd
  d=pd.read_csv('analysis/sacc/out/metrics_all_models.csv')
  need=['dataset','split','model','n','prevalence','auroc','auroc_lo','auroc_hi','auprc','auprc_lo','auprc_hi']
  assert all(c in d.columns for c in need)
  assert d[need].notna().all().all()
  print(len(d),'rows,',d.model.nunique(),'models,',d.dataset.nunique(),'variants')"
  ```
- Actual: PASS — `60 rows, 7 models, 3 variants`.

### CK-09 — the published artefacts were not modified
- Covers: FR-013
- Command:
  ```
  shasum -a 256 "pipeline/biolog_data_V9_saccromyces_09242025 copy/"{performance_results.txt,test_20_results_rdkit.csv,activity_20.csv,activity_80.csv,sacc_activity.csv} | cut -c1-16
  ```
- Expected: `7a92874f473d1eb4`, `349ed67d2c8f9009`, `3c4d924548a0add3`, `5c906d61742c45f3`,
  `48e150e66dda65b3`
- Actual: PASS — matches the table in `VERDICT.md`.

### CK-11 — figure determinism
- Covers: NFR-002
- Command:
  ```
  shasum -a 256 analysis/sacc/figures/*.png > /tmp/f1.txt
  python analysis/sacc/scripts/06_figures.py >/dev/null
  shasum -a 256 analysis/sacc/figures/*.png | diff /tmp/f1.txt - && echo "deterministic"
  ```
- Actual: ⬜ **not run.** Worth running before deposit: if PNGs are not byte-stable the cause is
  usually a font-cache or metadata difference, which is harmless but should be known.

## 4. Manual verification script
1. Open `F1_plate_confound.png`. → expected: four bars at 0.158 / 0.135 / 0.458 / 0.698 with a
   pooled line at 0.363, and panel B listing contradictory-label compounds. This is the root
   cause; if a reader takes one figure, it is this one.
2. Open `F4_confound_vs_models.png`. → expected: the `plate prior (no structure)` row sits at
   the top with an error bar containing the dashed `published 0.753` line, and the D-MPNN row
   sits below it.
3. Open `F5_carbon_only.png`. → expected: `ECFP4 + logistic` error bars clear of the dotted
   chance line on all three split markers, and `Tanimoto 1-NN` overlapping it.
4. Open `F10_published_reproduction.png` panel C. → expected: predicted and observed bars
   tracking each other across the three plate categories.
5. Print `F4` and `F5` in greyscale. → expected: the marker shapes (circle / square / triangle)
   still separate the three splits without colour.

## 5. Non-functional verification

| NFR | Tool | Measurement | Threshold | Result |
|---|---|---|---|---|
| NFR-001 | `time` | ten figures | ≤ 180 s | **~55 s** ✅ |
| NFR-002 | digest diff | byte stability | identical | ⬜ not run |
| NFR-003 | manifest | captions | 10/10 | ✅ |
| NFR-004 | inspection | minimum font | ≥ 6 pt | **6.4 pt** ✅ |
| NFR-005 | PIL | max width | ≤ 3400 px | **~3300 px** ✅ |

## 6. Edge-case checks

| Case (from requirements §9) | Check | Expected | Result |
|---|---|---|---|
| an input CSV missing | `load()` returns None, figure skipped | named, not silently stale | ✅ exercised — F4/F5 were first rendered with baselines only while the D-MPNN ran, then re-rendered |
| single-class subgroup | `if g.activity.nunique() < 2: continue` | omitted, not plotted as 0.5 | ✅ present in F6/F7/F8 |
| CI wider than the axis | axis limits widened | never clipped | ✅ F5 x-limits raised to 1.02 / 0.78 |
| < 3 points in a calibration bin | bin dropped | not plotted | ✅ `if sel.sum() < 3: continue` |
| D-MPNN run incomplete | figures render without it | manifest says so | ✅ exercised |
| red/green carrying meaning | palette | forbidden | ✅ Okabe-Ito |
| verdict is "upheld" | no correction text written | — | n/a — the verdict is SUPERSEDED |
| published artefacts moved | path named, F10 skipped | graceful | ✅ `if not (pr.exists() and tr.exists()): return` |

## 7. Regression protection

| Existing behaviour at risk | Why | Check that proves it still works |
|---|---|---|
| The published numbers stay quotable | they are the object of the correction | CK-09 digests; F10 is computed from them directly |
| `performance_curves.png` | the original figure | not overwritten — new figures go to `analysis/sacc/figures/` |
| Figures matching the metrics | an upstream fix could desync them | figure mtimes must be newer than `metrics_all_models.csv`; re-run costs ~55 s |
| The seminar decks | carry superseded numbers | noted in `VERDICT.md`; not edited |

## 8. Human review checklist
- [ ] The verdict wording is accurate and appropriately scoped to *S. cerevisiae*.
- [ ] The 10-row manuscript change list is complete and each replacement is acceptable.
- [ ] Main-text figure selection agreed (recommendation: F1, F4, F5).
- [ ] Greyscale legibility confirmed on a printed copy (manual step 5).
- [ ] The caveats in `RESULTS.md` §6 — especially the single-seed D-MPNN limitation and the
      class-split defect found mid-run — are stated strongly enough.
- [ ] Nothing in the figures overstates a 20-positive result.

## 9. Out-of-scope confirmation
- [x] The manuscript itself was not edited — only a change list produced.
- [x] No *P. putida* or *E. coli* figures were made.
- [x] No interactive or web figure.
- [x] The existing Morfeus / descriptor-space figures were not touched.
- [x] No target-journal figure format was assumed.

## 10. Sign-off

| Role | Who | Evidence needed | Date |
|---|---|---|---|
| Owner | <EMAIL> | CK-01/02/05/09 output, manual steps 1–5, figure selection, verdict final | — |
