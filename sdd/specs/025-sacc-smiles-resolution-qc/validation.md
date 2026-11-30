# Validation — 025-sacc-smiles-resolution-qc

> Status: draft · Last updated: 2026-09-08
> **Reporting status: this feature is SPECIFIED, not built.** The shared-structure check
> already exists inside `02_audit_labels.py` and produced the 15-row work list quoted below;
> the other three checks, the errata layer and the adjudication are not implemented. Every
> verdict below reflects that honestly.

## 1. Definition of done
- [x] The problem is quantified: 15 of 296 *S. cerevisiae* structures (5.1%) are shared by
      chemically distinct compounds; the work list exists at
      `analysis/sacc/out/audit_resolver_errors.csv`.
- [x] The blast radius is measured across organisms: *E. coli* 28 contradictory structures of
      211 and 21 name-collisions; *P. putida* 7 contradictory of 233.
- [x] A variant that excludes the flagged structures (`carbon_only_strict`) exists, so a
      headline can be reported without waiting for adjudication.
- [ ] All four checks implemented in `07_resolution_qc.py` (TG-01).
- [ ] Errata layer applied in the build with an empty-errata no-op proof (TG-02).
- [ ] Confidence-vs-error measured (TG-03).
- [ ] QC extended to *E. coli* and *P. putida* (TG-04).
- [ ] Flagged structures adjudicated (TG-05). **Blocked on user.**
- [ ] 2% gate wired into the pre-merge sequence (TG-06).

## 2. Traceability matrix

| ID | Requirement (short) | Task group | Check | Type | Verdict | Evidence |
|---|---|---|---|---|---|---|
| FR-001 | flag structures shared by distinct names | TG-01 | CK-01 | automated | ⚠ partial | implemented as `02_audit_labels.py` A2; 15 flagged. Needs generalising to `07_resolution_qc.py` |
| FR-002 | recompute and compare InChIKey skeleton | TG-01 | CK-02 | automated | ⬜ | not implemented |
| FR-003 | formula cross-check from the name | TG-01 | CK-03 | automated | ⬜ | not implemented |
| FR-004 | flag stereochemistry loss | TG-01 | CK-04 | automated | ⬜ | not implemented |
| FR-005 | confidence vs observed error rate | TG-03 | CK-05 | automated | ⬜ | not implemented. Informal observation: all 15 errors carry `Confidence = 0.9` |
| FR-006 | errata schema with source and reason | TG-02, TG-05 | CK-06 | inspection | ⬜ | schema specified in requirements §7; no file yet |
| FR-007 | build applies the errata | TG-02 | CK-07 | automated | ⬜ | not implemented |
| FR-008 | never guess an unresolvable structure | TG-02 | CK-08 | automated | ✅ | already true: 20 unresolved rows retained with null SMILES and counted in `attrition_sacc.csv` |
| FR-009 | non-zero exit above 2% | TG-06 | CK-09 | automated | ⚠ | `02_audit_labels.py` A2 already gates at 2% and currently FAILs at 5.1%; not yet in a dedicated QC script |
| FR-010 | run on all three organisms | TG-04 | CK-10 | automated | ⚠ | measured ad hoc for all three (evidence below); not yet a committed script |
| FR-011 | list every flagged row for one-pass adjudication | TG-01 | CK-01 | automated | ✅ | `audit_resolver_errors.csv`, 15 rows with names, plates, wells |
| NFR-001 | error rate ≤ 2% after correction | TG-05 | CK-09 | measured | ❌ | **currently 5.1%** |
| NFR-002 | InChIKey skeleton agreement ≥ 98% | TG-01 | CK-02 | measured | ⬜ | not measured |
| NFR-003 | every correction has a resolving URL | TG-05 | CK-06 | inspection | ⬜ | no corrections yet |
| NFR-004 | ≤ 120 s for three organisms | TG-01, TG-04 | CK-11 | measured | ⬜ | not measured |
| NFR-005 | no network call at build time | TG-02 | CK-12 | inspection | ✅ | `01_build_label_table.py` imports no network library |
| CON-003 | resolver output preserved | TG-02 | CK-12 | automated | ✅ | `Data/Data with SMILES/` input digests unchanged in `manifest_01.json` |
| CON-002 | see requirements §6 | TG-02 | CK-12 | inspection | ✅ | no network import in the build; the errata is static checked-in data |

Verdicts: ⬜ not run/not built · ✅ pass · ❌ fail · ⚠ partial.

## 3. Automated checks

### CK-01 — the work list exists and is actionable
- Covers: FR-001, FR-011
- Command: `python analysis/sacc/scripts/02_audit_labels.py`
- Expected: check A2 lists structures shared by chemically distinct compounds.
- Actual — **FAIL at the 2% gate, which is the correct behaviour**, with this work list:
  ```
  [FAIL] A2  distinct Biolog compounds do not share one SMILES
           structures_with_multiple_names: 22
           likely_resolver_errors: 15
           error_rate: 5.1%   tolerance: 2%
           worst offenders:
             D-Serine | L-Homoserine | L-Serine
             L-Leucine | L-Valine
             L-Methionine | S-Methyl-L- Cysteine
             D-Alanine | L-Alanine
             D-Glutamic Acid | L-Glutamic Acid
             D-Mannitol | D-Sorbitol | Dulcitol
             Adonitol | L-Arabitol | Xylitol
             D-Galactose | L-Glucose | 𝛂-D-Glucose
  ```
  Each line is a genuine chemical error, not a salt-form artefact: leucine and valine differ by
  a methylene; ribitol, arabitol and xylitol are distinct pentitols; galactose and glucose are
  distinct hexoses. The resolver reported confidence 0.9 for all of them.

### CK-02 — InChIKey skeleton agreement
- Covers: FR-002, NFR-002
- Command (once TG-01 lands):
  ```
  python analysis/sacc/scripts/07_resolution_qc.py --organism sacc
  ```
- Expected: ≥ 98% of resolved rows agree on the first InChIKey block.
- Actual: ⬜ **not run.** The label table already carries `Resolved_InChIKey`, so this check is
  cheap and is the single highest-value unimplemented item in this spec — it independently
  detects the same class of error without needing a name-collision heuristic.

### CK-06 — errata completeness
- Covers: FR-006, NFR-003
- Command (once an errata exists):
  ```
  python -c "
  import pandas as pd
  e=pd.read_csv('analysis/sacc/errata_sacc.csv')
  req=['compound','plate','well','old_smiles','new_smiles','source_name','source_url','reason','date','reviewer']
  assert list(e.columns)==req, e.columns.tolist()
  assert e.source_url.str.startswith(('http://','https://')).all()
  print('errata OK', len(e), 'corrections')"
  ```
- Actual: ⬜ not run — no errata file yet.

### CK-08 — unresolvable compounds are retained, not guessed
- Covers: FR-008
- Command:
  ```
  python -c "
  import pandas as pd
  d=pd.read_csv('analysis/sacc/out/labels_sacc.csv')
  bad=d[d.smiles.isna()]
  assert len(bad)==20, len(bad)
  print(bad[['plate','well','compound','Resolve_Status']].head(8).to_string(index=False))"
  ```
- Actual — PASS. The 20 retained-but-unresolved rows are `Negative Control` ×4, the Tweens,
  the cyclodextrins, Dextrin, Gelatin, Laminarin, Stachyose, Melezitose, Maltitol, Maltose,
  Glyoxylic Acid, Nitrate, and three phosphorylated nucleotides — i.e. genuinely polymeric,
  ill-defined or control wells. None was guessed.

### CK-10 — cross-organism error rates
- Covers: FR-010
- Actual — **measured ad hoc, awaiting a committed script:**

  | Organism | rows | parseable | unique structures | duplicate structures | **contradictory-label structures** | structures shared by > 1 name |
  |---|---|---|---|---|---|---|
  | *S. cerevisiae* | 383 | 363 | 296 | 54 | **25** | 22 (15 chemically distinct) |
  | *E. coli* | 286 | 284 | 211 | 54 | **28** | 21 |
  | *P. putida* | 261 | 261 | 233 | 28 | **7** | n/a — the table has no `Compound` column |

  The *E. coli* prevalence of 0.507 over 286 rows (≈ 3 × 96 wells) is consistent with the same
  multi-plate merge found in *S. cerevisiae*. **This must be checked before any *E. coli*
  number is reported.**

### CK-12 — determinism and input preservation
- Covers: NFR-005, CON-003
- Command: `python -c "import json;m=json.load(open('analysis/sacc/out/manifest_01.json'));print(m['inputs'])"` then re-run the build and compare.
- Actual: PASS — input digests unchanged; no network import in the build script.

## 4. Manual verification script
1. Open `analysis/sacc/out/audit_resolver_errors.csv`. For the row naming
   `D-Galactose | L-Glucose | 𝛂-D-Glucose`, look the SMILES up in PubChem. → expected: it
   matches at most one of the three names, confirming the other two are mis-resolved.
2. For `Adonitol | L-Arabitol | Xylitol`: → expected: three distinct pentitols
   (ribitol / arabitol / xylitol) that must not share a structure.
3. For `L-Leucine | L-Valine`: → expected: C6 vs C5 side chains; a shared SMILES is
   unambiguously wrong.
4. Check whether any flagged row is actually a legitimate salt/anomer pair. → expected: for
   these eight, none is; each needs a real correction (CON-004 exists for the cases that are).
5. Cross-check three flagged wells against `biolog_pubs/pm_plate_reference_PM1-PM8.csv`. →
   expected: the reference confirms the well's intended compound independently of the paper.

## 5. Non-functional verification

| NFR | Tool | Measurement | Threshold | Result |
|---|---|---|---|---|
| NFR-001 | `02_audit_labels.py` A2 | structure-level error rate | ≤ 2% | **5.1%** ❌ |
| NFR-002 | `07_resolution_qc.py` | InChIKey skeleton agreement | ≥ 98% | ⬜ not measured |
| NFR-003 | errata inspection | corrections with a resolving URL | 100% | ⬜ n/a |
| NFR-004 | `time` | three organisms | ≤ 120 s | ⬜ not measured |
| NFR-005 | code inspection | network calls at build time | 0 | **0** ✅ |

## 6. Edge-case checks

| Case (from requirements §9) | Check | Expected | Result |
|---|---|---|---|
| resolver returned nothing | CK-08 | retained, null, counted | ✅ 20 rows |
| legitimate salt/anomer sharing a structure | manual step 4 | suppressed only via explicit errata | ⬜ mechanism not built |
| no unambiguous formula (`Tween 80`, `Dextrin`) | CK-08 | skipped, marked | ✅ retained as null |
| `Negative Control` | CK-01 | excluded from QC | ⚠ currently included in the name-collision count |
| recorded InChIKey itself wrong | CK-02 | flagged for adjudication | ⬜ |
| genuine racemate | errata reason | achiral SMILES accepted | ⬜ |
| stale errata entry | CK-07 | abort | ⬜ |
| errata with unparseable SMILES | CK-07 | abort | ⬜ |
| same compound, two plates, different salts | errata keyed on (plate, well) | disambiguated | ⬜ schema supports it |

## 7. Regression protection

| Existing behaviour at risk | Why | Check that proves it still works |
|---|---|---|
| `Data/Data with SMILES/*` | must remain the untouched evidence of what the resolver produced | CK-12 input digests |
| `labels_sacc.csv` byte-stability | an errata layer could change it silently | TG-02's empty-errata no-op proof (CK-07) |
| The splits and every metric | correcting structures changes ECFPs and therefore folds | `splits_manifest.json` digests make the change visible; regenerate 023 and 024 after any correction |
| `carbon_only_strict` as a safe headline | it exists precisely so the paper does not block on adjudication | 022 CK-01 |

## 8. Human review checklist
- [ ] **Who adjudicates?** (requirements §14 Q1) This is the only fully human-bound step in
      Phase S and it gates the strict headline.
- [ ] Salt vs free-acid policy decided (requirements §14 Q2) before any re-resolution.
- [ ] The 15 *S. cerevisiae* flags reviewed against PubChem/ChEBI.
- [ ] The *E. coli* table triaged — 28 contradictions is worse than *S. cerevisiae* and that
      table backs a transfer claim in the manuscript.
- [ ] Confirmed that no correction was made by re-prompting the same LLM (CON-001).

## 9. Out-of-scope confirmation
- [x] No LLM re-resolution performed.
- [x] No general name→structure service built.
- [x] PM3B/PM4A chemistry flagged only, not curated.
- [x] Polymers and detergents left unresolved.
- [x] No flagged row was adjudicated by this script — flagging and adjudication stay separate.

## 10. Sign-off

| Role | Who | Evidence needed | Date |
|---|---|---|---|
| Owner | <EMAIL> | TG-01…TG-04 landed, TG-05 adjudicated, A2 error rate ≤ 2%, manual steps 1–5 | — |
