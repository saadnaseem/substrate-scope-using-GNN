# pm-curate — published Biolog PM results as one workbook

`out/pm_curated.xlsx` — every organism × compound call the Biolog Phenotype
MicroArray literature reports, keyed on `(organism, strain, plate, well)`, with
the plate setup and the citation on every row.

Governed by [`sdd/`](sdd/). The documents are the source of truth; the code is a
build artifact of them. Change the document first.

## Run it

```bash
python3 scripts/00_run_all.py
```

Idempotent, no network, ~5 s. Stages can also be run individually in numeric
order. Rollback is `rm -rf out/` followed by a re-run — no input is ever mutated.

## What is in the workbook

| Sheet | Rows | What it is |
|---|---|---|
| `observations` | 2,095 | **The grain.** One row per paper × organism × strain × plate × well, with the call, the metadata and full provenance |
| `matrix` | 15 | Strain × compound wide grid, for scanning |
| `plate_setup` | 960 | PM1–PM10 well map: compound, assay class, concentration, pH, background stress, control well |
| `publications` | 1,078 | `BPM####` → title, author, journal, DOI, PubMed, PMC |
| `coverage_qc` | 1,078 | Per-paper outcome and reason code — always the full corpus |

Every sheet is also a CSV in `out/`. The workbook is packaging; the CSVs are the store.

## Reading a call

`call` is one of four words, and **an absent row means _not tested_** — never a negative.

| Value | Means |
|---|---|
| `growth` | The paper reports utilization / a positive reaction |
| `no_color_change` | The well stayed colourless — tetrazolium was not reduced |
| `no_growth` | The paper reports no growth on an OD/turbidity readout |
| `weak` | Borderline; treat as neither |
| *(empty)* | The table measured a *contrast between genotypes*, not growth. Provenance kept, excluded from `matrix` |

PM wells read dye reduction, not optical density, so `no_color_change` and
`no_growth` are different claims. Which one a negative means is decided per
table by `readout_class`, declared with a Methods quote in
[`data/readout_classes.json`](data/readout_classes.json) — never guessed from
the row. See `sdd/product/decisions.md` ADR-002 and ADR-010.

**Every table in scope so far is respiration-based**, so there are currently no
`no_growth` rows. That is the assay, not a gap.

## Honest limits

- **Coverage is 6 of 1,078 papers.** Phase 1 exists to make the deliverable and
  its guarantees real, using the observations already extracted by the
  `../pm_mining/` pilot. Scaling to the **468** papers Europe PMC declares open access is Phase 2.
- **Routing is explicit about entitlement.** [`out/corpus_routing.csv`](out/corpus_routing.csv)
  gives every paper one route, and only `oa_fulltext` (468 papers) may ever be fetched. 89 papers
  whose full text Europe PMC holds but does not declare open access are listed in
  `out/oa_review_queue.csv` and stay unfetchable until a human judges each one; 235 more have no
  Europe PMC record at all. `audit.py` fails the build if any fetchable route lacks an
  open-access declaration (ADR-015).
  `coverage_qc` accounts for all 1,078 either way, so the number cannot be inflated.
- **The ceiling is open access.** 521 papers have no OA full text; they are
  reason-coded `no_oa_fulltext`, not guessed. PDF and figure reading are deferred
  (`sdd/product/roadmap.md § Not now`).
- **Strain, not species.** Collapsing the pilot to species makes 36.5 % of cells
  `conflicted` and loses over half the rows, because strains genuinely differ —
  *C. albicans* WO-1 white and opaque disagree on 285 of 759 wells.
  `out/matrix_species_LOSSY.csv` exists for species-level questions and is named
  for what it costs (ADR-009).
- **Mutants are flagged, not hidden.** `strain_role` is
  `wild_type` / `mutant` / `variant_state` / `unspecified` / `unreviewed`. Filter to
  `wild_type` before using this as a species-capability label set — 108 rows are
  knockouts.
- **`wild_type` is earned, never assumed.** A designation counts as wild type only
  if the paper says so (`CFBP2957 WT`) or a human reviewed the string and recorded
  it in [`data/strain_review.csv`](data/strain_review.csv) with a reason. Anything
  else is `unreviewed` — role unknown, *not* probably wild type — and is listed in
  `out/strain_review_queue.csv` for review. `audit.py` fails the build if any
  `wild_type` row lacks that backing (ADR-012, ADR-014).
- **Chemical identifiers are absent.** No SMILES, InChIKey or PubChem CID.
- **PM2A E09** is recorded as `γ-Hydroxybutyric Acid`, not Rev. E's
  `Glycolic Acid`, which duplicates PM1 F09. Reasoning in
  [`data/pm_errata_biolog_pubs.csv`](data/pm_errata_biolog_pubs.csv).

## Don't round-trip the CSVs through Excel

They are UTF-8 and full of `β γ α`. Opening is fine; a save-from-Excel mangles
them. Edit with a script, or edit the JSON specs and re-run. The `.xlsx` is
generated — never the place to make a correction.

## Checks

```bash
python3 -m pytest -q && python3 audit.py && python3 scripts/91_gold_regression.py
```

92 unit tests, 38 structural assertions, and a three-part regression against the
6 hand-written pilot specs (accounting, frozen baseline, direction invariant).
The audit's five FR-019 fault classes are each fault-injection tested, with a
clean-data control — an audit nobody has seen fail proves nothing.

## Layout

```
sdd/                    constitution + specs (the source of truth)
pmcurate/               library: plates, calls, strains, schema, workbook
scripts/NN_*.py         the pipeline, run in numeric order
data/                   readout declarations, errata, gold baseline
out/                    generated CSVs + the workbook
pub_ids.csv             BPM#### ↔ biolog_record_id crosswalk
assign_pub_ids.py       regenerates the ids (stable across corpus refreshes)
```
