# PM mining — microbe × compound phenotypes from the Biolog publication corpus

Turns published Biolog Phenotype MicroArray results into one auditable table of
which microbe metabolizes which compound.

## Run order

```bash
python3 scripts/00_build_plate_reference.py       # merge DuctApe + PMkbase plate layouts
python3 scripts/01_resolve_corpus.py              # corpus -> Europe PMC routing table
python3 scripts/02_inventory.py                   # track B: full text, score every table
python3 scripts/03_inventory_supplementary.py     # track C: supplementary files
python3 scripts/04_extract.py                     # run specs -> observations
python3 scripts/05_build_matrix.py --level strain # matrix view
python3 scripts/06_track_a_bacdive.py             # track A: independent validation
```

Every fetch is cached under `cache/`. Re-running costs nothing and never
re-hits an external API for content already held.

## How extraction works

Semantic judgements live in a per-table JSON **spec** in `specs/`; everything
mechanical is deterministic code in `pmlib/`. A spec says which axis holds
compounds, which column is which strain, what the symbols mean, and what
threshold applies. The code resolves compound names to PM wells, parses
`15.47 ± 0.85`, applies the rule, and writes provenance.

For the pilot the specs are hand-written, which makes them the gold set. In
production a model writes the same spec; because the seam is a small JSON
document, a model's spec can be diffed against a human's to see exactly which
judgement it got wrong.

### Spec keys

| key | meaning |
|---|---|
| `pmcid`, `doi`, `locator` | which table (`table_1` or `file.xlsx!Sheet1`) |
| `orientation` | `rows_are_compounds` / `cols_are_compounds` |
| `header_row`, `data_start_row` | for tables with a second header row |
| `plate_column`, `well_column` | when the table states plate/well outright (best case) |
| `compound_axis_index` | which column holds the compound name |
| `plate_hint`, `plate_source` | plates the paper says it ran |
| `series` | one entry per value column: organism, strain, optional own `call_rule` |
| `call_rule` | `value_map` / `control_relative` / `control_delta` / `threshold` / `ordinal` |
| `control_row_label` | the negative-control row, used as the call baseline |
| `skip_labels`, `skip_rows` | rows to ignore |

Omit `call_rule` when the table does not answer "does it grow" — the rows are
kept with provenance and excluded from the matrix rather than being converted
into growth calls that were never measured.

## Guards that exist because they were needed

- **Plate family.** Gen III / EcoPlate / FF / MT2 / PM-M share substrates with
  PM1/PM2, so their names resolve happily against the PM reference. Extraction
  requires positive evidence of a PM1–PM8 plate, checked per paper *and* per table.
- **Stereochemistry.** `D-Serine` must not match `L-Serine`. Strict tier first;
  a relaxed retry is tagged `stereo_relaxed` for review.
- **Data density.** A table whose value cells are mostly empty encoded its
  result as colour, which text extraction discards. Routed to the figure track.
- **Plate conflict.** A compound that resolves only to plates the paper never
  reported running gets no well assigned.
- **Out-of-scope plates.** Rows stating PM9–PM25 are counted and skipped, not
  flagged as failures.

## Output

`out/observations_pilot.csv` is the grain: one row per (paper, strain, plate,
well) with full provenance. The matrix is a *view* over it, so it can be re-cut
at species or strain level without re-extracting.
