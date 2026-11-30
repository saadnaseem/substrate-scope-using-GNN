# template_biolog — Biolog PM plates with structures, descriptors and a paste-in growth column

Every well of the Biolog Phenotype MicroArray plates **PM1–PM10** (960 wells) with its compound.
For the nutrient plates **PM1–PM8**, each compound also has a checked chemical structure and
precomputed descriptors: **MORFEUS v2 3D/xTB descriptors at pH 7** and **200 RDKit-2D
descriptors**. Paste one organism's grow / no-grow calls into the Excel template and you can
model them straight away, without redoing any chemistry.

- Why it is built this way, and every decision taken: [`PLAN.md`](PLAN.md).
- What was run, with input and output hashes: [`TRACE.md`](TRACE.md).
- Where the copied code and input tables came from: [`vendor/PROVENANCE.md`](vendor/PROVENANCE.md).

Paths below are relative to this folder (`template_biolog/`).

---

## What you get, ready to use

| File | What it is |
|---|---|
| `out/biolog_pm_wells_smiles_morfeus_ph7.csv` | **One flat table, one row per well (960).** Label, SMILES, pH 7 species, 18 MORFEUS descriptors with SDs, 200 RDKit-2D descriptors. |
| `out/biolog_pm_template.xlsx` | **The Excel template.** Paste growth calls into it; it also carries every reference table as a sheet. |
| `input/example_ECOLI_SCEREVISIAE.xlsx` | The template with two organisms already pasted in, as a worked example. |
| `out/*.csv` | The individual tables the two files above are built from (listed under [Layout](#layout)). |

### The flat CSV, column by column

| Columns | Content |
|---|---|
| `plate_id`, `plate_name`, `well`, `well_type`, `assay_category`, `compound` | The well and the label Biolog prints for it (Rev. E plate map). |
| `compound_id`, `structure_class`, `smiles`, `inchikey`, `pubchem_cid`, `formula`, `mol_weight`, `confidence` | The structure. `smiles` is the **neutral parent** (largest organic fragment, counter-ions stripped). `confidence` is A–D (see [Structures](#structures)). |
| `ph7_species_smiles`, `protonation_state`, `net_charge`, `n_charged_atoms`, `is_zwitterion` | The pH 7 species the MORFEUS descriptors were computed on: the dominant microstate from Dimorphite-DL. |
| `sasa_area` … `xtb_dipole_debye`, each with `_sd` | The 18 MORFEUS v2 descriptors, Boltzmann-averaged over the conformer ensemble at 298.15 K, each followed by its ensemble SD. Units and definitions are in `out/descriptor_dictionary.csv`. |
| `n_xtb_conformers`, `reused_from_manuscript` | How many xTB conformers went into the average, and whether the row reuses a calculation from the *P. putida* manuscript (identical pH 7 species, identical protocol). |
| `rdkit2d_*` (200 columns) | descriptastorus `RDKit2DNormalized` on the neutral parent SMILES. **These are CDF-normalised values in [0, 1], not raw RDKit values.** It is the feature set the manuscript uses. |
| `no_descriptor_reason` | Empty when the well has descriptors. Otherwise it says why not: control well, PM9/PM10, polymer, mixture, inorganic salt, metal complex or disputed label. |

720 of the 960 wells carry descriptors. The other 240 are:

| Reason | Wells |
|---|---|
| PM9/PM10 (osmotic and pH plates, listed for data entry only) | 189 |
| Control or reference wells | 16 |
| Polymers | 15 |
| Inorganic salts | 15 |
| Two-compound wells | 2 |
| Metal complexes | 2 |
| Disputed label (PM4A F03) | 1 |

---

## Use it with your own organism (about 5 minutes)

You need the main environment (see [Setup](#setup)). Run everything from the folder that
**contains** `template_biolog/`.

1. Copy the template:

```bash
cp template_biolog/out/biolog_pm_template.xlsx template_biolog/input/my_organism.xlsx
```

2. Open the copy. On sheet **`growth_entry`**, type an organism id (e.g. `KT2440`) into the header
   of a yellow column. Paste the calls below it. Rows run A01, A02 … H12 for each plate in turn, so
   one plate is one 96-cell paste. If your data is laid out as 8 × 12 plates, use sheet
   **`grid_entry`** instead.
   - `1` = growth, `0` = no growth.
   - **Blank = not tested**, never a negative.
   - `w` = weak, kept as unknown.
   - Raw kinetic numbers (AUC, max OD, OmniLog units) also work: add `--threshold X` in step 3,
     and growth is `value > X`. The kit never chooses a threshold for you.

3. Read the calls into the kit:

```bash
python template_biolog/scripts/10_ingest.py template_biolog/input/my_organism.xlsx
```

4. Fit the baseline models (carbon plates by default):

```bash
python template_biolog/scripts/11_model.py --organism KT2440
```

Results land in `out/organisms/KT2440/model_Carbon/`:

- `report.md`: the numbers in words.
- `metrics.csv`, `metrics_per_fold.csv`: ROC-AUC, PR-AUC, MCC and balanced accuracy per model and feature set.
- `oof.csv`: out-of-fold predictions.
- `predictions.csv`: a growth probability for every carbon-plate compound, measured or not.

Other options:

```bash
python template_biolog/scripts/11_model.py --organism KT2440 --category Nitrogen "Nitrogen (peptide)"
```

```bash
python template_biolog/scripts/11_model.py --organism KT2440 --sugar-form open
```

```bash
python template_biolog/scripts/11_model.py --organism KT2440 --automl
```

`--automl` needs `autogluon.tabular` installed (see [Things to know](#things-to-know-before-trusting-a-result)).

**What the models are.** One nutrient role at a time and one row per structure. Wells with
conflicting duplicate calls are dropped. Folds are repeated grouped stratified CV (5 × 5), grouped
on the InChIKey skeleton so stereoisomers never straddle a split. Preprocessing is fitted inside the
training fold. The models are logistic regression (inner grouped CV for C) and a random forest, each
on MORFEUS, RDKit-2D and both combined. Each is reported beside a majority-class floor and a
shuffled-label null.

---

## Setup

Two conda environments. Their specs, with the versions that produced the committed outputs, are in
`envs/`:

```bash
conda env create -f template_biolog/envs/descriptors.yml
```

```bash
conda env create -f template_biolog/envs/descriptastorus.yml
```

- **`template-biolog`** (`envs/descriptors.yml`): everything except the RDKit-2D step. It includes
  RDKit, morfeus-ml 0.8.0, Dimorphite-DL 2.1.0 and the xTB 6.7.1 binary.
- **`chemprop`** (`envs/descriptastorus.yml`): used only by `scripts/05_rdkit2d.py`, which calls it
  as a subprocess. If it isn't at `~/miniconda3/envs/chemprop`, set
  `DESCRIPTASTORUS_PY=/path/to/that/env/bin/python`.

Activate `template-biolog` before running any script. The commands in this README write `python`
for its interpreter.

---

## How the reference was built (and how to rebuild it)

The pipeline runs in numbered steps. Every step appends an entry to `TRACE.md` with the input and
output file hashes, and nothing is ever written outside `template_biolog/`.

| Step | Script | What it does | Output |
|---|---|---|---|
| 00 | `00_opm_identifiers.py` | One-off: extracts the curated CAS/ChEBI/KEGG identifier map from the R package `opm` (Vaas et al. 2013). | `data/opm_identifiers.csv` (committed) |
| 01 | `01_wells.py` | The 960-well table in paste order, scope flag, PM2A E09 erratum. | `out/wells.csv` |
| 02 | `02_resolve.py` | Looks each compound name up by up to five routes: PubChem by name, KEGG id, CAS number, ChEBI id, and, for peptides, a structure built residue by residue from the label. | `data/resolved_raw.json` |
| 03 | `03_compounds.py` | Chooses one structure per compound, grades how well the routes agree (A–D), merges synonyms and applies the hand curation. | `out/compounds.csv`, `well_compound.csv`, `review_queue.csv` |
| 04 | `04_descriptors.py` | MORFEUS v2 at pH 7 through the manuscript's own code (`vendor/10_descriptors.py`). | `out/descriptors_morfeus_v2.csv` |
| 05 | `05_rdkit2d.py` | RDKit-2D 200 features and the descriptor dictionary. | `out/features_rdkit2d.csv`, `descriptor_dictionary.csv` |
| 07 | `07_sugar_forms.py` | Open-chain form of every reducing sugar, and its descriptors. | `out/sugar_forms.csv`, `out/*_openchain.csv` |
| 08 | `08_flat_table.py` | The one flat CSV. | `out/biolog_pm_wells_smiles_morfeus_ph7.csv` |
| 06 | `06_workbook.py` | The Excel template, plus the worked example with `--example`. | `out/biolog_pm_template.xlsx` |
| 10 | `10_ingest.py` | A filled workbook → labels for each organism. | `out/organisms/<ID>/labels.csv` |
| 11 | `11_model.py` | Grouped-CV models and predictions. | `out/organisms/<ID>/model_<category>/` |
| 12 | `12_audit.py` | Read-only audit of everything above. | `out/audit_report.md` |

Rebuild everything, in order:

```bash
python template_biolog/scripts/01_wells.py
python template_biolog/scripts/02_resolve.py
python template_biolog/scripts/03_compounds.py
python template_biolog/scripts/04_descriptors.py --workers 8
python template_biolog/scripts/05_rdkit2d.py
python template_biolog/scripts/07_sugar_forms.py --workers 8
python template_biolog/scripts/08_flat_table.py
python template_biolog/scripts/06_workbook.py --example
```

- **Step 02 is offline** while `data/structure_cache.json` (the saved PubChem responses) is present.
  It only contacts PubChem for a name or id it has not seen.
- **Step 04 is resumable.** `runs/descriptors/ph7/` holds one checkpoint JSON per structure (conformers,
  per-conformer descriptors, Boltzmann weights), and finished structures are skipped. With the
  committed checkpoints nothing is recomputed. From empty, the run takes about 8 CPU-hours: roughly
  an hour on 8 cores.
- **Manuscript reuse is optional.** Inside the private manuscript repository, step 04 reuses the
  *P. putida* manuscript's checkpoints wherever the pH 7 species is identical (134 structures). Here
  that folder is absent, so those structures are computed from scratch, under the identical protocol.
  Point `MANUSCRIPT_CKPT_PH7` at a checkpoint folder to reuse one.
- **To change a structure,** edit `data/manual_structures.csv` and re-run from step 03. Never edit
  `out/` by hand.

### Structures

Each of the 658 distinct compound names on PM1–PM8 was looked up independently by up to five
routes. Comparison is made on the neutral parent (largest organic fragment, uncharged), so a salt
reached by CAS compares equal to its free acid.

| Grade | Meaning |
|---|---|
| **A** | A second, independent route gives the identical molecule (full InChIKey). |
| **B** | The routes agree on the skeleton but not on stereo or anomer detail, or the structure was written by hand (see below). |
| **C** | Only one source. |
| **D** | The routes disagree; hand-curated with a written reason. |

Of the 612 descriptor-eligible structures, 597 are A, 8 are B and 7 are D. Everything a person
should look at is listed in `out/review_queue.csv`.

Some structures are corrected by hand in `data/manual_structures.csv`, each with its reason. The
actions are `exclude`, `route`, `query`, `note` and `smiles`. The corrections include:

- **Adonitol and xylitol are written out by hand.** PubChem leaves their C3 centre undefined, which
  made the two wells one compound.
- **myo-Inositol and phytate are written as myo.** The PubChem records have no stereo.
- **Quinic acid is written as (1S,3R,4S,5R).**
- **D,L-lipoic acid has its centre left open.**
- **Labels without a stereo prefix were reviewed one by one** (PLAN decision D-10). For example,
  α-amino-N-valeric acid is L-norvaline, while lanthionine is left open as a DL + meso mixture.

A **reducing sugar keeps its anomeric centre open** unless the label names α or β. In water both
anomers are present.

### MORFEUS v2 descriptors

This is the protocol of the *P. putida* manuscript, run through its code copied unchanged into
`vendor/10_descriptors.py`:

1. pH 7.0 dominant microstate (Dimorphite-DL).
2. ETKDGv3 conformers.
3. MMFF94 optimisation; conformers within 10 kcal/mol are kept, at most 50.
4. GFN2-xTB with ALPB water optimisation.
5. morfeus SASA, Dispersion, BuriedVolume and XTB descriptors on each conformer.
6. Boltzmann average at 298.15 K, with the ensemble SD.

Models use 18 descriptors, 18 SDs and 3 charge-state columns, 39 features in all. The column
whitelist is `vendor/_features.py`.

### Both sugar forms

44 compounds are reducing sugars, which exist both as a ring and as an open-chain aldehyde or
ketone. The kit carries both, as two **alternative** descriptor sets. Use one per model, never both.

- **Cyclic (default)** is the form that dominates in water.
- **Open-chain** (`--sugar-form open`) is made by opening the kit's own cyclic structure at its one
  hemiacetal carbon. All 22 open-chain database records the lookup reached agree with it.

On the worked example, the open-chain form lifts MORFEUS-only ROC-AUC by up to 0.20. But a
one-bit "is a reducing sugar" flag alone already scores 0.64 (E. coli) and 0.74 (yeast). Much of the
gain is therefore probably class recognition, not finer structure–activity signal. Compare any
MORFEUS result against that flag.

---

## Checks

```bash
python -m pytest template_biolog/tests -q
```

```bash
python template_biolog/scripts/12_audit.py --recompute 6
```

There are 60 tests, one or more per requirement in `PLAN.md`. The audit only reads, and writes
`out/audit_report.md` with one line per check (PASS / FAIL / NOTE) and the offending rows. Its
latest run has **no failures**:

- All 960 wells match the Biolog Rev. E PDF by position.
- Every peptide's sequence, D/L and linkage read back from its structure matches the label.
- All 612 eligible structures have complete descriptors in physical ranges, computed on the
  compound's own pH 7 species.
- Six compounds recomputed from scratch reproduce the stored descriptors to about 1e-15.
- The seeded organisms' labels match their source call for call.

`--pdf-text` compares the labels with `pdftotext -layout` output of the Biolog PDF, which is not
redistributed here. Download it from the URL in the next section.

---

## Things to know before trusting a result

- **Three Rev. E labels are disputed.** PM2A E09 is treated as γ-hydroxybutyric acid (published
  erratum). PM4A F03 (printed *Sodium thiophosphate*; two curated maps say thiosulfate) is left
  unresolved and gets no descriptors. PM4A H08 is kept as printed (*m*-aminobenzene sulfonic acid),
  although two maps say *p*-. All three are in `review_queue`.
- **Racemic and unlabelled stereocentres are left open,** and the 3D embedding then samples them.
  The audit lists every such structure (check S12).
- **`--automl` is not reproducible by seed.** The vendored AutoGluon fit is not seeded. AutoGluon's
  internal bagging folds are also not grouped by structure. The outer folds reported here are grouped
  and are not affected.
- **A call is only as good as its rule.** Record how growth was called on sheet `organisms`. Two
  organisms called by different rules are not directly comparable.
- **Negative-control wells should be 0.** Ingest warns when an organism grows there.
- **Small data.** One organism on PM1 + PM2A gives at most about 180 modelled compounds. The fold SD
  in `report.md` is not a confidence interval.
- **The worked-example calls** (*E. coli*, *S. cerevisiae*; `inputs/phenotypes.csv`) are binary
  calls taken over from the parent project. The *E. coli* strain is unconfirmed (see
  `inputs/organisms.csv`). Treat them as a demonstration, not as reference phenotypes.

---

## Sources

- **Plate maps:** Biolog, Inc., *Phenotype MicroArrays 1-10 Plate Maps*, doc 00A 042 Rev. E (June 2024),
  <https://www.biolog.com/wp-content/uploads/2024/06/00A-042-Rev-E-Phenotype-MicroArrays-1-10-Plate-Maps.pdf>.
  `inputs/pm_plate_maps.csv` was extracted from it by position; the PM2A E09 erratum is in
  `inputs/pm_errata_biolog_pubs.csv`.
- **Identifier maps:** `opm` 1.3.77 (Vaas et al. 2013, *Bioinformatics*), and the DuctApe/PMkbase-lineage
  reference `inputs/pm_plate_reference_PM1-PM8.csv` (CAS and KEGG for PM1–PM8).
- **Structures:** PubChem (PUG REST), resolved through name, KEGG, CAS and ChEBI. The responses are
  saved in `data/structure_cache.json`.
- **Descriptors:** morfeus (Kemi), xtb (Grimme group), RDKit, descriptastorus, Dimorphite-DL.
- **Protocol code:** `vendor/` holds verbatim copies from the *P. putida* MORFEUS/AutoML manuscript
  pipeline, with SHA-256 hashes in `vendor/PROVENANCE.md`.

---

## Layout

```
README.md  PLAN.md  TRACE.md
envs/      conda environment specs (descriptors.yml, descriptastorus.yml)
inputs/    read-only input tables (plate map, references, seeded phenotypes), with provenance
vendor/    manuscript code used unchanged (10_descriptors.py, _features.py, automl_portfolio.py) + PROVENANCE.md
data/      manual_structures.csv (hand curation, with reasons) · opm_identifiers.csv ·
           structure_cache.json (PubChem responses) · resolved_raw.json (all lookup routes)
scripts/   00–08 build the reference · 10 ingest · 11 model · 12 audit · _lib.py shared helpers
out/       wells · compounds · well_compound · review_queue · descriptors_morfeus_v2 ·
           features_rdkit2d · descriptor_dictionary · sugar_forms · *_openchain ·
           biolog_pm_wells_smiles_morfeus_ph7.csv · biolog_pm_template.xlsx · audit_report.md ·
           organisms/<ID>/ (labels and model results)
runs/      descriptor checkpoints (one JSON per structure) and run logs
input/     your filled workbooks (only the worked example is tracked)
tests/     pytest checks
```

Don't open and re-save the CSVs in Excel: it mangles `α β γ`. The workbook is the place to edit.
