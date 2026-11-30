# Plan — 021-sacc-label-provenance

> Status: draft · Last updated: 2026-09-08
> The **how & in what order**. Every task group cites requirement IDs (R15).

## 1. Approach
A single deterministic script parses the raw workbook into a `(plate, well)` grid, attaches
the existing name→SMILES resolution by **asserted positional alignment**, and stamps constant
provenance columns. A second script audits the result declaratively and exits non-zero on any
blocking violation, so it can sit in the pre-merge gate.

- **Rationale.** The semantic judgements here are few and stable (four section headers, one
  plate relabel, one dropped control well), so they live as named constants at the top of the
  script rather than in a separate spec file. This is a deliberate simplification of the
  `pm_mining/specs/*.json` pattern, which pays off only when the number of tables is large.
- **Rejected alternative — fuzzy name join.** Would violate CON-001, is non-deterministic
  across `rapidfuzz` versions, and silently mis-assigns exactly the rows that matter
  (two amino-acid entries differing only in D-/L- prefix).
- **Rejected alternative — machine-read the cell fill colour.** More faithful in principle,
  but `openpyxl` fill extraction on this file is brittle and the `Activity` column has already
  been extracted and used; re-deriving it would create a second, competing label source with
  no way to adjudicate. Recorded as an open question instead.

## 2. Constitution compliance
- Conforms to `tech-stack.md` on: Python 3.12 modelling env (ADR-005), flat CSV star schema
  (ADR-006), provenance columns (§3), run manifests (§12), mechanical-code/declarative-spec
  separation (mission P3).
- Deviation: **none.**
- New: this feature introduces `analysis/sacc/` as the home for Saccharomyces scripts and
  outputs. Recorded as ADR-007.

## 3. Files to touch

| Action | Path | Reason |
|---|---|---|
| create | `analysis/sacc/scripts/01_build_label_table.py` | FR-001…FR-010 |
| create | `analysis/sacc/scripts/02_audit_labels.py` | NFR-001, gate check |
| create | `analysis/sacc/out/labels_sacc.csv` | output |
| create | `analysis/sacc/out/attrition_sacc.csv` | FR-007 |
| create | `analysis/sacc/out/manifest_01.json` | FR-008 |
| create | `analysis/sacc/out/audit_sacc.json` | audit verdicts |
| create | `analysis/sacc/out/audit_label_conflicts.csv` | feeds 022 |
| create | `analysis/sacc/out/audit_resolver_errors.csv` | feeds 025 |
| modify | `sdd/product/roadmap.md` | add Phase S |
| modify | `sdd/product/decisions.md` | append ADR-007…ADR-010 |
| read only | `Data/Sacromyces/*.xlsx`, `Data/Data with SMILES/activity_sacc.csv` | CON-002 |

## 4. Data & contract changes
- **Schema delta:** new table `labels_sacc.csv` per §7 of requirements. No existing table changes.
- **Migration plan:** none needed — `sacc_activity.csv` is left in place. Downstream specs
  (023) read `labels_sacc.csv`; the old flat file becomes a historical artefact.
- **Backwards compatibility:** `sacc_activity.csv` is not deleted, so the original notebooks
  keep running. They are simply no longer the source of a reported result.
- **Rollback plan:** delete `analysis/sacc/out/`; nothing else is mutated.

## 5. Task groups

### TG-01 — parse the plate layout   [size: S]   [satisfies: FR-001, FR-003, FR-006]
- **Objective:** turn workbook Sheet1 into 384 `(plate, category, well, well_name)` rows.
- **Inputs:** `Data/Sacromyces/41467_2019_11581_MOESM4_ESM (1).xlsx`; requirements §7.
- **Outputs:** `read_plate_layout()` in `01_build_label_table.py`.
- **Acceptance:** returns exactly 384 rows, 96 per plate, and aborts on any header mismatch.
- **Verify:** `python analysis/sacc/scripts/01_build_label_table.py` prints 4×96.
- **Depends on:** —
- [x] complete

### TG-02 — align and stamp provenance   [size: S]   [satisfies: FR-002, FR-004, FR-005, FR-009, FR-010]
- **Objective:** attach SMILES by asserted positional alignment; add constant provenance columns.
- **Inputs:** TG-01 output; `Data/Data with SMILES/activity_sacc.csv`.
- **Outputs:** `labels_sacc.csv`.
- **Acceptance:** name agreement ≥ 99% and the script refuses to write below that.
- **Verify:** script prints `name agreement: 99.7%`; `wc -l` gives 384.
- **Depends on:** TG-01
- [x] complete

### TG-03 — attrition + manifest   [size: S]   [satisfies: FR-007, FR-008, NFR-004]
- **Objective:** emit the reduction flow and a hashed run manifest.
- **Inputs:** TG-02 output.
- **Outputs:** `attrition_sacc.csv`, `manifest_01.json`.
- **Acceptance:** counts are monotonically non-increasing; manifest carries input+output digests.
- **Verify:** re-run twice, `diff` the two manifests' `outputs` blocks.
- **Depends on:** TG-02
- [x] complete

### TG-04 — declarative audit   [size: M]   [satisfies: NFR-001, and the gate for 022]
- **Objective:** checks A0–A6, blocking vs warning, non-zero exit on blocking failure.
- **Inputs:** `labels_sacc.csv`; the check list in validation.md §3.
- **Outputs:** `02_audit_labels.py`, `audit_sacc.json`, two failure CSVs.
- **Acceptance:** every check prints PASS/FAIL/WARN and the exit code reflects blocking failures.
- **Verify:** `python analysis/sacc/scripts/02_audit_labels.py; echo $?`
- **Depends on:** TG-02
- [x] complete

### TG-05 — errata for the two disagreeing names   [size: S]   [satisfies: FR-004]
- **Objective:** resolve `#NAME?` (index 141) and the mojibake-prefixed 4-hydroxybenzoic acid
  (index 149) via a checked-in errata file, so agreement reaches 100%.
- **Inputs:** open question in requirements §14; `PM data/pm_errata.csv` as the format model.
- **Outputs:** `analysis/sacc/errata_sacc.csv`; script consults it before comparing.
- **Acceptance:** `name_agrees` is True for all 383 rows.
- **Verify:** audit check A7 (to be added) asserts `name_agrees.all()`.
- **Depends on:** TG-02, **and the user's answer to requirements §14 Q1**
- [ ] complete — **blocked on user input**

### TG-06 — constitution updates   [size: S]   [satisfies: traceability]
- **Objective:** add Phase S to the roadmap; append ADR-007…ADR-010; correct the stale
  roadmap claim that the modelling code is absent from the tree.
- **Inputs:** `sdd/product/roadmap.md`, `decisions.md`.
- **Outputs:** both files updated.
- **Acceptance:** roadmap lists 021–026; ADRs cite this spec.
- **Verify:** `grep -n "Phase S" sdd/product/roadmap.md`
- **Depends on:** TG-04
- [x] complete

## 6. Coverage check

| Requirement | Task group(s) |
|---|---|
| FR-001 | TG-01 |
| FR-002 | TG-02 |
| FR-003 | TG-01 |
| FR-004 | TG-02, TG-05 |
| FR-005 | TG-02 |
| FR-006 | TG-01 |
| FR-007 | TG-03 |
| FR-008 | TG-03 |
| FR-009 | TG-02 |
| FR-010 | TG-02 |
| NFR-001 | TG-04 |
| NFR-002 | TG-02 |
| NFR-003 | TG-03 |
| NFR-004 | TG-03 |
| CON-001…005 | TG-01, TG-02 |
| CON-003 | TG-01…TG-04 (the environment every task runs in) |
| CON-004 | TG-02, TG-03 |
| CON-005 | TG-02 |

Orphan requirements: none · Orphan task groups: none

## 7. Parallelization
- Independent: TG-06 (docs) can run alongside anything.
- Strictly sequential: TG-01 → TG-02 → {TG-03, TG-04} → TG-05.

## 8. Risks

| Risk | Likelihood | Impact | Mitigation | Early signal |
|---|---|---|---|---|
| Positional alignment is wrong for a stretch of rows, silently mis-assigning plates | low | **high** — every downstream conclusion about the confound depends on it | 99% name-agreement assertion (FR-005); 381/383 agree and the 2 exceptions are both explainable text corruption | agreement rate drops in the manifest |
| The published `Activity` column does not match the workbook colour coding | low | high | recorded as an open question; a colour-read cross-check is cheap if ever needed | a spot-check of 10 known-positive sugars disagrees |
| The PM3B→PM4A relabel is wrong and the fourth plate really is PM3B | medium | low | category (`Phosphorus_Sulfur`) is what downstream code keys on, not the plate string | Biolog catalogue check |
| Google Drive path with spaces breaks tooling | medium | low | all paths quoted; `Path` objects throughout | any script fails on path parse |

## 9. Rollout
- Feature flag: n/a (offline analysis).
- Staged enablement: 021 outputs are consumed only by 023 onward; nothing user-facing.
- Monitor: `02_audit_labels.py` exit code in the pre-merge gate.
- Rollback trigger: audit check A0 or A5 regresses to FAIL.
