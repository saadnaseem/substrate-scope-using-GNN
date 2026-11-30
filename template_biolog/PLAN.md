# template_biolog — plan

> Status: implemented 2026-11-25 · decisions D-01…D-05 set by the user, D-06…D-09 provisional (need sign-off)
> Every step that ran is logged in `TRACE.md`. How to use the result: `README.md`.

## 1. Goal

One place where anyone can paste an organism's Biolog Phenotype MicroArray results and get a
model-ready table and models, without redoing the chemistry:

1. every PM1–PM10 well with its compound name (Biolog doc 00A 042 Rev. E);
2. for the nutrient plates PM1–PM8, a checked structure per compound (SMILES, InChIKey, PubChem CID,
   KEGG, CAS, ChEBI) and precomputed features — MORFEUS/xTB descriptors computed exactly as in the
   *P. putida* manuscript, plus the 200 RDKit-2D descriptors its model ladder uses;
3. a growth / no-growth column per organism (`y` = 1 / 0 / blank), entered by copy-paste;
4. one command to turn a filled workbook into labels, and one to run models on them.

## 2. What already existed (found before planning)

| Asset | Where | Used as |
|---|---|---|
| 960-well map, extracted from the Rev. E PDF by word coordinates and audited | `PM data/pm_plate_maps.csv` | the well list (read-only). Presence-checked against a fresh download of the PDF (SHA-256 `9cef31cdaafe…`): every word of all 960 labels occurs in its text. That is not a positional check — which well a label sits in rests on the `PM data` audit |
| CAS + KEGG for PM1–PM8 (DuctApe / PMkbase lineage) | `biolog_pubs/pm_plate_reference_PM1-PM8.csv` | one cross-check route |
| The PM2A E09 erratum, already adjudicated | `biolog_pubs/data/pm_errata_biolog_pubs.csv` | applied as is |
| MORFEUS v2 protocol and 233 finished checkpoints | `analysis/putida/scripts/10_descriptors.py`, `analysis/putida/runs/descriptors/ph7/` | imported unmodified; checkpoints reused |
| Feature whitelist, LR / AutoGluon definitions | `analysis/putida/scripts/_features.py`, `13_automl_ladder.py` | imported unmodified |
| Seeded calls for *E. coli* and *S. cerevisiae* | `PM data/phenotypes.csv` | the worked example |

> **Since 2026-11-30** the folder is `template_biolog/` (formerly `pm_kit/`) and is self-contained: the input tables above are copied into `inputs/` and the manuscript code into `vendor/`, each with its source path and SHA-256 in `vendor/PROVENANCE.md` (decision D-11).

Structures were the missing piece: no table in the repository had a SMILES or InChIKey per well.

## 3. Research findings that shaped the design

- **Identifier sources.** Three machine-readable maps exist: DuctApe `biolog.tsv`, PMkbase layouts
  (same lineage as DuctApe) and the R package **opm** (`SUBSTRATE_INFO`: CAS, ChEBI, KEGG, MetaCyc,
  SEED). opm is the only independently curated one, and its ChEBI column is the only curated
  identifier on the peptide plates PM6–PM8. None carries PubChem CIDs or SMILES. No
  Biolog-published identifier spreadsheet was found.
- **The references contain errors**, which is why no single route is trusted. Examples the
  cross-check caught: the DuctApe-lineage KEGG id for δ-aminolevulinic acid is 5-aminovaleric acid;
  its CAS for guanosine-2'-monophosphate is the 3' isomer; opm and DuctApe disagree on KEGG in 24 of
  518 PM1–PM10 wells.
- **Rev. E itself has probable misprints**: PM2A E09 (*Glycolic Acid*, duplicating PM1 F09; older
  maps and opm say γ-hydroxybutyric acid), PM4A F03 (*Sodium thiophosphate*, duplicating F05; opm and
  DuctApe say thiosulfate), PM4A H08 (*m*-aminobenzene sulfonic acid; opm and DuctApe say *p*-).
- **Name lookups fail silently on polymers.** PubChem returns a trisaccharide for "Dextrin" and the
  monomer for "Pectin". Polymers and mixtures must be excluded by hand, not by a failed lookup.
- **Sugars are the hard case.** A name lookup returns the open-chain aldehyde for some sugars and
  a ring for others; the manuscript set has the same mix (D-ribose, D-xylose, D-fructose, L-rhamnose
  and glucose-6-phosphate are open-chain there). 3D descriptors differ between the two forms.
- **Growth calls are not standardised.** Published rules include a fixed cut on maximum height
  (100 OmniLog units), k-means on curve parameters (opm, DuctApe), and tests against the control
  well (PMkbase). So the kit records the rule per organism and never thresholds on its own.
- **Prior work.** No published model of PM utilisation from compound descriptors was found (one
  literature pass, not a systematic review).

Citations for these are in the README sheet of the workbook and were collected in one research pass;
each DOI should be opened before it is cited in a manuscript.

## 4. Decisions

| # | Decision | Set by |
|---|---|---|
| D-01 | Structures, descriptors and models cover **PM1–PM8**. PM9/PM10 (stress conditions) are listed for data entry only. | user |
| D-02 | Features: **MORFEUS v2 (manuscript protocol, unchanged) + RDKit-2D 200**. | user |
| D-03 | Lives in a new top-level **`template_biolog/`**; everything outside it is read-only. | user |
| D-04 | Model step: **fast baselines by default** (logistic regression, random forest, majority floor, shuffled-label null) and `--automl` for the manuscript's AutoGluon portfolio. | user |
| D-05 | **Both sugar forms are carried.** Cyclic is the primary structure (11 sugars moved from the open-chain name hit to the KEGG ring form); the open-chain form of all 44 reducing sugars is an alternative descriptor set, selected with `--sugar-form open`, never mixed with the cyclic set in one model. | user, 2026-11-25 ("include both") — cyclic-as-default is my recommendation |
| D-06 | **Polymers, two-compound wells, metal complexes and inorganic nutrient salts get no descriptors** (listed, flagged, excluded from models). | provisional |
| D-07 | **Disputed Rev. E labels**: PM2A E09 follows the existing erratum; PM4A F03 is left unresolved (inorganic either way); PM4A H08 is kept as printed (*m*-) and flagged. | provisional |
| D-08 | **One model per nutrient role**, one row per structure, conflicting duplicate wells dropped, folds grouped on the stereo-blind InChIKey skeleton. | provisional (carried over from the manuscript analysis) |
| D-09 | **Blank = not tested; weak = unknown**; raw numbers need an explicit `--threshold`. | provisional |
| D-10 | **Stereo of labels with no prefix** (audit 2026-11-29, reviewed with the user): norvaline (PM3B G12) is **L** (opm, KEGG, CAS agree); lanthionine (PM4A G04) is **stereo-open** (sold as DL + meso); citramalic acid stays **open** (Biolog label silent, opm says D, DuctApe reference generic); α-hydroxyglutaric acid γ-lactone stays **S** (its CAS); 1,2-propanediol, bromosuccinic acid, sec-butylamine, acetoin, allantoin, cystathionine, oxalomalic acid, 2,3-butanediol, β-hydroxybutyric acid and 2,6-diaminopimelic acid stay **open** (no source names an isomer, or the commercial product is a racemate/mixture). | user, 2026-11-29 |
| D-11 | **Renamed to `template_biolog/` and made self-contained for publication.** Input tables copied into `inputs/`; the manuscript's `10_descriptors.py`, `_features.py` and the AutoGluon `PORTFOLIO`/`AG_FIT`/`fit_ag` copied verbatim into `vendor/` (a stub `_common.py` supplies `canonical_smiles`); the manuscript structure list reduced to SMILES only (no labels). Only this folder is published, to github.com/saadnaseem/substrate-scope-using-GNN; the rest of the manuscript repository stays private. Manuscript checkpoint reuse becomes optional (`MANUSCRIPT_CKPT_PH7`). | user, 2026-11-30 |

## 5. Data model

```
wells.csv (960)  ──(plate_id, well)──►  well_compound.csv (in-scope wells)  ──compound_id──►  compounds.csv
                                                                                   │ inchikey
                                              descriptors_morfeus_v2.csv ◄─────────┤
                                              features_rdkit2d.csv       ◄─────────┘
organisms/<ID>/labels.csv  (plate_id, well, y)  ── joins wells and compounds ──►  model_<category>/
```

`(plate_id, well)` is the only key data is entered on; compounds join on `compound_id` / InChIKey.
Names are never used as a join key.

## 6. Pipeline

| Step | Script | Does | Output |
|---|---|---|---|
| 00 | `00_opm_identifiers.py` | one-off extract of opm's identifier table | `data/opm_identifiers.csv` |
| 01 | `01_wells.py` | well table in paste order, scope flag, erratum | `out/wells.csv` |
| 02 | `02_resolve.py` | look each name up by five routes (name, KEGG, CAS, ChEBI, built peptide); cached | `data/resolved_raw.json` |
| 03 | `03_compounds.py` | choose a structure, grade route agreement A–D, merge duplicates | `out/compounds.csv`, `well_compound.csv`, `review_queue.csv` |
| 04 | `04_descriptors.py` | MORFEUS v2 through the manuscript's own code; reuse its checkpoints | `out/descriptors_morfeus_v2.csv` |
| 05 | `05_rdkit2d.py` | RDKit-2D 200 and the descriptor dictionary | `out/features_rdkit2d.csv` |
| 07 | `07_sugar_forms.py` | open-chain form of each reducing sugar by ring opening, checked against database records; its descriptors | `out/sugar_forms.csv`, `out/*_openchain.csv` |
| 08 | `08_flat_table.py` | one flat CSV, one row per well: label, SMILES, pH 7 species and the 18 MORFEUS descriptors with SDs, or the reason a well has none | `out/biolog_pm_wells_smiles_morfeus_ph7.csv` |
| 06 | `06_workbook.py` | the Excel workbook (+ worked example) | `out/biolog_pm_template.xlsx` |
| 10 | `10_ingest.py` | filled workbook → labels per organism | `out/organisms/<ID>/labels.csv` |
| 11 | `11_model.py` | grouped-CV models and predictions | `out/organisms/<ID>/model_<category>/` |
| 12 | `12_audit.py` | read-only audit: wells vs the Rev. E PDF / opm / DuctApe, coverage, structures (incl. peptides read back from the structure), descriptors, labels, workbook | `out/audit_report.md` |

## 7. Requirements and how each is checked

| ID | Requirement | Check |
|---|---|---|
| R-01 | The well table has exactly 960 unique `(plate_id, well)` rows and 96 per plate. | `tests/test_kit.py::test_wells` |
| R-02 | Every in-scope well maps to exactly one compound row, which either has a structure or a written exclusion reason. | `test_every_scope_well_accounted` |
| R-03 | Stored `inchikey` is recomputable from `model_smiles`; no two compound rows share a structure. | `test_structures_consistent` |
| R-04 | Peptide construction is right: L by default, D where labelled, β-Ala and γ-Glu links. | `test_peptide_builder` |
| R-05 | A structure is accepted without review only when an independent route confirms it; everything else is in `review_queue.csv`. | `test_review_queue_covers_low_confidence` |
| R-06 | Descriptors come from the manuscript protocol: for a compound whose pH 7 species matches a manuscript checkpoint, the values are identical. | `test_reused_descriptors_match_manuscript` |
| R-07 | Model features contain only whitelisted physical columns, never conformer-search bookkeeping. | `test_feature_whitelist` |
| R-08 | Ingest refuses unrecognised values, altered keys and unlabelled numbers; a blank is never a 0. | `test_ingest_*` |
| R-09 | No structure group is split across a train/test fold; preprocessing is fitted inside the training fold. | `test_folds_grouped` (and an assertion inside the model step) |
| R-10 | Nothing is written outside `template_biolog/`. | `test_write_isolation` |
| R-11 | Every step appends an entry to `TRACE.md` with input and output hashes. | by construction (`_lib.trace`) |
| R-13 | Stereo matches the label: a reducing sugar's anomeric centre is open unless α/β is named; a `D,L` label leaves its centre open; a named stereoisomer (myo-inositol, ribitol vs xylitol, quinic acid) is fully specified even where every database record is not. | `test_open_anomer_*`, `test_reducing_sugars_have_open_anomers_unless_named`, `test_audit_corrections`, `test_racemic_labels_leave_stereo_open`; `12_audit.py` S6–S12 |
| R-12 | The open-chain form is the ring-opened isomer of the cyclic structure with all other stereocentres kept; non-reducing structures are untouched; switching the form changes only the sugars' feature rows. | `test_ring_opening_*`, `test_sugar_forms_table`, `test_sugar_form_switch_changes_only_sugar_rows` |

## 8. Known limits

- Coverage is PM1–PM8. The 2 mixtures, 12 polymers, 2 metal complexes and the inorganic salts have
  no descriptors by design.
- Anomeric centres are left undefined where the label does not say α/β; the 3D embedding then picks
  one anomer, deterministically but arbitrarily.
- Racemic (`D,L-`) wells are modelled as a single stereo-undefined structure.
- The pH 7 species is Dimorphite-DL's dominant microstate — the manuscript's rule, with its limits.
- Structure confidence grades how well databases agree, not experimental identity of what Biolog
  put in the well.
- The model step is a screening baseline. Its fold SD is not a confidence interval, and a single
  organism's PM1+PM2A panel (190 wells, 11 of them polymers without descriptors; 178 compounds modelled in the worked example) is small.
