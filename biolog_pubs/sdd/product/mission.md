# Mission — pm-curate

> Status: approved · Approved by: curator (2026-09-08) · Last updated: 2026-09-08
> The **why**. Amend by appending to `sdd/product/decisions.md`, never by silent rewrite.
> Scope: the `biolog_pubs/` folder only. The GNN root has its own separate constitution at
> `../sdd/product/mission.md`, whose non-goals explicitly exclude literature mining — this
> tree governs that excluded work and does not amend the root. `[DERIVED: ../sdd/product/mission.md §9]`

## 1. Pitch
One curated Excel workbook of published Biolog Phenotype MicroArray results — every
organism × compound call (**growth / no growth / no color change**) mined from a 1,078-paper
PM literature corpus, with the plate setup and the citation attached to every single row.

## 2. Problem
- **Pain.** Twenty-five years of PM results exist only as per-paper tables, supplementary
  spreadsheets and colour figures, each with its own symbols, thresholds and compound synonyms.
  There is no table of "which microbe does what on which PM well".
- **Who has it.** Anyone needing multi-organism substrate labels: the upstream `substrate-gnn`
  project is bounded to *E. coli* + *S. cerevisiae* purely because broader labels do not exist
  in usable form `[DERIVED: ../sdd/product/mission.md §9]`; also comparative-physiology and
  chassis-selection work.
- **Current workaround.** Hand-reading papers one at a time; BacDive's utilization records
  (2,017 rows, partial and not PM-keyed) `[DERIVED: ../pm_mining/out/bacdive_utilization.csv]`;
  and a 6-paper pilot `[DERIVED: ../pm_mining/out/observations_pilot.csv — 2,099 rows, 7 organisms]`.
- **Why that's inadequate.** 6 papers of 1,078 is 0.6% of the corpus. Hand-reading does not
  scale, loses provenance, and silently conflates *not tested* with *negative* — the single
  most damaging error for anything downstream.

## 3. Target users
### Curator / data scientist — primary
- Role / context: owns this corpus, must hand collaborators an auditable spreadsheet and feed
  the same data to a model.
- Technical level: fluent Python and CSV; not a text-mining engineer.
- What they care about: that a cell can be traced to a paper, a table and a quote; that
  re-running reproduces the file.
- What they will not tolerate: a `no growth` that the paper never actually said, or a coverage
  number inflated by guesses.

### Bench microbiologist — secondary
- Role / context: wants to answer "has anyone tested compound X on organism Y, and what happened?"
- Technical level: Excel, filters and pivots. Will not run a script.
- What they care about: opening one file and filtering it.
- What they will not tolerate: needing a database or a notebook to read the result.

## 4. Jobs to be done (ranked)
1. As a curator, I need one row per organism × compound × call with its citation, so that I can
   build multi-organism training labels without re-reading the literature.
2. As a reader, I need to know how the well was set up — plate, well, assay class, concentration,
   pH, background stress, control well — so that a call means something specific.
3. As a curator, I need *not tested* to be visibly distinct from *no growth*, per-strain results
   kept apart rather than averaged into a species, and disagreements between papers made visible.
4. As a reviewer, I need to trace any cell back to the exact table and the verbatim quote, so
   that I can check a suspicious call in under a minute.
5. As a maintainer, I need a re-run to produce the same workbook, so that additions are diffable.

## 5. Differentiators
- **Better at provenance** than BacDive or hand curation: every call carries `pub_id`, evidence
  locator and a verbatim quote. `[DERIVED: ../pm_mining/pmlib/schema.py]`
- **Better at plate fidelity**: keyed on `(plate_id, well)` against a triple-verified 960-well
  map, never joined on compound name — the same compound recurs across plates.
  `[DERIVED: ../PM data/README.md § Verification]`
- **Deliberately worse at coverage.** Phase 1 mines only open-access full text; the other 695
  papers get a reason code, not a guess. `[USER]`
- **Deliberately worse at recency of judgement.** We record the authors' calls; we do not
  re-analyse their kinetics.
- **Closest alternative:** BacDive plus manual reading.

## 6. Success metrics
| Metric | Target | By when | How measured | Status |
|---|---|---|---|---|
| Papers with a resolved outcome (extracted **or** reason-coded) | 1078 / 1078 | Phase 1 exit | `coverage_qc` row count equals corpus row count | ✅ **1078 / 1078** |
| **Papers whose text this project may legitimately read** | measured, not assumed | every release | `out/corpus_routing.csv` route `oa_fulltext`; audit 7.5 FAILs on any fetchable route without an open-access declaration | ✅ **468**, with 89 awaiting human OA review (ADR-015) |
| Observations with an empty `strain_id` | 0 | Phase 1 exit | audit assertion — unresolved strains become `<species> (strain unspecified)`, never blank | ✅ **0** |
| Rows asserting a negative with no supporting `evidence_quote` | 0 | every release | audit check 5.5, exits non-zero | ✅ **0** |
| Reproducibility | byte-identical workbook over unchanged inputs | every release | two consecutive builds, SHA-256 compared | ✅ **identical** |
| Agreement with the hand-written pilot specs (gold set) | ≥ 95 % of calls unchanged | every release | `scripts/91_gold_regression.py` | ✅ **100.00 %** |
| **Tables whose `readout_class` carries a Methods quote** | 100 % | every release | `data/readout_classes.json`, asserted by test | ✅ **6 / 6** |
| **Strain designations resolved without a silent default** | 100 % | Phase 2 exit | `out/strain_review_queue.csv` is empty *and* was reviewed; audit check 2.5 FAILs on an unbacked `wild_type` | ✅ **met for the current corpus** — 24 designations reviewed, queue header-only (spec 002) |
| Distinct organisms with ≥ 1 call | ≥ 50 | Phase 2 exit | distinct `organism_name` on `observations` | ⧗ 7 |
| Distinct **strains** with ≥ 1 call | ≥ 150 | Phase 2 exit | distinct `(organism_name, strain_id)` | ⧗ 25 |
| Observations | ≥ 15,000 | Phase 2 exit | `observations` row count | ⧗ 2,095 |

Two of these were rewritten after Phase 1 shipped. "Rows asserting `no_growth`…" became
"asserting **a negative**", because every table in scope so far reads respiration, so a
`no_growth`-only check would have passed vacuously over 954 real negatives. And
"byte-identical **except the run timestamp**" lost its exception once the timestamp moved to
`out/BUILD.txt` — a timestamp inside a zip archive cannot be excluded from a byte comparison,
so the original wording was unverifiable. The two new metrics are Phase 1 findings promoted to
standing checks.

## 7. Product principles (tie-breakers)
1. **Absent ≠ negative.** A missing row means *not tested*. Never emit a negative to fill a grid.
2. **Key on `(plate_id, well)`.** Compound names are synonym soup; wells are not.
   `[DERIVED: ../PM data/README.md § Data model]`
3. **Every call is traceable** to `pub_id` + locator + verbatim quote, or it does not ship.
4. **Semantic judgement lives in reviewable JSON specs; mechanics live in deterministic code.**
   A model's spec can then be diffed against a human's. `[DERIVED: ../pm_mining/README.md]`
5. **Honest coverage over impressive coverage.** Log the miss with a reason code.
6. **Cache every fetch.** A re-run must never re-hit an external API for content already held.
7. **The author's wording survives.** `raw_verdict` keeps the paper's own phrasing after
   harmonisation, so a disputed mapping is re-decidable without re-reading the paper.

## 8. Constraints
- **Timeline:** none external. Phase 1 is the useful-today milestone.
- **Team / capacity:** one curator. No CI, no reviewers — so the audit script is the only
  standing check and must be cheap enough to run on every edit.
- **Budget:** free APIs only (Europe PMC, KEGG, BacDive exports already on disk).
- **Compliance / policy:** open-access and author-deposited content only. No paywall
  circumvention, no bulk scraping of publisher HTML.
- **Platform / environment:** macOS, Python 3.13, a Google Drive folder — **not a git
  repository** `[DERIVED: repo check — is_git_repo false]`. Version safety therefore rests on
  the append-only decision log and the reproducible generators, not on commits.
- **Excel hazard:** 64 plate-map fields contain non-ASCII (`β γ α δ ε ’`); the `.xlsx` is a
  generated output and the source CSVs must never be round-tripped through Excel.
  `[DERIVED: ../PM data/README.md § Editing rules]`

## 9. Non-goals (mandatory)
- **Not a re-analysis of raw kinetics.** We harmonise the authors' published calls; we do not
  refit growth curves or re-threshold OD/respiration traces.
- **Not a substrate predictor.** Model training is the root `substrate-gnn` project's job; this
  tree is its upstream label provider and stops at the workbook.
- **Not mechanistic.** No transporter, enzyme or pathway attribution.
- **Not figure or heatmap reading** in this cycle — routed to a deferred track, not guessed.
- **Not paywalled-text acquisition.** 695 papers will remain reason-coded until someone
  supplies the PDFs legitimately.
- **Not a service.** No database, API, web app or GUI. Files on disk: `.xlsx` plus the CSVs
  behind it.
- **Not chemical-identifier resolution.** SMILES / InChIKey / PubChem CID stay reserved and
  empty; resolving them is the root project's spec 025. `[DERIVED: ../sdd/specs/025-sacc-smiles-resolution-qc/]`
- **Not non-PM plate families.** Gen III, EcoPlate, FF, MT2 and PM-M share substrate names with
  PM1/PM2 and will resolve happily against the reference — they are excluded by positive-evidence
  check, not by hope. `[DERIVED: ../pm_mining/README.md § Guards]`
- **Not a curation UI.** Review happens by editing JSON specs and re-running.

## 10. Glossary
| Term | Means |
|---|---|
| PM plate | Biolog Phenotype MicroArray, a 96-well plate with one pre-dried substrate per well |
| PM1–PM10 | The ten plates in scope: PM1, PM2A, PM3B, PM4A, PM5–PM10; 960 wells `[USER]` |
| well | Zero-padded `A01`…`H12`. `(plate_id, well)` is the primary key everywhere |
| `pub_id` | `BPM0001`–`BPM1078`, this corpus's stable publication ID, oldest first |
| observation | The data grain: one row per paper × organism × strain × plate × well |
| call | Harmonised verdict: `growth`, `no_growth`, `no_color_change`, `weak`. Absent = not tested |
| `no_color_change` | The paper specifically reports the well stayed colourless — tetrazolium was not reduced. Distinct from an OD-based `no_growth` `[USER]` |
| `raw_verdict` | The author's own wording, preserved verbatim |
| `differential` | A `readout_class` for tables reporting a *contrast between genotypes* rather than growth. Rows keep value and provenance, take no `call`, and are excluded from the matrix |
| CF-nnn | A defect found at a phase exit and carried into the next spec rather than fixed in place. Listed in the closing spec's requirements § 16 |
| gold baseline | `data/gold_calls.csv` — the frozen call set the regression compares against |
| `readout_class` | What the table actually measured: `respiration` (tetrazolium colour), `growth` (OD/turbidity), `growth_rate` (kinetic), `differential` (a contrast between genotypes, not a growth call). A property of the table, set once per spec |
| `strain_role` | `wild_type`, `mutant`, `variant_state`, `unspecified` or `unreviewed` — so knockout phenotypes are never mistaken for a species' native capability. `wild_type` is earned from an explicit marker or a recorded review; `unreviewed` means the role is unknown, never that it is probably wild type (ADR-012, ADR-014) |
| review registry | `data/strain_review.csv` — the hand-maintained record of which strain designations a human has judged, and why. Outranks the resolver's rules |
| tetrazolium | The redox dye whose reduction to purple formazan is the PM readout |
| spec | A per-table JSON document holding the semantic judgements for one extraction |
| track A/B/C/D | Independent validation / full text / supplementary / no-OA-text `[DERIVED: ../pm_mining/README.md]` |
| `base_condition` | The background stress on PM9/PM10 wells (e.g. `NaCl 6%`, `pH 4.5`) |
| gold set | The 6 hand-written pilot specs, used as the extraction regression baseline |

## Assumptions
- [ASSUMED: the corpus CSV is a complete-enough snapshot of the Biolog publication index; it is
  refreshed by re-running `build_csv.py`, not curated by hand.]
- `[USER]` **Strain is the grain of the wide matrix**, not species — strains of one species
  genuinely differ, and the pilot measures how much: collapsing to species turns 33.7 % of cells
  into `conflicted` and discards 56 % of the rows, while the strain-level view has zero conflicts.
  See ADR-009. A species-level view is still emitted, clearly labelled as lossy.
- [ASSUMED: where two *papers* disagree on the same strain × well, the long sheet keeps both rows
  and the matrix shows the majority call with a `conflict` flag and `n_papers` — rather than
  dropping the cell or silently picking one.]
- [ASSUMED: `weak` is a fourth call value rather than being folded into growth, because papers
  that report it usually mean "borderline, do not treat as either".]

## Open questions
| Question | Owner | Needed by |
|---|---|---|
| Which of the 695 non-OA papers, if any, are worth manual PDF supply? | curator | Phase 3 |
| PM2A E09 is printed `Glycolic Acid` in Rev. E, duplicating PM1 F09; older maps say γ-Hydroxybutyric Acid. Which is right? `[DERIVED: ../PM data/README.md § Flagged, not changed]` | curator | Phase 2 |

## Changelog
- 2026-09-08 — spec 003: readable-corpus metric added; routing is derived from open-access status,
  so the honest coverage ceiling is 468 papers rather than the 557 Europe PMC merely holds.
- 2026-09-08 — `strain_role` widened to five values and the review-registry term added, per
  ADR-014; the silent-default metric marked met for the current corpus (spec 002).
- 2026-09-08 — created. Scope confirmed by user: PM1–PM10, 4-value call vocabulary with
  `no_color_change` distinct, open-access-first extraction, 5-sheet workbook.
