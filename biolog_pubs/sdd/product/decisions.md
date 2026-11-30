# Decision log (ADR) — append only

Newest last. Never edit or delete an entry; supersede it with a new one that says so.
Scope: `biolog_pubs/` only. This log — not git — is the durable record of every semantic change
in this tree, because the folder is not a git repository.

---

## ADR-001 — A separate, self-contained SDD tree for `biolog_pubs/`
- **Date:** 2026-09-08
- **Status:** accepted
- **Context:** A constitution already exists at the GNN root for the `substrate-gnn` project, and
  its non-goals state plainly that literature mining is *not* a user-facing deliverable there:
  "`pm_mining/` and `PM data/` are upstream label providers under this constitution, not
  user-facing deliverables." This curation effort has a different deliverable (a workbook, not a
  model), a different primary user, and different success metrics.
- **Decision:** Create `biolog_pubs/sdd/` as an independent constitution + spec tree. Do not amend
  the root constitution. Cross-reference it where the two touch.
- **Alternatives considered:**
  - *Add specs 029+ under the root `sdd/`* — rejected: would put a non-goal of that mission inside
    its own roadmap, and its success metrics (model AUC, calibration) cannot score this work.
  - *No SDD, just scripts* — rejected: the semantic decisions here (what a call means, what counts
    as evidence) are exactly the kind that rot silently without a written source of truth.
- **Consequences:** Two constitutions coexist in one folder tree; the `sdd-status.sh` script
  resolves to whichever `sdd/` is nearest the working directory, so it must be run from
  `biolog_pubs/`. Makes this work independently reviewable; costs one cross-reference to maintain.
- **Affects:** `sdd/product/mission.md`, `sdd/product/roadmap.md`, `../sdd/product/mission.md` (referenced, unchanged)

## ADR-002 — Four-value call vocabulary, with `no_color_change` distinct from `no_growth`
- **Date:** 2026-09-08
- **Status:** accepted
- **Context:** A PM well reports tetrazolium dye reduction (respiration), not optical density.
  Papers variously report "no growth" (often OD-based), "no colour change" (dye-based), and
  borderline results. The extraction pilot flattened all of this to
  `positive` / `negative` / `weak` `[DERIVED: ../pm_mining/out/observations_pilot.csv]`, which
  discards the distinction the curator explicitly wants surfaced.
- **Decision:** The harmonised `call` column takes exactly one of `growth`, `no_growth`,
  `no_color_change`, `weak`. An **absent row means not tested** and is never materialised as a
  value. A companion `raw_verdict` column preserves the author's own wording verbatim, so the
  mapping stays re-decidable. `metric` and `call_basis` continue to record what was actually
  measured and on whose authority.
- **Alternatives considered:**
  - *Collapse `no_color_change` into `no_growth`* — rejected by the curator: it is the assay's own
    readout and deserves to be visible.
  - *Two parallel columns (`call_respiration`, `call_growth`)* — rejected: biologically cleaner,
    but most papers report only one readout, so one column would be mostly empty and pivots on it
    would mislead.
  - *Keep `not_tested` as a value* — rejected: a materialised `not_tested` invites someone to
    complete the grid, which is how absent silently becomes negative.
- **Consequences:** The 2,099 pilot observations must be migrated (`positive`→`growth`,
  `negative`→`no_growth` unless the evidence quote shows a colour statement, `weak`→`weak`), and
  the gold regression baseline is stated in the new vocabulary. Locks in that any future readout
  type is expressed through `metric`, not through a new `call` value.
- **Affects:** `sdd/specs/002-call-vocabulary`, `sdd/specs/003-observation-schema-v2`, `../pm_mining/pmlib/schema.py`

## ADR-003 — PM1–PM10 in scope; `../PM data/pm_plate_maps.csv` is the canonical plate reference
- **Date:** 2026-09-08
- **Status:** accepted
- **Context:** Two plate references exist: `pm_mining/data/pm_plate_reference_PM1-PM8.csv`
  (768 wells, carries `kegg_compound` and `moa_class`) and `PM data/pm_plate_maps.csv` (960 wells,
  PM1–PM10, verified by two independent PDF engines, a visual read of 384 wells, and 71 structural
  assertions, with the PM9/PM10 `base_condition` / `conc_pct` / `conc_mM` / `ph` decomposition).
- **Decision:** PM1–PM10 (960 wells) is in scope. `PM data/pm_plate_maps.csv` is canonical for the
  `plate_setup` sheet and for the `(plate_id, well)` key. The PM1–PM8 reference is retained only
  as a source of `kegg_id` / `cas` / `nutrient_category` annotations, joined on `(plate_id, well)`.
- **Alternatives considered:**
  - *PM1–PM8 only* — rejected: excludes the osmolyte and pH plates whose `base_condition` structure
    is precisely the "how the plate was set up" information requested.
  - *Carbon only (PM1 + PM2A)* — rejected: narrower than the mission's "all organisms" intent.
  - *Merge both references into a new file* — rejected for now: a merge would need its own
    verification pass; a join on the key costs nothing and keeps each file's provenance intact.
- **Consequences:** Plate ids follow the `PM1, PM2A, PM3B, PM4A, PM5…PM10` convention, not `PM01`.
  The two references must be reconciled where names disagree (spec 001), and the flagged PM2A E09
  and PM10 C07 oddities become open questions rather than silent choices.
- **Affects:** `sdd/specs/001-plate-setup-reference`, `sdd/product/mission.md §10`

## ADR-004 — Open-access-first extraction; every other paper is reason-coded, never guessed
- **Date:** 2026-09-08
- **Status:** accepted
- **Context:** Of 1,078 papers, 383 carry a PMC id (machine-readable full text) and 670 a
  `pdf_url`. Extracting from PDFs or figures would raise coverage but needs uninstalled
  dependencies and has a materially noisier failure mode.
- **Decision:** Phase 1–2 mine only open-access full text and supplementary files. Each of the
  remaining papers gets a row in the `coverage_qc` sheet with a machine-readable reason code. The
  sheet must always total the corpus row count.
- **Alternatives considered:**
  - *Add PDF table extraction now* — deferred to after Phase 2, when the OA yield is a known number.
  - *Add figure/heatmap reading* — deferred; needs a confidence tier and a review loop first.
- **Consequences:** A published coverage ceiling of roughly a third of the corpus, stated plainly
  in the release README. In exchange, no observation exists that cannot be traced to a quotable
  piece of text.
- **Affects:** `sdd/specs/004-coverage-qc`, `sdd/product/roadmap.md § Not now`

## ADR-005 — Five-sheet workbook; the long sheet is the grain and everything else is a view
- **Date:** 2026-09-08
- **Status:** accepted
- **Context:** The curator needs pivots and traceability; the secondary persona needs to open one
  file and filter it. A single flat sheet cannot express *not tested* versus *conflicting*, and a
  sheet-per-organism breaks cross-organism filtering.
- **Decision:** `out/pm_curated.xlsx` carries exactly: `observations` (the grain — one row per
  paper × organism × strain × plate × well, with the metadata and provenance columns), `matrix`
  (organism × compound wide view), `plate_setup` (the 960-well map), `publications`
  (`pub_id` → citation), `coverage_qc` (per-paper outcome and conflicts). Every sheet is also
  written as a CSV in `out/`; the workbook is a packaging step, never the store.
- **Alternatives considered:** one flat denormalised sheet (rejected: redundant, cannot express
  absence); one sheet per organism (rejected: breaks pivots, 100+ tabs expected).
- **Consequences:** The wide `matrix` sheet is regenerable at species or strain level without
  re-extracting anything — the property that makes the grain worth keeping.
- **Affects:** `sdd/specs/005-workbook-builder`

## ADR-006 — `BPM####` publication ids, keyed on `biolog_record_id`
- **Date:** 2026-09-08
- **Status:** accepted
- **Context:** Every downstream row must cite a paper, and the corpus has 103 papers with no DOI,
  so DOI cannot be the key. `biolog_record_id` is present and unique on all 1,078 rows.
- **Decision:** Assign `BPM0001`–`BPM1078` in ascending publication order (year, then full date
  where real, then normalised title) and key the assignment on `biolog_record_id`. Publish the
  mapping in `pub_ids.csv` and stamp `pub_id` as the leading column of both corpus CSVs.
  Generated by `assign_pub_ids.py`, which is re-runnable without reshuffling existing ids.
- **Alternatives considered:**
  - *Use `biolog_record_id` directly* — rejected: 7-digit vendor ids are unreadable in a citation
    column and carry no ordering.
  - *Key on DOI* — rejected: 103 papers have none.
  - *Sort by `publication_date` alone* — rejected and corrected during implementation: 49 records
    carry a `0000-00-00` sentinel that sorted them ahead of 2001, and some `year`/`date` pairs
    disagree. Sorting on `year` first, then a validated date, yields zero ordering violations.
- **Consequences:** Ids are stable across corpus refreshes as long as `biolog_record_id` is stable;
  new papers append at the end. If the vendor ever reissues those ids, `pub_ids.csv` is the record
  needed to detect it.
- **Affects:** `pub_ids.csv`, `assign_pub_ids.py`, both corpus CSVs

## ADR-007 — No database; CSV plus a generated `.xlsx`, `pandas`/`openpyxl` permitted
- **Date:** 2026-09-08
- **Status:** accepted
- **Context:** The existing `pm_mining` pipeline is pure-stdlib CSV; `PM data/` uses `pandas` for
  its loader. The deliverable is a spreadsheet, which needs an Excel writer.
- **Decision:** No database. CSV files keyed on `(plate_id, well)` are the store; `openpyxl` writes
  the workbook; `pandas` is permitted for reshaping and the wide matrix, but pipeline and
  extraction code stays stdlib-`csv`. `xlsxwriter`, `pdfplumber`, `camelot`, `tabula` and `rdkit`
  require a new ADR before use.
- **Alternatives considered:** SQLite (rejected: adds a build step and a second source of truth for
  a dataset that fits comfortably in CSV); pure-stdlib xlsx writing (rejected: `openpyxl` is
  already installed).
- **Consequences:** Cheap and inspectable; means the "no round-tripping these CSVs through Excel"
  rule from `../PM data/README.md` applies to this tree too and must be stated in the release README.
- **Affects:** `sdd/product/tech-stack.md §3, §6`

## ADR-008 — Reuse `../pm_mining/cache/` in place rather than duplicating it
- **Date:** 2026-09-08
- **Status:** accepted
- **Context:** 3.1 GB of fetched full text and supplementary archives already exist, with
  cache semantics where an empty cached file is a *recorded miss* rather than a failure.
- **Decision:** Point this tree's source layer at the existing cache directory. Do not copy it, and
  do not change its miss semantics.
- **Alternatives considered:** copy into `biolog_pubs/cache/` (rejected: 3.1 GB duplicated into a
  Google Drive folder, and two caches drift); re-fetch (rejected: pointless external load).
- **Consequences:** This tree is not self-contained on disk — it depends on a sibling directory.
  Recorded here so a future move does not silently trigger a full re-fetch.
- **Affects:** `sdd/product/tech-stack.md §5`

## ADR-009 — Strain is the grain of the matrix; species-level is a labelled lossy view
- **Date:** 2026-09-08
- **Status:** accepted — supersedes the species-level assumption in `mission.md` as first drafted
- **Context:** The curator asked for strain-level output on the grounds that strains can differ.
  The pilot quantifies exactly how much, and the numbers are not marginal
  `[DERIVED: ../pm_mining/out/matrix_long_strain.csv vs matrix_long_species.csv]`:

  | View | Rows | `conflicted` |
  |---|---|---|
  | strain-level | 2,066 | 0 (0.0 %) |
  | species-level | 905 | 305 (33.7 %) |

  Collapsing to species discards 56 % of the rows and converts a third of what survives into
  `conflicted`. The conflicts are not measurement noise — they are the biology:
  *Candida albicans* WO-1 **white** and **opaque** disagree on **285 of 759 wells**, which is the
  published phenotypic switch itself; every *Ralstonia solanacearum* strain appears as a WT/`phcA`
  mutant pair that disagrees by experimental design.
- **Decision:** `(organism_name, strain_id, plate_id, well)` is the matrix key. Strain-level is the
  default and primary view. A species-level view is still emitted but is labelled lossy and carries
  the `conflict` flag and `n_strains`. An unresolved strain becomes
  `<species> (strain unspecified)` — its own row, never blank and never merged into a named strain.
- **Alternatives considered:**
  - *Species-level default* — rejected on the numbers above; it manufactures conflict from real
    strain variation and would teach a downstream model that a third of the corpus is contradictory.
  - *Strain-level only, no species view* — rejected: some questions genuinely are species-level, and
    the view is free to emit once the grain is right.
  - *Treat white/opaque as one strain* — rejected: they are distinct, stably heritable states and
    the source paper reports them separately.
- **Consequences:** Strain normalisation stops being cosmetic and becomes load-bearing — it moves
  from Phase 2 to Phase 1 (see the roadmap change). 33 pilot rows currently carry a blank
  `strain_id` and must be resolved before Phase 1 can exit. A new `strain_role` column
  (`wild_type` / `mutant` / `variant_state` / `unspecified`) is required so that knockout
  phenotypes are filterable and are never read as a species' native capability — without it, the
  216 `phcA`-mutant rows would silently pollute any training set drawn from this workbook.
- **Affects:** `sdd/product/mission.md §4 §6 §10 Assumptions`, `sdd/product/roadmap.md`,
  `sdd/specs/003-observation-schema-v2`, future `sdd/specs/…-conflict-resolution`

## ADR-010 — Migrate the call vocabulary by `readout_class`, decided once per table, not per row
- **Date:** 2026-09-08
- **Status:** accepted — refines ADR-002's migration step
- **Context:** ADR-002 requires splitting the pilot's 1,023 `negative` rows into `no_growth` versus
  `no_color_change`. Stated as a per-row problem this is 1,023 evidence-quote reads. It is not a
  per-row problem: what a table measured is a property of *the table*, and the pilot's 1,023
  negatives fall into just **five** (paper, table, metric) groups
  `[DERIVED: ../pm_mining/out/observations_pilot.csv]`:

  | n | table | `metric` | readout | negative maps to |
  |---|---|---|---|---|
  | 747 | PMC5120136 `mbo006163081st1.xlsx` | `ductape_activity_index` | tetrazolium colour kinetics | `no_color_change` |
  | 120 | PMC6510287 `table_3` | `binary` | author-stated — read the Methods once | *per-paper* |
  | 69 | PMC10470067 `table_4` | `fast_growth_binary` | genotype contrast, **not** a growth call | *no call* |
  | 62 | PMC8147183 `table_1` | `growth_rate` | kinetic growth | `no_growth` |
  | 25 | PMC3783153 `table_3` | `binary` | author-stated — read the Methods once | *per-paper* |

- **Decision:** Add a required `readout_class` key to the extraction spec JSON — the semantic seam
  that already exists — taking `respiration` / `growth` / `growth_rate` / `differential`. The
  negative call value is then *derived*: `respiration` → `no_color_change`, `growth` and
  `growth_rate` → `no_growth`. A `differential` table answers "which genotype grew faster", not
  "did it grow", so its rows keep `raw_verdict`, `value_raw` and full provenance but take **no**
  `call` and are excluded from the matrix — the pilot already flags this in `condition_note` for
  the `phcA` rows, and this makes the flag structural. Two decisions remain genuinely manual:
  the `readout_class` of the two `binary` author-stated tables.
- **Alternatives considered:**
  - *Read all 1,023 quotes* — rejected: 1,023 judgements where 5 exist, unrepeatable, and it does
    not scale to Phase 2's hundreds of tables.
  - *Default every negative to `no_growth`* — rejected: it would mislabel 747 rows (73 % of the
    negatives) whose source metric is a colour index.
  - *Infer `readout_class` from the `metric` string alone* — rejected as the sole mechanism: it
    works for the pilot's four metric names but `binary` is ambiguous by construction, so the spec
    must state the readout explicitly and the metric string is only a cross-check.
- **Consequences:** Migration cost drops from 1,023 reads to 2 Methods reads plus 5 spec edits, and
  the same one-decision-per-table rule carries into Phase 2, where the model writing a spec must
  declare `readout_class` and a human reviews that one field. The audit gains an assertion that
  `readout_class` and the emitted negative value agree, so a mismatch cannot ship silently.
- **Affects:** `sdd/specs/002-call-vocabulary`, `sdd/specs/003-observation-schema-v2`,
  `sdd/specs/006-audit-and-gold`, `../pm_mining/pmlib/schema.py`

## ADR-011 — Phase 1 ships as one spec with seven task groups, not seven specs
- **Date:** 2026-09-08
- **Status:** accepted for Phase 1; approach superseded for later phases by ADR-013
- **Context:** The roadmap decomposes Phase 1 into features 1.1–1.7 and names a spec directory for
  each. On approval the curator asked to proceed straight to implementation. Written as seven spec
  triples that is 21 documents, and none of the seven is independently shippable: they share one
  artifact (`out/pm_curated.xlsx`) and one exit criterion, and six of the seven produce nothing a
  user can open on their own. R17 requires a *task group* to be independently shippable; it does
  not require every roadmap line to become its own spec.
- **Decision:** Phase 1 is one feature spec, `sdd/specs/001-pm-workbook-skeleton/`, whose task
  groups TG-01…TG-07 correspond one-to-one with roadmap features 1.1–1.7. The roadmap's Spec column
  is updated to point every Phase 1 row at that one directory. Phases 2 and 3 keep their own specs.
- **Alternatives considered:**
  - *Seven spec triples* — rejected: 21 documents of ceremony for one deliverable, and the
    traceability would be spread so thin that no single document could be reviewed as a whole.
  - *No spec at all, straight to code* — rejected: violates R1, and the call-vocabulary and
    strain-key decisions are exactly the kind that need a written acceptance criterion.
- **Consequences:** One `requirements.md` covers the whole walking skeleton, so it runs to roughly
  the R17 word bar and must stay disciplined. Task-group granularity, not spec granularity, is what
  keeps each working session shippable.
- **Affects:** `sdd/product/roadmap.md § Phase 1`, `sdd/specs/001-pm-workbook-skeleton/`

## ADR-012 — `wild_type` must be earned, not defaulted; unmatched strains go to a review queue
- **Date:** 2026-09-08
- **Status:** accepted
- **Context:** Found at the Phase 1 exit audit. `pmcurate/strains.classify_role` returns
  `wild_type` whenever a designation matches no explicit mutant or variant-state marker — a
  *default*, not a determination. Probed against 13 realistic designations, all of these came
  back `wild_type`: `KT2440 pcaK-`, `BW25113 rpoS-`, `SC5314 cnaA/cnaA`, `EGDe sigB minus`,
  `strain 168 trpC2`, `H37Rv Rv0678 SNP`, `MG1655 evolved clone 7`. Every one is a mutant or an
  evolved variant. This was harmless in Phase 1 because all 25 strains were hand-verified, and
  no Phase 1 check is invalidated by it. It is not harmless at Phase 2's expected few hundred:
  it would label knockouts as native capability, which is the precise failure ADR-009 introduced
  `strain_role` to prevent, and which would silently poison any label set drawn from the workbook.
- **Decision:** `wild_type` may be assigned only where no marker matched **and** the designation
  has been reviewed. Anything else is written to `out/strain_review_queue.csv` with its
  organism, paper and source string. Phase 2 exit requires that queue to be empty *and*
  reviewed. This lands as feature 2.0, before extraction scales — it is the same principle as
  "absent is not negative", applied to identity: **unrecognised is not wild type**.
- **Alternatives considered:**
  - *Add more regex patterns* — rejected as the primary fix: it moves the boundary without
    removing the silent default, and the next unanticipated notation fails the same way.
  - *Default to `unspecified` instead of `wild_type`* — rejected: it would relabel the 436 rows
    already verified as genuinely wild type, losing real information to avoid a future error.
  - *Fix it after Phase 2 extraction* — rejected on cost. Fixing first is about a day; fixing
    after means re-reviewing every strain that landed in between.
- **Consequences:** Phase 2 gains a blocking prerequisite and a new standing metric. The review
  queue is human work that scales with new strains, which is the intended trade — the
  alternative is unreviewable confidence. Recorded as CF-001 in
  `sdd/specs/001-pm-workbook-skeleton/requirements.md § 16`.
- **Affects:** `sdd/product/mission.md §6`, `sdd/product/roadmap.md § Phase 2`,
  `sdd/specs/002-strain-resolution-safety`, `pmcurate/strains.py`

## ADR-013 — one spec per feature in Phase 2 and beyond
- **Date:** 2026-09-08
- **Status:** accepted — supersedes ADR-011's approach for later phases
- **Context:** ADR-011 folded Phase 1's seven features into one spec to avoid 21 documents, and
  predicted the requirements document would "run to roughly the R17 word bar". It came out at
  2,406 words — twice the bar. The consequence was real: 36 requirements in one table, a
  traceability matrix long enough that the four hidden `and SHALL` violations survived approval
  and were only caught by a mechanical audit afterwards.
- **Decision:** Phase 2 and Phase 3 features each get their own `sdd/specs/NNN-slug/`. ADR-011
  stands as the record of why Phase 1 was different — it was a single artifact with a single
  exit criterion, and six of its seven features shipped nothing openable alone. That is not true
  of Phase 2's features, each of which is independently shippable.
- **Alternatives considered:**
  - *Keep bundling by phase* — rejected: the Phase 1 document is at the edge of reviewable, and
    Phase 2 is larger.
  - *Retroactively split spec 001* — rejected: it is implemented and its traceability is now
    clean. Splitting a shipped spec churns history for no gain (R9).
- **Consequences:** More directories, each small enough to review in one sitting. The audit
  becomes cheaper per spec and the `and SHALL` class of defect is far less likely to hide.
- **Affects:** `sdd/product/roadmap.md § Phase 2`, all future spec directories

## ADR-014 — `unreviewed` is a fifth `strain_role`; the registry outranks the rules
- **Date:** 2026-09-08
- **Status:** accepted
- **Context:** ADR-012 required that `wild_type` be earned rather than defaulted, and left four
  shaping questions open. They were put to the curator at the spec-002 requirements interview.
  Re-probed on 2026-09-08, `classify_role` still returns `wild_type` for 7/7 of ADR-012's
  designations. Today's table holds 436 `wild_type` rows across 9 designations, all hand-verified
  during Phase 1; ADR-009 fixed the `strain_role` vocabulary at four values.
- **Decision:** four points.
  1. **`unreviewed` becomes a fifth `strain_role` value.** The row keeps its `strain_id` and its
     place in the observations sheet and the matrix, flagged and filterable, but claims no role.
  2. **A registry entry outranks any rule outcome.** `data/strain_review.csv` is hand-maintained
     and versioned; a curator can correct a misfiring rule without editing code, which is this
     tree's standing convention (tech-stack § 13). The audit counts overrides so a bad rule stays
     visible.
  3. **All 25 Phase 1 designations are seeded as reviewed**, each with reviewer, date and reason.
     The queue therefore starts empty and the gold regression stays at 100 %.
  4. **A non-empty queue WARNs; an unbacked `wild_type` FAILs** and exits non-zero. The hard
     invariant is the backing, not the queue length.
- **Alternatives considered:**
  - *Reuse `unspecified` for unreviewed strings* — rejected: it conflates "the paper named no
    strain" (the 33 *M. bovis* rows) with "nobody has judged this designation".
  - *Blank role plus a `needs_strain_review` column* — rejected: breaks audit check 2.4 and adds a
    column every view must learn.
  - *Abort the build on an undeclared designation*, mirroring `readout_classes.json` — rejected on
    operability: at 2.4's scale the first unrecognised strain of a few hundred would halt
    extraction until a human intervened.
  - *Rules first, registry only for the fall-through* — rejected: a wrong rule would then be
    correctable only in code.
  - *Start with an empty registry and re-review all 25* — rejected: it re-queues 25 answered
    questions and fails the phase-exit criterion for no new information. ADR-012 explicitly
    refused to discard the Phase 1 verification.
  - *Hard FAIL on a non-empty queue* — rejected: every intermediate Phase 2 build would be red, so
    the audit would stop being run on every edit, which is its whole value.
- **Consequences:** ADR-009's four-value vocabulary becomes five, so `mission.md` § 6 and § 10,
  `pmcurate/strains.py`, `pmcurate/schema.py`, `audit.py` check 2.4 and the workbook legend all
  widen. `data/strain_review.csv` becomes a load-bearing hand-maintained input alongside
  `data/readout_classes.json`, and it grows with every new organism — the intended trade, since
  the alternative is unreviewable confidence. Downstream consumers must now treat `unreviewed`
  as "role unknown", not as wild type.
- **Affects:** `sdd/product/mission.md` § 6, § 10, `sdd/specs/002-strain-resolution-safety/`,
  `pmcurate/strains.py`, `pmcurate/schema.py`, `audit.py`

## ADR-015 — Routing is derived from open-access status, not from "Europe PMC holds it"
- **Date:** 2026-09-08
- **Status:** accepted
- **Context:** `pm_mining/scripts/01_resolve_corpus.py:64-70` assigns each paper's extraction track
  from `inEPMC` — whether Europe PMC holds full text — and never consults `isOpenAccess`. Measured
  on the 1,078-row manifest: **89 papers sit in tracks B/B+C while Europe PMC flags them
  `isOpenAccess=N`**, and 91 track-B/B+C rows carry no license string. Tech-stack § 9 and ADR-004
  make open-access-and-author-deposited-only a hard bar, not a preference, so the routing table
  currently points the pipeline at text it may not be entitled to read. Two further measurements
  came out of the same audit: **235 papers Europe PMC never matched** (134 with a DOI, and 101
  with neither DOI nor PubMed id, which `01_resolve_corpus.py`'s `if doi elif pubmed_id` never
  queried at all), and the roadmap's "383 PMC papers" matches **no** column in the data — the
  candidates are 383 (`pub_ids.pmc_id`), 559 (manifest PMCID), 557 (`inEPMC=Y`), 468
  (`isOpenAccess=Y`) and 461 (OA *and* a PMCID). The `biolog_record_id` join, which the roadmap
  named as 2.1's motivation, is in fact clean at 1,078/1,078.
- **Decision:** four points.
  1. **`oa_fulltext` requires `isOpenAccess=Y` and `inEPMC=Y`.** The 89 become
     `oa_review_needed`, are written to `out/oa_review_queue.csv`, and are never fetched. A human
     promotes an author manuscript individually; the rule does not guess. This is spec 002's
     principle again: unrecognised is not permission.
  2. **The Phase 2 exit denominator is whatever the routing table measures**, published in the run
     log, with the five rejected candidates recorded here so it cannot drift again.
  3. **The refresh re-queries only the 235 unmatched papers**, one cached query each for those
     carrying an identifier; the 101 without one are routed `no_identifier` with no request.
  4. **Routing is this tree's own artifact**, `out/corpus_routing.csv`, keyed on `pub_id`.
     `biolog_record_id` survives as a column and is joined on nowhere.
- **Alternatives considered:**
  - *Keep `inEPMC` routing and check the license at fetch time* — rejected: it leaves the routing
    table asserting 557 readable papers when 89 may not be, and moves a legal judgement into 2.4,
    the highest-risk feature in the roadmap.
  - *Route on `isOpenAccess=Y` or any `cc-*` license* — rejected: the license field is blank on 91
    of exactly the rows in question, so it would widen the fetch set on unverified evidence.
  - *Treat every PMC-deposited paper as author-deposited and include all 89* — rejected as an
    assumption dressed as a rule: the manifest cannot tell an NIH author manuscript from indexed
    subscription text. The review queue exists so that distinction is made by a person.
  - *Fix the denominator to 468 now* — rejected: it pre-judges what the refresh will change.
  - *Re-query all 1,078* — rejected: the manifest is two weeks old, so the yield per request is
    near zero outside the 235.
  - *Re-key inside `40_build_coverage.py`* — rejected: 2.2, 2.3 and 2.4 all need to read routing,
    and decisions invisible inside a builder cannot be audited.
  - *Copy the manifest into `data/`* — rejected: a second source of truth for one corpus (ADR-007).
- **Consequences:** ADR-004's operative definition of "readable" narrows from "Europe PMC holds
  it" to "Europe PMC says it is open access", so the fetchable set shrinks by up to 89 papers and
  the honest-coverage number falls — the intended direction. `roadmap.md`'s Phase 2 exit criterion
  must be rewritten from "383 PMC papers" to the measured `oa_fulltext` count, and the reason-code
  vocabulary gains `oa_review_needed` and `no_identifier`. `pmcurate/sources.py` becomes this
  tree's first networked module, and `../pm_mining/cache/` gains an `epmc_search/` subdirectory —
  the first time this tree writes into that cache rather than only reading it (ADR-008).
- **Affects:** `sdd/product/roadmap.md § Phase 2`, `sdd/product/mission.md § 6`,
  `sdd/specs/003-corpus-routing-refresh/`, `scripts/40_build_coverage.py`, `pmcurate/sources.py`
