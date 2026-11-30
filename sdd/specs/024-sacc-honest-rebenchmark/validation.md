# Validation — 024-sacc-honest-rebenchmark

> Status: draft · Last updated: 2026-09-08
> **Reporting status: the baseline half is complete and decisive. The D-MPNN half is
> executing. Every ⬜ and [~] below is honest — nothing is marked passing that was not run.**

## 1. Definition of done
- [x] Six comparators evaluated on all 9 (variant × split) cells; 51 pooled metric rows.
- [x] Every metric row carries a bootstrap 95% CI and its chance level.
- [x] Per-compound out-of-fold predictions stored for every baseline.
- [x] chemprop 1.7.1 installed from the in-tree source and driven with an external partition;
      wiring verified end to end by `--smoke`.
- [ ] D-MPNN 45-fold matrix complete (TG-02). **In progress.**
- [ ] `feature_set` / `tuning_budget` / `underpowered` columns in the metrics table (TG-03).
- [ ] `applicability_domain.csv` emitted as a standalone table (TG-04).
- [ ] `VERDICT.md` final rather than provisional (TG-05).
- [ ] Re-run reproducibility measured (TG-06).
- [ ] 10-seed ensemble decision (TG-07). **Blocked on user.**

## 2. Traceability matrix

| ID | Requirement (short) | Task group | Check | Type | Verdict | Evidence |
|---|---|---|---|---|---|---|
| FR-001 | all models × 3 splits × 3 variants | TG-01, TG-02 | CK-01 | automated | ⚠ | baselines ✅ 51 rows; D-MPNN in progress |
| FR-002 | pooled OOF, not mean-of-folds | TG-01 | CK-02 | inspection | ✅ | metrics computed from the pooled `oof` array |
| FR-003 | bootstrap 95% CI, n=2000 | TG-01 | CK-03 | automated | ✅ | 51/51 rows have `auroc_lo/hi`, `auprc_lo/hi` |
| FR-004 | prevalence beside AUPRC | TG-01 | CK-03 | automated | ✅ | `prevalence` column, 51/51 |
| FR-005 | seven named comparators | TG-01, TG-02 | CK-01 | automated | ⚠ | 6 of 7 present; `dmpnn` pending |
| FR-006 | original hyperparameters verbatim | TG-02 | CK-04 | inspection | ✅ | depth 3, dropout 0.05, hidden 1500, FFN 3×1500, batch 50, 30 epochs, `rdkit_2d_normalized`, `--no_features_scaling` — matched to `checkpoints_rdkit/0/args.json` |
| FR-007 | per-compound OOF predictions stored | TG-01, TG-02 | CK-05 | automated | ✅ | `oof_baselines.csv` ≈ 1.0 MB, one row per (variant, split, model, compound) |
| FR-008 | val set from training folds only | TG-02 | CK-06 | inspection | ✅ | `rng.choice` over `train_idx` only; `fit_idx = train_idx − val_idx`; test fold never touched |
| FR-009 | single-class folds skipped and counted | TG-01 | CK-07 | inspection | ✅ | `if te.activity.nunique() > 1` guard; no such fold occurred post-class-fix |
| FR-010 | feature set + tuning budget recorded | TG-03 | CK-08 | automated | ⬜ | documented in requirements §7 and the script docstring, **not yet in the table** |
| FR-011 | under-power flag | TG-03 | CK-08 | automated | ⬜ | not implemented |
| FR-012 | explicit verdict on 0.753 | TG-05 | CK-09 | inspection | ⚠ | provisional verdict written; final wording awaits the D-MPNN |
| FR-013 | calibration / ECE | TG-04 | CK-10 | automated | ⚠ | implemented in figure F7; standalone table not emitted |
| FR-014 | applicability-domain stratification | TG-04 | CK-11 | automated | ⚠ | implemented in figure F8; standalone table not emitted |
| NFR-001 | 100% of rows have a CI | TG-01 | CK-03 | measured | ✅ | 51/51 |
| NFR-002 | identical folds for every model | TG-01 | CK-12 | automated | ✅ | row-alignment assertion in both scripts |
| NFR-003 | ≤ 180 s per D-MPNN fold | TG-02 | CK-13 | measured | ✅ so far | 16 s at 5 epochs; ~75 s at 30 epochs on the folds completed |
| NFR-004 | ≤ 120 min total | TG-01, TG-02 | CK-13 | measured | ⚠ | the two scripts were run **concurrently**, which inflated both; serial estimate ~15 min + ~60 min |
| NFR-005 | re-run within ±0.01 AUROC | TG-06 | CK-14 | measured | ⬜ | not run |
| CON-002 | no tuning | TG-02 | CK-04 | inspection | ✅ | hyperparameters are a frozen literal in the script |
| CON-004 | chemprop 1.7.1 | TG-02 | CK-15 | automated | ✅ | `chemprop==1.7.1` from the in-tree source, `--no-deps` |
| CON-001 | CPU only / Python 3.12 env | TG-01, TG-02 | CK-13 | inspection | ✅ | `args.json` records `cuda: false`, `device: cpu`; 21–29 s per fold |
| CON-003 | see requirements §6 | TG-01, TG-05 | CK-16 | inspection | ✅ | no point comparison is drawn; every claim in `VERDICT.md` is stated as a CI overlap |

Verdicts: ⬜ not run · ✅ pass · ❌ fail · ⚠ accepted exception / partial.

## 3. Automated checks

### CK-01 — the comparator matrix is complete
- Covers: FR-001, FR-005
- Command:
  ```
  python -c "
  import pandas as pd
  d=pd.read_csv('analysis/sacc/out/metrics_pooled.csv')
  print(d.pivot_table(index='model', columns=['dataset','split'], values='auroc').round(3).to_string())"
  ```
- Actual: PASS for the six baselines — 51 rows = 6 models × 9 cells, minus the 6 vacuous
  `plate_prior` cells on the two single-category variants (correctly skipped).

### CK-03 — every metric carries its uncertainty and its chance level
- Covers: FR-003, FR-004, NFR-001
- Command:
  ```
  python -c "
  import pandas as pd
  d=pd.read_csv('analysis/sacc/out/metrics_pooled.csv')
  cols=['auroc_lo','auroc_hi','auprc_lo','auprc_hi','prevalence']
  assert d[cols].notna().all().all(), d[d[cols].isna().any(axis=1)]
  print(f'{len(d)}/{len(d)} rows complete')"
  ```
- Actual: PASS — `51/51 rows complete`.

### CK-04 — D-MPNN fidelity to the original run
- Covers: FR-006, CON-002
- Command:
  ```
  python -c "
  import json
  orig=json.load(open('pipeline/biolog_data_V9_saccromyces_09242025 copy/chemprop/checkpoints_rdkit/0/args.json'))
  keep=['depth','dropout','ffn_hidden_size','ffn_num_layers','hidden_size','batch_size','epochs','features_generator','no_features_scaling','dataset_type','aggregation']
  print({k:orig[k] for k in keep})"
  ```
- Expected: `depth 3, dropout 0.05, ffn_hidden_size 1500, ffn_num_layers 3, hidden_size 1500,
  batch_size 50, epochs 30, features_generator ['rdkit_2d_normalized'],
  no_features_scaling True, dataset_type classification, aggregation mean`
- Actual: PASS — matches the frozen `HPARAMS` literal and CLI flags in `05_benchmark_dmpnn.py`.
- **Deliberate differences, all recorded:** `--separate_val_path` / `--separate_test_path`
  replace the internal `--split_type random --split_sizes 0.8 0.1 0.1`; `--metric prc-auc`
  replaces `--metric auc` for early stopping under imbalance; `--seed 20260908` replaces the
  per-run seeds 0–9; one seed per fold replaces the 10-seed ensemble (ADR-010).

### CK-06 — the test fold never leaks into validation
- Covers: FR-008
- Command: `grep -n "val_idx\|fit_idx\|test_idx" analysis/sacc/scripts/05_benchmark_dmpnn.py`
- Expected: `val_idx` sampled only from `train_idx`; `fit_idx = set(train_idx) − set(val_idx)`;
  `test_idx` used only to write `test.csv`.
- Actual: PASS.

### CK-12 — every model saw the same folds
- Covers: NFR-002
- Command: `grep -n "not row-aligned\|is not row-aligned" analysis/sacc/scripts/0[45]*.py`
- Expected: an assertion in each script.
- Actual: PASS — present in both.

### CK-15 — chemprop version
- Covers: CON-004
- Command: `python -c "import chemprop; print(chemprop.__version__)"`
- Actual: PASS — `1.7.1`.

## 4. Manual verification script
1. Open `metrics_pooled.csv`, filter `dataset == merged_as_published`, `model == plate_prior`.
   → expected: AUROC 0.767 / 0.762 / 0.762 across random / scaffold / class, CI ≈ [0.70, 0.82].
2. Compare that CI with `performance_results.txt` (AUROC 0.753). → expected: the published
   value lies **inside** the plate-prior CI. This is the finding.
3. Filter `dataset == carbon_only`, `split == scaffold`. → expected: the best model's AUROC CI
   excludes 0.5, i.e. a weak but non-null signal survives leakage control.
4. Filter `dataset == carbon_only`, `split == class`. → expected: every CI contains 0.5.
5. Confirm `tanimoto_1nn` and the learned models overlap on the carbon-only scaffold split.
   → expected: overlap, i.e. no evidence that a learned model beats similarity at this n.

## 5. Non-functional verification

| NFR | Tool | Measurement | Threshold | Result |
|---|---|---|---|---|
| NFR-001 | CK-03 | rows with complete CI | 100% | **51/51** ✅ |
| NFR-002 | CK-12 | alignment assertion present | both scripts | ✅ |
| NFR-003 | per-fold print | wall clock per D-MPNN fold | ≤ 180 s | **~75 s** at 30 epochs ✅ (16 s at 5) |
| NFR-004 | `time` | total wall clock | ≤ 120 min | ⚠ measured under concurrency; serial estimate ~75 min |
| NFR-005 | two runs | pooled AUROC delta | ≤ 0.01 | ⬜ not run |

## 6. Edge-case checks

| Case (from requirements §9) | Check | Expected | Result |
|---|---|---|---|
| single-class fold | CK-07 | skipped and counted | ✅ guard present; did not trigger |
| no positives in training folds | code guard | model skipped with a reason | ✅ present in both scripts |
| `plate_prior` on a single-category variant | CK-01 | omitted, omission stated | ✅ absent from `carbon_only*` |
| chemprop training crash | stdout/stderr tail printed, run continues | fold skipped | ✅ exercised — the first run failed on `--target_columns` being rejected by `chemprop_predict`, and the handler printed the argparse error rather than a traceback |
| bootstrap resample with one class | `if len(np.unique(y[i])) < 2: continue` | discarded | ✅ |
| RDKit descriptor NaN/inf | `SimpleImputer(strategy='median')` | imputed, stated | ✅ in the `rdkit2d_gbm` pipeline |
| variant with < 20 positives | FR-011 | flagged | ⬜ not implemented |
| a baseline beats the D-MPNN | manual step 5 | reported as the result | ✅ `ecfp_gbm` beats every other model on the merged random split (0.799) and this is reported |
| re-run drift | CK-14 | ≤ 0.01 | ⬜ not run |

## 7. Regression protection

| Existing behaviour at risk | Why | Check that proves it still works |
|---|---|---|
| The published numbers stay quotable | they are the object of the correction | `performance_results.txt`, `test_20_results_rdkit.csv`, `activity_20.csv` unmodified; figure F10 is computed directly from them |
| The original chemprop checkpoints | evidence of what was run | `checkpoints_rdkit/` untouched; `args.json` read only |
| chemprop's own behaviour | installed from the in-tree source with `--no-deps` into a separate venv | CK-15; the project's own `.venv` (empty, Python 3.9.6) is untouched |
| Baseline metrics computed before the class-split fix | a split change invalidates them | 023 CK-08: random and scaffold fold vectors are byte-identical, so only class rows were recomputed |

## 8. Human review checklist
- [ ] `--metric prc-auc` for early stopping instead of the original `auc` is accepted — it is
      the better choice under 12.8% prevalence, but it is a deviation and must be stated.
- [ ] One seed per fold instead of the 10-seed ensemble is accepted, or TG-07 is scheduled.
- [ ] The verdict wording in `VERDICT.md` is accurate and appropriately scoped to
      *S. cerevisiae*.
- [ ] The four open questions in requirements §14 are answered before 026 begins.
- [ ] No metric in the manuscript is quoted without variant, split, CI and prevalence.
- [ ] No debug output or dead code in either benchmark script.

## 9. Out-of-scope confirmation
- [x] No hyperparameter tuning was performed.
- [x] No new architecture was introduced.
- [x] No seed ensembling was used as a performance claim.
- [x] No other organism was re-benchmarked here.
- [x] No wet-lab validation was implied.

## 10. Sign-off

| Role | Who | Evidence needed | Date |
|---|---|---|---|
| Owner | <EMAIL> | TG-02 complete, CK-01/03/04 output, `VERDICT.md` final, manual steps 1–5 | — |
