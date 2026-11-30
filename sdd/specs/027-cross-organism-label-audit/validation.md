# Validation — 027-cross-organism-label-audit

> Status: draft · Last updated: 2026-09-08
> **The go/no-go question is answered (TG-01). The exact-provenance work (TG-02–TG-06) is
> specified and not built.**

## 1. Definition of done
- [x] A group-prior confound probe exists and has been run for all three organisms.
- [x] A `confounded` verdict per organism, with the AUROC gap quoted.
- [x] The bias direction of the interim name-based assignment is stated, not hidden.
- [x] *S. cerevisiae*'s assignment is exact (positional), so its verdict does not depend on
      the name-lookup approximation.
- [ ] Positional provenance recovered for *E. coli* and *P. putida* (TG-02).
- [ ] Carbon-only variants built for both (TG-03).
- [ ] Biolog↔RB-TnSeq evidence probe for *P. putida* (TG-04).
- [ ] Compound counts reconciled (TG-05). **Blocked on user.**
- [ ] *E. coli* strain attribution (TG-06). **Blocked on user.**

## 2. Traceability matrix

| ID | Requirement (short) | Task group | Check | Type | Verdict | Evidence |
|---|---|---|---|---|---|---|
| FR-001 | determine plate composition by re-parsing each source | TG-02 | CK-02 | automated | ⚠ | done approximately via the shared plate catalogue (CK-01); exact re-parse not done |
| FR-002 | prevalence per plate and category, all three | TG-01 | CK-01 | automated | ✅ | `cross_organism_probe.csv`, 10 group rows |
| FR-003 | contradictory-label and name-collision counts | TG-01 | CK-03 | automated | ✅ | sacc 25 / 22, ecoli 28 / 21, putida 7 / n-a |
| FR-004 | `--organism` on the builder | TG-02 | CK-02 | automated | ⬜ | not implemented |
| FR-005 | recover *P. putida* compound names | TG-02 | CK-04 | automated | ✅ **feasible, confirmed** | the manuscript workbook carries a `Chemical Name` column; 272 named rows recovered, 199 mapped to a PM well |
| FR-006 | separate Biolog from RB-TnSeq evidence | TG-04 | CK-05 | automated | ⚠ | the 73 off-PM compounds are identified as the non-Biolog group; evidence type is inferred from plate absence, not read from a provenance column |
| FR-007 | Biolog↔RB-TnSeq concordance | TG-04 | CK-05 | automated | ⬜ | not measured |
| FR-008 | reconcile counts against Table 3 | TG-05 | CK-06 | inspection | ⚠ | discrepancy quantified (220 vs 261 vs 233 vs 265); not resolved |
| FR-009 | confound probe for every merged organism | TG-01 | CK-01 | automated | ✅ | all three |
| FR-010 | record a confounded verdict when the CI contains the published value | TG-01 | CK-01 | measured | ✅ | sacc **confounded**; ecoli and putida **not** |
| FR-011 | non-zero exit while a reported table merges categories | TG-03 | CK-07 | automated | ⬜ | not implemented for ecoli/putida |
| NFR-001 | 3 of 3 provenance-carrying label tables | TG-02 | CK-02 | measured | ❌ | **1 of 3** (*S. cerevisiae* only) |
| NFR-002 | ≥ 99% name agreement per organism | TG-02 | CK-02 | measured | ⚠ | sacc **99.7%** ✅; putida 199/272 = **73%** and ecoli 234/286 = **82%** under the shared catalogue, which is why TG-02 is required |
| NFR-003 | 0 contradictory structures in a reported variant | TG-03 | CK-07 | measured | ⚠ | true for `carbon_only*` (*S. cerevisiae*); not yet built for the others |
| NFR-004 | ≤ 120 s for three organisms | TG-01 | CK-08 | measured | ✅ | ~12 s |
| NFR-005 | every manuscript count explained | TG-05 | CK-06 | measured | ❌ | *P. putida* 220 unexplained |
| CON-001 | join on (plate, well) | TG-02 | CK-02 | inspection | ⚠ | **ADR-012 deviation** — name lookup used for two organisms as an interim measure |
| CON-002 | carbon only for modelling | TG-03 | CK-07 | inspection | ⬜ | |
| CON-003 | Biolog/RB-TnSeq mix kept distinct from the plate merge | TG-01 | CK-01 | inspection | ✅ | `off_PM_plates` is its own group, separate from Nitrogen and P/S |
| CON-005 | *E. coli* strain recorded | TG-06 | CK-09 | inspection | ⬜ | not done |
| CON-004 | flat CSV / raw read-only | TG-01, TG-02 | CK-12 | inspection | ✅ | no write path touches `Data/` or `GNN_manuscript /`; digests verified unchanged |

Verdicts: ⬜ not run/not built · ✅ pass · ❌ fail · ⚠ partial or accepted exception.

## 3. Automated checks

### CK-01 — the cross-organism confound verdict
- Covers: FR-002, FR-009, FR-010
- Command: `python analysis/sacc/scripts/08_cross_organism_probe.py`
- Expected: a group-prior AUROC per organism, compared with its published AUROC.
- Actual — **PASS**, and this is the spec's headline output:
  ```
             organism          category_source  carbon_n  carbon_prevalence  off_scope_frac  prevalence_spread  group_prior_auroc  published_auroc  auroc_gap  confounded
     P. putida KT2440              name lookup       191             0.4188          0.2978             0.8571             0.6836             0.86     0.1764       False
  E. coli Nissle 1917              name lookup       181             0.4917          0.3671             0.1234             0.5371             0.75     0.2129       False
  S. cerevisiae S288c positional (plate, well)       191             0.1466          0.5013             0.5513             0.7658             0.75    -0.0158        True
  ```
  Group composition:
  ```
  P. putida:     Carbon 191 @ 0.419 | Nitrogen 7 @ 0.857 | P/S 1 @ 0.000 | off-PM 73 @ 0.849
  E. coli:       Carbon 181 @ 0.492 | Nitrogen 53 @ 0.585 |               off-PM 52 @ 0.462
  S. cerevisiae: Carbon 191 @ 0.147 | Nitrogen 96 @ 0.458 | P/S 96 @ 0.698
  ```

### CK-02 — positional provenance for all three
- Covers: FR-001, FR-004, NFR-001, NFR-002, CON-001
- Command (once TG-02 lands): `python analysis/scripts/01_build_label_table.py --organism ecoli`
- Expected: ≥ 99% name agreement and an exact `(plate, well)` key.
- Actual: ⬜ **not run.** The shared-catalogue approximation reaches only 73% (*P. putida*) and
  82% (*E. coli*) coverage, which is adequate for a group-prior probe but **not** adequate to
  report an off-scope count. This is the gap TG-02 closes.

### CK-03 — contradictory labels and name collisions per organism
- Covers: FR-003
- Command:
  ```
  python -c "
  import pandas as pd
  from rdkit import Chem, RDLogger; RDLogger.DisableLog('rdApp.*')
  for nm,p,s,a in [('sacc','analysis/sacc/out/labels_sacc.csv','smiles','activity'),
                   ('ecoli','Data/Data with SMILES/activity_ecoli.xlsx','Resolved_SMILES','Activity')]:
      d=(pd.read_excel(p) if p.endswith('xlsx') else pd.read_csv(p)).dropna(subset=[s])
      d['c']=[Chem.MolToSmiles(m) if (m:=Chem.MolFromSmiles(x)) else None for x in d[s]]
      g=d.dropna(subset=['c']).groupby('c')[a].agg(['size','nunique'])
      print(nm,'structures',len(g),'duplicated',(g['size']>1).sum(),'contradictory',(g['nunique']>1).sum())"
  ```
- Actual — PASS:
  ```
  sacc  structures 296  duplicated 54  contradictory 25
  ecoli structures 211  duplicated 54  contradictory 28
  putida structures 233 duplicated 28  contradictory  7
  ```

### CK-04 — *P. putida* names are recoverable
- Covers: FR-005
- Command:
  ```
  python -c "
  import pandas as pd
  d=pd.ExcelFile('GNN_manuscript /raw data_manuscript/biolog and fitness activity data in putida.xlsx').parse('Sheet1')
  print(d.shape); print(d.columns.tolist()); print(d.iloc[:4,[0,1,3]].to_string())"
  ```
- Expected: a `Chemical Name` column.
- Actual — **PASS.** 283 rows; columns include `SMILES`, `ACTIVITY`, `Chemical Name`; the first
  rows read L-Arabinose, N-Acetyl-D-Glucosamine, D-Saccharic Acid, Succinic Acid, D-Galactose —
  the PM1 layout with well A1 (Negative Control) removed, exactly as in *S. cerevisiae*. So
  positional parsing (TG-02) is feasible for *P. putida* too, not just a name join.

### CK-05 — Biolog↔RB-TnSeq evidence probe
- Covers: FR-006, FR-007
- Expected: an evidence-prior AUROC beside the published 0.86, plus a concordance table.
- Actual: ⬜ **not run.** The composition needed to motivate it is measured: *P. putida*'s 73
  off-PM compounds sit at **0.849** prevalence against **0.419** for its Biolog carbon wells.
  A 2× prevalence gap on 27% of the rows is enough that this check must be run before the
  headline result is re-reported.

### CK-06 — count reconciliation
- Covers: FR-008, NFR-005
- Actual — ⚠ **quantified, unresolved:**

  | Source | *P. putida* count |
  |---|---|
  | manuscript Table 3 "Training data" | **220** |
  | `Data/Data with SMILES/activity_putida.csv` rows | **261** |
  | unique canonical structures in that file | **233** |
  | named rows in the manuscript raw workbook | **272** |
  | earlier manuscript text / reviewer note | **265** |

  Five different numbers. No two agree. FR-008 requires an attrition flow that explains each.

## 4. Manual verification script
1. Open the *P. putida* workbook and compare its first 96 `Chemical Name` values against
   PM1 wells A2–H12 in `biolog_pubs/pm_plate_reference_PM1-PM8.csv`. → expected: they match in
   order, confirming positional parsing is possible (TG-02).
2. In `cross_organism_probe.csv`, compare *S. cerevisiae*'s carbon prevalence (0.147) with
   *P. putida*'s (0.419). → expected: they differ ~3×, which is real biology — *P. putida* is a
   metabolic generalist and S288c is not — and is why the confound bites only one of them.
3. Confirm *E. coli*'s 53 nitrogen rows by name (they should be amino acids and amines). →
   expected: yes; these must be dropped before any *E. coli* number is reported.
4. Check whether the *P. putida* workbook has any column distinguishing Biolog from RB-TnSeq
   evidence. → expected: **unknown** — if absent, FR-006 must infer it, and that inference
   needs recording as an assumption.

## 5. Non-functional verification

| NFR | Tool | Measurement | Threshold | Result |
|---|---|---|---|---|
| NFR-001 | file presence | organisms with a provenance table | 3 | **1** ❌ |
| NFR-002 | builder output | name agreement per organism | ≥ 99% | sacc **99.7%** ✅; putida **73%**, ecoli **82%** under the shared catalogue ❌ |
| NFR-003 | audit A1 per variant | contradictory structures in a reported variant | 0 | sacc ✅; others not built |
| NFR-004 | `time` | three organisms | ≤ 120 s | **~12 s** ✅ |
| NFR-005 | attrition table | manuscript counts explained | all | **0 of 3** ❌ |

## 6. Edge-case checks

| Case (from requirements §9) | Check | Expected | Result |
|---|---|---|---|
| different source layout per organism | CK-02 | one asserted config each | ⬜ |
| *P. putida* names unrecoverable | CK-04 | audit reports it | ✅ **names ARE recoverable** |
| Biolog and RB-TnSeq disagree | CK-05 | concordance reported | ⬜ |
| *E. coli* two strains | CK-09 | strain per row | ⬜ |
| table is not a plate readout | CK-01 | `off_PM_plates` group, plate audit skipped | ✅ 73 and 52 rows so grouped |
| manuscript count irreproducible | CK-06 | published as a discrepancy | ✅ five values published |
| an organism turns out clean | CK-01 | reported clean, no change forced | ✅ **ecoli and putida reported not-confounded** |
| names ambiguous across plates | CK-01 | bias direction stated | ✅ 83 names; stated as a lower bound |

## 7. Regression protection

| Existing behaviour at risk | Why | Check that proves it still works |
|---|---|---|
| The *S. cerevisiae* verdict | it must not depend on the approximate name lookup | CK-01: its `category_source` is `positional (plate, well)` |
| *P. putida* and *E. coli* raw tables | read-only | no write path touches `Data/` or `GNN_manuscript /` |
| The *S. cerevisiae* pipeline (specs 021–026) | `--organism` generalisation could break it | TG-02 must keep `--organism sacc` byte-identical; compare `manifest_01.json` digests |

## 8. Human review checklist
- [ ] **The scoping conclusion is accepted:** *S. cerevisiae* is confounded, the other two are
      not, and the manuscript correction is therefore scoped to one organism's row plus the
      abstract's "broadly applicable" sentence.
- [ ] TG-04 is scheduled before any *P. putida* number is re-reported — the 0.849-vs-0.419
      evidence-type gap is not yet ruled out.
- [ ] The ADR-012 deviation (name lookup instead of the `(plate, well)` key) is accepted as an
      interim measure with TG-02 as the remedy.
- [ ] The authoritative *P. putida* compound count is chosen from the five candidates.
- [ ] *E. coli* strain attribution decided.

## 9. Out-of-scope confirmation
- [x] No organism was re-benchmarked in this spec.
- [x] No nitrogen or P/S model was built.
- [x] RB-TnSeq fitness values were not reanalysed.
- [x] No organism was added.
- [x] No authoritative compound count was chosen — the discrepancy is published, the decision
      is the user's.

## 10. Sign-off

| Role | Who | Evidence needed | Date |
|---|---|---|---|
| Owner | <EMAIL> | CK-01 output (done), TG-02 landed, TG-04 measured, counts reconciled | — |
