# Requirements — 001-pm-workbook-skeleton

> Status: implemented · Approved by: curator (2026-09-08) · Last updated: 2026-09-08
> The **what & why**. Behaviour and constraints only — no implementation choices (R11).
> Covers roadmap Phase 1 features 1.1–1.7 as one deliverable, per ADR-011.

## 1. Summary
Produce `out/pm_curated.xlsx` — a five-sheet workbook of published Biolog PM results keyed on
`(organism, strain, plate, well)`, carrying the harmonised call, the metadata, the plate setup and
the citation for every row. Phase 1 populates it from the 2,099 observations that already exist, so
the deliverable and its guarantees are real before extraction scales. No network access.

## 2. Mission & roadmap link
- Serves: JTBD 1–5; metrics "1078/1078 papers resolved", "0 silent negatives", "0 blank strains",
  "reproducibility", "gold agreement ≥ 95 %".
- Roadmap item: Phase 1, features 1.1–1.7 (task groups TG-01…TG-07).

## 3. User stories
### US-001 — Open one file and filter it
As a **bench microbiologist** I want to open a single spreadsheet and filter to an organism or a
compound so that I can see what has been published without running code.
Acceptance:
- WHEN the workbook is opened THE workbook SHALL present the five sheets `observations`, `matrix`,
  `plate_setup`, `publications`, `coverage_qc`, each with a frozen header row and an autofilter.
- THE workbook SHALL express every call as a word, never as colour alone.

### US-002 — Trace a call to its source
As a **curator** I want every call to carry its paper, table and quote so that I can check a
suspicious value in under a minute.
Acceptance:
- THE `observations` sheet SHALL carry `pub_id`, `evidence_locator` and `evidence_quote` populated
  on every row.
- WHEN a reader looks up a `pub_id` on the `publications` sheet THE sheet SHALL return its DOI,
  PubMed and PMC links.

### US-003 — Never mistake untested for negative
As a **curator** I want absence and negativity to be different things so that downstream labels
are not poisoned.
Acceptance:
- IF an organism × well was not measured THEN THE workbook SHALL contain no row for it and the
  `matrix` cell SHALL be empty.
- IF a table's readout is a genotype contrast THEN THE `observations` sheet SHALL leave `call`
  empty and exclude the row from `matrix`.

## 4. Functional requirements

| ID | Requirement | Priority |
|---|---|---|
| FR-001 | THE `plate_setup` sheet SHALL contain exactly 960 rows, one per `(plate_id, well)` for PM1, PM2A, PM3B, PM4A, PM5–PM10. | must |
| FR-002 | THE `plate_setup` sheet SHALL carry, per well: `compound`, `compound_full`, `assay_category`, `well_type`, `base_condition`, `conc_pct`, `conc_mM`, `ph`, `control_well`, `kegg_id`, `cas`. | must |
| FR-003 | WHEN the PM1–PM8 annotation reference is joined to the plate map THE build SHALL join on `(plate_id, well)` after normalising `PM01→PM1`, `PM02→PM2A`, `PM03→PM3B`, `PM04→PM4A`. | must |
| FR-004 | IF a joined compound name disagrees with the plate map beyond diacritic and punctuation normalisation THEN THE build SHALL record it in `out/plate_name_disagreements.csv`. | must |
| FR-005 | THE `call` column SHALL take exactly one of `growth`, `no_growth`, `no_color_change`, `weak`, or be empty; and THE build SHALL abort on any other value. | must |
| FR-006 | THE build SHALL derive the negative call value from `readout_class`: `respiration`→`no_color_change`, `growth`→`no_growth`, `growth_rate`→`no_growth`, `differential`→ empty `call`. | must |
| FR-007 | IF a source row's `readout_class` is absent THEN THE build SHALL abort naming the table, rather than defaulting the call. | must |
| FR-008 | THE `observations` sheet SHALL preserve `raw_verdict` verbatim from the source for every row. | must |
| FR-009 | THE `observations` sheet SHALL carry a single human-readable `metadata` column combining the recorded assay conditions (medium, temperature, pH, incubation, condition note) with the field names retained. | must |
| FR-010 | THE `observations` sheet SHALL populate `strain_id` on every row, substituting `<species> (strain unspecified)` where the source names no strain. | must |
| FR-011 | THE `observations` sheet SHALL carry `strain_role` taking one of `wild_type`, `mutant`, `variant_state`, `unspecified`. | must |
| FR-012 | THE `matrix` sheet SHALL be keyed on `(organism_name, strain_id)` × compound. | must |
| FR-013 | WHERE a species-level view is emitted THE build SHALL write it to a separate CSV whose filename contains `LOSSY`, carrying `n_strains` and a `conflict` flag. | must |
| FR-014 | IF two papers report different calls for the same `(organism, strain, plate, well)` THEN THE `matrix` cell SHALL show the majority call and THE row SHALL carry `conflict = yes` with `n_papers`. | must |
| FR-015 | THE `coverage_qc` sheet SHALL contain exactly one row per `pub_id` in the corpus, totalling 1,078, each with a reason code from a closed vocabulary. | must |
| FR-016 | THE `publications` sheet SHALL contain one row per `pub_id` with title, first author, year, journal, DOI, PubMed and PMC links. | must |
| FR-017 | THE build SHALL write every sheet also as a CSV in `out/`, the workbook being a packaging step over those files. | must |
| FR-018 | WHEN the build runs THE build SHALL print rows in, rows out, and rows skipped with a per-reason breakdown. | must |
| FR-019 | THE audit SHALL exit non-zero if any `observations` row references a `(plate_id, well)` absent from `plate_setup`, a `pub_id` absent from `publications`, an out-of-vocabulary `call`, a blank `strain_id`, or a `no_growth`/`no_color_change` call with an empty `evidence_quote`. | must |
| FR-020 | THE gold regression SHALL compare every migrated call against the pilot's 2,099 observations and report the agreement rate and every disagreement. | must |
| FR-021 | IF fewer than 768 of 768 annotation rows join THEN THE build SHALL abort, naming the unjoined keys. | must |
| FR-022 | IF a joined compound name disagrees with the plate map THEN THE build SHALL retain the plate map's name unchanged. | must |
| FR-023 | THE `matrix` sheet SHALL exclude every observation whose `call` is empty. | must |
| FR-024 | THE species-level view SHALL NOT be a sheet in the workbook. | must |

## 5. Non-functional requirements

| ID | Requirement | Threshold | Measured by |
|---|---|---|---|
| NFR-001 | Workbook build time from existing CSVs | ≤ 60 s | `time python3 scripts/90_build_workbook.py` |
| NFR-002 | Audit run time | ≤ 20 s | `time python3 audit.py` |
| NFR-003 | External network requests during the whole of Phase 1 | 0 | no HTTP client imported in any Phase 1 script |
| NFR-004 | Workbook size, and it opens in Excel and Google Sheets | ≤ 50 MB | `ls -l` plus one manual open |
| NFR-005 | Reproducibility: two consecutive runs | byte-identical except the run timestamp | `shasum` of both, timestamp cell excluded |
| NFR-006 | Gold agreement with the pilot's calls | ≥ 95 % | `scripts/91_gold_regression.py` |

## 6. Constraints

| ID | Constraint | Source |
|---|---|---|
| CON-001 | Python 3.13, stdlib `csv` + `pandas` + `openpyxl` + `pytest` only; no new dependency. | tech-stack.md §6 |
| CON-002 | All CSVs read and written as `utf-8-sig`; generated CSVs are never hand-edited or round-tripped through Excel. | tech-stack.md §3, ADR-007 |
| CON-003 | `(plate_id, well)` is the join key everywhere; joining on compound name is prohibited. | mission.md principle 2 |
| CON-004 | An absent observation means *not tested* and is never materialised. | mission.md principle 1 |
| CON-005 | The canonical plate reference is `../PM data/pm_plate_maps.csv`; the PM1–PM8 file supplies annotations only. | ADR-003 |
| CON-006 | Phase 1 reads only data already on disk. | roadmap.md § Sequencing |

## 7. Interfaces & data

### Sheets
```
observations : pub_id, obs_id, organism_name, strain_id, strain_role, plate_id, well,
               compound, call, raw_verdict, readout_class, metric, value_raw, value_sd,
               call_basis, metadata, evidence_locator, evidence_quote, confidence, flags
matrix       : organism_name, strain_id, strain_role, <one column per plate:well compound>
plate_setup  : plate_id, plate_name, well, compound, compound_full, assay_category, well_type,
               base_condition, conc_pct, conc_mM, ph, control_well, kegg_id, cas, substrate_id
publications : pub_id, title, first_author, year, journal, doi, pubmed_url, pmc_url, pdf_url
coverage_qc  : pub_id, doi, pmcid, has_oa_text, has_suppl, outcome, reason_code, n_observations,
               n_strains, n_conflicts
```

### `reason_code` closed vocabulary
`extracted` · `no_oa_fulltext` · `no_pm_data_in_text` · `out_of_scope_plate` ·
`plate_family_not_pm` · `figure_only` · `low_data_density` · `not_yet_processed` · `extraction_failed`

### Key data rules
| Field | Type | Nullable | Notes |
|---|---|---|---|
| `call` | enum | yes | Empty only where `readout_class = differential` |
| `strain_id` | text | **no** | `<species> (strain unspecified)` where unnamed |
| `readout_class` | enum | no | `respiration`/`growth`/`growth_rate`/`differential` |
| `conc_pct`, `conc_mM`, `ph` | number | yes | Blank where the label encodes no dose |

## 8. Flows
**Happy path**
1. Build `plate_setup` from the 960-well map, join PM1–PM8 annotations on the normalised key.
2. Assign `readout_class` per source table; migrate the pilot's calls into the new vocabulary.
3. Normalise strain identity and role; fill unnamed strains.
4. Emit `observations`, then `matrix` as a view over it, then the species-level CSV.
5. Reason-code all 1,078 papers into `coverage_qc`.
6. Package the five sheets into the workbook; run the audit and the gold regression.

**Alternate paths**
- A source row with `readout_class = differential` → kept with provenance, no `call`, out of `matrix`.
- A compound-name disagreement → logged, plate map wins.
- A paper with no observations → `coverage_qc` row with a reason code, no `observations` rows.

## 9. Edge cases & failure modes
| Case | Expected behaviour | Requirement |
|---|---|---|
| empty / none — a paper yielding no observations | `coverage_qc` row with a reason code; no rows elsewhere | FR-015 |
| out-of-vocabulary `call` value | abort the build, name the offending row | FR-005 |
| missing `readout_class` | abort, name the table; never default | FR-007 |
| blank `strain_id` in the source | substitute `<species> (strain unspecified)` | FR-010 |
| duplicate `(pub_id, organism, strain, plate, well)` | keep both in `observations`; `matrix` resolves by majority with `conflict = yes` | FR-014 |
| two strains of one species disagreeing | not a conflict — separate rows by construction | FR-012 |
| plate-map vs annotation name disagreement | log, do not overwrite | FR-004 |
| a `(plate_id, well)` not on the plate map | audit fails non-zero | FR-019 |
| a negative call with no evidence quote | audit fails non-zero | FR-019 |
| re-running the build | idempotent, byte-identical bar the timestamp | NFR-005 |
| rollback | delete `out/`, re-run; no input is ever mutated | CON-002 |

## 10. Reuse (existing code to build on)
| What | Path | Used for |
|---|---|---|
| 960-well verified plate map | `../PM data/pm_plate_maps.csv` | `plate_setup` (canonical) |
| Plate-level metadata | `../PM data/pm_plates.csv` | `plate_name`, catalog number |
| PM1–PM8 annotations | `pm_plate_reference_PM1-PM8.csv` | `kegg_id`, `cas`, `nutrient_category` |
| Pilot observations | `../pm_mining/out/observations_pilot.csv` | the Phase 1 row source |
| Corpus routing manifest | `../pm_mining/out/corpus_manifest.csv` | `coverage_qc` seeding |
| Publication corpus + ids | `pub_ids.csv`, `..._slim.csv` | `publications` sheet |
| Audit-by-assertion pattern | `../PM data/audit.py` | `audit.py` shape |
| Observation field list | `../pm_mining/pmlib/schema.py` | schema v2 baseline |

New abstraction justified: `pmcurate/` — a small library for the workbook build, because the
existing `pmlib` is extraction-oriented and Phase 1 adds no extraction.

## 11. Out of scope (mandatory)
- **No extraction and no network.** Phase 1 reshapes what is on disk; new papers are Phase 2.
- **No PDF or figure reading.** Deferred tracks (roadmap § Not now).
- **No chemical identifiers.** SMILES/InChIKey/PubChem stay empty (mission non-goal).
- **No re-analysis of kinetics.** Authors' calls are taken as given.
- **No organism normalisation beyond the pilot's 7.** Rules are written now, applied at scale in 2.5.
- **No conditional formatting or charts.** Words, not colour (NFR/US-001).
- **No BacDive cross-validation.** Phase 3.

## 12. Decisions made while shaping
| Decision | Rationale | Alternative rejected |
|---|---|---|
| PM2A E09 is `γ-Hydroxybutyric Acid`, not Rev. E's `Glycolic Acid` | Two independent sources disagree with Rev. E, whose value duplicates PM1 F09 — a revision copy-paste error. Recorded as errata; `label_pdf` stays verbatim | Keeping Rev. E as printed; asking the curator to decide without evidence |
| `metadata` is one combined column, field names retained | The curator asked for "a column with meta data"; keeping the field names inside it means nothing is lost to the merge | Five separate condition columns; an opaque blob |
| `matrix` excludes empty-`call` rows rather than dropping them from `observations` | Preserves the 216 genotype-contrast rows with provenance while keeping them out of a grid they would misinform | Deleting them; giving them a call |

## 13. Assumptions
- [ASSUMED: the pilot's `condition_note`, `medium`, `temperature_c`, `ph`, `incubation_h` are the
  full set of condition fields worth merging into `metadata`.]
- [ASSUMED: `variant_state` covers the *C. albicans* white/opaque case; a mutant is anything whose
  strain string names a gene disruption.]
- [ASSUMED: majority-call resolution needs no tie-break rule at Phase 1 scale; a tie is reported as
  `conflict = yes` with no majority call, and the rule is revisited in Phase 3.]

## 14. Open questions
| Question | Owner | Needed by phase |
|---|---|---|
| `readout_class` for the two author-stated `binary` tables (PMC6510287 table 3, PMC3783153 table 3) | agent — resolve by reading each Methods section during TG-02 | Phase 1 |
| Should `strain_role = mutant` rows be excluded from the default `matrix`? (assumed: shown, flagged) | curator | Phase 3 |

## 15. Amendments after approval
Recorded rather than silently absorbed (R10). Neither changes observable behaviour the
curator asked for.

| # | Change | Why |
|---|---|---|
| A-1 | **NFR-005** read "byte-identical except the run timestamp". Amended to "byte-identical", with the build timestamp written to `out/BUILD.txt` instead of into the workbook. | A timestamp inside an `.xlsx` cannot be excluded from a byte comparison of a zip archive, so the original wording was unverifiable. Moving it out makes the check real: two runs now produce an identical SHA-256. |
| A-2 | **FR-012** implemented so that `matrix` columns are only the 759 wells actually measured, not all 960. | An absent column and an empty cell both mean *not tested* (CON-004), so 201 all-empty columns would add width and no information. Recorded because it is a visible difference from a literal reading of § 7. |
| A-3 | **FR-003/004/012/013 split**; the second half of each became **FR-021…FR-024**. Existing ids keep their original meaning (R14). | The SDD audit found each hid two requirements behind `and SHALL`, so a reviewer could not fail half of one (R12). Behaviour is unchanged — all four halves were already implemented and tested; this makes them separately traceable. |
| A-4 | **Carried-forward requirement recorded** (§ 16) — an unmatched strain designation must go to a review queue instead of defaulting. Deliberately *not* added to § 4, because it is not implemented and a requirement with no task group would break this spec's traceability (R15). | Phase 1 exit review found `strain_role` falls back to `wild_type` for any string matching no explicit marker. Verified against 13 realistic designations: `pcaK-`, `cnaA/cnaA`, `sigB minus`, `trpC2` and `Rv0678 SNP` all silently returned `wild_type`. Harmless across 25 hand-verified strains, actively dangerous at Phase 2's few hundred — it would label knockouts as native capability, the exact failure ADR-009 exists to prevent. **Not yet implemented: this is the first task of Phase 2 (ADR-012).** |

Discovered during implementation and worth stating plainly: **every table in the pilot is
respiration-based**, so `no_growth` has zero rows and every negative is `no_color_change`.
Defaulting negatives to `no_growth` -- the obvious shortcut -- would have mislabelled all 954
of them. This is the concrete vindication of ADR-002 and ADR-010.

## 16. Carried forward to Phase 2
Found at Phase 1 exit, out of scope to fix here, and too consequential to leave only in a
changelog. Owned by spec 002; see ADR-012.

**CF-001 — `strain_role` falls back to `wild_type` silently.**
`pmcurate/strains.classify_role` returns `wild_type` whenever a designation matches no
explicit mutant or variant-state marker. That is a *default*, not a determination. Probed
with 13 realistic designations, all of these returned `wild_type`:

| designation | should be |
|---|---|
| `KT2440 pcaK-` | mutant |
| `BW25113 rpoS-` | mutant |
| `SC5314 cnaA/cnaA` | mutant |
| `EGDe sigB minus` | mutant |
| `strain 168 trpC2` | mutant |
| `H37Rv Rv0678 SNP` | mutant (point mutation) |
| `MG1655 evolved clone 7` | variant / evolved |

Harmless across Phase 1's 25 hand-verified strains — every one was checked. Actively
dangerous at Phase 2's expected few hundred, because it labels knockouts as native
capability, which is precisely the failure ADR-009 introduced `strain_role` to prevent.

Required behaviour in Phase 2: `wild_type` may only be assigned when no marker matched
**and** the designation has been reviewed; anything else goes to
`out/strain_review_queue.csv`. This must land **before** extraction scales, not after.
