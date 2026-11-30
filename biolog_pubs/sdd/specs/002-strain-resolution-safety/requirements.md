# Requirements — 002-strain-resolution-safety

> Status: approved · Approved by: curator (2026-09-08) · Last updated: 2026-09-08
> The **what & why**. Behaviour and constraints only — no implementation choices (R11).
> Closes CF-001 (`001-pm-workbook-skeleton/requirements.md § 16`); implements ADR-012.
> Shaping rationale lives in **ADR-014**, not here.

## 1. Summary
`pmcurate.strains.classify_role` returns `wild_type` for any designation matching no mutant or
variant-state marker — a default, not a determination. Re-probed today, 7/7 of ADR-012's
designations still return `wild_type`, including `KT2440 pcaK-` and `SC5314 cnaA/cnaA`. This
feature makes `wild_type` earned: the paper's own wording says so, or a human reviewed the string
and recorded it. Everything else becomes a new fifth role, `unreviewed`, and lands in a review
queue. It ships before extraction scales, because at Phase 2's few hundred strains the default
labels knockouts as native capability.

## 2. Mission & roadmap link
- Serves the mission metric **"strain designations resolved without a silent default" = 100 %**
  (⧗ not met) and principle P1 applied to identity: *unrecognised is not wild type*.
- Roadmap **Phase 2, feature 2.0**. Blocks 2.1–2.5.

## 3. User stories

### US-001 — a knockout is never read as a species capability
As a `curator` I want every `wild_type` row backed by evidence so that a label set drawn from the
workbook cannot present a mutant's phenotype as the wild type's.
Acceptance: FR-001, FR-002, FR-017.

### US-002 — the review work is a finite, named list
As a `curator` I want unreviewed designations in one file with their papers so that review is a
bounded task, not a re-read of the corpus.
Acceptance: FR-014, FR-015.

### US-003 — review survives a re-run
As a `maintainer` I want a recorded review to be permanent so that a re-run never re-asks an
answered question.
Acceptance: FR-007, FR-008.

## 4. Functional requirements

**Resolution**
- FR-001 — THE strain resolver SHALL assign `wild_type` only where the designation carries an
  explicit wild-type marker or a registry entry names that role.
- FR-002 — IF a designation matches no rule and has no registry entry THEN THE strain resolver
  SHALL assign `unreviewed`.
- FR-003 — IF a designation carries an explicit wild-type marker (`WT`, `wild type`, `wildtype`,
  `parent`, `parental`, `reference`) THEN THE strain resolver SHALL assign `wild_type`.
- FR-004 — IF a designation carries a trailing gene-minus token (`pcaK-`), the word `minus` after
  a gene token, a homozygous `gene/gene` pair, or `SNP` / `point mutation` THEN THE strain
  resolver SHALL assign `mutant`.
- FR-005 — THE observation schema SHALL accept `unreviewed` as a fifth `strain_role` value.
- FR-006 — THE strain resolver SHALL preserve the `strain_id` produced today for every designation
  whose role is unchanged.

**Registry**
- FR-007 — THE strain resolver SHALL read reviewed determinations from `data/strain_review.csv`
  keyed on `(organism_name, whitespace-squashed strain_verbatim)`.
- FR-008 — WHERE a registry entry exists THE strain resolver SHALL use its `strain_role` in
  preference to any rule outcome.
- FR-009 — THE registry SHALL ship seeded with the 24 keyed Phase 1 designations, each carrying
  reviewer, review date and a one-line reason. (The 25th distinct row carries no designation at
  all — the *M. bovis* blank — and is rule-determined `unspecified`, so it is unkeyable and needs
  no review; amended from "25" during TG-03 on measuring the file.)
- FR-010 — IF a registry row omits `reviewed_by`, `reviewed_on` or `reason` THEN THE strain
  resolver SHALL abort the run naming that row.
- FR-011 — IF a registry row names a `strain_role` outside the vocabulary THEN THE strain resolver
  SHALL abort the run naming that row.
- FR-012 — IF two registry rows share a key THEN THE strain resolver SHALL abort the run naming
  the duplicated key.
- FR-013 — IF `data/strain_review.csv` is absent THEN THE strain resolver SHALL abort the run.

**Queue**
- FR-014 — WHEN the migration runs THE migration script SHALL write `out/strain_review_queue.csv`
  with one row per distinct `(organism_name, strain_verbatim)` resolved as `unreviewed`.
- FR-015 — THE queue row SHALL carry `organism_name`, `strain_verbatim`, `proposed_strain_id`,
  `n_rows` and pipe-joined sorted `pub_ids`.
- FR-016 — WHEN no designation is unreviewed THE migration script SHALL write a header-only queue
  file rather than deleting or skipping it.

**Standing checks**
- FR-017 — IF any observation carries `wild_type` without an explicit marker or a registry entry
  THEN THE audit SHALL report FAIL and exit non-zero.
- FR-018 — WHILE the queue is non-empty THE audit SHALL report WARN naming the count of distinct
  unreviewed designations.
- FR-019 — IF a registry entry matches no designation in the corpus THEN THE audit SHALL report
  WARN naming that stale entry.
- FR-020 — IF a designation matches a registry key only case-insensitively THEN THE audit SHALL
  report WARN naming both strings.
- FR-021 — THE migration script SHALL print row counts broken down by `strain_role`, including
  `unreviewed`.

## 5. Non-functional requirements
- NFR-001 — Two consecutive runs over unchanged inputs SHALL produce a byte-identical
  `out/strain_review_queue.csv`; measured by SHA-256 across two runs.
- NFR-002 — `python3 audit.py` SHALL complete in ≤ 20 s with the added checks; measured by `time`.
- NFR-003 — Every new guard (FR-010…FR-013, FR-017) SHALL have a test that fails when the guard is
  removed; measured by deleting the guard and observing a red test.

## 6. Constraints
- CON-001 — No new dependency; stdlib `csv` only.
- CON-002 — Every CSV read and written `utf-8-sig`.
- CON-003 — Corrections land in `data/strain_review.csv`; nothing under `out/` is hand-edited.
- CON-004 — The 33 blank-strain rows SHALL still resolve to `<species> (strain unspecified)` and
  blank `strain_id` count SHALL stay 0 (spec 001 FR-010, audit 5.4).
- CON-005 — No `call` value SHALL change; the gold regression stays at 100 %.
- CON-006 — Widening the `strain_role` vocabulary requires ADR-014, with `mission.md` § 6 and § 10
  updated to match (R11).
- CON-007 — No network access in this feature.

## 7. Interfaces & data

`data/strain_review.csv` — hand-maintained, the review record. `strain_id` may be empty, meaning
"use the normaliser's value"; `reviewed_on` is `YYYY-MM-DD`:
```
organism_name,strain_verbatim,strain_id,strain_role,reviewed_by,reviewed_on,reason
Listeria monocytogenes,EGDe,EGDe,wild_type,curator,2026-09-08,"Phase 1 hand-verified; reference genome strain, no marker in the designation"
```

`out/strain_review_queue.csv` — generated, sorted by `organism_name` then `strain_verbatim`:
```
organism_name,strain_verbatim,proposed_strain_id,n_rows,pub_ids
```

`pmcurate/strains.py`:
```python
UNREVIEWED = "unreviewed"                             # STRAIN_ROLES gains a fifth member
load_review_registry(path) -> dict[(str, str), dict]  # aborts per FR-010…FR-013
resolve(strain_verbatim, organism_name, registry) -> (strain_id, strain_role)
```

## 8. States & flows
1. The migration loads the registry, aborting on any malformed row.
2. Per source row: blank designation → `unspecified`; registry hit → its role; variant-state
   marker → `variant_state`; mutant marker → `mutant`; wild-type marker → `wild_type`; else
   `unreviewed`.
3. Observations are written; unreviewed designations are aggregated into the queue.
4. The audit re-derives each `wild_type` row's backing and fails if any is unbacked.
5. The curator moves a queue row into the registry with a reason, and re-runs.

## 9. Edge cases & failure modes
- Registry missing, incomplete, duplicate-keyed or out-of-vocabulary → abort (FR-010…FR-013).
- Stale registry entry, or a case-only key near-miss such as `EGDe` / `egde` → WARN (FR-019,
  FR-020). Keys are case-sensitive because strain names are.
- Registry disagreeing with a rule → the human wins (FR-008); the audit counts overrides so a
  misfiring rule stays visible.
- Nothing unreviewed → header-only file (FR-016), so no check reads a stale queue.
- Blank `organism_name` cannot occur; the schema validator already rejects it.

## 10. Reuse
- `pmcurate/strains.py` — the ordered rule list; extend, do not rewrite.
- `scripts/20_migrate_observations.py:89` — the sole call site of `strains.resolve`.
- `pmcurate/schema.py` — `strain_role` validation; `audit.py` 2.4 / 5.4 — the `check()` FAIL/WARN
  helper and exit convention.
- `data/readout_classes.json` (declared-or-abort, ADR-010) and `data/pm_errata_biolog_pubs.csv`
  (versioned correction carrying a reason) — the two precedents this registry follows.
- `tests/test_strains.py` — `test_FR_011_wild_type_default` asserts the defect and must be replaced.
- `scripts/91_gold_regression.py` — proves CON-005.

## 11. Out of scope
- No sixth workbook sheet: the queue is a CSV, and ADR-005 fixes the workbook at five sheets.
- No organism-name or NCBI taxid normalisation — roadmap 2.5.
- No automated strain lookup against any external source (BacDive, StrainInfo, NCBI); review is
  human and CON-007 forbids the network here.
- No re-extraction; no change to the call vocabulary or `readout_class`.
- No retro-review of the 25 Phase 1 designations — seeded as reviewed (FR-009).
- No review UI (mission § 9).

## 12. Decisions
Four shaping decisions were taken by the curator in the Phase B interview and are recorded with
their rejected alternatives in **ADR-014**: `unreviewed` as a fifth role; registry beats rules;
all 25 Phase 1 designations seeded as reviewed; the queue WARNs while an unbacked `wild_type`
FAILs.

## 13. Assumptions
- [ASSUMED: rules for the mechanically unambiguous notations (FR-004) belong here alongside the
  queue. ADR-012 rejected more-regex as the *primary* fix, not as an accompaniment. `strain 168
  trpC2` and `MG1655 evolved clone 7` deliberately stay unreviewed — a bare allele name and an
  evolution experiment are judgement calls.]
- [ASSUMED: an explicit `WT` / `parental` / `reference` marker (FR-003) is the authors asserting
  wild type, so it needs no separate review; it covers 4 of today's 9 `wild_type` designations.]
- [ASSUMED: `reviewed_by` is the literal string `curator`, matching the constitution's approver.]

## 14. Open questions
| Question | Owner | Needed by |
|---|---|---|
| Should `unreviewed` rows be excluded from the species lossy matrix view, where an unknown role is likelier to mislead? | curator | 3.1 |
| At 2.5's scale, is one registry file still the right shape, or does it want splitting per organism? | curator | 2.5 |

## 15. Changelog
- 2026-09-08 — created. Closes CF-001.
- 2026-09-08 — FR-009 amended during TG-03: 24 keyed designations, not 25.
- 2026-09-08 — approved by the curator, who also authorised proceeding through plan and
  validation to implementation in one session (the documents are still written; the waits are
  waived, as in ADR-011's precedent).
