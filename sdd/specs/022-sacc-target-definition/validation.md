# Validation — 022-sacc-target-definition

> Status: draft · Last updated: 2026-09-08
> **How we know it's done.** Durable: keep after the feature ships.

## 1. Definition of done
- [x] Three variants emitted with published conflict-drop counts.
- [x] `plate_prior` present on every split of every multi-category variant.
- [x] Every metric carries a bootstrap 95% CI and its chance level.
- [ ] `02_audit_labels.py --table dataset_carbon_only.csv` exits 0 (TG-06). **Gate for this spec.**
- [ ] `VERDICT.md` states upheld / superseded / withdrawn (TG-04, awaiting D-MPNN).
- [ ] The four open questions in requirements §14 are answered (TG-07). **Blocked on user.**
- [x] Out-of-scope confirmation passes.

## 2. Traceability matrix
| ID | Requirement (short) | Task group | Check | Type | Verdict | Evidence |
|---|---|---|---|---|---|---|
| FR-001 | `carbon_only` = PM1+PM2A only | TG-01 | CK-01 | automated | ✅ | 156 structures; `categories` single-valued |
| FR-002 | one row per canonical SMILES | TG-01 | CK-02 | automated | ✅ | 178 carbon rows → 156 structures |
| FR-003 | conflicts dropped, not voted | TG-01 | CK-03 | automated | ✅ | 3 dropped (carbon), 25 (merged); printed |
| FR-004 | counts reported per variant | TG-01 | CK-01 | automated | ✅ | stdout: n / positives / prevalence / dropped |
| FR-005 | `merged_as_published` retained | TG-01 | CK-01 | automated | ✅ | 271 structures, prevalence 0.365 |
| FR-006 | plate + category on every row | TG-01 | CK-02 | automated | ✅ | `plates`, `categories` columns |
| FR-007 | `plate_prior` comparator exists | TG-02 | CK-04 | automated | ✅ | AUROC 0.767 [0.703, 0.823] random split |
| FR-008 | run on every split of multi-category variants | TG-02 | CK-04 | automated | ✅ | 3 rows: random, scaffold, class |
| FR-009 | confounded verdict when CIs overlap | TG-04 | CK-05 | measured | ✅ **CONFOUNDED** | published 0.753 lies inside plate_prior's [0.703, 0.823]; best structural model (ecfp_gbm, scaffold) 0.770 [0.710, 0.826] overlaps plate_prior 0.762 [0.700, 0.819] almost completely |
| FR-010 | audit fails on off-scope rows | TG-03, TG-06 | CK-06 | automated | ⚠ | A4 FAILs on `labels_sacc.csv` as designed; not yet pointed at the emitted variant |
| FR-011 | explicit verdict on 0.753 | TG-04 | CK-05 | inspection | ⬜ | `VERDICT.md` pending the D-MPNN run |
| FR-012 | separate targets if N or P/S is ever modelled | TG-01 | CK-07 | inspection | ✅ | the variant mechanism enforces it; no merged column can be produced |
| NFR-001 | prevalence spread ≤ 0.05 in a variant | TG-06 | CK-08 | measured | ✅ | `carbon_only` spread = 0.023 (PM1 0.158 vs PM2A 0.135) |
| NFR-002 | 0 label conflicts in a variant | TG-06 | CK-09 | measured | ✅ | conflicts removed by construction |
| NFR-003 | every metric has a 95% CI | 024 TG-01 | CK-10 | automated | ✅ | `metrics_pooled.csv`: `auroc_lo/hi`, `auprc_lo/hi` non-null on all 51 rows |
| NFR-004 | AUPRC printed beside chance | 024 TG-01 | CK-10 | automated | ✅ | `prevalence` column present on all rows |
| CON-001 | carbon only | TG-01 | CK-01 | automated | ✅ | |
| CON-002 | protocol suits n≈150 | 024 | CK-11 | inspection | ✅ | 5-fold CV pooled out-of-fold + 2000-sample bootstrap, no single holdout |
| CON-004 | the loss is reported | TG-01 | CK-03 | automated | ✅ | drop counts in stdout and in this matrix |
| CON-003 | binarisation inherited; no re-thresholding available | TG-01 | CK-12 | inspection | ✅ | `label_rule` in `labels_sacc.csv` states it verbatim; Supplementary Data 1 publishes colour-coded calls, not OD, so no threshold sweep is possible (021 CON-005) |

Verdicts: ⬜ not run · ✅ pass · ❌ fail · ⚠ accepted exception.

## 3. Automated checks

### CK-01 — variant definitions and counts
- Covers: FR-001, FR-004, FR-005, CON-001
- Command: `python analysis/sacc/scripts/03_splits.py`
- Expected: three variant lines; `carbon_only` has one distinct `categories` value.
- Actual — PASS:
  ```
  merged_as_published    structures= 271 positives= 99 prevalence=0.365  (dropped 25 conflicted)
  carbon_only            structures= 156 positives= 20 prevalence=0.128  (dropped  3 conflicted)
  carbon_only_strict     structures= 144 positives= 18 prevalence=0.125  (dropped  0 conflicted)
  ```

### CK-02 — deduplication and provenance columns
- Covers: FR-002, FR-006
- Command:
  ```
  python -c "
  import pandas as pd
  d=pd.read_csv('analysis/sacc/out/dataset_carbon_only.csv')
  assert d.smiles.is_unique
  assert set(d.categories.unique())=={'Carbon'}
  assert d[['plates','categories','n_wells']].notna().all().all()
  print('CK-02 OK', len(d))"
  ```
- Expected: `CK-02 OK 156`
- Actual: PASS.

### CK-03 — conflicts are dropped, never voted
- Covers: FR-003, CON-004
- Command:
  ```
  python -c "
  import pandas as pd
  lab=pd.read_csv('analysis/sacc/out/labels_sacc.csv')
  ds=pd.read_csv('analysis/sacc/out/dataset_carbon_only.csv')
  conf=pd.read_csv('analysis/sacc/out/audit_label_conflicts.csv')
  assert not set(ds.smiles) & set(conf.iloc[:,0]), 'a conflicted structure survived into the variant'
  print('CK-03 OK')"
  ```
- Expected: `CK-03 OK`
- Actual: PASS.

### CK-04 — the confound probe ran on every split
- Covers: FR-007, FR-008
- Command:
  ```
  python -c "
  import pandas as pd
  d=pd.read_csv('analysis/sacc/out/metrics_pooled.csv')
  p=d[(d.model=='plate_prior')&(d.dataset=='merged_as_published')]
  assert set(p.split)=={'random','scaffold','class'}, p.split.tolist()
  print(p[['split','auroc','auroc_lo','auroc_hi','auprc']].to_string(index=False))"
  ```
- Actual — PASS:
  ```
     split  auroc  auroc_lo  auroc_hi  auprc
    random  0.767     0.703     0.823  0.610
  scaffold  0.762     0.700     0.819  0.603
     class  0.762     0.703     0.821  0.604
  ```

### CK-05 — the confound verdict
- Covers: FR-009, FR-011
- Method: compare the published point estimate and the best structural model's CI against
  `plate_prior`'s CI on the identical split.
- Expected: an explicit verdict sentence in `VERDICT.md`.
- Actual — the comparison is done and FR-009's condition is **met** (result is confounded);
  the memo itself is pending TG-04.

### CK-08 / CK-09 / CK-10 — variant-level audit and metric hygiene
- Covers: NFR-001, NFR-002, NFR-003, NFR-004
- Command: `python analysis/sacc/scripts/02_audit_labels.py --table dataset_carbon_only.csv`
- Expected: `AUDIT PASSED`, exit 0.
- Actual: ⬜ **not run — the `--table` argument does not exist yet (TG-06).** NFR-001/002 were
  verified by hand from the variant builder's output; NFR-003/004 by column presence in
  `metrics_pooled.csv` (51/51 rows complete).

## 4. Manual verification script
Setup: `analysis/sacc/out/` populated by scripts 01–04.

1. Open `analysis/sacc/out/audit_label_conflicts.csv`. → expected: 25 rows; the `categories`
   column shows `Carbon;Nitrogen` or similar on ~21 of them, i.e. the conflicts are
   predominantly an artefact of merging plates rather than assay noise.
2. Pick three amino acids (L-glutamine, L-leucine, L-alanine) in that file. → expected: each
   has one label on a carbon plate and the opposite on PM3B, which is the expected biology and
   confirms the diagnosis.
3. In `metrics_pooled.csv`, filter `dataset == merged_as_published`. → expected: `plate_prior`
   is not the worst model on any split, and beats `tanimoto_1nn` on all three.
4. Filter `dataset == carbon_only`, `split == class`. → expected: every model's AUROC CI
   contains 0.5, i.e. no model generalises across held-out chemical classes.

## 5. Non-functional verification

| NFR | Tool | Measurement | Threshold | Result |
|---|---|---|---|---|
| NFR-001 | variant builder | max−min prevalence across categories in the variant | ≤ 0.05 | **0.023** ✅ |
| NFR-002 | construction + CK-03 | conflicted structures in the variant | 0 | **0** ✅ |
| NFR-003 | `04_benchmark_baselines.py` | rows with non-null CI bounds | 100% | **51/51** ✅ |
| NFR-004 | same | rows with a prevalence column | 100% | **51/51** ✅ |

## 6. Edge-case checks

| Case (from requirements §9) | Check | Expected | Result |
|---|---|---|---|
| empty variant after filtering | — | abort | ⬜ not implemented (no variant is empty) |
| every structure conflicted | — | abort | ⬜ not implemented |
| single-class fold | benchmark loop `if te.activity.nunique() > 1` | fold skipped | ✅ implemented; not exercised on these variants |
| fold with 0 positives | pooled out-of-fold reporting | pooled metric only | ✅ pooled OOF is the reported number throughout |
| `plate_prior` on a single-category variant | `if df.categories.nunique() < 2: continue` | skipped | ✅ absent from `carbon_only*` rows, as intended |
| **the confound probe wins** | CK-04 vs CK-05 | recorded as the finding | ✅ **it does, and it is recorded** |
| CI wider than the point estimate | NFR-003 | reported anyway | ✅ e.g. carbon_only/random AUPRC 0.274 [0.169, 0.479] |
| duplicates with agreeing labels | CK-02 | collapsed, `n_wells` records it | ✅ |

## 7. Regression protection

| Existing behaviour at risk | Why | Check that proves it still works |
|---|---|---|
| The published 0.753 remains reproducible | it is the object of the correction and must not become unverifiable | `merged_as_published` retained (FR-005); the original `activity_80/20.csv` digests recorded in spec 026 |
| *P. putida* headline result | shares the resolution pipeline; **7 contradictory structures found there too** | spec **027** extends this audit to all three organisms — do not report the putida number until it passes |
| *E. coli* transfer result | **28 contradictory structures of 211; prevalence 0.507** | spec 027 |
| `labels_sacc.csv` | consumed by 023–026 | audit A0/A3/A5 stay PASS |

## 8. Human review checklist
- [ ] **Open question 1 is answered:** was the four-plate merge deliberate?
- [ ] The decision to drop rather than `max` conflicted structures is accepted.
- [ ] The under-powered nature of `carbon_only` (20 positives) is accepted as a reporting
      constraint, and the user has decided whether the *S. cerevisiae* result is reported as a
      result or as a limitation.
- [ ] The cross-organism finding (putida 7, ecoli 28 contradictions) is triaged before any
      other organism's number is reported.
- [ ] No metric anywhere in the manuscript is quoted without its split name and CI.

## 9. Out-of-scope confirmation
- [x] No nitrogen or P/S model was trained.
- [x] No compounds were added from other sources to raise n.
- [x] No multi-task model was built (deferred, with a revive trigger in plan.md).
- [x] No label was re-derived from OD.
- [x] No SMILES was re-resolved (spec 025).

## 10. Sign-off

| Role | Who | Evidence needed | Date |
|---|---|---|---|
| Owner | <EMAIL> | CK-01…CK-04 output above, TG-06 passing, `VERDICT.md`, and answers to the four open questions | — |
