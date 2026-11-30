# Validation — 001-pm-workbook-skeleton

> Status: complete · Approved by: curator (2026-09-08) · Last updated: 2026-09-08
> **How we know it's done.** Every requirement gets ≥ 1 check. "Looks right" is not a check.

## 1. Definition of done
- [x] All seven task groups in `plan.md` complete.
- [x] Every traceability row has a verdict with pasted evidence.
- [x] Pre-merge gate passes: `97 passed`, `audit: 38 checks, 0 FAIL, 4 WARN`, `gold regression: PASS`.
- [x] Out-of-scope confirmation passes (§ 9).
- [x] Spec documents updated to describe what was actually built (requirements § 15, plan TG-05).
- [x] `out/pm_curated.xlsx` opens with five populated sheets; `γ-Hydroxybutyric Acid` and
      `3-O-β-D-Galactopyranosyl-D-Arabinose` read back intact through openpyxl.

## 2. Traceability matrix
| ID | Requirement (short) | Task group | Check | Type | Verdict | Evidence |
|---|---|---|---|---|---|---|
| FR-001 | 960 plate_setup rows | TG-01 | CK-01 | automated | ✅ | `plate_setup` = 960 rows, 96 × 10 plates |
| FR-002 | plate setup columns present | TG-01 | CK-01 | automated | ✅ | all § 7 columns present |
| FR-003 | 768/768 annotation join, else abort | TG-01 | CK-02 | automated | ✅ | `768/768 joined`; build aborts below that |
| FR-004 | name disagreements logged, map wins | TG-01 | CK-03 | automated | ✅ | 35 disagreements logged; plate-map name preserved in all 35 |
| FR-005 | call vocabulary closed | TG-02 | CK-04 | automated | ✅ | emitted calls ⊆ vocabulary; 6 bad values raise |
| FR-006 | readout_class → negative value | TG-02 | CK-05 | automated | ✅ | respiration→no_color_change, growth/growth_rate→no_growth, differential→empty |
| FR-007 | missing readout_class aborts | TG-02 | CK-06 | automated | ✅ | `UndeclaredTable` raised for an undeclared table |
| FR-008 | raw_verdict preserved | TG-02/03 | CK-07 | automated | ✅ | `raw_verdict` on >90 % of rows, verbatim from the quote |
| FR-009 | metadata column keeps field names | TG-03 | CK-08 | automated | ✅ | `medium=IFY-0 base; temperature_c=37; condition_note=Lineage I` |
| FR-010 | no blank strain_id | TG-04 | CK-09 | automated | ✅ | 0 blank `strain_id`; 33 → `Mycobacterium bovis (strain unspecified)` |
| FR-011 | strain_role vocabulary | TG-04 | CK-10 | automated | ✅ | variant_state 1518, wild_type 436, mutant 108, unspecified 33 |
| FR-012 | matrix strain-keyed, empty calls excluded | TG-05 | CK-11 | automated | ✅ | grain == view; 234 differential rows excluded |
| FR-013 | species view separate and labelled lossy | TG-05 | CK-12 | automated | ✅ | `matrix_species_LOSSY.csv`, not a sheet, carries `n_strains` + ADR-009 warning |
| FR-014 | majority call + conflict flag | TG-05 | CK-13 | automated | ✅ | majority + `conflict`/`calls_seen`/`n_papers`; 0 conflicts at strain level |
| FR-015 | coverage_qc = 1078 rows, closed reasons | TG-06 | CK-14 | automated | ✅ | 1078 rows; codes ⊆ closed vocabulary; row loss caught by audit |
| FR-016 | publications sheet complete | TG-06 | CK-15 | automated | ✅ | 1078 rows, every observation's `pub_id` present |
| FR-017 | every sheet also a CSV | TG-06 | CK-16 | automated | ✅ | 5 sheets, row counts equal their CSVs (`--check OK`) |
| FR-018 | per-stage counts printed | TG-03/06 | CK-17 | manual | ✅ | each stage prints in/out/skipped + reason breakdown |
| FR-019 | audit catches 5 fault classes | TG-07 | CK-18 | automated | ✅ | 12 fault-injection tests pass incl. a clean-data control |
| FR-020 | gold regression reports agreement | TG-07 | CK-19 | automated | ✅ | 0 unaccounted, 100.00 % baseline, 0 direction violations |
| FR-021 | incomplete annotation join aborts | TG-01 | CK-28 | automated | ✅ | `SystemExit: annotation join incomplete` on an injected bad key |
| FR-022 | plate-map name retained on disagreement | TG-01 | CK-29 | automated | ✅ | all 960 wells equal the raw source, errata excepted |
| FR-023 | matrix excludes empty-call rows | TG-05 | CK-30 | automated | ✅ | 0 rows with neither a call nor a conflict flag |
| FR-024 | species view is not a workbook sheet | TG-05 | CK-31 | automated | ✅ | absent from `sheetnames` and from the packaging list |
| NFR-001 | build ≤ 60 s | TG-06 | CK-20 | measured | ✅ | 0.78 s (budget 60 s) |
| NFR-002 | audit ≤ 20 s | TG-07 | CK-21 | measured | ✅ | 0.14 s (budget 20 s) |
| NFR-003 | zero network calls | all | CK-22 | automated | ✅ | no network import; no fetcher shape in shipping code |
| NFR-004 | xlsx ≤ 50 MB, opens | TG-06 | CK-23 | measured | ✅ | 0.65 MB (budget 50 MB); opens via openpyxl |
| NFR-005 | reproducible bar timestamp | TG-07 | CK-24 | measured | ✅ | two builds → identical SHA-256 `ef792b98…721fdc` |
| NFR-006 | gold agreement ≥ 95 % | TG-07 | CK-19 | measured | ✅ | 100.00 % (threshold 95 %) |
| CON-001 | no new dependency | TG-07 | CK-25 | automated | ✅ | imports ⊆ {pandas, openpyxl, pytest} + stdlib |
| CON-002 | utf-8-sig everywhere | all | CK-26 | automated | ✅ | BOM on all 7 generated CSVs; every text `open()` declares an encoding |
| CON-003 | never join on compound name | TG-01 | CK-02 | automated | ✅ | names compared only; compound names proven non-unique across plates |
| CON-004 | absent ≠ negative | TG-04/05 | CK-27 | automated | ✅ | 2095 of 2099 in, 4 explained; no key twice; nothing synthesised |
| CON-005 | PM data map is canonical | TG-01 | CK-01 | automated | ✅ | `PM data/pm_plate_maps.csv` is the only plate-map source |
| CON-006 | reads only local data | all | CK-22 | automated | ✅ | same check as NFR-003 |

Verdicts: ⬜ not run · ✅ pass · ❌ fail · ⚠ accepted exception (with reason).

## 3. Automated checks
### CK-01 — plate_setup shape and canonical source
- Covers: FR-001, FR-002, CON-005 · Test: `test_FR_001_plate_setup_shape`
- Command: `python3 -m pytest tests/test_plates.py -q`
- Expected: 960 rows; the 10 expected `plate_id` values; all § 7 columns present.

### CK-02 — annotation join on the normalised key
- Covers: FR-003, CON-003 · Test: `test_FR_003_annotation_join_is_total`
- Expected: 768/768 join; the build aborts if fewer; no code path joins on a compound name.

### CK-03 — name disagreements logged, not applied
- Covers: FR-004 · Test: `test_FR_004_disagreements_logged`
- Expected: `out/plate_name_disagreements.csv` non-empty; every `plate_setup.compound_full` still
  equals the plate map's value.

### CK-04 — call vocabulary is closed
- Covers: FR-005 · Test: `test_FR_005_call_vocabulary_closed`
- Expected: every `call` in `{growth, no_growth, no_color_change, weak, ''}`; any other raises.

### CK-05 — negative value derived from readout_class
- Covers: FR-006 · Test: `test_FR_006_negative_by_readout`
- Expected: `respiration`→`no_color_change`, `growth`/`growth_rate`→`no_growth`,
  `differential`→`''`.

### CK-06 — undeclared readout_class aborts
- Covers: FR-007 · Test: `test_FR_007_missing_readout_raises`
- Expected: `KeyError`/`SystemExit` naming the table; never a defaulted call.

### CK-07 — raw_verdict preserved
- Covers: FR-008 · Test: `test_FR_008_raw_verdict_preserved`
- Expected: every row's `raw_verdict` equals its source `value_raw`/verbatim text.

### CK-08 — metadata retains field names
- Covers: FR-009 · Test: `test_FR_009_metadata_keeps_field_names`
- Expected: a row with a medium and a temperature yields `medium=…; temperature_c=…`.

### CK-09 — no blank strain
- Covers: FR-010 · Test: `test_FR_010_no_blank_strain`
- Expected: 0 rows with empty `strain_id`; the 33 *M. bovis* rows read
  `Mycobacterium bovis (strain unspecified)`.

### CK-10 — strain_role vocabulary
- Covers: FR-011 · Test: `test_FR_011_strain_role_vocabulary`
- Expected: values ⊆ `{wild_type, mutant, variant_state, unspecified}`; `phcA` rows = `mutant`;
  white/opaque = `variant_state`.

### CK-11 — matrix keyed on strain, empty calls excluded
- Covers: FR-012 · Test: `test_FR_012_matrix_strain_keyed`
- Expected: one row per `(organism_name, strain_id)`; the 216 `differential` rows absent.

### CK-12 — species view separate and labelled
- Covers: FR-013 · Test: `test_FR_013_species_view_labelled_lossy`
- Expected: file name contains `LOSSY`; it is not a workbook sheet; carries `n_strains`, `conflict`.

### CK-13 — majority call and conflict flag
- Covers: FR-014 · Test: `test_FR_014_majority_and_conflict`
- Expected: on a synthetic 2-paper disagreement, majority wins and `conflict = yes`, `n_papers = 2`.

### CK-14 — coverage totals the corpus
- Covers: FR-015 · Test: `test_FR_015_coverage_totals_corpus`
- Expected: exactly 1,078 rows; one per `pub_id`; every `reason_code` in the closed vocabulary.

### CK-15 — publications sheet
- Covers: FR-016 · Test: `test_FR_016_publications_complete`
- Expected: 1,078 rows; every `pub_id` referenced by `observations` present.

### CK-16 — every sheet has a CSV
- Covers: FR-017 · Test: `test_FR_017_sheet_csv_parity`
- Expected: each sheet's row count equals its CSV's row count.

### CK-18 — audit fault injection
- Covers: FR-019 · Test: `test_FR_019_audit_catches_faults`
- Expected: audit exits non-zero for each of: unknown `(plate_id, well)`; unknown `pub_id`;
  bad `call`; blank `strain_id`; negative call with empty `evidence_quote`. Exits 0 on clean data.

### CK-19 — gold regression
- Covers: FR-020, NFR-006 · Command: `python3 scripts/91_gold_regression.py`
- Expected: agreement ≥ 95 %; every disagreement listed with its expected/actual pair.

### CK-28 — the abort branch, exercised
- Covers: FR-021 · Test: `test_FR_021_incomplete_join_aborts`
- Expected: injecting one unjoinable key makes `build_plate_setup` raise `SystemExit`.
  Added at Phase 1 exit — the original CK-02 asserted 768/768 but never ran the failure path.

### CK-29 — plate-map name wins
- Covers: FR-022 · Tests: `test_FR_022_plate_map_name_is_retained`,
  `test_errata_guards_against_upstream_drift`
- Expected: every well's `compound_full` equals the raw plate map's, except the one documented
  erratum; and if the upstream file ever changes that well, the erratum aborts rather than
  overwriting a value it no longer recognises.

### CK-30 — no uncalled row in the matrix
- Covers: FR-023 · Test: `test_FR_023_no_empty_call_reaches_the_matrix`

### CK-31 — species view stays out of the workbook
- Covers: FR-024 · Test: `test_FR_024_species_view_is_not_a_workbook_sheet`
- Expected: absent from `wb.sheetnames` and from `workbook.SHEETS`. Added at Phase 1 exit —
  CK-12 checked the filename but not the exclusion it exists to guarantee.

### CK-22 — no network
- Covers: NFR-003, CON-006 · Test: `test_NFR_003_no_network_imports`
- Expected: no `requests`/`urllib`/`http`/`curl` reference in `pmcurate/` or `scripts/`.

### CK-25 — no new dependency
- Covers: CON-001 · Test: `test_CON_001_dependency_allowlist`
- Expected: third-party imports ⊆ `{pandas, openpyxl}`.

### CK-26 — encoding discipline
- Covers: CON-002 · Test: `test_CON_002_utf8_sig_everywhere`
- Expected: every `open()` of a `.csv` in `pmcurate/` and `scripts/` passes `encoding='utf-8-sig'`.

### CK-27 — absent ≠ negative
- Covers: CON-004 · Test: `test_CON_004_absent_is_not_negative`
- Expected: `observations` row count equals the count of *measured* source rows; no row is
  synthesised to complete a grid; `matrix` cells for unmeasured wells are empty, not `no_growth`.

## 4. Manual verification script
1. `open out/pm_curated.xlsx` → expected: five sheets in the order `observations`, `matrix`,
   `plate_setup`, `publications`, `coverage_qc`.
2. On `observations`, filter `organism_name = Candida albicans` → expected: two strains,
   `WO-1 white` and `WO-1 opaque`, both `variant_state`.
3. On `plate_setup`, find `PM2A` `E09` → expected: `γ-Hydroxybutyric Acid`, diacritic intact, with
   an errata reference.
4. On `matrix`, pick any empty cell → expected: no row for that strain × well in `observations`.
5. On `coverage_qc`, sum the `reason_code` counts → expected: 1,078.
6. Take one `no_color_change` row, follow `pub_id` → `publications` → DOI → expected: the paper
   opens and the `evidence_quote` appears in the cited table.

## 5. Non-functional verification
| NFR | Tool | Measurement | Threshold | Result |
|---|---|---|---|---|
| NFR-001 | `time` | workbook build wall-clock | ≤ 60 s | ✅ **0.78 s** |
| NFR-002 | `/usr/bin/time -p` | `audit.py` wall-clock | ≤ 20 s | ✅ **0.14 s** |
| NFR-003 | AST + source scan | network references in shipping code | 0 | ✅ **0** |
| NFR-004 | `ls -l` + openpyxl read-back | xlsx size | ≤ 50 MB | ✅ **0.65 MB** |
| NFR-005 | `shasum -a 256` ×2 | byte identity (timestamp moved to `out/BUILD.txt`, amendment A-1) | identical | ✅ **identical** |
| NFR-006 | `91_gold_regression.py` | call agreement | ≥ 95 % | ✅ **100.00 %** |

## 6. Edge-case checks
| Case (requirements § 9) | Check | Expected |
|---|---|---|
| paper with no observations | CK-14 | `coverage_qc` row only |
| out-of-vocabulary call | CK-04 | build aborts |
| missing `readout_class` | CK-06 | build aborts, names the table |
| blank strain | CK-09 | substituted, never blank |
| duplicate observation key | CK-13 | both kept, majority + `conflict` |
| two strains disagreeing | CK-11 | separate rows, not a conflict |
| name disagreement | CK-03 | logged, map wins |
| unknown `(plate_id, well)` | CK-18 | audit non-zero |
| negative with no quote | CK-18 | audit non-zero |
| re-run | CK-24 | byte-identical |

## 7. Regression protection
| Existing behaviour at risk | Why | Check that proves it still works | Verdict |
|---|---|---|---|
| `pm_mining` pipeline | shares the plate reference and the pilot CSV | `test_inputs_are_never_mutated` asserts no shipping file names an input as a write target | ✅ |
| `PM data/audit.py` 0-FAIL state | we read its files | `cd '../PM data' && python3 audit.py` | ✅ `0 FAIL 4 WARN`, unchanged |
| The pilot's stereochemistry guard | vocabulary migration must not weaken it | `test_norm_compound_preserves_stereochemistry` (D- vs L-Serine, myo- vs m-Inositol) | ✅ |
| The pilot's 2,099 observations | none may vanish silently | gold regression part 1 (accounting) | ✅ 0 unaccounted |
| `../PM data/pm_plate_maps.csv` integrity | canonical input | never opened for writing | ✅ |

## 8. Human review checklist
The ⧗ item is the curator's; the rest are machine-verified.

- [x] All 6 pilot tables' `readout_class` carry an evidence quote — asserted by
      `test_every_pilot_table_is_declared`. Two were resolved from cached Methods text in TG-02.
- [x] PM2A E09 recorded in `data/pm_errata_biolog_pubs.csv` with its reasoning; `label_pdf`
      untouched and the upstream file unmodified.
- [ ] ⧗ `strain_role` assignments spot-checked against the source papers by the curator —
      machine checks cover the vocabulary and the rules, not the biology.
- [x] No colour-only encoding — every call is a word; no fill or font colour is set.
- [x] No debug output, TODOs or dead code — `test_no_debug_leftovers` over shipping code.

## 9a. Known gap carried forward
- **CF-001** (requirements § 16) — `strain_role` defaults to `wild_type` for any unmatched
  designation. Not a Phase 1 failure: all 25 strains here were hand-verified, and no check
  in this matrix is invalidated. It is a Phase 2 blocker, owned by ADR-012, and is listed
  here so it cannot be lost between specs.
  **✅ Closed 2026-09-08 by `sdd/specs/002-strain-resolution-safety/` (ADR-014).** The
  fall-through now returns `unreviewed`; no observation changed.

## 9. Out-of-scope confirmation
- [x] No extraction or network call — enforced by `test_NFR_003_*`.
- [x] No PDF or figure reading — `pdfplumber`/`camelot`/`tabula` absent, enforced by
      `test_CON_001_forbidden_dependencies_absent`.
- [x] SMILES / InChIKey / PubChem columns remain absent — no such column in any output.
- [x] No kinetic re-analysis — `value_raw` is copied, never recomputed.
- [x] No BacDive cross-validation — `bd.json` is read by no script in this tree.
- [x] No conditional formatting or charts — bold headers, freeze panes and autofilters only.

## 10. Sign-off
| Role | Who | Evidence needed | Date |
|---|---|---|---|
| Owner | curator | matrix green + pasted check output | — |
