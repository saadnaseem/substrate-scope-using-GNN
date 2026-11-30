# Requirements — 021-sacc-label-provenance

> Status: draft · Approved by: — · Last updated: 2026-09-08
> The **what & why**. Behaviour and constraints only — no implementation choices (R11).

## 1. Summary
The *S. cerevisiae* modelling table (`sacc_activity.csv`) is a flat `SMILES,Activity` file
with no record of which assay produced each label. Its source workbook holds four different
Biolog plates measuring three different nutrient phenotypes, and that fact is currently
invisible downstream. This feature rebuilds the table so every label carries its
`(plate, well, nutrient category, source)` provenance, and publishes the attrition flow from
384 wells to the compounds actually modelled.

## 2. Mission & roadmap link
- Serves mission metric **M5 Label auditability** (100% of rows carry source, assay,
  threshold, provenance) and principle **P2 Provenance beats convenience**.
- Roadmap: new **Phase S**, item **FS.1**. Analogous to F2.3/F2.6 for *P. putida*.
- Blocks: 022, 023, 024, 026. Nothing in Phase S can start before this lands.

## 3. User stories

### US-001 — a reviewer can audit any label
As a `reviewer/reproducer` I want every activity value traceable to a plate and a well
so that a heterogeneous multi-plate table is auditable rather than asserted.
Acceptance:
- WHEN a reviewer selects any row of the label table THE label table SHALL expose the
  organism, plate, well, nutrient category, assay, label rule and source DOI for that row.
- IF a row cannot be attributed to exactly one `(plate, well)` THEN THE build script SHALL
  exclude the row and record it in the attrition log.

### US-002 — the author can see what was lost
As the `author` I want a published attrition flow so that the compound count in the
manuscript can be defended against a reviewer who counts differently.
Acceptance:
- THE build script SHALL emit a monotonically decreasing count for each stage from
  wells-on-plate through to unique modelled structures.

## 4. Functional requirements

| ID | Requirement | Priority |
|---|---|---|
| FR-001 | THE build script SHALL parse the raw supplementary workbook into one row per `(plate, well)` for all four plate sections. | must |
| FR-002 | THE build script SHALL record for each row: `organism`, `plate`, `category`, `well`, `compound`, `activity`, `smiles`, `assay`, `label_rule`, `source_doi`, `source_file`. | must |
| FR-003 | THE build script SHALL classify each plate into exactly one nutrient category from {`Carbon`, `Nitrogen`, `Phosphorus_Sulfur`}. | must |
| FR-004 | WHEN the script attaches a SMILES to a well THE script SHALL verify the compound name in the workbook matches the name in the resolution table under a documented normalisation. | must |
| FR-005 | IF name agreement across the table falls below 99% THEN THE script SHALL abort without writing a label table. | must |
| FR-006 | IF a section header in the workbook does not match its expected text THEN THE script SHALL abort and name the mismatch. | must |
| FR-007 | THE build script SHALL emit an attrition table with one row per reduction stage and a count. | must |
| FR-008 | THE build script SHALL emit a run manifest recording input SHA-256 digests, output digests, interpreter version and library versions. | must |
| FR-009 | THE label table SHALL record the label rule verbatim, including the statement that the binarisation is inherited from the source publication and not re-derived from OD. | must |
| FR-010 | WHERE a well is a control (`Negative Control`) THE label table SHALL retain the row and mark it, rather than silently dropping it. | should |

## 5. Non-functional requirements

| ID | Requirement | Threshold | Measured by |
|---|---|---|---|
| NFR-001 | Provenance completeness across the emitted table | 100% of rows non-null on the FR-002 column set | `02_audit_labels.py` check A5 |
| NFR-002 | Name-agreement rate between workbook and resolution table | ≥ 99% | printed by `01_build_label_table.py`; recorded in `manifest_01.json` |
| NFR-003 | Runtime, cold, single core | ≤ 30 s | `time python 01_build_label_table.py` |
| NFR-004 | Byte-identical re-run given identical inputs | output SHA-256 unchanged | compare `manifest_01.json` digests across two runs |

## 6. Constraints

| ID | Constraint | Source |
|---|---|---|
| CON-001 | The join key is `(plate, well)`. Compound name is never a join key. | `PM data/README.md` |
| CON-002 | Raw inputs are read-only; no file under `Data/` is modified. | tech-stack.md §3 |
| CON-003 | Python 3.12 modelling environment. | decisions.md ADR-005 |
| CON-004 | Flat CSV output, no database. | decisions.md ADR-006 |
| CON-005 | The source publication's own binarisation must be inherited — Supplementary Data 1 publishes a colour-coded call, not OD values, so no threshold is recoverable. | `Data/Sacromyces/41467_2019_11581_MOESM4_ESM (1).xlsx` |

## 7. Interfaces & data

```
python analysis/sacc/scripts/01_build_label_table.py
  reads  Data/Sacromyces/41467_2019_11581_MOESM4_ESM (1).xlsx
         Data/Data with SMILES/activity_sacc.csv
  writes analysis/sacc/out/labels_sacc.csv
         analysis/sacc/out/attrition_sacc.csv
         analysis/sacc/out/manifest_01.json
  exit 0 on success; non-zero and no output on any assertion failure
```

### `labels_sacc.csv`

| Field | Type | Nullable | Notes |
|---|---|---|---|
| organism | str | no | `Saccharomyces cerevisiae S288c` |
| plate | str | no | `PM1` \| `PM2A` \| `PM3B` \| `PM4A` |
| category | str | no | `Carbon` \| `Nitrogen` \| `Phosphorus_Sulfur` |
| well | str | no | `A1`…`H12` |
| compound | str | no | name as given in the resolution table |
| well_name | str | no | name as given in the workbook |
| activity | int | no | 0 or 1, as published |
| smiles | str | **yes** | null when resolution failed; row retained |
| Resolved_InChIKey | str | yes | |
| Resolve_Status | str | no | `ok` \| `invalid` \| `error` |
| Confidence | float | yes | resolver self-reported, 0–1 |
| smiles_resolver | str | no | model that produced the SMILES |
| assay, label_rule, source_doi, source_file | str | no | constant per source |
| name_agrees | bool | no | FR-004 result for the row |

## 8. Flows

**Happy path**
1. Assert all four section headers match their expected text (FR-006).
2. Parse 4 × 8 × 12 = 384 wells in file reading order; assert the count.
3. Align the resolution table positionally, offset by the dropped leading control well.
4. Assert name agreement ≥ 99% (FR-005).
5. Attach constant provenance columns; write table, attrition and manifest.

**Alternate paths**
- Header text changed → abort, name the row and the two strings (FR-006).
- Row-count mismatch after offset → abort; positional alignment is not valid.
- Agreement 99%–99.9% → proceed, but the disagreeing rows are flagged `name_agrees = False`
  and enumerated in the manifest.

## 9. Edge cases & failure modes

| Case | Expected behaviour | Requirement |
|---|---|---|
| empty / no rows parsed | abort with the parsed vs expected count | FR-001 |
| well count ≠ 384 | abort | FR-001 |
| workbook layout changed | abort naming the section | FR-006 |
| duplicate `(plate, well)` | abort — the key must be unique | CON-001 |
| SMILES resolution failed | retain row, `smiles` null, counted in attrition | FR-007 |
| control wells | retained and marked, not dropped | FR-010 |
| Greek letters / mojibake in names (`#NAME?`, ``) | normalised away for comparison only; raw names preserved in both name columns | FR-004 |
| name disagreement | flagged per row, not silently accepted | FR-005 |
| re-run | byte-identical output | NFR-004 |

## 10. Reuse (existing code to build on)

| What | Path | Used for |
|---|---|---|
| `(plate, well)` grain and the never-join-on-name rule | `PM data/README.md` | key design |
| PM1–PM10 plate reference | `biolog_pubs/pm_plate_reference_PM1-PM8.csv` | cross-check well→compound |
| Declarative-audit convention | `PM data/audit.py` | shape of `02_audit_labels.py` |
| Name→SMILES resolution already performed | `Data/Data with SMILES/activity_sacc.csv` | SMILES source; QC'd in spec 025 |

New abstraction justified: none — this is a script in the existing `analysis/` style.

## 11. Out of scope (mandatory)
- **Re-resolving SMILES.** Correcting the resolution errors is spec **025**; this feature only
  records which resolver produced each structure and what its status was.
- **Deciding the modelling target.** Which plates enter a model is spec **022**.
- **Re-deriving the binarisation from OD.** The source publishes calls, not OD (CON-005).
- **Other organisms.** *P. putida* and *E. coli* tables are untouched.
- **PM3B/PM4A well-level chemistry curation.** Recorded, not curated, in this cycle.

## 12. Decisions made while shaping

| Decision | Rationale | Alternative rejected |
|---|---|---|
| Positional alignment, asserted by name agreement | The resolution table preserves workbook order and has no well column; a name join would violate CON-001 and fails on mojibake | Fuzzy name join — non-deterministic, and silently mis-assigns |
| Record the fourth plate as `PM4A` | Biolog catalogues P/S sources as PM4A; the workbook's "PM3B … Phosphorus and Sulfur" header is a source typo | Trust the header — would give one plate ID two disjoint chemistries |
| Rows with a failed SMILES are retained | Attrition must be countable; dropping them at build time hides the loss | Drop at build — reproduces the current opacity |

## 13. Assumptions
- `[DERIVED: workbook Sheet1 rows 1, 10, 19, 28]` The workbook contains exactly four plate
  sections of 96 wells in a fixed 8×12 layout.
- `[DERIVED: 99.7% name agreement, offset 1]` `activity_sacc.csv` is the workbook read in
  order with PM1 well A1 removed.
- `[ASSUMED]` The green-cell colour coding in the source equals `activity = 1`; the workbook's
  legend states this but the colour itself is not machine-read here — the already-extracted
  `Activity` column is trusted.
- `[ASSUMED]` One strain (S288c), one timepoint. The source reports no replicates.

## 14. Open questions

| Question | Owner | Needed by phase |
|---|---|---|
| Should the two rows whose names disagree (`#NAME?` at index 141, ` 4-Hydroxy Benzoic Acid` at 149) be repaired by hand in a checked-in errata file, in the style of `PM data/pm_errata.csv`? | user | before 022 approval |
| Is the S288c Biolog readout available anywhere as OD values rather than colour calls, which would let the threshold be re-derived and a sensitivity analysis run? | user | Phase S exit |
