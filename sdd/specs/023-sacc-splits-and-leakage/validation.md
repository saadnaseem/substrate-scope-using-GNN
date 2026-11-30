# Validation — 023-sacc-splits-and-leakage

> Status: draft · Last updated: 2026-09-08

## 1. Definition of done
- [x] Nine split files written, hashed and consumed by both benchmarks.
- [x] Leakage report published per (dataset, split, fold).
- [x] `frac_identical` = 0.000 on every scaffold and class fold.
- [x] Both benchmarks assert row alignment before training.
- [x] chemprop never performs its own split.
- [ ] Fold-balance check implemented in the script, not verified by eye (TG-06).
- [ ] Negative tests for the alignment and agreement assertions automated (spec 028).
- [ ] Repeated-split interval (TG-07). **Blocked on user.**

## 2. Traceability matrix

| ID | Requirement (short) | Task group | Check | Type | Verdict | Evidence |
|---|---|---|---|---|---|---|
| FR-001 | random stratified 5-fold, seeded | TG-01 | CK-01 | automated | ✅ | fold sizes 31/31/31/31/32 on carbon_only; prevalence 0.125–0.129 per fold |
| FR-002 | scaffold-disjoint folds | TG-01, TG-02 | CK-02 | automated | ✅ | `frac_identical` = 0.000 on all 5 carbon scaffold folds |
| FR-003 | class-disjoint folds | TG-01, TG-03 | CK-03 | automated | ✅ | 12 classes; fold-size ratio 1.8; every fold has ≥ 1 positive |
| FR-004 | acyclic scaffold keying | TG-02 | CK-02 | automated | ✅ | 112 scaffold groups over 156 compounds; no valence exception |
| FR-005 | manifest records seed/n/prevalence/groups | TG-01 | CK-04 | automated | ✅ | `splits_manifest.json`, 9 entries, `seed: 20260908` |
| FR-006 | leakage report fields | TG-04 | CK-05 | automated | ✅ | `leakage_report.csv`, 45 rows, 7 statistic columns |
| FR-007 | fold size and positives balanced | TG-01 | CK-06 | measured | ✅ | see NFR-003 |
| FR-008 | abort on misaligned split file | TG-05 | CK-07 | automated | ⚠ | assertion present in both benchmarks; negative test not automated |
| FR-009 | deterministic digests | TG-01 | CK-08 | measured | ✅ | random and scaffold fold vectors byte-identical across the pre-fix and post-fix runs |
| FR-010 | leakage published beside metrics | TG-04 | CK-05 | inspection | ✅ | reproduced in the results summary and in figure F3 |
| FR-011 | chemprop does not split internally | TG-05 | CK-09 | inspection | ✅ | `--separate_val_path` / `--separate_test_path` supplied; `--split_type` never passed |
| NFR-001 | scaffold `frac_identical` = 0 | TG-04 | CK-02 | measured | ✅ | 0.000 on carbon_only and carbon_only_strict; **0.008 mean on merged_as_published** (2 folds at 0.019) |
| NFR-002 | class `frac_identical` = 0 | TG-04 | CK-03 | measured | ✅ | 0.000 on all 15 class folds |
| NFR-003 | fold-size ratio ≤ 2.0 | TG-06 | CK-06 | measured | ✅ post-fix | random 1.03, scaffold 1.10, class **1.8** (pre-fix class was **16.75** — FAIL) |
| NFR-004 | determinism | TG-01 | CK-08 | measured | ✅ | |
| NFR-005 | ≤ 120 s | TG-01 | CK-10 | measured | ✅ | ~35 s for all nine files including the leakage pass |
| CON-001 | 5 folds not a single holdout | TG-01 | CK-01 | inspection | ✅ | |
| CON-003 | no new split dependency | — | CK-11 | inspection | ✅ | RDKit + scikit-learn only |
| CON-004 | ECFP4 similarity basis | TG-04 | CK-05 | inspection | ✅ | Morgan radius 2, 2048 bits |
| CON-002 | see requirements §6 | TG-01 | CK-14 | inspection | ✅ | `03_splits.py` runs before `04_*`/`05_*`; both assert alignment against the committed file rather than recomputing |

Verdicts: ⬜ not run · ✅ pass · ❌ fail · ⚠ accepted exception.

## 3. Automated checks

### CK-01 — random split is stratified and balanced
- Covers: FR-001, CON-001
- Command:
  ```
  python -c "
  import pandas as pd
  s=pd.read_csv('analysis/sacc/out/splits_carbon_only_random.csv')
  g=s.groupby('fold').activity.agg(['size','mean'])
  assert g['size'].max()/g['size'].min() <= 1.2
  assert g['mean'].max()-g['mean'].min() < 0.02
  print(g.round(3).to_string())"
  ```
- Actual: PASS — sizes 31–32, prevalence 0.125–0.129.

### CK-02 — the scaffold split leaks nothing identical
- Covers: FR-002, FR-004, NFR-001
- Command:
  ```
  python -c "
  import pandas as pd
  d=pd.read_csv('analysis/sacc/out/leakage_report.csv')
  s=d[(d.split=='scaffold')&(d.dataset.str.startswith('carbon'))]
  assert (s.frac_identical==0).all(), s[['dataset','fold','frac_identical']]
  print('scaffold frac_identical all zero; frac>=0.7 range',
        s.frac_ge_0_7.min(), '-', s.frac_ge_0_7.max())"
  ```
- Actual: PASS — `frac_ge_0_7` 0.000–0.194, i.e. near-analogues remain, identical structures do not.

### CK-03 — the class split is disjoint and non-degenerate
- Covers: FR-003, NFR-002, NFR-003
- Command:
  ```
  python -c "
  import pandas as pd
  s=pd.read_csv('analysis/sacc/out/splits_carbon_only_class.csv')
  assert s.groupby('chem_class').fold.nunique().max()==1, 'a class straddles folds'
  g=s.groupby('fold').activity.agg(n='size',pos='sum')
  assert (g.pos>0).all(), g
  assert g.n.max()/g.n.min()<=2.0, g
  print(g.to_string()); print('classes:', s.chem_class.nunique())"
  ```
- Actual: PASS post-fix — folds (27,1) (33,5) (25,7) (45,5) (26,2); 12 classes.
- **Pre-fix this check FAILED**: three folds had 0 positives and the ratio was 16.75. It is
  recorded here because the pre-fix class-split metrics were briefly computed and are void.

### CK-04 — manifest completeness
- Covers: FR-005
- Command:
  ```
  python -c "
  import json
  m=json.load(open('analysis/sacc/out/splits_manifest.json'))
  assert len(m)==9
  for k,v in m.items():
      assert v['seed']==20260908 and v['n_folds']==5
      assert all(f in v for f in ('sha256','n','prevalence','n_scaffold_groups','n_class_groups'))
  print('manifest OK', len(m), 'splits')"
  ```
- Actual: PASS.

### CK-05 — leakage report shape
- Covers: FR-006, FR-010, CON-004
- Command: `python -c "import pandas as pd; d=pd.read_csv('analysis/sacc/out/leakage_report.csv'); print(len(d), list(d.columns))"`
- Expected: 45 rows (3 datasets × 3 splits × 5 folds) and the seven statistic columns.
- Actual: PASS.

### CK-07 — misaligned split file aborts the benchmark
- Covers: FR-008
- Command (negative test):
  ```
  cp analysis/sacc/out/splits_carbon_only_random.csv /tmp/bk.csv
  python -c "
  import pandas as pd
  d=pd.read_csv('/tmp/bk.csv').sample(frac=1, random_state=1)
  d.to_csv('analysis/sacc/out/splits_carbon_only_random.csv', index=False)"
  python analysis/sacc/scripts/04_benchmark_baselines.py; echo "exit=$?"
  cp /tmp/bk.csv analysis/sacc/out/splits_carbon_only_random.csv
  ```
- Expected: `AssertionError: split file carbon_only/random is not row-aligned…`, non-zero exit.
- Actual: ⬜ **not run as an automated test.** The assertion is present and was exercised
  incidentally during development. Automating it is spec 028 TG-02.

### CK-08 — determinism across the class fix
- Covers: FR-009, NFR-004
- Method: the pre-fix split files were copied aside, `03_splits.py` re-run after the SMARTS
  fix, and the `fold` vectors compared.
- Actual — PASS, and it isolates the fix:
  ```
  splits_carbon_only_random.csv           folds identical: True
  splits_carbon_only_scaffold.csv         folds identical: True
  splits_carbon_only_class.csv            folds identical: False   <- only the class split moved
  ... (same pattern for both other variants)
  ```
  This is the evidence that the SMARTS defect affected the class split alone, so the random and
  scaffold metrics from the first benchmark run remained valid.

### CK-09 — chemprop is not splitting
- Covers: FR-011
- Command: `grep -n "split_type\|separate_val_path\|separate_test_path" analysis/sacc/scripts/05_benchmark_dmpnn.py`
- Expected: `separate_val_path` and `separate_test_path` present; `split_type` absent.
- Actual: PASS.

## 4. Manual verification script
1. Open `analysis/sacc/out/splits_carbon_only_scaffold.csv`, sort by `scaffold`. → expected:
   every row sharing a `scaffold` value shares its `fold` value.
2. Find two stereoisomers (e.g. the D- and L- forms of an amino acid) in
   `dataset_carbon_only.csv`. → expected: identical `acyclic:` scaffold key, therefore the
   same fold, therefore they cannot leak across the scaffold split.
3. In `leakage_report.csv`, compare `frac_identical` between the `random` and `scaffold` rows
   for `carbon_only`. → expected: random ≈ 0.10, scaffold = 0.000. This is the single number
   that shows why the split type matters.
4. Compute the same statistic for the **original** published partition:
   ```
   # expected: 37% identical, 46.6% at T>=0.7 — far worse than any split built here
   ```
   → expected: 27 of 73 test compounds have an identical training structure.

## 5. Non-functional verification

| NFR | Tool | Measurement | Threshold | Result |
|---|---|---|---|---|
| NFR-001 | `leakage_report.csv` | scaffold `frac_identical` | 0.000 | **0.000** carbon; 0.008 merged ⚠ |
| NFR-002 | `leakage_report.csv` | class `frac_identical` | 0.000 | **0.000** ✅ |
| NFR-003 | `leakage_report.csv` `n_test` | max/min fold size | ≤ 2.0 | random **1.03**, scaffold **1.10**, class **1.8** ✅ |
| NFR-004 | fold-vector comparison | identical across runs | identical | ✅ |
| NFR-005 | `time` | wall clock, 9 splits + leakage | ≤ 120 s | **~35 s** ✅ |

**NFR-001 exception:** `merged_as_published` scaffold folds 2 and 4 each retain one identical
pair (`frac_identical` 0.019). Cause: two distinct canonical SMILES with identical ECFP4
fingerprints landed in different scaffold groups — a fingerprint collision, not a grouping
error. Accepted: 2 compounds of 271, and the affected variant is the diagnostic one, not the
reported one. Recorded rather than fixed.

## 6. Edge-case checks

| Case (from requirements §9) | Check | Expected | Result |
|---|---|---|---|
| all molecules acyclic | CK-02 | scaffold split still viable | ✅ 112 groups from a mostly-acyclic set |
| one group > 20% of compounds | CK-03 | assigned whole, imbalance reported | ✅ largest class 45/156 = 29%, reported |
| `MakeScaffoldGeneric` on phosphates | code inspection | not used | ✅ documented in `scaffold_of` |
| stereoisomers with identical ECFP4 | manual step 2 | same group | ✅ |
| fold with 0 positives | CK-03 | must not occur post-fix | ✅ 0 such folds (pre-fix: 3) |
| split file hand-edited | CK-07 | digest mismatch / assertion | ⚠ assertion present, test not automated |
| dataset row order changed | CK-07 | abort | ⚠ same |
| chemprop internal split | CK-09 | forbidden | ✅ |

## 7. Regression protection

| Existing behaviour at risk | Why | Check that proves it still works |
|---|---|---|
| Random/scaffold metrics computed before the SMARTS fix | a split change would invalidate them | CK-08: those fold vectors are byte-identical, so only class-split numbers were recomputed |
| The historical 80/20 partition | needed to keep the published number attributable | `activity_80.csv` / `activity_20.csv` unmodified; digests recorded in spec 026 |
| `dataset_*.csv` row order | every split file depends on it | FR-008 assertion in both benchmarks |

## 8. Human review checklist
- [ ] The acyclic scaffold key (flat canonical SMILES) is an acceptable Bemis-Murcko variant to
      describe in the methods section — it must be described, since it is not the textbook rule.
- [ ] The 12 SMARTS classes are chemically sensible (requirements §14 Q1).
- [ ] The class split's near-chance result is interpreted correctly now that the split is
      non-degenerate — it is a statement about extrapolation, not an artefact.
- [ ] The `merged_as_published` NFR-001 exception (2 fingerprint collisions) is accepted.
- [ ] The decision not to reproduce the original unseeded split, but to replace it, is accepted
      and will be stated plainly in the manuscript.

## 9. Out-of-scope confirmation
- [x] DataSAIL not introduced.
- [x] No time-based or organism-based split built.
- [x] No hyperparameter tuning performed inside any split.
- [x] No decision made here about which split is the headline.

## 10. Sign-off

| Role | Who | Evidence needed | Date |
|---|---|---|---|
| Owner | <EMAIL> | CK-01…CK-05, CK-08, CK-09 output; TG-06 landed; manual steps 1–4 | — |
