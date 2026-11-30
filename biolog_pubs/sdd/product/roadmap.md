# Roadmap — pm-curate

> Status: approved · Approved by: curator (2026-09-08) · Last updated: 2026-09-08
> The **when**. Sizes are S (<1 day) / M (1–3 days) / L (>3 days, likely split).
> Scope: `biolog_pubs/` only.

## Current phase
**Phase 2 — scale to the open-access corpus.** Features **2.0 and 2.1 shipped 2026-09-08**.

2.1 (`sdd/specs/003-corpus-routing-refresh/`) rebuilt routing as `out/corpus_routing.csv`, keyed
on `pub_id`, with the route derived from Europe PMC's open-access declaration rather than from its
merely holding the text — the old rule had **89 papers queued for reading that Europe PMC does not
declare open access**, against the hard bar in `tech-stack.md` § 9. Those 89 now sit in
`out/oa_review_queue.csv` and are unfetchable. The re-query of the 235 unresolved papers returned
no new records, so the readable corpus is **468 papers**, which replaces the roadmap's earlier
"383". **Next: 2.2 table and supplementary inventory.**

Feature **2.0 shipped 2026-09-08**
(`sdd/specs/002-strain-resolution-safety/`): `wild_type` is now earned from an explicit marker or
a recorded review, an unmatched designation resolves to the new fifth role `unreviewed` and lands
in `out/strain_review_queue.csv`, and audit check 2.5 fails the build on any unbacked `wild_type`.
The 24 keyed Phase 1 designations are seeded as reviewed, so the queue is empty and not one of the
2,095 rows changed its `strain_id`, `strain_role` or `call`. **Next: 2.1 corpus routing refresh.**

Phase 1 shipped on 2026-09-08:
`out/pm_curated.xlsx` exists with all five sheets, 2,095 observations across 7 organisms and
25 strains, `coverage_qc` accounting for all 1,078 papers, 92 unit tests, 38 structural
assertions at 0 FAIL, and a gold regression at 100 %. Spec:
`sdd/specs/001-pm-workbook-skeleton/`.

---

## Phase 0 — Foundations ✅ complete
Goal: a stable, identifiable corpus and a trustworthy plate reference.
Exit criterion: every publication has a permanent id and every PM well has a verified compound.

| # | Feature | Size | Serves | Depends on | Spec | Status |
|---|---|---|---|---|---|---|
| 0.1 | Corpus build from the Biolog index (1,078 papers, deduped) | M | all metrics | — | `build_csv.py` | done |
| 0.2 | Stable publication ids `BPM0001`–`BPM1078` + crosswalk | S | JTBD 1, 4 | 0.1 | `assign_pub_ids.py` | done |
| 0.3 | PM1–PM10 plate map, 960 wells, triple-verified | M | JTBD 2 | — | `../PM data/` | done |
| 0.4 | Extraction pilot: 6 specs → 2,099 observations, 5 guards | L | metric "gold agreement" | 0.3 | `../pm_mining/` | done |

---

## Phase 1 — Walking skeleton ✅ complete (2026-09-08)
Goal: **the deliverable exists and is honest**, even though it is thin — a 5-sheet workbook built
from the pilot's 7 organisms, with all 1,078 papers accounted for in the coverage sheet.
Exit criterion: `out/pm_curated.xlsx` opens in Excel with all five sheets populated,
`coverage_qc` has exactly 1,078 rows, **no observation has a blank `strain_id`**, `pytest` and
`audit.py` both exit 0, and the gold regression reports ≥ 95 % call agreement with the pilot.
The `#` column is a stable feature id; the table is listed in build order.

| # | Feature | Size | Serves | Depends on | Spec | Status |
|---|---|---|---|---|---|---|
| 1.1 | **Plate-setup reference sheet** — adopt the 960-well map; reconcile it against `pm_mining`'s PM1–PM8 reference; add the control-well column | M | JTBD 2 | 0.3 | `001…` TG-01 | done |
| 1.2 | **Call vocabulary** — define `growth`/`no_growth`/`no_color_change`/`weak`, `raw_verdict`, and the required `readout_class` spec key that derives the negative value (ADR-002, ADR-010) | S | JTBD 1, 3 | — | `001…` TG-02 | done |
| 1.3 | **Observation schema v2** — add `pub_id`, `raw_verdict`, `readout_class`, `strain_role`, `metadata`, `plate_id`; keep every existing column | M | JTBD 1, 4 | 1.2 | `001…` TG-03 | done |
| 1.7 | **Strain identity & role** — normalise `strain_verbatim` → `strain_id`; assign `strain_role`; resolve the 33 blank-strain rows to `<species> (strain unspecified)`. Load-bearing now that strain is the matrix key (ADR-009) | M | JTBD 1, 3; metric "0 blank strains" | 1.3 | `001…` TG-04 | done |
| 1.4 | **Coverage & QC sheet** — one row per `pub_id` with a machine-readable outcome reason; must total 1,078 | M | metric "1078/1078" | 1.3 | `001…` TG-05 | done |
| 1.5 | **Workbook builder** — the 5-sheet `.xlsx` from the CSVs, ≤ 60 s, readable without colour; `matrix` is strain-keyed with a labelled species view | M | JTBD 1, 2, secondary persona | 1.1, 1.3, 1.4, 1.7 | `001…` TG-06 | done |
| 1.6 | **Audit + gold regression harness** — assertion audit, guard unit tests, pilot call diff, `readout_class`↔negative-value agreement | M | metrics "0 silent negatives", "gold agreement" | 1.3, 1.7 | `001…` TG-07 | done |

---

## Phase 2 — Scale to the open-access corpus
Goal: go from 7 organisms to the full open-access yield without loosening a single guard.

Exit criteria — all of:
- ≥ 50 distinct organisms, ≥ 150 distinct strains, ≥ 15,000 observations;
- every one of the **468 `oa_fulltext` papers** extracted **or** reason-coded, `coverage_qc`
  still totalling 1,078. That denominator is measured by `out/corpus_routing.csv`, not assumed:
  the earlier "383" matched no column in the data (ADR-015 records the five candidates). The
  89 `oa_review_needed` papers are **excluded** until a human judges each one, and the 235
  with no Europe PMC record — 134 unmatched, 101 with no identifier at all — are reason-coded,
  never counted as reachable;
- gold regression still ≥ 95 % against the Phase 1 baseline;
- **`out/strain_review_queue.csv` empty and reviewed** — no `wild_type` assigned by default (CF-001)
  — *mechanism shipped in 2.0; must be re-confirmed after 2.4/2.5 add new designations*;
- **every extracted table's `readout_class` carries a Methods quote**, reviewed by a human.

Per ADR-013 each feature below gets its own spec directory. Spec 001 came out at twice the R17
word bar precisely because it bundled seven features; that mistake is not repeated here.

| # | Feature | Size | Serves | Depends on | Spec | Status |
|---|---|---|---|---|---|---|
| 2.0 | **Strain resolution safety** — a designation matching no explicit rule goes to `out/strain_review_queue.csv`; `wild_type` only where no marker matched *and* the string was reviewed. **Blocks everything else in this phase** (CF-001, ADR-012) | S | metric "no silent default"; JTBD 3 | 1.7 | `sdd/specs/002-strain-resolution-safety` ✅ | **done** |
| 2.1 | Corpus routing refresh — `out/corpus_routing.csv` keyed on `pub_id`; route derived from **open-access status**, not from Europe PMC merely holding the text; the 89 held-but-not-OA papers queued for review; the 235 unmatched re-queried | S | metric "1078/1078" | 1.4 | `sdd/specs/003-corpus-routing-refresh` ✅ | **done** |
| 2.2 | Table & supplementary inventory at corpus scale — score every candidate table across the **468** `oa_fulltext` papers | M | organism count | 2.1 | `004-…` | **next** |
| 2.3 | **Model-written extraction specs + human review queue** — the highest-risk item in the whole roadmap. A spec is reviewable JSON precisely so a model's judgement can be diffed against a human's. Must emit `readout_class` **with its Methods quote**; that one field is the primary review surface | L | organism count, observation count | 2.2, 2.0, 1.6 | `005-…` | planned |
| 2.4 | Extraction run at scale + per-paper failure triage into `reason_code`s | L | observation count | 2.3 | `006-…` | planned |
| 2.5 | Organism normalisation at scale — `organism_verbatim` → name + NCBI taxid; re-apply the Phase 1 strain rules to a few hundred new verbatim strings | M | JTBD 1, 3; metric "≥ 150 strains" | 2.4, 2.0 | `007-…` | planned |

---

## Phase 3 — Trust and release
Goal: the workbook is defensible to someone who did not build it.
Exit criterion: conflicts are visible and counted, an independent source agrees at a stated rate,
and a versioned workbook ships with a README stating its honest limits.

| # | Feature | Size | Serves | Depends on | Spec | Status |
|---|---|---|---|---|---|---|
| 3.1 | Conflict resolution — majority call + `conflict` flag + `n_papers`; species and strain views | M | JTBD 3 | 2.5 | — | planned |
| 3.2 | BacDive cross-validation — agreement rate per organism, disagreements listed not hidden | M | trust | 3.1 | — | planned |
| 3.3 | Release: versioned workbook + README with the coverage ceiling stated plainly | S | both personas | 3.1, 3.2 | — | planned |

---

## Sequencing notes
- **Vocabulary before schema before workbook.** Renaming a call value after observations exist
  means rewriting every row; ADR-002 lands first (1.2 → 1.3 → 1.5).
- **The coverage sheet is built before the extraction scales.** It is what keeps the honest-coverage
  principle enforceable: at any moment the sheet must total 1,078, so new extraction can only move
  papers between reason codes, never quietly drop them.
- **The gold regression (1.6) precedes model-written specs (2.3)** — without a baseline there is no
  way to tell whether an automated spec writer made things worse. The baseline now exists:
  `data/gold_calls.csv`, 2,095 rows.
- **Strain safety (2.0) blocks the rest of Phase 2.** `strain_role` currently defaults to
  `wild_type` for any unmatched designation. Fixing that after a few hundred strains have landed
  means re-reviewing all of them; fixing it first costs a day. This is the same "absent is not
  negative" principle applied to strain identity: *unrecognised* is not *wild type*.
- **The first OD-based paper is a review event, not a routine row.** Every table in scope so far
  reads respiration, so `no_growth` has zero rows. The first `readout_class = growth` table
  changes that, and 2.3's acceptance must require a human to confirm it before the rows ship.
- **Strain identity (1.7) moved into Phase 1** by ADR-009. It was scheduled late on the reasoning
  that normalising 7 organisms teaches nothing — but once strain is the matrix key, a blank or
  unnormalised `strain_id` is a broken key, not a cosmetic gap. The *rules* are written against the
  pilot's 25 strains in Phase 1; *applying* them to a few hundred verbatim strings stays in 2.5.
- **`readout_class` (1.2) must exist before any migration or re-extraction runs.** It is what turns
  1,023 per-row judgements into 5 per-table ones (ADR-010), and Phase 2 inherits the same rule.
- Phase 1 touches no network. It is entirely a re-shaping of data already on disk.

## Milestones
| Date | Milestone | Hard? |
|---|---|---|
| — | Phase 1 exit: an openable, honest workbook | no — no external deadline exists |
| — | Phase 2 exit: ≥ 50 organisms | no |

No external dates. `[ASSUMED: no grant or demo deadline constrains this tree; say so and this
roadmap gets re-sequenced around it.]`

## Not now (deferred)
| Feature | Why deferred | Revive when |
|---|---|---|
| PDF table extraction (670 papers with a `pdf_url`) | Needs `pdfplumber`/`camelot`, neither installed; noisier failure mode needs its own QC tier | Phase 2 exits and the OA yield is measured — decide with a real number in hand |
| Figure / colour-heatmap reading | Lowest precision; `pm_mining` already routes low-density tables to a figure track rather than guessing | A confidence tier and a human review loop exist |
| Chemical identifiers (SMILES / InChIKey / PubChem CID) | Owned by the root project's spec 025; `rdkit` not installed | The root project needs the join |
| Non-PM plate families (Gen III, EcoPlate, FF, MT2, PM-M) | Share substrate names with PM1/PM2 and would corrupt the well key | Never, unless given their own separate plate reference |
| Re-analysing published kinetics | A mission non-goal, not a scheduling choice | Never under this constitution |
| A queryable database or web UI | Mission non-goal; the deliverable is a file | Never under this constitution |

## Open product questions
| Question | Blocks | Owner |
|---|---|---|
| Is any manual PDF supply worth it for high-value non-OA papers? | deferred PDF track | curator |
| PM2A E09 — `Glycolic Acid` (Rev. E) or γ-Hydroxybutyric Acid (older maps)? | 1.1 | curator |
| Should `weak` collapse into `growth` for the wide matrix, or stay a fourth value? (assumed: stays) | 3.1 | curator |
| Should `strain_role = mutant` rows be excluded from the default matrix view, or shown with a flag? (assumed: shown, flagged, filterable — 108 rows today) | 3.1 | curator |
| Is the `differential` treatment right — value and provenance kept, no `call`, out of the matrix (234 rows)? | nothing structurally; revisit before 2.4 multiplies it | curator |

Resolved: the `readout_class` of both author-stated `binary` tables (PMC6510287 table 3,
PMC3783153 table 3) — both `respiration`, quoted in `data/readout_classes.json` during TG-02.

## Changelog
- 2026-09-08 — feature 2.1 done (spec 003, ADR-015). Routing moved into this tree keyed on
  `pub_id` and derived from open-access status; 89 papers reclassified as `oa_review_needed` and
  excluded from every fetchable route; the 235 unmatched re-queried with 0 new records; Phase 2's
  exit denominator corrected from 383 to the measured 468. 2.2 becomes next.
- 2026-09-08 — feature 2.0 done (spec 002, ADR-014). CF-001 closed: `unreviewed` added as a fifth
  `strain_role`, `data/strain_review.csv` seeded with 24 reviewed designations, audit check 2.5 and
  warnings W5–W7 added. No observation changed. 2.1 becomes next.
- 2026-09-08 — created. Phase 0 recorded as already complete; scope set to PM1–PM10 and
  open-access-first extraction per user decision.
- 2026-09-08 — Phase 1 complete: all seven task groups green, deliverable shipped. Current
  phase advanced to Phase 2.
- 2026-09-08 — Phase 2 re-planned after the Phase 1 exit audit: new blocking feature 2.0
  (strain resolution safety, CF-001/ADR-012), one spec per feature (ADR-013), exit criteria
  expanded from three to five, and the first-OD-paper review gate added to 2.3.
- 2026-09-08 — amended per ADR-011: Phase 1 features 1.1–1.7 become task groups TG-01…TG-07 of
  the single spec `sdd/specs/001-pm-workbook-skeleton/`.
- 2026-09-08 — amended per ADR-009 (strain is the matrix grain; new feature 1.7 pulled into
  Phase 1) and ADR-010 (`readout_class` added to feature 1.2). Two open questions resolved, three
  added.
