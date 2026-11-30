# Requirements — 025-sacc-smiles-resolution-qc

> Status: draft · Approved by: — · Last updated: 2026-09-08

## 1. Summary
The compound names in every activity table were converted to SMILES by an LLM
(`sonar-pro`) with a self-reported confidence, and the result contains chemically wrong
structures: D-ribose and L-sorbose share one SMILES, so do L-leucine and L-valine, D-galactose
and L-glucose, and D-/L-alanine. Across the *S. cerevisiae* table 15 structures — 5.1% — are
shared by chemically distinct compounds. This feature adds a deterministic structural QC gate
that catches these errors, re-resolves the failures against an authoritative identifier, and
records the corrections as a versioned errata file.

## 2. Mission & roadmap link
- Serves **M5** (label auditability) and principle **P2** (provenance beats convenience);
  guards **M1/M2**, since a headline metric computed on wrong structures is not a result.
- Roadmap: **Phase S, FS.5.** Applies to all three organisms, so it is upstream of spec 027.
- Depends on: 021. Blocks: the `carbon_only_strict` headline in 024/026.

## 3. User stories

### US-001 — a structure is verified, not asserted
As a `reviewer` I want each SMILES checked against a formula and an InChIKey from an
authoritative source so that "resolved by an LLM with confidence 0.9" is not the only evidence.
Acceptance:
- THE QC gate SHALL recompute the InChIKey from the stored SMILES and compare it to the
  `Resolved_InChIKey` recorded by the resolver.
- IF the recomputed and recorded InChIKey skeletons disagree THEN THE QC gate SHALL mark the
  row `resolution_failed` and exclude it from any strict dataset variant.

### US-002 — corrections are versioned, not silent
As the `author` I want every corrected structure in a checked-in errata file with a reason and
a source so that the correction history is auditable.
Acceptance:
- WHEN a structure is corrected THE errata file SHALL record the compound, the old SMILES, the
  new SMILES, the authoritative source, and the reason.

## 4. Functional requirements

| ID | Requirement | Priority |
|---|---|---|
| FR-001 | THE QC gate SHALL flag any canonical SMILES shared by two or more chemically distinct compound names. | must |
| FR-002 | THE QC gate SHALL recompute the InChIKey from the stored SMILES and compare its first block (the connectivity skeleton) to the recorded `Resolved_InChIKey`. | must |
| FR-003 | THE QC gate SHALL compare the molecular formula implied by the SMILES against the formula expected from the compound name where the name encodes one unambiguously (e.g. a named monosaccharide). | should |
| FR-004 | THE QC gate SHALL flag a stereochemistry loss: a name carrying a D-/L-/α-/β- descriptor whose SMILES has no corresponding stereocentre assignment. | must |
| FR-005 | THE QC gate SHALL report the resolver's self-reported `Confidence` distribution against the observed error rate, so the confidence field's usefulness is measured rather than trusted. | should |
| FR-006 | THE errata file SHALL record compound, old SMILES, new SMILES, source URL, source name, reason and date for every correction. | must |
| FR-007 | WHEN the label table is built THE build script SHALL apply the errata file after the resolver output and record which rows were corrected. | must |
| FR-008 | IF a compound cannot be resolved to a verified structure THEN THE build script SHALL retain the row with a null SMILES and count it in the attrition flow, never guess. | must |
| FR-009 | THE QC gate SHALL exit non-zero while the structure-level error rate exceeds 2%. | must |
| FR-010 | THE QC gate SHALL run against the *E. coli* and *P. putida* tables as well as *S. cerevisiae*. | must |
| FR-011 | THE QC report SHALL list every flagged row so a chemist can adjudicate it in one pass. | must |

## 5. Non-functional requirements

| ID | Requirement | Threshold | Measured by |
|---|---|---|---|
| NFR-001 | Structure-level resolver error rate after correction | ≤ 2% | audit check A2 |
| NFR-002 | InChIKey skeleton agreement between recomputed and recorded | ≥ 98% of resolved rows | QC report |
| NFR-003 | Corrections carrying a resolvable source URL | 100% | errata file inspection |
| NFR-004 | Runtime for all three organisms | ≤ 120 s | `time` |
| NFR-005 | Determinism — no network call at build time | 0 network calls in `01_build_label_table.py` | code inspection; the errata file is static |

## 6. Constraints

| ID | Constraint | Source |
|---|---|---|
| CON-001 | Corrections are made by a human or an authoritative database, never by the same LLM that produced the error. | mission P2 |
| CON-002 | The build must not depend on network access; corrections are checked in as data. | NFR-005, ADR-006 |
| CON-003 | Original resolver output is preserved unmodified; corrections are a separate layer. | tech-stack.md §3 |
| CON-004 | Biolog wells often contain a salt or a specific anomer; the errata must not "correct" a legitimate salt form into a free acid. | `PM data/README.md` |

## 7. Interfaces & data

```
python analysis/sacc/scripts/07_resolution_qc.py [--organism sacc|ecoli|putida|all]
  reads   analysis/sacc/out/labels_sacc.csv  (and the ecoli / putida equivalents)
          analysis/sacc/errata_<organism>.csv   if present
  writes  analysis/sacc/out/resolution_qc_<organism>.csv
          analysis/sacc/out/resolution_qc_summary.json
  exit 0 only while the structure-level error rate is <= 2%
```

### `errata_<organism>.csv`

| Field | Type | Nullable | Notes |
|---|---|---|---|
| compound | str | no | must match `compound` in the label table exactly |
| plate, well | str | no | the join key; disambiguates repeated names |
| old_smiles | str | yes | null when the resolver returned nothing |
| new_smiles | str | yes | null means "confirmed unresolvable" |
| source_name | str | no | e.g. `PubChem`, `ChEBI`, `manual` |
| source_url | str | no | must resolve |
| reason | str | no | free text, one line |
| date | date | no | ISO |
| reviewer | str | no | who adjudicated |

### `resolution_qc_<organism>.csv`

| Field | Notes |
|---|---|
| flag | `shared_structure` \| `inchikey_mismatch` \| `stereo_loss` \| `formula_mismatch` |
| severity | `blocking` \| `review` |
| compound(s), plate(s), well(s), smiles | the evidence |
| note | why it was flagged |

## 8. Flows

**Happy path**
1. Load the label table; canonicalise every SMILES.
2. Run the four checks (FR-001…FR-004); collect flags.
3. Apply any existing errata; re-run the checks on the corrected table.
4. Write the per-row report and the summary; exit non-zero above the 2% bar.

**Alternate paths**
- No errata file → the report is the work list; the gate fails and names the count.
- A flagged row is a legitimate salt or anomer → recorded in the errata with `new_smiles`
  equal to `old_smiles` and reason `confirmed correct`, which suppresses the flag without
  hiding it.

## 9. Edge cases & failure modes

| Case | Expected behaviour | Requirement |
|---|---|---|
| resolver returned nothing | row retained, SMILES null, counted | FR-008 |
| two names legitimately share a structure (salt vs free acid) | suppressed only via an explicit errata entry | CON-004 |
| name has no unambiguous formula (`Tween 80`, `Dextrin`, `Laminarin`) | formula check skipped; row marked `unresolvable_polymer` | FR-003 |
| `Negative Control` | excluded from QC, not flagged | FR-001 |
| recorded InChIKey is itself wrong | flagged as `inchikey_mismatch`; adjudication decides which side is wrong | FR-002 |
| stereo descriptor in the name but the well genuinely holds a racemate | errata with reason `racemic, achiral SMILES correct` | FR-004 |
| errata references a compound not in the table | abort — a stale errata is a defect | FR-007 |
| errata introduces an unparseable SMILES | abort | FR-007 |
| the same compound appears on two plates with different salts | `plate`/`well` in the errata key disambiguates | §7 |

## 10. Reuse (existing code to build on)

| What | Path | Used for |
|---|---|---|
| The flag list already produced | `analysis/sacc/out/audit_resolver_errors.csv` | the initial work list — 15 structures |
| Errata-file convention | `PM data/pm_errata.csv` | schema model |
| Name-mismatch precedent | `PM data/phenotypes_name_mismatches.csv` | precedent for a checked-in mismatch table |
| Biolog plate reference | `biolog_pubs/pm_plate_reference_PM1-PM8.csv` | authoritative well→compound, independent of the paper |
| Existing resolver metadata | `Resolved_InChIKey`, `Confidence`, `Resolved_Source_URL` in the label table | FR-002, FR-005 |

## 11. Out of scope (mandatory)
- **Re-running an LLM resolver.** CON-001 forbids correcting an LLM error with the same LLM.
- **Building a general name→structure service.** This is a QC gate plus a static errata file.
- **Curating the PM3B/PM4A chemistry** beyond flagging it, since those plates are out of scope.
- **Resolving polymers and detergents** (`Tween`, `Dextrin`, `Laminarin`, cyclodextrins).
  They have no single SMILES; they stay null and are counted.
- **Deciding whether a flagged row is wrong.** The gate flags; a human adjudicates.

## 12. Decisions made while shaping

| Decision | Rationale | Alternative rejected |
|---|---|---|
| Errata as a separate layer, not an edit to the resolver output | Keeps the original evidence intact and makes the correction history reviewable | edit `activity_sacc.csv` in place |
| InChIKey **skeleton** (first block) comparison | The full key includes a stereo block, so a full-key comparison would flag every legitimate stereo normalisation; the skeleton catches connectivity errors, which is where the real damage is | full-key equality |
| Stereo-loss is a separate flag from shared-structure | They need different remedies: one needs a better SMILES, the other needs adjudication of which name is right | one combined flag |
| 2% bar | Matches the tolerance already coded in the audit; above it the structure column cannot support a chemistry claim | no bar |
| Run on all three organisms from the start | The *E. coli* table has 28 contradictory structures and *P. putida* has 7; fixing only *S. cerevisiae* would leave the headline organism unaudited | sacc only |

## 13. Assumptions
- `[DERIVED: audit_resolver_errors.csv]` 15 of 296 *S. cerevisiae* structures are shared by
  chemically distinct compounds — a 5.1% structure-level error rate.
- `[DERIVED: activity_sacc.csv Perplexity_Model column]` All SMILES came from `sonar-pro`
  with a self-reported confidence, mostly 0.9.
- `[DERIVED: Resolve_Status]` 21 rows are `invalid` and 1 is `error`; most are polymers or
  controls that have no single structure.
- `[ASSUMED]` PubChem and ChEBI are acceptable authoritative sources for adjudication.
- `[ASSUMED]` The `Confidence` field is uninformative about correctness — the errors are all
  at confidence 0.9. FR-005 measures this rather than assuming it.

## 14. Open questions

| Question | Owner | Needed by phase |
|---|---|---|
| Who adjudicates the 15 flagged *S. cerevisiae* structures and the ~21 *E. coli* ones — the user, or is a chemist collaborator available? This is the only step that cannot be automated. | user | **blocks the `carbon_only_strict` headline** |
| For Biolog wells holding a salt (`D-Glucose-6-Phosphate sodium salt`), should the SMILES be the salt or the free acid? The choice changes the ECFP and therefore the split. | user | before re-resolution |
| Should `Confidence` below a threshold auto-fail rather than only being reported (FR-005)? Depends on what the measured relationship turns out to be. | user | Phase S exit |
