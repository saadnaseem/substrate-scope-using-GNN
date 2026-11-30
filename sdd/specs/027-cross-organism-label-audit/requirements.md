# Requirements — 027-cross-organism-label-audit

> Status: draft · Approved by: — · Last updated: 2026-09-08
> **Priority: highest in Phase S.** This spec decides whether the manuscript's headline
> *P. putida* result is affected by the same defect found in *S. cerevisiae*.

## 1. Summary
The *S. cerevisiae* defect — four Biolog plates measuring three different nutrient phenotypes
merged into one `Activity` column — was found because the raw supplementary workbook was
re-parsed. The other two organisms' tables have never been re-parsed, and both show the
signature: *E. coli* has 286 rows (≈ 3 × 96 wells) at 50.7% prevalence with 28
contradictory-label structures, and *P. putida* has 261 rows at 53.3% prevalence with 7. This
feature applies the provenance recovery and the audit to all three organisms so that every
number in the manuscript rests on a target whose definition is known.

## 2. Mission & roadmap link
- Serves **M5** (label auditability), **M2** (headline claim survives or is corrected),
  and non-goal §9 (carbon sources only) for *every* organism, not just one.
- Roadmap: **Phase S, FS.7.** Supersedes the *P. putida*-only framing of F2.3/F2.6 by making
  provenance recovery organism-generic.
- Depends on: 021 (the parser), 022 (the variant mechanism), 025 (the resolution QC).
- **Blocks: reporting any *P. putida* or *E. coli* metric, and therefore the manuscript.**

## 3. User stories

### US-001 — the headline organism is audited before it is quoted
As the `author` I need to know whether the *P. putida* AUROC of 0.86 rests on a merged
multi-phenotype target so that I do not correct one organism's row and leave the same defect
in the headline row.
Acceptance:
- THE audit SHALL report, per organism, the plate composition of its activity table.
- IF an organism's table merges more than one nutrient category THEN THE audit SHALL fail and
  name the categories and their prevalences.

### US-002 — one pipeline, three organisms
As a `reproducer` I want one script that takes an organism and emits its provenance-carrying
label table so that the three organisms cannot drift apart in method.
Acceptance:
- WHEN the build script is given an organism name THE script SHALL emit that organism's label
  table using the same column contract as *S. cerevisiae*.

## 4. Functional requirements

| ID | Requirement | Priority |
|---|---|---|
| FR-001 | THE audit SHALL determine, for the *P. putida* and *E. coli* activity tables, which Biolog plates and nutrient categories the rows came from, by re-parsing their source supplementary files. | must |
| FR-002 | THE audit SHALL report prevalence per plate and per nutrient category for all three organisms. | must |
| FR-003 | THE audit SHALL report, per organism, the count of structures carrying contradictory labels and the count of structures shared by chemically distinct compound names. | must |
| FR-004 | THE build script SHALL accept an `--organism` argument and emit a label table with the same column contract for each. | must |
| FR-005 | THE *P. putida* table SHALL regain its compound-name column, recovered from `GNN_manuscript /raw data_manuscript/biolog and fitness activity data in putida.xlsx`, since `activity_putida.csv` carries only `SMILES,ACTIVITY` and therefore cannot be audited for name collisions. | must |
| FR-006 | THE audit SHALL distinguish, for *P. putida*, rows whose evidence is Biolog from rows whose evidence is RB-TnSeq, and report each separately. | must |
| FR-007 | IF a compound has both Biolog and RB-TnSeq evidence THEN THE audit SHALL report their concordance rather than silently preferring one. | must |
| FR-008 | THE audit SHALL reconcile the compound counts against the manuscript: Table 3 states 220 (*P. putida*), 363 (*S. cerevisiae*), 286 (*E. coli*), and SHALL publish an attrition flow explaining each. | must |
| FR-009 | THE confound probe (`plate_prior`) SHALL be run for every organism whose table merges categories. | must |
| FR-010 | IF an organism's headline metric lies inside its plate-prior comparator's 95% CI THEN THE verdict SHALL record that organism's result as confounded. | must |
| FR-011 | THE audit SHALL exit non-zero while any organism's reported modelling table merges nutrient categories. | must |

## 5. Non-functional requirements

| ID | Requirement | Threshold | Measured by |
|---|---|---|---|
| NFR-001 | Organisms with a provenance-carrying label table | 3 of 3 | presence of `labels_<organism>.csv` |
| NFR-002 | Name-agreement rate when aligning each source to its resolution table | ≥ 99% per organism | printed per organism |
| NFR-003 | Contradictory-label structures in any reported modelling variant | 0 | audit A1 per variant |
| NFR-004 | Runtime for all three organisms | ≤ 120 s | `time` |
| NFR-005 | Count reconciliation | every manuscript figure explained to ±0 | attrition table |

## 6. Constraints

| ID | Constraint | Source |
|---|---|---|
| CON-001 | `(plate, well)` is the join key for every organism. | `PM data/README.md` |
| CON-002 | Carbon sources only for modelling; other categories are recorded, not modelled. | mission §9 |
| CON-003 | *P. putida* mixes two evidence types (Biolog and RB-TnSeq) by design — that is a documented mission property, distinct from the plate merge, and must not be conflated with it. | mission glossary |
| CON-004 | Raw inputs read-only. | tech-stack.md §3 |
| CON-005 | The *E. coli* source is Nissle 1917 vs K-12 MG1655 comparative data; the strain each label belongs to must be recorded. | `Data/ecoli/Table S2…xlsx` |

## 7. Interfaces & data

```
python analysis/scripts/01_build_label_table.py --organism {sacc,ecoli,putida}
python analysis/scripts/02_audit_labels.py      --organism {sacc,ecoli,putida,all}
  writes analysis/<organism>/out/labels_<organism>.csv
         analysis/<organism>/out/attrition_<organism>.csv
         analysis/out/cross_organism_audit.csv
```

### `cross_organism_audit.csv`

| Field | Notes |
|---|---|
| organism, strain | e.g. `E. coli Nissle 1917` |
| source_doi, source_file | provenance |
| plate, category | one row per (organism, plate) |
| n_wells, positives, prevalence | the confound evidence |
| contradictory_structures | FR-003 |
| name_collision_structures | FR-003 |
| evidence_type | `Biolog` \| `RB-TnSeq` \| `both` — FR-006 |
| manuscript_count | what Table 3 claims — FR-008 |

### Known starting position (measured, 2026-09-08)

| Organism | rows | unique structures | contradictory | name collisions | prevalence | manuscript Table 3 |
|---|---|---|---|---|---|---|
| *S. cerevisiae* S288c | 383 | 296 | **25** | 22 (15 chemical) | 0.372 | n = 363, avg 0.37 |
| *E. coli* Nissle 1917 | 286 | 211 | **28** | 21 | 0.507 | n = 286, avg 0.50 |
| *P. putida* KT2440 | 261 | 233 | **7** | n/a — no name column | 0.533 | n = **220**, avg 0.54 |

## 8. Flows

**Happy path**
1. For each organism, locate its raw supplementary source and re-parse the plate layout.
2. Align to the resolution table, asserting name agreement (≥ 99%).
3. Emit the label table, attrition flow and the cross-organism audit row set.
4. Run the confound probe wherever categories are merged; write the verdict per organism.

**Alternate paths**
- *P. putida*'s source has no plate layout recoverable → the audit reports "provenance not
  recoverable" for that organism and the modelling table stays flagged as
  unknown-composition, which blocks FR-011 rather than passing it silently.

## 9. Edge cases & failure modes

| Case | Expected behaviour | Requirement |
|---|---|---|
| source file has a different layout per organism | one parser config per organism, asserted | FR-001 |
| *P. putida* names unrecoverable | audit reports it and FR-011 keeps failing | FR-005 |
| Biolog and RB-TnSeq disagree on a compound | concordance reported, neither silently preferred | FR-007 |
| *E. coli* labels belong to two strains | strain recorded per row; a two-strain merge is itself a confound to report | CON-005 |
| an organism's table is not a plate readout at all | recorded as `evidence_type` other than Biolog; the plate audit is skipped with a reason | FR-006 |
| manuscript count cannot be reproduced | published as an unexplained discrepancy, not silently reconciled | FR-008 |
| an organism turns out to be clean | reported as clean; no change forced | mission P1 |

## 10. Reuse (existing code to build on)

| What | Path | Used for |
|---|---|---|
| The plate parser and alignment assertion | `analysis/sacc/scripts/01_build_label_table.py` | generalise via `--organism` |
| The declarative audit | `analysis/sacc/scripts/02_audit_labels.py` | already organism-agnostic apart from paths |
| Variant builder and confound probe | `03_splits.py`, `04_benchmark_baselines.py` | reused unchanged |
| *E. coli* raw sources | `Data/ecoli/Table S2…xlsx`, `Table S3…xlsx`, `ijms-22-02122.pdf` | FR-001 |
| *P. putida* raw source | `GNN_manuscript /raw data_manuscript/biolog and fitness activity data in putida.xlsx` | FR-005, FR-006 |
| Existing PM provenance infrastructure | `PM data/pm.py`, `audit.py`, `pm_plate_maps.json`, `pm_errata.csv` | authoritative plate→well→compound maps for all of PM1–PM10 |
| Independent plate reference | `biolog_pubs/pm_plate_reference_PM1-PM8.csv` | cross-check the parsed layout |

## 11. Out of scope (mandatory)
- **Re-benchmarking *P. putida* or *E. coli*.** This spec establishes what their targets *are*.
  Re-running their models is a follow-on spec, correctly sized only once the target is known.
- **Modelling nitrogen or P/S sources** for any organism.
- **RB-TnSeq reanalysis.** Fitness values are consumed as published; only the Biolog↔RB-TnSeq
  concordance is measured (FR-007), which is roadmap F2.4.
- **Adding organisms.** Three only.
- **Resolving the 220-vs-261-vs-265 count** by choosing a number. The spec publishes the
  attrition flow; the user chooses the authoritative count.

## 12. Decisions made while shaping

| Decision | Rationale | Alternative rejected |
|---|---|---|
| Audit all three before correcting any | Correcting one organism's manuscript row while the same defect sits in another would be worse than not correcting at all | fix *S. cerevisiae* now, look at the others later |
| Recover *P. putida* compound names | Without names, name-collision detection is impossible and the 220-vs-261 discrepancy cannot be explained | audit *P. putida* on structures alone |
| Keep the Biolog/RB-TnSeq mix as a separate axis from the plate merge | They are different phenomena: one is a documented design choice, the other is an accident | treat both as "label heterogeneity" |
| `--organism` on the existing scripts rather than three copies | Three copies would drift; the *S. cerevisiae* scripts are already 90% generic | per-organism scripts |

## 13. Assumptions
- `[DERIVED: 286 rows, prevalence 0.507, 28 contradictory structures]` The *E. coli* table
  very likely merges about three plates. **Not yet confirmed by re-parsing its source.**
- `[DERIVED: activity_putida.csv has only SMILES,ACTIVITY]` *P. putida* provenance must be
  recovered from the manuscript's raw-data workbook.
- `[DERIVED: manuscript Table 3]` The manuscript's *S. cerevisiae* count (363) and prevalence
  (0.37) match the four-plate merge exactly, which is what makes the *E. coli* row (286, 0.50)
  suspicious by the same logic.
- `[ASSUMED]` The *P. putida* 53.3% prevalence is explained by the Biolog+RB-TnSeq union rather
  than by a plate merge — this is the assumption FR-001 exists to test, and it is the single
  most consequential open item in the project.

## 14. Open questions

| Question | Owner | Needed by phase |
|---|---|---|
| **Does the *P. putida* table merge nutrient categories, or is its 53.3% prevalence entirely explained by the Biolog+RB-TnSeq union?** This determines whether the manuscript's headline result needs correcting. | **answered by FR-001 — run it first** | immediately |
| Which *E. coli* strain do the labels belong to — Nissle 1917, K-12 MG1655, or a comparison of both? Table S2 is a comparative table. | user | before any *E. coli* number |
| Authoritative *P. putida* compound count: 220 (Table 3), 261 (the file), 233 (unique structures), or 265 (earlier text)? | user | FR-008 |
| Should the three organisms be reported as three separate models, or is the "broadly applicable" claim to be dropped entirely in favour of a *P. putida*-only paper with a stated transfer bound? | user | blocks the manuscript's framing |
