# Biolog Phenotype MicroArray plate maps + organism phenotype library

Machine-readable plate maps for **PM1–PM10** (960 wells), extracted from the vendor PDF,
plus a star-schema scaffold for accumulating per-organism phenotypes on those wells.

**Source:** Biolog, Inc. — *Phenotype MicroArrays 1-10 Plate Maps*, doc `00A 042, Rev. E, June 2024`
<https://www.biolog.com/wp-content/uploads/2024/06/00A-042-Rev-E-Phenotype-MicroArrays-1-10-Plate-Maps.pdf>

Extraction was done from PDF word coordinates (not flat text), so cells whose text
overflows its column are still assigned to the right well. All 10 plates × 96 wells
parsed with zero blanks.

---

## Files

| File | Rows | What it is |
|---|---|---|
| `pm_plate_maps.csv` | 960 | **The reference table.** One row per well, PM1–PM10. |
| `pm_plates.csv` | 10 | Plate-level metadata (catalog #, assay class, substrate_id range). |
| `pm_plate_maps.json` | — | Same data nested `plate → wells → {…}`, for code that prefers dicts. |
| `pm_errata.csv` | 60 | Every normalisation applied to a PDF label, with the reason. |
| `organisms.csv` | 3 | Organism registry. |
| `phenotypes.csv` | 669 | **The fact table.** One row per organism × well measurement. |
| `phenotypes_name_mismatches.csv` | 49 | Wells where a source dataset's compound name differs from the plate map — review these. |
| `ingest_activity.py` | — | Rebuilds `organisms.csv` / `phenotypes.csv` from the repo's activity files. |
| `pm.py` | — | Loader / query helpers (pandas). |
| `audit.py` | — | Integrity audit. **Run after every edit** — `python3 audit.py`, exits 1 on failure. |

## Data model

```
pm_plates.csv          organisms.csv
     │ plate_id             │ organism_id
     ▼                      ▼
pm_plate_maps.csv ◄──── phenotypes.csv
  (plate_id, well)       (organism_id, plate_id, well)
     PRIMARY KEY              FOREIGN KEY
```

`(plate_id, well)` is the join key everywhere. **Never join on compound name** — the same
compound appears on several plates (e.g. `D-Trehalose` on PM1 A10 and inside PM9 C08),
and source datasets use inconsistent synonyms.

### `pm_plate_maps.csv` columns

| Column | Example | Notes |
|---|---|---|
| `substrate_id` | `9` | 1…959 sequential index — see *Substrate ID convention* below. Blank for PM1 A01. |
| `plate_id` | `PM2A` | `PM1, PM2A, PM3B, PM4A, PM5, PM6, PM7, PM8, PM9, PM10` |
| `plate_number` | `2` | 1–10, for sorting |
| `plate_name` | `Carbon Utilization Assays` | |
| `catalog_number` | `12112` | Biolog catalog # |
| `assay_category` | `Sulfur` | Per-well, finer than plate-level (see below) |
| `well` | `A02` | **Zero-padded — use this as the key** |
| `well_raw` | `A2` | As printed on the plate map |
| `row`, `col` | `A`, `2` | |
| `label_pdf` | `ß-Methyl-D-Glucoside` | Verbatim from the PDF, unmodified |
| `compound_full` | `β-Methyl-D-Glucoside` | Normalised label (typography + typo fixes) |
| `compound` | `Betaine` | The *analyte*, with background stress stripped off |
| `base_condition` | `NaCl 6%` | Background stress for PM9 B–C and PM10 B–G; else blank |
| `conc_pct` | `6` | Parsed numeric, % w/v |
| `conc_mM` | `20` | Parsed numeric, mM |
| `ph` | `4.5` | Parsed numeric |
| `well_type` | `test` | `test`, `negative_control`, `positive_control`, `reference` |
| `pubchem_cid`, `smiles`, `inchikey`, `kegg_id`, `chebi_id` | *(empty)* | Reserved — not yet populated |

`compound` vs `compound_full` matters on PM9/PM10, where a label encodes *background + additive*:

| plate/well | `label_pdf` | `compound` | `base_condition` | `conc_pct` | `ph` |
|---|---|---|---|---|---|
| PM9 A01 | `NaCl 1%` | `NaCl` | | `1` | |
| PM9 B01 | `NaCl 6%` | *(empty — reference well)* | `NaCl 6%` | | |
| PM9 B02 | `NaCl 6% + Betaine` | `Betaine` | `NaCl 6%` | | |
| PM9 G05 | `Sodium Benzoate pH 5.2 20 mM` | `Sodium Benzoate` | | | `5.2` (+ `conc_mM` 20) |
| PM10 B02 | `pH 4.5 + L-Alanine` | `L-Alanine` | `pH 4.5` | | `4.5` |

`assay_category` is per-well because two plates are internally split:
**PM4A** rows A–E are Phosphorus, rows F–H are Sulfur (hence two negative controls, A01 and F01).
**PM9** splits into NaCl dose / osmoprotectant / ion / buffer blocks; **PM10** into pH dose /
decarboxylase (pH 4.5) / deaminase (pH 9.5) / chromogenic-substrate blocks.

### `phenotypes.csv` columns

`organism_id`, `plate_id`, `well`, `substrate_id`, `compound`, `value`, `value_type`,
`call`, `source_label`, `source_dataset`, `name_agrees_with_plate_map`, `notes`

- `value` + `value_type` keep the raw measurement (`binary_activity` today; use
  `AUC`, `OD_max`, `respiration_max` etc. as you add real kinetic data).
- `call` is the harmonised verdict: `positive` / `negative` / `unknown`.
- `source_label` preserves the compound name **as the source wrote it**, so provenance
  survives even where it disagrees with the plate map (`name_agrees_with_plate_map = no`).
- A missing row means *not tested*, which is different from `call = negative`.

## Substrate ID convention

Your existing files (`compound_features_morfeus.csv`, `activity_sacc.csv`) index substrates
by position, not by well. `substrate_id` reproduces that convention so old files still join:

> **1-based index over PM1 A02→H12, then PM2A A01→H12, PM3B, PM4A, PM5, PM6, PM7, PM8, PM9, PM10.**
> (PM1's negative control A01 is excluded and gets a blank `substrate_id`; every other
> plate's A01 *is* counted.)

Verified against `activity_sacc.csv`: **383/383 positions align**, with exact compound-name
agreement on 353 and standard Biolog synonyms on the other 30. Ranges: PM1 `1–95`,
PM2A `96–191`, PM3B `192–287`, PM4A `288–383`, PM5 `384–479`, PM6 `480–575`,
PM7 `576–671`, PM8 `672–767`, PM9 `768–863`, PM10 `864–959`.

Positional indexing is fragile — prefer `(plate_id, well)` for anything new.

## Provenance of the seeded phenotypes

| organism_id | source | rows | positional convention (verified) |
|---|---|---|---|
| `ECOLI` | `Data/ecoli/ecoli_acitivity.xlsx` → `Sheet3` | 286 | PM1 A01→H12 (96) + PM2A A02→H12 (95) + PM3B A02→H12 (95). 269/286 exact name matches, 17 synonyms. |
| `SCEREVISIAE` | `Data/Data with SMILES/activity_sacc.csv` | 383 | PM1 A02→H12 + PM2A + PM3B + PM4A, all A01s included after PM1. 353/383 exact. |

`ingest_activity.py` refuses to load a file whose row count disagrees with its declared
convention, so a silent off-by-one can't creep in.

## Corrections applied to the source PDF

`label_pdf` is always verbatim; `compound_full` is normalised. `pm_errata.csv` lists all 60.

- `ß` → `β` (21 wells), curly `’` → `'`, en-dash → hyphen.
- `lle` → `Ile` — lowercase L for capital I: PM6 H01, PM8 A05/B02/D02/E04/H04.
- `Hydroxy-LProline` → `Hydroxy-L-Proline` (PM2A G08) — missing hyphen.
- `3-0-ß-D-Galactopyranosyl…` → `3-O-β-D-…` (PM2A B12) — digit zero for letter O.
- `Cytidine-2-monophosphate` / `-3-` → `-2'-` / `-3'-` (PM4A C08/C09) — missing primes,
  inconsistent with C10 `Cytidine-5'-monophosphate`.
- `Thymidine 3',5'-cyclic` → `Thymidine-3',5'-cyclic` (PM4A E12).

### Flagged, *not* changed
- **PM2A E09** reads `Glycolic Acid` in Rev. E, duplicating PM1 F09. Your
  `ecoli_acitivity.xlsx` and older Biolog maps list this well as **γ-Hydroxybutyric Acid**.
  Left as printed — worth resolving before using PM2A E09.
- **PM10 C07** is `L-Citrulline` while its pH 9.5 counterpart **F07** is `L-Tyrosine`.
  The two blocks are otherwise parallel. As printed in Rev. E.

## Usage

```python
import pm

pm.plate_map()                 # all 960 wells
pm.grid("PM1")                 # 8x12, reads like the printed map
pm.lookup("PM1", "A2")         # one well (accepts A2 or A02)
pm.find("trehalose")           # every plate/well containing it
pm.phenotypes("ECOLI")         # one organism's calls
pm.annotated("ECOLI")          # calls joined to full well annotation
pm.matrix()                    # organism x well wide matrix for ML
pm.coverage()                  # which organism x plate combos exist
```

---

## Verification

The plate maps were checked three independent ways.

**1. Second PDF engine.** Re-extracted all 960 wells with PyMuPDF — a different PDF
engine, its own text-block segmentation, and separate plate/column assignment code
(no shared logic with the poppler/bbox parser that produced the CSV).

| | |
|---|---|
| Wells extracted by both | 960 / 960, identical `(plate_id, well)` key set |
| Byte-identical labels | **932 / 960 (97.08%)** |
| Character-level agreement | **960 / 960 (100%)** |

All 28 non-identical labels differ by exactly one space, at a mid-name hyphen line-wrap
(`α-Amino-N-` + `Butyric Acid`). The delivered file joins these without the space, which
is the chemically correct form. **No well disagrees on content.**

**2. Visual read of the rendered pages.** PM1, PM4A, PM9 and PM10 — 384 wells — were
rendered at 4× and read directly, to catch any error the two text engines could share
(row/column transposition, a column shifted by one, a mis-assigned plate).
**384 / 384 agree.** Plates chosen deliberately: PM1 as the baseline, PM4A for the
dense phosphate/prime chemistry, PM9 and PM10 for the compound + dose + pH structure.
This pass is also what confirmed the flagged oddities are real and not parse artifacts:
`D-1` printed instead of `D1`, PM4A C08/C09 genuinely missing the primes that C10 has,
and PM10 C07 `L-Citrulline` against F07 `L-Tyrosine`.

**3. `audit.py` — 71 structural assertions.** Grid completeness, key uniqueness,
`substrate_id` integrity, reversibility of every normalisation against `pm_errata.csv`,
JSON/CSV agreement, and full referential integrity between `organisms.csv`,
`phenotypes.csv` and the plate map. Current state: **0 FAIL, 4 WARN** (the warnings are
the known gaps — no strains, no chemical identifiers, source synonyms, partial coverage).

The audit was itself tested by injecting faults; each was caught:
non-existent well `PM1 A13`, duplicate `(organism, plate, well)`, phenotype pointing at
an organism absent from `organisms.csv`, `substrate_id` drifted from the plate map, and
`call` contradicting `value`.

### Confidence by column

| | |
|---|---|
| `plate_id`, `well`, `row`, `col`, `catalog_number` | Certain — structural, triple-checked |
| `label_pdf` | Certain — verbatim, two engines + visual agree |
| `compound_full` | Certain, modulo the 60 documented normalisations in `pm_errata.csv` |
| `compound`, `base_condition`, `conc_pct`, `conc_mM`, `ph` | Derived by rule from `compound_full`; audited for internal consistency and spot-read against the rendered PM9/PM10 pages |
| `assay_category`, `well_type` | **My interpretation**, not vendor text. Sensible defaults; relabel freely |
| `substrate_id` | Reproduces your existing convention; 383/383 verified against `activity_sacc.csv` |
| `pubchem_cid`, `smiles`, `inchikey`, `kegg_id`, `chebi_id` | Empty — nothing asserted |

Two source-document issues are flagged but deliberately **not** corrected — see
*Flagged, not changed* above. They need a decision, not a guess.

---

## Editing rules

Tested by actually doing it. Adding an organism took 8 lines and the audit stayed green.

**Do**
- Key everything on `(plate_id, well)`. Never join on compound name.
- Add per-organism data by appending rows to `phenotypes.csv`. Only add wells you
  actually measured — **a missing row means "not tested", which is not `call = negative`.**
- Add per-compound data by filling the reserved `pubchem_cid` / `smiles` / `inchikey` /
  `kegg_id` / `chebi_id` columns in `pm_plate_maps.csv`. They join through to every
  organism automatically via `pm.annotated()`.
- Need a new measurement type? Use `value` + `value_type` (`AUC`, `OD_max`,
  `respiration_max`, …) and keep `call` as the harmonised verdict. No schema change needed.
- Run `python3 audit.py` after every edit.

**Don't**
- Don't renumber `substrate_id` by hand. It only means anything in canonical
  plate/well order; regenerate it rather than editing it.
- Don't edit `label_pdf` — it is the immutable record of what the PDF says. Correct
  `compound_full` instead, and add a row to `pm_errata.csv`.
- **Don't round-trip these files through Excel.** 64 fields contain non-ASCII
  (`β γ α δ ε ’`) and the files are UTF-8 with no BOM, so Excel on macOS will mangle
  them silently. Sorting is safe (the audit downgrades that to a warning and all
  `pm.py` functions still work), but a save-as from Excel is not. Edit with a script,
  a text editor, or the JSON.

## Adding an organism

1. Add a row to `organisms.csv` with a new `organism_id`.
2. Append rows to `phenotypes.csv` keyed on `(organism_id, plate_id, well)`.
   Only add wells that were actually measured — absent ≠ negative.
3. If ingesting a positional file, add an entry to `SOURCES` in `ingest_activity.py`
   with its verified `well_order` and re-run, rather than pasting rows by hand.

## Open questions

1. **`activity_putida.csv` (261 rows) is not in PM plate order.** Its SMILES match
   `compound_features_morfeus.csv` row-for-row (261/261) but disagree with the
   PM sequence from about position 3 onward, so P. putida was **not** ingested.
   The substrate list behind those 261 rows is needed to place them on wells.
2. **Which E. coli strain is `Sheet3`?** The workbook sits beside a table comparing
   Nissle 1917 with K-12 MG1655; `organisms.csv` currently records only species.
3. **Chemical identifiers are empty.** `pubchem_cid` / `smiles` / `inchikey` / `kegg_id`
   / `chebi_id` are reserved columns awaiting resolution across the 851 unique `compound_full` values.
