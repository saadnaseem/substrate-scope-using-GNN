# Requirements — 022-sacc-target-definition

> Status: draft · Approved by: — · Last updated: 2026-09-08
> The **what & why**. Behaviour and constraints only — no implementation choices (R11).

## 1. Summary
The *S. cerevisiae* model was trained on a single `Activity` column that merges carbon-source,
nitrogen-source and phosphorus/sulfur-source utilization from four Biolog plates. Prevalence
runs 13.5% on PM2A to 69.8% on PM4A, so plate identity alone predicts the label better than the
published model does — and 25 structures carry both labels at once. This feature defines the
modelling target precisely, restricts it to the carbon-only scope the mission already declares,
and requires every reported result to be accompanied by the confound probe that proves the
metric is not plate identity in disguise.

## 2. Mission & roadmap link
- Serves **M1** (a leakage- and confound-controlled result exists), **M4** (comparison is
  confound-free), **M5** (label auditability), and non-goal §9 "not nitrogen / phosphorus /
  sulfur source prediction".
- Roadmap: **Phase S, item FS.2.** Gating item for the whole Saccharomyces track.
- Depends on: 021. Blocks: 023, 024, 026.

## 3. User stories

### US-001 — the target means one thing
As a `metabolic engineer` I want a prediction whose meaning is unambiguous so that a
probability of 0.8 tells me something actionable about carbon utilization rather than about
three different phenotypes averaged together.
Acceptance:
- THE dataset builder SHALL emit a target defined for exactly one nutrient category.
- IF a structure carries more than one distinct label within the selected category THEN THE
  dataset builder SHALL exclude that structure and count the exclusion.

### US-002 — no result without its confound probe
As the `author` I want every reported metric shown beside a model that sees no molecular
structure at all so that a reviewer can see immediately how much of the number is biology.
Acceptance:
- WHEN a metric is reported for a multi-category dataset THE report SHALL include the
  plate-prior baseline metric on the identical split.
- IF the plate-prior baseline's 95% CI overlaps the structural model's point estimate THEN THE
  report SHALL state that the result is not distinguishable from the plate confound.

## 4. Functional requirements

| ID | Requirement | Priority |
|---|---|---|
| FR-001 | THE dataset builder SHALL emit a `carbon_only` variant containing PM1 and PM2A rows exclusively. | must |
| FR-002 | THE dataset builder SHALL deduplicate to one row per canonical SMILES. | must |
| FR-003 | WHEN two rows share a canonical SMILES and disagree on `activity` THE dataset builder SHALL drop the structure entirely rather than vote, average, or take a maximum. | must |
| FR-004 | THE dataset builder SHALL report, per variant, the row count, positive count, prevalence, and the number of structures dropped for label conflict. | must |
| FR-005 | THE dataset builder SHALL retain a `merged_as_published` variant so the published result can be reproduced and its confound demonstrated, not merely asserted. | must |
| FR-006 | THE dataset builder SHALL record on every row the plate(s) and nutrient category(ies) the structure came from. | must |
| FR-007 | THE benchmark SHALL include a `plate_prior` comparator that predicts the source category's training prevalence and consumes no molecular feature. | must |
| FR-008 | WHERE a dataset variant contains more than one nutrient category THE benchmark SHALL run `plate_prior` on every split of that variant. | must |
| FR-009 | IF `plate_prior` attains an AUROC point estimate within the 95% CI of the best structural model on the same split THEN THE verdict memo SHALL record the result as confounded. | must |
| FR-010 | THE audit SHALL fail with a non-zero exit while the modelling table contains rows outside the selected nutrient category. | must |
| FR-011 | THE verdict memo SHALL state explicitly whether the published *S. cerevisiae* AUROC of 0.753 is upheld, superseded, or withdrawn. | must |
| FR-012 | WHERE the user elects to model nitrogen or P/S utilization THE dataset builder SHALL emit those as separate, separately-reported targets and never as one merged column. | could |

## 5. Non-functional requirements

| ID | Requirement | Threshold | Measured by |
|---|---|---|---|
| NFR-001 | Prevalence spread across categories inside any single modelling variant | ≤ 0.05 | audit check A6 |
| NFR-002 | Label conflicts remaining in any modelling variant | 0 | audit check A1 on the emitted variant |
| NFR-003 | Every reported metric carries a bootstrap 95% CI | 100% of table rows | `metrics_pooled.csv` has `*_lo` / `*_hi` non-null |
| NFR-004 | Every reported AUPRC is printed beside its chance level (prevalence) | 100% of table rows | `metrics_pooled.csv` has a `prevalence` column |

## 6. Constraints

| ID | Constraint | Source |
|---|---|---|
| CON-001 | Carbon sources only. | mission.md §9 |
| CON-002 | n is small and cannot be increased from this source: 156 carbon structures, 20 positive. Protocol must suit n≈150, not n≈10,000. | `attrition_sacc.csv` |
| CON-003 | The label is inherited from the source publication; no re-thresholding is available. | 021 CON-005 |
| CON-004 | Dropping conflicts is lossy; the loss must be reported, not hidden. | mission P1 |

## 7. Interfaces & data

```
# emitted by analysis/sacc/scripts/03_splits.py
analysis/sacc/out/dataset_carbon_only.csv
analysis/sacc/out/dataset_carbon_only_strict.csv
analysis/sacc/out/dataset_merged_as_published.csv
```

| Field | Type | Nullable | Notes |
|---|---|---|---|
| smiles | str | no | canonical, RDKit |
| activity | int | no | 0 or 1; unanimous across contributing wells |
| n_wells | int | no | how many wells contributed |
| plates | str | no | `;`-joined, sorted |
| categories | str | no | `;`-joined, sorted; single-valued in `carbon_only` |
| compounds | str | no | ` \| `-joined source names |
| scaffold | str | no | added by 023 |
| chem_class | str | no | added by 023 |

### Variant definitions

| Variant | Rows in | Definition | Purpose |
|---|---|---|---|
| `merged_as_published` | all 4 plates | dedup + drop conflicts | reproduce and diagnose the published number |
| `carbon_only` | PM1 + PM2A | dedup + drop conflicts | **the mission-scope target** |
| `carbon_only_strict` | PM1 + PM2A | also drops structures implicated in a SMILES-resolution error (spec 025) | the result that does not rest on known-wrong chemistry |

## 8. Flows

**Happy path**
1. Read `labels_sacc.csv`; canonicalise SMILES.
2. Filter to the target category.
3. Group by canonical SMILES; drop groups with >1 distinct label; count them.
4. Emit the variant with its provenance columns and print the summary line.
5. Benchmark every model on every split; include `plate_prior` where >1 category exists.
6. Write the verdict memo.

**Alternate paths**
- Positives after filtering < 20 → the variant is emitted but flagged as under-powered, and the
  verdict memo reports interval estimates only, never a point comparison.
- User elects to model nitrogen → a `nitrogen_only` variant is emitted under FR-012, reported
  in its own table.

## 9. Edge cases & failure modes

| Case | Expected behaviour | Requirement |
|---|---|---|
| empty variant after filtering | abort, name the filter | FR-001 |
| every structure conflicted | abort rather than emit an empty table | FR-003 |
| single-class fold after splitting | fold skipped, and the skip is counted and printed | NFR-003 |
| a fold with 0 positives | AUPRC undefined; report pooled out-of-fold only | NFR-003 |
| `plate_prior` on a single-category variant | comparator skipped as vacuous, and the skip is stated | FR-008 |
| the confound probe *wins* | recorded as the finding, not suppressed | FR-009, mission P1 |
| n too small for a stable CI | report the CI anyway and state the width | NFR-003 |
| duplicate structures with agreeing labels | collapsed to one row, `n_wells` records the count | FR-002 |

## 10. Reuse (existing code to build on)

| What | Path | Used for |
|---|---|---|
| Provenance-carrying label table | `analysis/sacc/out/labels_sacc.csv` | input |
| Conflict list | `analysis/sacc/out/audit_label_conflicts.csv` | quantifies FR-003's cost |
| Resolver-error list | `analysis/sacc/out/audit_resolver_errors.csv` | defines `carbon_only_strict` |
| Existing chemprop hyperparameters | `pipeline/.../chemprop/hyperparameters.json` | keep the architecture fixed so only the target changes |

New abstraction justified: none.

## 11. Out of scope (mandatory)
- **Modelling nitrogen or P/S utilization.** Mission non-goal. FR-012 only guarantees that
  *if* it is ever done, it is done as a separate target.
- **Adding compounds from other organisms or other publications** to raise n. That is a
  data-acquisition project, not a target definition.
- **Multi-task learning across the three nutrient categories.** Defensible, and possibly the
  right answer, but it is a modelling proposal — recorded in 024 §"Not now".
- **Re-deriving labels from OD.** Not available (CON-003).
- **Repairing the SMILES-resolution errors.** Spec 025.

## 12. Decisions made while shaping

| Decision | Rationale | Alternative rejected |
|---|---|---|
| Drop label conflicts rather than resolve them | A structure that is 0 as a carbon source and 1 as a nitrogen source has no single correct value; `max` would invent 20 false positives in the carbon set | `max` (what a naive dedup does) — silently converts the confound into label noise |
| Keep `merged_as_published` | The confound must be *demonstrated* on the same data that produced the published number, not argued from prevalence tables | Delete it — leaves the published claim un-refuted and un-reproduced |
| `plate_prior` as a first-class comparator, not a footnote | It is the single cheapest test of whether the result is real, and here it changes the conclusion | Report it in supplementary text only |
| Add `carbon_only_strict` | Lets the headline result be stated without depending on the 15 structures whose SMILES are known wrong | Only `carbon_only` — invites the objection that the signal comes from mis-resolved rows |

## 13. Assumptions
- `[DERIVED: prevalence 0.158 / 0.135 / 0.458 / 0.698 by plate]` The prevalence differences
  across plates are large enough to be learnable from structure alone.
- `[DERIVED: plate_prior AUROC 0.767 (95% CI 0.703–0.823) vs published 0.753]` The published
  metric is inside the confound probe's interval.
- `[ASSUMED]` PM1 and PM2A are directly poolable with each other: both are carbon-source
  plates for the same strain in the same publication.
- `[ASSUMED]` 20 positives in 156 structures is enough to report an interval, not enough to
  support a point comparison between two models.

## 14. Open questions

| Question | Owner | Needed by phase |
|---|---|---|
| **Was the four-plate merge deliberate?** If the intent was ever "can yeast metabolise this compound at all, by any route", that is a legitimate target — but it needs its own name, its own prevalence table, and a plate-prior comparator; it is not carbon-source utilization. | user | **blocks 022 approval** |
| Given only 20 carbon positives, is the *S. cerevisiae* result worth reporting as a result at all, or should it be reported solely as a negative/limitations finding bounding the *P. putida* generalization claim (roadmap F3.2)? | user | blocks 024 scope |
| Should the `nitrogen_only` and `ps_only` variants be built now under FR-012, since the data is already parsed and each has ~44 and ~65 positives — more than carbon? | user | Phase S exit |
| Does the manuscript currently report the *S. cerevisiae* 0.753 as a carbon-utilization result? If so the correction is a text change, not just a table change. | user | blocks 026 |
