# Plan — 001-pm-workbook-skeleton

> Status: complete · Approved by: curator (2026-09-08) · Last updated: 2026-09-08
> The **how & in what order**. Every task group cites requirement IDs (R15).

## 1. Approach
A linear, idempotent pipeline of numbered scripts over a small library, mirroring the shape that
already works in `../pm_mining/`. Each script reads CSVs and writes CSVs; the workbook is the last
step and is pure packaging. The observation table is the grain and `matrix` is computed from it, so
the matrix can be re-cut at strain or species level without touching extraction.

- **Rationale:** the grain-plus-views shape is what lets ADR-009 be reversed cheaply if the curator
  ever wants species as primary; and CSV intermediates make every stage independently inspectable
  and diffable, which matters more than speed at this size (2,099 rows).
- **Rejected alternative:** build the workbook directly from the pilot CSV in one script. Faster to
  write, but then `matrix` is not derivable without re-running everything, and no stage is
  inspectable — the audit would have nothing to audit.
- **Rejected alternative:** SQLite as the intermediate. Real gains only above ~10⁶ rows; adds a
  second source of truth (ADR-007).

## 2. Constitution compliance
- Conforms to `tech-stack.md` on language (3.13), dependencies (stdlib `csv`, `pandas`, `openpyxl`,
  `pytest` — nothing new), data layer (CSV keyed on `(plate_id, well)`), directory layout,
  logging (per-stage counts), and testing (pytest + assertion audit + gold regression).
- **Deviation:** `requirements.md` is ~2,210 words against R17's ~1,200 bar. Accepted consequence of
  ADR-011 folding seven roadmap features into one spec; the alternative was 21 documents. Recorded
  here rather than resolved by padding a split or trimming real requirements.
- No other deviation; no new ADR required.

## 3. Files to touch
| Action | Path | Reason |
|---|---|---|
| create | `pmcurate/__init__.py` | package marker |
| create | `pmcurate/plates.py` | plate-id normalisation, plate-setup build, well validation |
| create | `pmcurate/calls.py` | call vocabulary, `readout_class` → negative value |
| create | `pmcurate/strains.py` | strain id normalisation and `strain_role` |
| create | `pmcurate/schema.py` | observation schema v2 field list + row validator |
| create | `pmcurate/workbook.py` | CSV → xlsx packaging |
| create | `data/readout_classes.json` | per-table `readout_class` declarations (the semantic seam) |
| create | `data/pm_errata_biolog_pubs.csv` | PM2A E09 correction, with reason |
| create | `scripts/10_build_plate_setup.py` | TG-01 |
| create | `scripts/20_migrate_observations.py` | TG-02–TG-04 |
| create | `scripts/30_build_matrix.py` | TG-05 |
| create | `scripts/40_build_coverage.py` | TG-06 |
| create | `scripts/90_build_workbook.py` | TG-06 |
| create | `scripts/91_gold_regression.py` | TG-07 |
| create | `audit.py` | TG-07 |
| create | `tests/test_*.py` | TG-07 |
| create | `requirements.txt` | pin pandas/openpyxl/lxml (tech-stack.md §6 assumption) |
| create | `README.md` | what the workbook is and its honest limits |
| modify | — | no existing file is mutated; all inputs are read-only |

## 4. Data & contract changes
- **Schema delta:** observation schema v2 = the pilot's 35 fields plus `pub_id`, `raw_verdict`,
  `readout_class`, `strain_role`, `metadata`, and `plate_id` replacing `plate`. No field removed.
- **Migration plan:** the pilot CSV is read-only input; v2 rows are written fresh to
  `out/observations.csv`. `call` is remapped by `readout_class` per ADR-010.
- **Backwards compatibility:** the pilot file is untouched, so `pm_mining` keeps working unchanged.
- **Rollback:** `rm -rf out/ && python3 scripts/…` — every output is regenerable, no input mutated.

## 5. Task groups
Order: reference data → vocabulary → grain → views → packaging → verification.

### TG-01 — Plate setup reference   [size: M]   [satisfies: FR-001, FR-002, FR-003, FR-004, FR-021, FR-022, CON-003, CON-005]
- **Objective:** one 960-row `plate_setup.csv` with annotations joined on the normalised key.
- **Inputs:** `../PM data/pm_plate_maps.csv`, `../PM data/pm_plates.csv`,
  `pm_plate_reference_PM1-PM8.csv`; requirements §7.
- **Outputs:** `pmcurate/plates.py`, `scripts/10_build_plate_setup.py`,
  `out/plate_setup.csv`, `out/plate_name_disagreements.csv`, `data/pm_errata_biolog_pubs.csv`.
- **Acceptance:** 960 rows; 768/768 annotation rows join; disagreement file written and the plate
  map's name preserved; PM2A E09 corrected with an errata row.
- **Verify:** `python3 scripts/10_build_plate_setup.py`
- **Depends on:** —
- [x] complete

### TG-02 — Call vocabulary and `readout_class`   [size: S]   [satisfies: FR-005, FR-006, FR-007, FR-008]
- **Objective:** encode the four-value vocabulary and the per-table readout declarations; resolve
  the two open `binary` tables by reading their Methods.
- **Inputs:** ADR-002, ADR-010; `../pm_mining/out/observations_pilot.csv`; the two papers' Methods.
- **Outputs:** `pmcurate/calls.py`, `data/readout_classes.json`.
- **Acceptance:** every `(pmcid, table)` in the pilot has a declared `readout_class`; the mapping
  function is total; an undeclared table raises rather than defaulting.
- **Verify:** `python3 -m pytest tests/test_calls.py -q`
- **Depends on:** —
- [x] complete

### TG-03 — Observation schema v2   [size: M]   [satisfies: FR-008, FR-009, FR-017, FR-018]
- **Objective:** the v2 field list, the row validator, and the `metadata` column.
- **Inputs:** `../pm_mining/pmlib/schema.py`; requirements §7.
- **Outputs:** `pmcurate/schema.py`.
- **Acceptance:** validator rejects an out-of-vocabulary `call`, a blank `strain_id`, and an unknown
  `(plate_id, well)`; `metadata` retains field names.
- **Verify:** `python3 -m pytest tests/test_schema.py -q`
- **Depends on:** TG-02
- [x] complete

### TG-04 — Strain identity and role   [size: M]   [satisfies: FR-010, FR-011]
- **Objective:** normalise strain designations, assign `strain_role`, eliminate blank strains.
- **Inputs:** ADR-009; the pilot's 25 strain strings including the 33 blank-strain rows.
- **Outputs:** `pmcurate/strains.py`, `out/observations.csv`, `scripts/20_migrate_observations.py`.
- **Acceptance:** zero blank `strain_id`; `phcA` rows classed `mutant`; white/opaque classed
  `variant_state`; the *M. bovis* blank becomes `Mycobacterium bovis (strain unspecified)`.
- **Verify:** `python3 scripts/20_migrate_observations.py && python3 -m pytest tests/test_strains.py -q`
- **Depends on:** TG-03
- [x] complete

### TG-05 — Matrix views   [size: M]   [satisfies: FR-012, FR-013, FR-014, FR-023, FR-024]
- **Objective:** strain-keyed wide matrix plus the labelled lossy species view.
- **Inputs:** `out/observations.csv`, `out/plate_setup.csv`.
- **Outputs:** `scripts/30_build_matrix.py`, `out/matrix_strain.csv`,
  `out/matrix_long_strain.csv`, `out/matrix_species_LOSSY.csv`.
- **Acceptance:** empty-`call` rows excluded; strain view has zero conflicts on pilot data;
  species view reproduces ADR-009's finding. **Measured: strain 0.0 %, species 36.5 %.**
  The species figure is 36.5 % rather than ADR-009's 33.7 % because this build excludes the
  238 `differential` rows and the 4 unresolved ones from the matrix, which the pilot's own
  species view included -- a smaller, cleaner base. The finding is unchanged and stronger.
- **Verify:** `python3 scripts/30_build_matrix.py`
- **Depends on:** TG-04
- [x] complete

### TG-06 — Coverage sheet and workbook   [size: M]   [satisfies: FR-015, FR-016, FR-017, FR-018, NFR-001, NFR-004]
- **Objective:** reason-code all 1,078 papers, then package five sheets into the xlsx.
- **Inputs:** `pub_ids.csv`, `..._slim.csv`, `../pm_mining/out/corpus_manifest.csv`, `out/*.csv`.
- **Outputs:** `scripts/40_build_coverage.py`, `scripts/90_build_workbook.py`,
  `pmcurate/workbook.py`, `out/coverage_qc.csv`, `out/publications.csv`, `out/pm_curated.xlsx`.
- **Acceptance:** `coverage_qc` has exactly 1,078 rows with closed-vocabulary reason codes; the
  workbook has five sheets, frozen headers, autofilters, no colour-only encoding; ≤ 60 s, ≤ 50 MB.
- **Verify:** `python3 scripts/40_build_coverage.py && time python3 scripts/90_build_workbook.py`
- **Depends on:** TG-05
- [x] complete

### TG-07 — Audit, unit tests and gold regression   [size: M]   [satisfies: FR-019, FR-020, NFR-002, NFR-005, NFR-006]
- **Objective:** the standing checks — assertion audit, guard tests, pilot call diff, reproducibility.
- **Inputs:** `../PM data/audit.py` as the pattern; `../pm_mining/out/observations_pilot.csv` as gold.
- **Outputs:** `audit.py`, `scripts/91_gold_regression.py`, `tests/`, `requirements.txt`, `README.md`.
- **Acceptance:** audit exits 0 on good data and non-zero for each of the five injected fault
  classes in FR-019; gold agreement ≥ 95 %; two runs byte-identical bar the timestamp.
- **Verify:** `python3 -m pytest -q && python3 audit.py && python3 scripts/91_gold_regression.py`
- **Depends on:** TG-06
- [x] complete

## 6. Coverage check
| Requirement | Task group(s) |
|---|---|
| FR-001, FR-002, FR-003, FR-004, FR-021, FR-022 | TG-01 |
| FR-005, FR-006, FR-007 | TG-02 |
| FR-008 | TG-02, TG-03 |
| FR-009 | TG-03 |
| FR-010, FR-011 | TG-04 |
| FR-012, FR-013, FR-014, FR-023, FR-024 | TG-05 |
| FR-015, FR-016 | TG-06 |
| FR-017, FR-018 | TG-03, TG-06 |
| FR-019, FR-020 | TG-07 |
| NFR-001, NFR-004 | TG-06 |
| NFR-002, NFR-005, NFR-006 | TG-07 |
| NFR-003 | TG-01…TG-07 (no HTTP client imported anywhere) |
| CON-001 | TG-07 (`requirements.txt`) |
| CON-002 | TG-01…TG-06 (`utf-8-sig` on every read and write) |
| CON-003, CON-005 | TG-01 |
| CON-004 | TG-04, TG-05 |
| CON-006 | NFR-003 check |

Orphan requirements: none · Orphan task groups: none
CF-001 (requirements § 16) is deliberately unassigned here — it is carried to spec 002, not
implemented in this feature.

## 7. Parallelization
- Independent: TG-01 and TG-02 (different inputs, no shared output).
- Strictly sequential: TG-02 → TG-03 → TG-04 → TG-05 → TG-06 → TG-07.

## 8. Risks
| Risk | Likelihood | Impact | Mitigation | Early signal |
|---|---|---|---|---|
| The two `binary` tables' Methods are ambiguous on readout | medium | medium | Declare `readout_class` explicitly in JSON and record the quote that justified it; if truly ambiguous, mark the table `differential` so no call is asserted | Methods text names no dye and no OD |
| Strain-string rules overfit to 25 pilot strains | high | medium | Keep rules in `strains.py` as an ordered, testable rule list, not regex sprawl; Phase 2.5 re-tests them at scale | a Phase 2 strain string matching no rule |
| Plate-id normalisation wrong for PM2A/PM3B/PM4A revisions | low | high | Assert 768/768 join and abort otherwise (FR-003) | join count below 768 |
| Excel mangles diacritics in compound names | medium | medium | Write xlsx via `openpyxl` (native unicode), never via CSV import; `utf-8-sig` on CSVs | `β` renders as `Î²` on open |
| `matrix` column count exceeds Excel's 16,384 limit | low | high | 960 wells + 3 key columns = 963 columns, well inside the limit; assert it | column count assertion |

## 9. Rollout
- Feature flag: none — a new artifact, nothing to toggle.
- Staged enablement: n/a, single-user local tree.
- Monitor: the per-stage counts in the run log; `coverage_qc` must always total 1,078.
- Rollback trigger: audit exits non-zero, or gold agreement below 95 % → `rm -rf out/`, fix, re-run.
