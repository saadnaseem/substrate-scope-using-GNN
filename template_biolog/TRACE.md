# TRACE — template_biolog

Entries up to the rename (2026-11-30) were written when this folder was called `pm_kit/`; their
paths say `pm_kit/...`, which is now `template_biolog/...`, and `PM data/`, `biolog_pubs/` and
`analysis/putida/` inputs are now the copies in `inputs/` and `vendor/` (see vendor/PROVENANCE.md).

Append-only log of every step run in this folder: what went in, what came out, and why.
One entry per step, newest at the bottom. Never edit an old entry; add a correction entry instead.
Hashes are the first 12 hex characters of SHA-256. Paths are relative to the repository root.

    ## T-NNN · YYYY-MM-DD · <short title>
    - Goal:     why this step was run
    - Inputs:   path · sha256 · rows/notes
    - Command:  script or command that produced the outputs
    - Outputs:  path · sha256 · rows/notes
    - Notes:    decisions, caveats, open questions

---

## T-001 · 2026-11-25 · Well table (step 01)
- Goal: one row per PM1-PM10 well, in paste order, with modelling scope
- Inputs:
  - `PM data/pm_plate_maps.csv` · 08a4a1774422 · 960 wells, Rev. E
  - `biolog_pubs/data/pm_errata_biolog_pubs.csv` · b85a8274f467 · PM2A E09
- Command: `python pm_kit/scripts/01_wells.py`
- Outputs:
  - `pm_kit/out/wells.csv` · f07c98b19138 · 960 rows; 755 in scope
- Notes: No chemistry added. PM2A E09 carries the already-adjudicated erratum, label_pdf stays verbatim.

## T-002 · 2026-11-25 · opm identifier extract (step 00)
- Goal: an independently curated CAS/ChEBI/KEGG map for PM1-PM10
- Inputs:
  - none
- Command: `python pm_kit/scripts/00_opm_identifiers.py <opm 1.3.77 source>`
- Outputs:
  - `pm_kit/data/opm_identifiers.csv` · 46355ebddd3f · 960 wells
- Notes: Source: R package opm 1.3.77 (GPL >= 2), R/well-map.R and R/substrate-info.R, read as text. The MESH column is not carried over (unreliable).

## T-003 · 2026-11-25 · Structure lookup (step 02)
- Goal: candidate structures for every in-scope name by independent routes
- Inputs:
  - `pm_kit/out/wells.csv` · f07c98b19138
  - `biolog_pubs/pm_plate_reference_PM1-PM8.csv` · b9cd4ee33e3c
  - `pm_kit/data/opm_identifiers.csv` · 46355ebddd3f
  - `pm_kit/data/manual_structures.csv` · 40137d777a71
- Command: `python pm_kit/scripts/02_resolve.py`
- Outputs:
  - `pm_kit/data/resolved_raw.json` · 8b4699b192ec · 658 names, 1032 PubChem records
  - `pm_kit/data/structure_cache.json` · 5c3c001c3175 · 2781 cached PubChem responses
- Notes: Routes: name, KEGG, CAS, ChEBI (opm), built peptides. 724 new requests this run; PubChem PUG REST only.

## T-004 · 2026-11-25 · Compound table (step 03)
- Goal: one adjudicated structure per compound, with route agreement
- Inputs:
  - `pm_kit/data/resolved_raw.json` · 8b4699b192ec
  - `pm_kit/data/manual_structures.csv` · 40137d777a71
  - `pm_kit/out/wells.csv` · f07c98b19138
  - `analysis/putida/out/dataset_combined.csv` · fd853094d0e1 · cross-reference only
- Command: `python pm_kit/scripts/03_compounds.py`
- Outputs:
  - `pm_kit/out/compounds.csv` · 20cb4f38e82f · 641 rows, 611 descriptor-eligible
  - `pm_kit/out/well_compound.csv` · fbaf9dd5caa5 · 755 wells
  - `pm_kit/out/review_queue.csv` · 2c2094aebcf2 · 54 rows
- Notes: Confidence among eligible: {'A': 600, 'D': 6, 'B': 5}. Classes: {'organic': 611, 'inorganic': 13, 'polymer': 12, 'mixture': 2, 'metal_complex': 2, 'disputed_label': 1}. 129 eligible structures are also in the P. putida manuscript set.

## T-005 · 2026-11-25 · Compound table (step 03)
- Goal: one adjudicated structure per compound, with route agreement
- Inputs:
  - `pm_kit/data/resolved_raw.json` · 8b4699b192ec
  - `pm_kit/data/manual_structures.csv` · 05b0354798f0
  - `pm_kit/out/wells.csv` · f07c98b19138
  - `analysis/putida/out/dataset_combined.csv` · fd853094d0e1 · cross-reference only
- Command: `python pm_kit/scripts/03_compounds.py`
- Outputs:
  - `pm_kit/out/compounds.csv` · fbae690f60de · 641 rows, 611 descriptor-eligible
  - `pm_kit/out/well_compound.csv` · 05d3523eb62e · 755 wells
  - `pm_kit/out/review_queue.csv` · 100e387f2284 · 54 rows
- Notes: Confidence among eligible: {'A': 599, 'D': 7, 'B': 5}. Classes: {'organic': 611, 'inorganic': 13, 'polymer': 12, 'mixture': 2, 'metal_complex': 2, 'disputed_label': 1}. 129 eligible structures are also in the P. putida manuscript set.

## T-006 · 2026-11-25 · RDKit-2D features (step 05)
- Goal: the manuscript ladder's 200-column 2D block for the same compounds
- Inputs:
  - `pm_kit/out/compounds.csv` · fbae690f60de · 611 eligible structures
- Command: `python pm_kit/scripts/05_rdkit2d.py`
- Outputs:
  - `pm_kit/out/features_rdkit2d.csv` · 45a400d893cf · 611 x 200
  - `pm_kit/out/descriptor_dictionary.csv` · eeb08950eb3f · 239 feature definitions
- Notes: descriptastorus 2.8.0 in the chemprop env; 0 rows flagged not ok.

## T-007 · 2026-11-25 · Workbook (step 06)
- Goal: the Excel deliverable: reference sheets plus paste-in sheets
- Inputs:
  - `pm_kit/out/wells.csv` · f07c98b19138
  - `pm_kit/out/well_compound.csv` · 05d3523eb62e
  - `pm_kit/out/compounds.csv` · fbae690f60de
  - `pm_kit/out/descriptors_morfeus_v2.csv` · -
  - `pm_kit/out/features_rdkit2d.csv` · 45a400d893cf
  - `pm_kit/out/descriptor_dictionary.csv` · eeb08950eb3f
  - `pm_kit/out/review_queue.csv` · 100e387f2284
- Command: `python pm_kit/scripts/06_workbook.py --example`
- Outputs:
  - `pm_kit/out/pm_kit_template.xlsx` · 8197923fab00 · 960 wells; 0/755 in-scope wells with descriptors
  - `pm_kit/input/example_ECOLI_SCEREVISIAE.xlsx` · ede2ad1a1fa5 · ECOLI + SCEREVISIAE from PM data/phenotypes.csv
- Notes: 0 MORFEUS rows, 611 RDKit-2D rows, 54 review rows.

## T-008 · 2026-11-25 · Ingest pasted calls (step 10)
- Goal: turn a filled workbook into one label table per organism
- Inputs:
  - `pm_kit/input/example_ECOLI_SCEREVISIAE.xlsx` · ede2ad1a1fa5 · filled workbook
  - `pm_kit/out/wells.csv` · f07c98b19138
  - `pm_kit/out/well_compound.csv` · 05d3523eb62e
- Command: `python pm_kit/scripts/10_ingest.py example_ECOLI_SCEREVISIAE.xlsx`
- Outputs:
  - `pm_kit/out/organisms/ECOLI/labels.csv` · 4dfc9b933aae · ECOLI: 144 grow / 141 no-grow
  - `pm_kit/out/organisms/SCEREVISIAE/labels.csv` · cfe50958fd37 · SCEREVISIAE: 139 grow / 240 no-grow
- Notes: Blank = not tested; weak kept as unknown.

## T-009 · 2026-11-25 · MORFEUS v2 descriptors (step 04)
- Goal: Boltzmann-weighted 3D/xTB descriptors under the manuscript protocol, for the PM1-PM8 compounds
- Inputs:
  - `pm_kit/out/compounds.csv` · fbae690f60de · 611 eligible structures
  - `analysis/putida/scripts/10_descriptors.py` · 9982243d714e · protocol code, imported unmodified
- Command: `python pm_kit/scripts/04_descriptors.py --assemble-only`
- Outputs:
  - `pm_kit/out/descriptors_morfeus_v2.csv` · 657b16d4e66a · 277 rows
  - `pm_kit/out/descriptors_failures.csv` · 8e736393158f · 0 failed, 334 not computed
- Notes: 133 rows reuse a manuscript checkpoint (identical pH 7 species); 0.22 CPU-h recorded in checkpoints; window 10.0 kcal/mol, max 50 xTB conformers.

## T-010 · 2026-11-25 · Models for ECOLI / Carbon (step 11)
- Goal: grouped-CV baselines on precomputed descriptors
- Inputs:
  - `pm_kit/out/organisms/ECOLI/labels.csv` · 4dfc9b933aae
  - `pm_kit/out/descriptors_morfeus_v2.csv` · 657b16d4e66a
  - `pm_kit/out/features_rdkit2d.csv` · 45a400d893cf
- Command: `python pm_kit/scripts/11_model.py --organism ECOLI --repeats 2 --permutations 5`
- Outputs:
  - `pm_kit/out/organisms/ECOLI/model_Carbon/metrics.csv` · ff003c2d017d
  - `pm_kit/out/organisms/ECOLI/model_Carbon/oof.csv` · 56939d77f1dc
  - `pm_kit/out/organisms/ECOLI/model_Carbon/predictions.csv` · 32e7eecf8820
  - `pm_kit/out/organisms/ECOLI/model_Carbon/report.md` · fe2a0f7bf3ea
- Notes: 158 compounds (77/81); 2x5 grouped folds; seed 20261125; 5 label permutations

## T-011 · 2026-11-25 · Models for SCEREVISIAE / Carbon (step 11)
- Goal: grouped-CV baselines on precomputed descriptors
- Inputs:
  - `pm_kit/out/organisms/SCEREVISIAE/labels.csv` · cfe50958fd37
  - `pm_kit/out/descriptors_morfeus_v2.csv` · 657b16d4e66a
  - `pm_kit/out/features_rdkit2d.csv` · 45a400d893cf
- Command: `python pm_kit/scripts/11_model.py --organism SCEREVISIAE --folds 2 --repeats 1 --permutations 0 --automl --automl-features morfeus`
- Outputs:
  - `pm_kit/out/organisms/SCEREVISIAE/model_Carbon/metrics.csv` · e3eea69399e1
  - `pm_kit/out/organisms/SCEREVISIAE/model_Carbon/oof.csv` · 94f9e427be7d
  - `pm_kit/out/organisms/SCEREVISIAE/model_Carbon/predictions.csv` · e1bf729bf48c
  - `pm_kit/out/organisms/SCEREVISIAE/model_Carbon/report.md` · 0a1a547b32bc
- Notes: 158 compounds (22/136); 1x2 grouped folds; seed 20261125; 0 label permutations; AutoGluon portfolio run

## T-012 · 2026-11-25 · MORFEUS v2 descriptors (step 04)
- Goal: Boltzmann-weighted 3D/xTB descriptors under the manuscript protocol, for the PM1-PM8 compounds
- Inputs:
  - `pm_kit/out/compounds.csv` · fbae690f60de · 611 eligible structures
  - `analysis/putida/scripts/10_descriptors.py` · 9982243d714e · protocol code, imported unmodified
- Command: `python pm_kit/scripts/04_descriptors.py --assemble-only`
- Outputs:
  - `pm_kit/out/descriptors_morfeus_v2.csv` · 8ba701730407 · 605 rows
  - `pm_kit/out/descriptors_failures.csv` · ee9262651819 · 0 failed, 6 not computed
- Notes: 133 rows reuse a manuscript checkpoint (identical pH 7 species); 6.86 CPU-h recorded in checkpoints; window 10.0 kcal/mol, max 50 xTB conformers.

## T-013 · 2026-11-25 · Workbook (step 06)
- Goal: the Excel deliverable: reference sheets plus paste-in sheets
- Inputs:
  - `pm_kit/out/wells.csv` · f07c98b19138
  - `pm_kit/out/well_compound.csv` · 05d3523eb62e
  - `pm_kit/out/compounds.csv` · fbae690f60de
  - `pm_kit/out/descriptors_morfeus_v2.csv` · 8ba701730407
  - `pm_kit/out/features_rdkit2d.csv` · 45a400d893cf
  - `pm_kit/out/descriptor_dictionary.csv` · eeb08950eb3f
  - `pm_kit/out/review_queue.csv` · 100e387f2284
- Command: `python pm_kit/scripts/06_workbook.py --example`
- Outputs:
  - `pm_kit/out/pm_kit_template.xlsx` · 230a5081790c · 960 wells; 714/755 in-scope wells with descriptors
  - `pm_kit/input/example_ECOLI_SCEREVISIAE.xlsx` · 2dbecd4cf285 · ECOLI + SCEREVISIAE from PM data/phenotypes.csv
- Notes: 605 MORFEUS rows, 611 RDKit-2D rows, 60 review rows.

## T-014 · 2026-11-25 · Ingest pasted calls (step 10)
- Goal: turn a filled workbook into one label table per organism
- Inputs:
  - `pm_kit/input/example_ECOLI_SCEREVISIAE.xlsx` · 2dbecd4cf285 · filled workbook
  - `pm_kit/out/wells.csv` · f07c98b19138
  - `pm_kit/out/well_compound.csv` · 05d3523eb62e
- Command: `python pm_kit/scripts/10_ingest.py example_ECOLI_SCEREVISIAE.xlsx`
- Outputs:
  - `pm_kit/out/organisms/ECOLI/labels.csv` · 4dfc9b933aae · ECOLI: 144 grow / 141 no-grow
  - `pm_kit/out/organisms/SCEREVISIAE/labels.csv` · cfe50958fd37 · SCEREVISIAE: 139 grow / 240 no-grow
- Notes: Blank = not tested; weak kept as unknown.

## T-015 · 2026-11-25 · Models for SCEREVISIAE / Carbon (step 11)
- Goal: grouped-CV baselines on precomputed descriptors
- Inputs:
  - `pm_kit/out/organisms/SCEREVISIAE/labels.csv` · cfe50958fd37
  - `pm_kit/out/descriptors_morfeus_v2.csv` · 8ba701730407
  - `pm_kit/out/features_rdkit2d.csv` · 45a400d893cf
- Command: `python pm_kit/scripts/11_model.py --organism SCEREVISIAE`
- Outputs:
  - `pm_kit/out/organisms/SCEREVISIAE/model_Carbon/metrics.csv` · 5b114648b2a1
  - `pm_kit/out/organisms/SCEREVISIAE/model_Carbon/oof.csv` · c777e5c3bc52
  - `pm_kit/out/organisms/SCEREVISIAE/model_Carbon/predictions.csv` · d40615a9e23c
  - `pm_kit/out/organisms/SCEREVISIAE/model_Carbon/report.md` · db35849cd5c9
- Notes: 174 compounds (26/148); 5x5 grouped folds; seed 20261125; 20 label permutations

## T-016 · 2026-11-25 · Models for ECOLI / Carbon (step 11)
- Goal: grouped-CV baselines on precomputed descriptors
- Inputs:
  - `pm_kit/out/organisms/ECOLI/labels.csv` · 4dfc9b933aae
  - `pm_kit/out/descriptors_morfeus_v2.csv` · 8ba701730407
  - `pm_kit/out/features_rdkit2d.csv` · 45a400d893cf
- Command: `python pm_kit/scripts/11_model.py --organism ECOLI`
- Outputs:
  - `pm_kit/out/organisms/ECOLI/model_Carbon/metrics.csv` · 891522091017
  - `pm_kit/out/organisms/ECOLI/model_Carbon/oof.csv` · 56a6b8fca20b
  - `pm_kit/out/organisms/ECOLI/model_Carbon/predictions.csv` · 476a369a48eb
  - `pm_kit/out/organisms/ECOLI/model_Carbon/report.md` · a0b75c1c969b
- Notes: 174 compounds (86/88); 5x5 grouped folds; seed 20261125; 20 label permutations

## T-017 · 2026-11-25 · MORFEUS v2 descriptors (step 04)
- Goal: Boltzmann-weighted 3D/xTB descriptors under the manuscript protocol, for the PM1-PM8 compounds
- Inputs:
  - `pm_kit/out/compounds.csv` · fbae690f60de · 611 eligible structures
  - `analysis/putida/scripts/10_descriptors.py` · 9982243d714e · protocol code, imported unmodified
- Command: `python pm_kit/scripts/04_descriptors.py --workers 9`
- Outputs:
  - `pm_kit/out/descriptors_morfeus_v2.csv` · c3463a3f3a1a · 611 rows
  - `pm_kit/out/descriptors_failures.csv` · 31534a157296 · 0 failed, 0 not computed
- Notes: 133 rows reuse a manuscript checkpoint (identical pH 7 species); 7.9 CPU-h recorded in checkpoints; window 10.0 kcal/mol, max 50 xTB conformers.

## T-018 · 2026-11-25 · Workbook (step 06)
- Goal: the Excel deliverable: reference sheets plus paste-in sheets
- Inputs:
  - `pm_kit/out/wells.csv` · f07c98b19138
  - `pm_kit/out/well_compound.csv` · 05d3523eb62e
  - `pm_kit/out/compounds.csv` · fbae690f60de
  - `pm_kit/out/descriptors_morfeus_v2.csv` · c3463a3f3a1a
  - `pm_kit/out/features_rdkit2d.csv` · 45a400d893cf
  - `pm_kit/out/descriptor_dictionary.csv` · eeb08950eb3f
  - `pm_kit/out/review_queue.csv` · 100e387f2284
- Command: `python pm_kit/scripts/06_workbook.py --example`
- Outputs:
  - `pm_kit/out/pm_kit_template.xlsx` · 21a034abd7ef · 960 wells; 720/755 in-scope wells with descriptors
  - `pm_kit/input/example_ECOLI_SCEREVISIAE.xlsx` · 8525a425d59a · ECOLI + SCEREVISIAE from PM data/phenotypes.csv
- Notes: 611 MORFEUS rows, 611 RDKit-2D rows, 54 review rows.

## T-019 · 2026-11-25 · Ingest pasted calls (step 10)
- Goal: turn a filled workbook into one label table per organism
- Inputs:
  - `pm_kit/input/example_ECOLI_SCEREVISIAE.xlsx` · 8525a425d59a · filled workbook
  - `pm_kit/out/wells.csv` · f07c98b19138
  - `pm_kit/out/well_compound.csv` · 05d3523eb62e
- Command: `python pm_kit/scripts/10_ingest.py example_ECOLI_SCEREVISIAE.xlsx`
- Outputs:
  - `pm_kit/out/organisms/ECOLI/labels.csv` · 4dfc9b933aae · ECOLI: 144 grow / 141 no-grow
  - `pm_kit/out/organisms/SCEREVISIAE/labels.csv` · cfe50958fd37 · SCEREVISIAE: 139 grow / 240 no-grow
- Notes: Blank = not tested; weak kept as unknown.

## T-020 · 2026-11-25 · Models for ECOLI / Carbon (step 11)
- Goal: grouped-CV baselines on precomputed descriptors
- Inputs:
  - `pm_kit/out/organisms/ECOLI/labels.csv` · 4dfc9b933aae
  - `pm_kit/out/descriptors_morfeus_v2.csv` · c3463a3f3a1a
  - `pm_kit/out/features_rdkit2d.csv` · 45a400d893cf
- Command: `python pm_kit/scripts/11_model.py --organism ECOLI --repeats 1 --permutations 0`
- Outputs:
  - `pm_kit/out/organisms/ECOLI/model_Carbon/metrics.csv` · 2541d8e34631
  - `pm_kit/out/organisms/ECOLI/model_Carbon/oof.csv` · d5fac9c0c6d5
  - `pm_kit/out/organisms/ECOLI/model_Carbon/predictions.csv` · 1e76fccad5c3
  - `pm_kit/out/organisms/ECOLI/model_Carbon/report.md` · c6be96640bbf
- Notes: 178 compounds (86/92); 1x5 grouped folds; seed 20261125; 0 label permutations

## T-021 · 2026-11-25 · Models for SCEREVISIAE / Carbon (step 11)
- Goal: grouped-CV baselines on precomputed descriptors
- Inputs:
  - `pm_kit/out/organisms/SCEREVISIAE/labels.csv` · cfe50958fd37
  - `pm_kit/out/descriptors_morfeus_v2.csv` · c3463a3f3a1a
  - `pm_kit/out/features_rdkit2d.csv` · 45a400d893cf
- Command: `python pm_kit/scripts/11_model.py --organism SCEREVISIAE`
- Outputs:
  - `pm_kit/out/organisms/SCEREVISIAE/model_Carbon/metrics.csv` · 86b04ea016e4
  - `pm_kit/out/organisms/SCEREVISIAE/model_Carbon/oof.csv` · e95f4bbea1cc
  - `pm_kit/out/organisms/SCEREVISIAE/model_Carbon/predictions.csv` · c4fb1afdc8bc
  - `pm_kit/out/organisms/SCEREVISIAE/model_Carbon/report.md` · 18b4f562c166
- Notes: 178 compounds (26/152); 5x5 grouped folds; seed 20261125; 20 label permutations

## T-022 · 2026-11-25 · Models for ECOLI / Carbon (step 11)
- Goal: grouped-CV baselines on precomputed descriptors
- Inputs:
  - `pm_kit/out/organisms/ECOLI/labels.csv` · 4dfc9b933aae
  - `pm_kit/out/descriptors_morfeus_v2.csv` · c3463a3f3a1a
  - `pm_kit/out/features_rdkit2d.csv` · 45a400d893cf
- Command: `python pm_kit/scripts/11_model.py --organism ECOLI`
- Outputs:
  - `pm_kit/out/organisms/ECOLI/model_Carbon/metrics.csv` · d75db1a6bb3f
  - `pm_kit/out/organisms/ECOLI/model_Carbon/oof.csv` · c0e6051d00be
  - `pm_kit/out/organisms/ECOLI/model_Carbon/predictions.csv` · 5322af1b40c7
  - `pm_kit/out/organisms/ECOLI/model_Carbon/report.md` · 6ca83ba6846d
- Notes: 178 compounds (86/92); 5x5 grouped folds; seed 20261125; 20 label permutations

## T-023 · 2026-11-25 · Open-chain sugar forms (step 07)
- Goal: an alternative descriptor set with reducing sugars in their open-chain form
- Inputs:
  - `pm_kit/out/compounds.csv` · fbae690f60de · cyclic primary structures
  - `pm_kit/data/resolved_raw.json` · 8b4699b192ec · database records used as the check
- Command: `python pm_kit/scripts/07_sugar_forms.py --workers 9`
- Outputs:
  - `pm_kit/out/sugar_forms.csv` · c0df3232f004 · 44 sugars
  - `pm_kit/out/descriptors_morfeus_v2_openchain.csv` · fdff86295c40 · 42 rows, 0 failed
  - `pm_kit/out/features_rdkit2d_openchain.csv` · e4e8d047825a · 42 rows
- Notes: Ring opening at the single hemiacetal carbon; 22/44 confirmed against a database open-chain record, none contradicted. 22 MORFEUS rows reuse a manuscript checkpoint. descriptastorus 2.8.0.

## T-024 · 2026-11-25 · Ingest pasted calls (step 10)
- Goal: turn a filled workbook into one label table per organism
- Inputs:
  - `pm_kit/input/example_ECOLI_SCEREVISIAE.xlsx` · 8525a425d59a · filled workbook
  - `pm_kit/out/wells.csv` · f07c98b19138
  - `pm_kit/out/well_compound.csv` · 05d3523eb62e
- Command: `python pm_kit/scripts/10_ingest.py example_ECOLI_SCEREVISIAE.xlsx`
- Outputs:
  - `pm_kit/out/organisms/ECOLI/labels.csv` · 4dfc9b933aae · ECOLI: 144 grow / 141 no-grow
  - `pm_kit/out/organisms/SCEREVISIAE/labels.csv` · cfe50958fd37 · SCEREVISIAE: 139 grow / 240 no-grow
- Notes: Blank = not tested; weak kept as unknown.

## T-025 · 2026-11-25 · Models for SCEREVISIAE / Carbon (step 11)
- Goal: grouped-CV baselines on precomputed descriptors
- Inputs:
  - `pm_kit/out/organisms/SCEREVISIAE/labels.csv` · cfe50958fd37
  - `pm_kit/out/descriptors_morfeus_v2.csv` · c3463a3f3a1a
  - `pm_kit/out/features_rdkit2d.csv` · 45a400d893cf
- Command: `python pm_kit/scripts/11_model.py --organism SCEREVISIAE --sugar-form cyclic`
- Outputs:
  - `pm_kit/out/organisms/SCEREVISIAE/model_Carbon/metrics.csv` · 86b04ea016e4
  - `pm_kit/out/organisms/SCEREVISIAE/model_Carbon/oof.csv` · fac225c2b779
  - `pm_kit/out/organisms/SCEREVISIAE/model_Carbon/predictions.csv` · 8a4d166efce5
  - `pm_kit/out/organisms/SCEREVISIAE/model_Carbon/report.md` · 027b2301a111
- Notes: 178 compounds (26/152); 5x5 grouped folds; seed 20261125; 20 label permutations

## T-026 · 2026-11-25 · Models for ECOLI / Carbon (step 11)
- Goal: grouped-CV baselines on precomputed descriptors
- Inputs:
  - `pm_kit/out/organisms/ECOLI/labels.csv` · 4dfc9b933aae
  - `pm_kit/out/descriptors_morfeus_v2.csv` · c3463a3f3a1a
  - `pm_kit/out/features_rdkit2d.csv` · 45a400d893cf
- Command: `python pm_kit/scripts/11_model.py --organism ECOLI --sugar-form cyclic`
- Outputs:
  - `pm_kit/out/organisms/ECOLI/model_Carbon/metrics.csv` · d75db1a6bb3f
  - `pm_kit/out/organisms/ECOLI/model_Carbon/oof.csv` · b3835019ab8e
  - `pm_kit/out/organisms/ECOLI/model_Carbon/predictions.csv` · a60085f31565
  - `pm_kit/out/organisms/ECOLI/model_Carbon/report.md` · 0af4dd8ac5f0
- Notes: 178 compounds (86/92); 5x5 grouped folds; seed 20261125; 20 label permutations

## T-027 · 2026-11-25 · Open-chain sugar forms (step 07)
- Goal: an alternative descriptor set with reducing sugars in their open-chain form
- Inputs:
  - `pm_kit/out/compounds.csv` · fbae690f60de · cyclic primary structures
  - `pm_kit/data/resolved_raw.json` · 8b4699b192ec · database records used as the check
- Command: `python pm_kit/scripts/07_sugar_forms.py --workers 4`
- Outputs:
  - `pm_kit/out/sugar_forms.csv` · c0df3232f004 · 44 sugars
  - `pm_kit/out/descriptors_morfeus_v2_openchain.csv` · fdff86295c40 · 42 rows, 0 failed
  - `pm_kit/out/features_rdkit2d_openchain.csv` · e4e8d047825a · 42 rows
- Notes: Ring opening at the single hemiacetal carbon; 22/44 confirmed against a database open-chain record, none contradicted. 22 MORFEUS rows reuse a manuscript checkpoint. descriptastorus 2.8.0.

## T-028 · 2026-11-25 · Workbook (step 06)
- Goal: the Excel deliverable: reference sheets plus paste-in sheets
- Inputs:
  - `pm_kit/out/wells.csv` · f07c98b19138
  - `pm_kit/out/well_compound.csv` · 05d3523eb62e
  - `pm_kit/out/compounds.csv` · fbae690f60de
  - `pm_kit/out/descriptors_morfeus_v2.csv` · c3463a3f3a1a
  - `pm_kit/out/features_rdkit2d.csv` · 45a400d893cf
  - `pm_kit/out/sugar_forms.csv` · c0df3232f004
  - `pm_kit/out/descriptors_morfeus_v2_openchain.csv` · fdff86295c40
  - `pm_kit/out/features_rdkit2d_openchain.csv` · e4e8d047825a
  - `pm_kit/out/descriptor_dictionary.csv` · eeb08950eb3f
  - `pm_kit/out/review_queue.csv` · 100e387f2284
- Command: `python pm_kit/scripts/06_workbook.py --example`
- Outputs:
  - `pm_kit/out/pm_kit_template.xlsx` · f3a51656bd36 · 960 wells; 720/755 in-scope wells with descriptors
  - `pm_kit/input/example_ECOLI_SCEREVISIAE.xlsx` · ac36baa59a7b · ECOLI + SCEREVISIAE from PM data/phenotypes.csv
- Notes: 611 MORFEUS rows, 611 RDKit-2D rows, 54 review rows.

## T-029 · 2026-11-25 · Ingest pasted calls (step 10)
- Goal: turn a filled workbook into one label table per organism
- Inputs:
  - `pm_kit/input/example_ECOLI_SCEREVISIAE.xlsx` · ac36baa59a7b · filled workbook
  - `pm_kit/out/wells.csv` · f07c98b19138
  - `pm_kit/out/well_compound.csv` · 05d3523eb62e
- Command: `python pm_kit/scripts/10_ingest.py example_ECOLI_SCEREVISIAE.xlsx`
- Outputs:
  - `pm_kit/out/organisms/ECOLI/labels.csv` · 4dfc9b933aae · ECOLI: 144 grow / 141 no-grow
  - `pm_kit/out/organisms/SCEREVISIAE/labels.csv` · cfe50958fd37 · SCEREVISIAE: 139 grow / 240 no-grow
- Notes: Blank = not tested; weak kept as unknown.

## T-030 · 2026-11-25 · Models for SCEREVISIAE / Carbon_opensugars (step 11)
- Goal: grouped-CV baselines on precomputed descriptors
- Inputs:
  - `pm_kit/out/organisms/SCEREVISIAE/labels.csv` · cfe50958fd37
  - `pm_kit/out/descriptors_morfeus_v2.csv` · c3463a3f3a1a
  - `pm_kit/out/features_rdkit2d.csv` · 45a400d893cf
- Command: `python pm_kit/scripts/11_model.py --organism SCEREVISIAE --sugar-form open`
- Outputs:
  - `pm_kit/out/organisms/SCEREVISIAE/model_Carbon_opensugars/metrics.csv` · 817911b6af84
  - `pm_kit/out/organisms/SCEREVISIAE/model_Carbon_opensugars/oof.csv` · d5ce741cd261
  - `pm_kit/out/organisms/SCEREVISIAE/model_Carbon_opensugars/predictions.csv` · 383dfb0a2345
  - `pm_kit/out/organisms/SCEREVISIAE/model_Carbon_opensugars/report.md` · 418948a9101e
- Notes: 178 compounds (26/152); 5x5 grouped folds; seed 20261125; 20 label permutations

## T-031 · 2026-11-25 · Models for SCEREVISIAE / Carbon (step 11)
- Goal: grouped-CV baselines on precomputed descriptors
- Inputs:
  - `pm_kit/out/organisms/SCEREVISIAE/labels.csv` · cfe50958fd37
  - `pm_kit/out/descriptors_morfeus_v2.csv` · c3463a3f3a1a
  - `pm_kit/out/features_rdkit2d.csv` · 45a400d893cf
- Command: `python pm_kit/scripts/11_model.py --organism SCEREVISIAE --sugar-form cyclic`
- Outputs:
  - `pm_kit/out/organisms/SCEREVISIAE/model_Carbon/metrics.csv` · 86b04ea016e4
  - `pm_kit/out/organisms/SCEREVISIAE/model_Carbon/oof.csv` · 4bc915e4b7c4
  - `pm_kit/out/organisms/SCEREVISIAE/model_Carbon/predictions.csv` · ccd7c74c42aa
  - `pm_kit/out/organisms/SCEREVISIAE/model_Carbon/report.md` · 027b2301a111
- Notes: 178 compounds (26/152); 5x5 grouped folds; seed 20261125; 20 label permutations

## T-032 · 2026-11-25 · Models for ECOLI / Carbon (step 11)
- Goal: grouped-CV baselines on precomputed descriptors
- Inputs:
  - `pm_kit/out/organisms/ECOLI/labels.csv` · 4dfc9b933aae
  - `pm_kit/out/descriptors_morfeus_v2.csv` · c3463a3f3a1a
  - `pm_kit/out/features_rdkit2d.csv` · 45a400d893cf
- Command: `python pm_kit/scripts/11_model.py --organism ECOLI --sugar-form cyclic`
- Outputs:
  - `pm_kit/out/organisms/ECOLI/model_Carbon/metrics.csv` · d75db1a6bb3f
  - `pm_kit/out/organisms/ECOLI/model_Carbon/oof.csv` · fc6dd8665485
  - `pm_kit/out/organisms/ECOLI/model_Carbon/predictions.csv` · a71f2cd9fc09
  - `pm_kit/out/organisms/ECOLI/model_Carbon/report.md` · 0af4dd8ac5f0
- Notes: 178 compounds (86/92); 5x5 grouped folds; seed 20261125; 20 label permutations

## T-033 · 2026-11-25 · Models for ECOLI / Carbon_opensugars (step 11)
- Goal: grouped-CV baselines on precomputed descriptors
- Inputs:
  - `pm_kit/out/organisms/ECOLI/labels.csv` · 4dfc9b933aae
  - `pm_kit/out/descriptors_morfeus_v2.csv` · c3463a3f3a1a
  - `pm_kit/out/features_rdkit2d.csv` · 45a400d893cf
- Command: `python pm_kit/scripts/11_model.py --organism ECOLI --sugar-form open`
- Outputs:
  - `pm_kit/out/organisms/ECOLI/model_Carbon_opensugars/metrics.csv` · d767b19ff9ff
  - `pm_kit/out/organisms/ECOLI/model_Carbon_opensugars/oof.csv` · faca13fb079c
  - `pm_kit/out/organisms/ECOLI/model_Carbon_opensugars/predictions.csv` · 24debb7622a4
  - `pm_kit/out/organisms/ECOLI/model_Carbon_opensugars/report.md` · c1771a12785f
- Notes: 178 compounds (86/92); 5x5 grouped folds; seed 20261125; 20 label permutations

## T-034 · 2026-11-29 · Audit (step 12)
- Goal: check wells, coverage, structures, descriptors and labels
- Inputs:
  - `pm_kit/out/wells.csv` · f07c98b19138
  - `pm_kit/out/compounds.csv` · fbae690f60de
  - `pm_kit/out/well_compound.csv` · 05d3523eb62e
  - `pm_kit/out/descriptors_morfeus_v2.csv` · c3463a3f3a1a
  - `pm_kit/out/features_rdkit2d.csv` · 45a400d893cf
  - `pm_kit/out/pm_kit_template.xlsx` · f3a51656bd36
- Command: `python pm_kit/scripts/12_audit.py --pdf-text <Rev. E text>`
- Outputs:
  - `pm_kit/out/audit_report.md` · 6fd83895d151 · 28 pass, 6 fail, 5 notes
- Notes: none

## T-035 · 2026-11-29 · Audit (step 12)
- Goal: check wells, coverage, structures, descriptors and labels
- Inputs:
  - `pm_kit/out/wells.csv` · f07c98b19138
  - `pm_kit/out/compounds.csv` · fbae690f60de
  - `pm_kit/out/well_compound.csv` · 05d3523eb62e
  - `pm_kit/out/descriptors_morfeus_v2.csv` · c3463a3f3a1a
  - `pm_kit/out/features_rdkit2d.csv` · 45a400d893cf
  - `pm_kit/out/pm_kit_template.xlsx` · f3a51656bd36
- Command: `python pm_kit/scripts/12_audit.py --pdf-text <Rev. E text>`
- Outputs:
  - `pm_kit/out/audit_report.md` · a313bc2bfe02 · 31 pass, 3 fail, 5 notes
- Notes: none

## T-036 · 2026-11-29 · Audit (step 12)
- Goal: check wells, coverage, structures, descriptors and labels
- Inputs:
  - `pm_kit/out/wells.csv` · f07c98b19138
  - `pm_kit/out/compounds.csv` · fbae690f60de
  - `pm_kit/out/well_compound.csv` · 05d3523eb62e
  - `pm_kit/out/descriptors_morfeus_v2.csv` · c3463a3f3a1a
  - `pm_kit/out/features_rdkit2d.csv` · 45a400d893cf
  - `pm_kit/out/pm_kit_template.xlsx` · f3a51656bd36
- Command: `python pm_kit/scripts/12_audit.py --pdf-text <Rev. E text>`
- Outputs:
  - `pm_kit/out/audit_report.md` · 759c82090117 · 32 pass, 2 fail, 5 notes
- Notes: none

## T-037 · 2026-11-29 · Audit (step 12)
- Goal: check wells, coverage, structures, descriptors and labels
- Inputs:
  - `pm_kit/out/wells.csv` · f07c98b19138
  - `pm_kit/out/compounds.csv` · fbae690f60de
  - `pm_kit/out/well_compound.csv` · 05d3523eb62e
  - `pm_kit/out/descriptors_morfeus_v2.csv` · c3463a3f3a1a
  - `pm_kit/out/features_rdkit2d.csv` · 45a400d893cf
  - `pm_kit/out/pm_kit_template.xlsx` · f3a51656bd36
- Command: `python pm_kit/scripts/12_audit.py --pdf-text <Rev. E text>`
- Outputs:
  - `pm_kit/out/audit_report.md` · 23bde7249b00 · 33 pass, 2 fail, 5 notes
- Notes: none

## T-038 · 2026-11-29 · Compound table (step 03)
- Goal: one adjudicated structure per compound, with route agreement
- Inputs:
  - `pm_kit/data/resolved_raw.json` · 8b4699b192ec
  - `pm_kit/data/manual_structures.csv` · d936d11191d9
  - `pm_kit/out/wells.csv` · f07c98b19138
  - `analysis/putida/out/dataset_combined.csv` · fd853094d0e1 · cross-reference only
- Command: `python pm_kit/scripts/03_compounds.py`
- Outputs:
  - `pm_kit/out/compounds.csv` · 8064540ce8b3 · 642 rows, 612 descriptor-eligible
  - `pm_kit/out/well_compound.csv` · c3c1a9dd0266 · 755 wells
  - `pm_kit/out/review_queue.csv` · bb1fdc6b537d · 60 rows
- Notes: Confidence among eligible: {'A': 596, 'B': 9, 'D': 7}. Classes: {'organic': 612, 'inorganic': 13, 'polymer': 12, 'mixture': 2, 'metal_complex': 2, 'disputed_label': 1}. 131 eligible structures are also in the P. putida manuscript set.

## T-039 · 2026-11-29 · RDKit-2D features (step 05)
- Goal: the manuscript ladder's 200-column 2D block for the same compounds
- Inputs:
  - `pm_kit/out/compounds.csv` · 8064540ce8b3 · 612 eligible structures
- Command: `python pm_kit/scripts/05_rdkit2d.py`
- Outputs:
  - `pm_kit/out/features_rdkit2d.csv` · 9475c6243f66 · 612 x 200
  - `pm_kit/out/descriptor_dictionary.csv` · eeb08950eb3f · 239 feature definitions
- Notes: descriptastorus 2.8.0 in the chemprop env; 0 rows flagged not ok.

## T-040 · 2026-11-29 · MORFEUS v2 descriptors (step 04)
- Goal: Boltzmann-weighted 3D/xTB descriptors under the manuscript protocol, for the PM1-PM8 compounds
- Inputs:
  - `pm_kit/out/compounds.csv` · 8064540ce8b3 · 612 eligible structures
  - `analysis/putida/scripts/10_descriptors.py` · 9982243d714e · protocol code, imported unmodified
- Command: `python pm_kit/scripts/04_descriptors.py --workers 9`
- Outputs:
  - `pm_kit/out/descriptors_morfeus_v2.csv` · ee685267afc5 · 612 rows
  - `pm_kit/out/descriptors_failures.csv` · 31534a157296 · 0 failed, 0 not computed
- Notes: 135 rows reuse a manuscript checkpoint (identical pH 7 species); 7.92 CPU-h recorded in checkpoints; window 10.0 kcal/mol, max 50 xTB conformers.

## T-041 · 2026-11-29 · Open-chain sugar forms (step 07)
- Goal: an alternative descriptor set with reducing sugars in their open-chain form
- Inputs:
  - `pm_kit/out/compounds.csv` · 8064540ce8b3 · cyclic primary structures
  - `pm_kit/data/resolved_raw.json` · 8b4699b192ec · database records used as the check
- Command: `python pm_kit/scripts/07_sugar_forms.py --workers 9`
- Outputs:
  - `pm_kit/out/sugar_forms.csv` · b3ca9d5c5fec · 44 sugars
  - `pm_kit/out/descriptors_morfeus_v2_openchain.csv` · fdff86295c40 · 42 rows, 0 failed
  - `pm_kit/out/features_rdkit2d_openchain.csv` · e4e8d047825a · 42 rows
- Notes: Ring opening at the single hemiacetal carbon; 22/44 confirmed against a database open-chain record, none contradicted. 22 MORFEUS rows reuse a manuscript checkpoint. descriptastorus 2.8.0.

## T-042 · 2026-11-29 · Workbook (step 06)
- Goal: the Excel deliverable: reference sheets plus paste-in sheets
- Inputs:
  - `pm_kit/out/wells.csv` · f07c98b19138
  - `pm_kit/out/well_compound.csv` · c3c1a9dd0266
  - `pm_kit/out/compounds.csv` · 8064540ce8b3
  - `pm_kit/out/descriptors_morfeus_v2.csv` · ee685267afc5
  - `pm_kit/out/features_rdkit2d.csv` · 9475c6243f66
  - `pm_kit/out/sugar_forms.csv` · b3ca9d5c5fec
  - `pm_kit/out/descriptors_morfeus_v2_openchain.csv` · fdff86295c40
  - `pm_kit/out/features_rdkit2d_openchain.csv` · e4e8d047825a
  - `pm_kit/out/descriptor_dictionary.csv` · eeb08950eb3f
  - `pm_kit/out/review_queue.csv` · bb1fdc6b537d
- Command: `python pm_kit/scripts/06_workbook.py --example`
- Outputs:
  - `pm_kit/out/pm_kit_template.xlsx` · 0ee471c25eab · 960 wells; 720/755 in-scope wells with descriptors
  - `pm_kit/input/example_ECOLI_SCEREVISIAE.xlsx` · 6f9b75a05568 · ECOLI + SCEREVISIAE from PM data/phenotypes.csv
- Notes: 612 MORFEUS rows, 612 RDKit-2D rows, 60 review rows.

## T-043 · 2026-11-29 · Ingest pasted calls (step 10)
- Goal: turn a filled workbook into one label table per organism
- Inputs:
  - `pm_kit/input/example_ECOLI_SCEREVISIAE.xlsx` · 6f9b75a05568 · filled workbook
  - `pm_kit/out/wells.csv` · f07c98b19138
  - `pm_kit/out/well_compound.csv` · c3c1a9dd0266
- Command: `python pm_kit/scripts/10_ingest.py example_ECOLI_SCEREVISIAE.xlsx`
- Outputs:
  - `pm_kit/out/organisms/ECOLI/labels.csv` · 05594218a158 · ECOLI: 144 grow / 141 no-grow
  - `pm_kit/out/organisms/SCEREVISIAE/labels.csv` · 7fdde02db883 · SCEREVISIAE: 139 grow / 240 no-grow
- Notes: Blank = not tested; weak kept as unknown.

## T-044 · 2026-11-29 · Models for SCEREVISIAE / Carbon (step 11)
- Goal: grouped-CV baselines on precomputed descriptors
- Inputs:
  - `pm_kit/out/organisms/SCEREVISIAE/labels.csv` · 7fdde02db883
  - `pm_kit/out/descriptors_morfeus_v2.csv` · ee685267afc5
  - `pm_kit/out/features_rdkit2d.csv` · 9475c6243f66
- Command: `python pm_kit/scripts/11_model.py --organism SCEREVISIAE --sugar-form cyclic`
- Outputs:
  - `pm_kit/out/organisms/SCEREVISIAE/model_Carbon/metrics.csv` · 15d4f2c47c37
  - `pm_kit/out/organisms/SCEREVISIAE/model_Carbon/oof.csv` · 65d7e3ea4eca
  - `pm_kit/out/organisms/SCEREVISIAE/model_Carbon/predictions.csv` · 1a32969ac323
  - `pm_kit/out/organisms/SCEREVISIAE/model_Carbon/report.md` · 7d3bebbd5e7d
- Notes: 179 compounds (26/153); 5x5 grouped folds; seed 20261125; 20 label permutations

## T-045 · 2026-11-29 · Models for ECOLI / Carbon (step 11)
- Goal: grouped-CV baselines on precomputed descriptors
- Inputs:
  - `pm_kit/out/organisms/ECOLI/labels.csv` · 05594218a158
  - `pm_kit/out/descriptors_morfeus_v2.csv` · ee685267afc5
  - `pm_kit/out/features_rdkit2d.csv` · 9475c6243f66
- Command: `python pm_kit/scripts/11_model.py --organism ECOLI --sugar-form cyclic`
- Outputs:
  - `pm_kit/out/organisms/ECOLI/model_Carbon/metrics.csv` · 975603647fad
  - `pm_kit/out/organisms/ECOLI/model_Carbon/oof.csv` · 544f54570f4c
  - `pm_kit/out/organisms/ECOLI/model_Carbon/predictions.csv` · 1354746b0566
  - `pm_kit/out/organisms/ECOLI/model_Carbon/report.md` · c213a2eb3458
- Notes: 179 compounds (86/93); 5x5 grouped folds; seed 20261125; 20 label permutations

## T-046 · 2026-11-29 · Models for SCEREVISIAE / Carbon_opensugars (step 11)
- Goal: grouped-CV baselines on precomputed descriptors
- Inputs:
  - `pm_kit/out/organisms/SCEREVISIAE/labels.csv` · 7fdde02db883
  - `pm_kit/out/descriptors_morfeus_v2.csv` · ee685267afc5
  - `pm_kit/out/features_rdkit2d.csv` · 9475c6243f66
- Command: `python pm_kit/scripts/11_model.py --organism SCEREVISIAE --sugar-form open`
- Outputs:
  - `pm_kit/out/organisms/SCEREVISIAE/model_Carbon_opensugars/metrics.csv` · 93cef4d5e794
  - `pm_kit/out/organisms/SCEREVISIAE/model_Carbon_opensugars/oof.csv` · fffb41c60fc8
  - `pm_kit/out/organisms/SCEREVISIAE/model_Carbon_opensugars/predictions.csv` · 1e38d08534f3
  - `pm_kit/out/organisms/SCEREVISIAE/model_Carbon_opensugars/report.md` · 78c4c9f224bb
- Notes: 179 compounds (26/153); 5x5 grouped folds; seed 20261125; 20 label permutations

## T-047 · 2026-11-29 · Models for ECOLI / Carbon_opensugars (step 11)
- Goal: grouped-CV baselines on precomputed descriptors
- Inputs:
  - `pm_kit/out/organisms/ECOLI/labels.csv` · 05594218a158
  - `pm_kit/out/descriptors_morfeus_v2.csv` · ee685267afc5
  - `pm_kit/out/features_rdkit2d.csv` · 9475c6243f66
- Command: `python pm_kit/scripts/11_model.py --organism ECOLI --sugar-form open`
- Outputs:
  - `pm_kit/out/organisms/ECOLI/model_Carbon_opensugars/metrics.csv` · 4a41627023fa
  - `pm_kit/out/organisms/ECOLI/model_Carbon_opensugars/oof.csv` · 511f35de1f99
  - `pm_kit/out/organisms/ECOLI/model_Carbon_opensugars/predictions.csv` · 5e6f8aee2adc
  - `pm_kit/out/organisms/ECOLI/model_Carbon_opensugars/report.md` · 5dd922444f62
- Notes: 179 compounds (86/93); 5x5 grouped folds; seed 20261125; 20 label permutations

## T-048 · 2026-11-29 · Audit (step 12)
- Goal: check wells, coverage, structures, descriptors and labels
- Inputs:
  - `pm_kit/out/wells.csv` · f07c98b19138
  - `pm_kit/out/compounds.csv` · 8064540ce8b3
  - `pm_kit/out/well_compound.csv` · c3c1a9dd0266
  - `pm_kit/out/descriptors_morfeus_v2.csv` · ee685267afc5
  - `pm_kit/out/features_rdkit2d.csv` · 9475c6243f66
  - `pm_kit/out/pm_kit_template.xlsx` · 0ee471c25eab
- Command: `python pm_kit/scripts/12_audit.py --pdf-text <Rev. E text> --recompute 6`
- Outputs:
  - `pm_kit/out/audit_report.md` · d6bd5a352377 · 36 pass, 0 fail, 7 notes
- Notes: none

## T-049 · 2026-11-29 · Compound table (step 03)
- Goal: one adjudicated structure per compound, with route agreement
- Inputs:
  - `pm_kit/data/resolved_raw.json` · 8b4699b192ec
  - `pm_kit/data/manual_structures.csv` · f1ced8210489
  - `pm_kit/out/wells.csv` · f07c98b19138
  - `analysis/putida/out/dataset_combined.csv` · fd853094d0e1 · cross-reference only
- Command: `python pm_kit/scripts/03_compounds.py`
- Outputs:
  - `pm_kit/out/compounds.csv` · 65ddc59eeb8f · 642 rows, 612 descriptor-eligible
  - `pm_kit/out/well_compound.csv` · e8fa7ff6232e · 755 wells
  - `pm_kit/out/review_queue.csv` · 2001ea26c45a · 61 rows
- Notes: Confidence among eligible: {'A': 597, 'B': 8, 'D': 7}. Classes: {'organic': 612, 'inorganic': 13, 'polymer': 12, 'mixture': 2, 'metal_complex': 2, 'disputed_label': 1}. 130 eligible structures are also in the P. putida manuscript set.

## T-050 · 2026-11-29 · MORFEUS v2 descriptors (step 04)
- Goal: Boltzmann-weighted 3D/xTB descriptors under the manuscript protocol, for the PM1-PM8 compounds
- Inputs:
  - `pm_kit/out/compounds.csv` · 65ddc59eeb8f · 612 eligible structures
  - `analysis/putida/scripts/10_descriptors.py` · 9982243d714e · protocol code, imported unmodified
- Command: `python pm_kit/scripts/04_descriptors.py --workers 4`
- Outputs:
  - `pm_kit/out/descriptors_morfeus_v2.csv` · b096097aaffa · 612 rows
  - `pm_kit/out/descriptors_failures.csv` · 31534a157296 · 0 failed, 0 not computed
- Notes: 134 rows reuse a manuscript checkpoint (identical pH 7 species); 7.92 CPU-h recorded in checkpoints; window 10.0 kcal/mol, max 50 xTB conformers.

## T-051 · 2026-11-29 · RDKit-2D features (step 05)
- Goal: the manuscript ladder's 200-column 2D block for the same compounds
- Inputs:
  - `pm_kit/out/compounds.csv` · 65ddc59eeb8f · 612 eligible structures
- Command: `python pm_kit/scripts/05_rdkit2d.py`
- Outputs:
  - `pm_kit/out/features_rdkit2d.csv` · 49efbb7c8d38 · 612 x 200
  - `pm_kit/out/descriptor_dictionary.csv` · eeb08950eb3f · 239 feature definitions
- Notes: descriptastorus 2.8.0 in the chemprop env; 0 rows flagged not ok.

## T-052 · 2026-11-29 · Open-chain sugar forms (step 07)
- Goal: an alternative descriptor set with reducing sugars in their open-chain form
- Inputs:
  - `pm_kit/out/compounds.csv` · 65ddc59eeb8f · cyclic primary structures
  - `pm_kit/data/resolved_raw.json` · 8b4699b192ec · database records used as the check
- Command: `python pm_kit/scripts/07_sugar_forms.py --workers 4`
- Outputs:
  - `pm_kit/out/sugar_forms.csv` · b3ca9d5c5fec · 44 sugars
  - `pm_kit/out/descriptors_morfeus_v2_openchain.csv` · fdff86295c40 · 42 rows, 0 failed
  - `pm_kit/out/features_rdkit2d_openchain.csv` · e4e8d047825a · 42 rows
- Notes: Ring opening at the single hemiacetal carbon; 22/44 confirmed against a database open-chain record, none contradicted. 22 MORFEUS rows reuse a manuscript checkpoint. descriptastorus 2.8.0.

## T-053 · 2026-11-29 · Workbook (step 06)
- Goal: the Excel deliverable: reference sheets plus paste-in sheets
- Inputs:
  - `pm_kit/out/wells.csv` · f07c98b19138
  - `pm_kit/out/well_compound.csv` · e8fa7ff6232e
  - `pm_kit/out/compounds.csv` · 65ddc59eeb8f
  - `pm_kit/out/descriptors_morfeus_v2.csv` · b096097aaffa
  - `pm_kit/out/features_rdkit2d.csv` · 49efbb7c8d38
  - `pm_kit/out/sugar_forms.csv` · b3ca9d5c5fec
  - `pm_kit/out/descriptors_morfeus_v2_openchain.csv` · fdff86295c40
  - `pm_kit/out/features_rdkit2d_openchain.csv` · e4e8d047825a
  - `pm_kit/out/descriptor_dictionary.csv` · eeb08950eb3f
  - `pm_kit/out/review_queue.csv` · 2001ea26c45a
- Command: `python pm_kit/scripts/06_workbook.py --example`
- Outputs:
  - `pm_kit/out/pm_kit_template.xlsx` · d6002ca25121 · 960 wells; 720/755 in-scope wells with descriptors
  - `pm_kit/input/example_ECOLI_SCEREVISIAE.xlsx` · c34e1fe2cf1c · ECOLI + SCEREVISIAE from PM data/phenotypes.csv
- Notes: 612 MORFEUS rows, 612 RDKit-2D rows, 61 review rows.

## T-054 · 2026-11-29 · Ingest pasted calls (step 10)
- Goal: turn a filled workbook into one label table per organism
- Inputs:
  - `pm_kit/input/example_ECOLI_SCEREVISIAE.xlsx` · c34e1fe2cf1c · filled workbook
  - `pm_kit/out/wells.csv` · f07c98b19138
  - `pm_kit/out/well_compound.csv` · e8fa7ff6232e
- Command: `python pm_kit/scripts/10_ingest.py example_ECOLI_SCEREVISIAE.xlsx`
- Outputs:
  - `pm_kit/out/organisms/ECOLI/labels.csv` · aa1f04df4575 · ECOLI: 144 grow / 141 no-grow
  - `pm_kit/out/organisms/SCEREVISIAE/labels.csv` · 2f319e188d17 · SCEREVISIAE: 139 grow / 240 no-grow
- Notes: Blank = not tested; weak kept as unknown.

## T-055 · 2026-11-29 · Audit (step 12)
- Goal: check wells, coverage, structures, descriptors and labels
- Inputs:
  - `pm_kit/out/wells.csv` · f07c98b19138
  - `pm_kit/out/compounds.csv` · 65ddc59eeb8f
  - `pm_kit/out/well_compound.csv` · e8fa7ff6232e
  - `pm_kit/out/descriptors_morfeus_v2.csv` · b096097aaffa
  - `pm_kit/out/features_rdkit2d.csv` · 49efbb7c8d38
  - `pm_kit/out/pm_kit_template.xlsx` · d6002ca25121
- Command: `python pm_kit/scripts/12_audit.py --pdf-text <Rev. E text>`
- Outputs:
  - `pm_kit/out/audit_report.md` · 7c22ce2c29d4 · 35 pass, 0 fail, 7 notes
- Notes: none

## T-056 · 2026-11-29 · Audit (step 12)
- Goal: check wells, coverage, structures, descriptors and labels
- Inputs:
  - `pm_kit/out/wells.csv` · f07c98b19138
  - `pm_kit/out/compounds.csv` · 65ddc59eeb8f
  - `pm_kit/out/well_compound.csv` · e8fa7ff6232e
  - `pm_kit/out/descriptors_morfeus_v2.csv` · b096097aaffa
  - `pm_kit/out/features_rdkit2d.csv` · 49efbb7c8d38
  - `pm_kit/out/pm_kit_template.xlsx` · d6002ca25121
- Command: `python pm_kit/scripts/12_audit.py --pdf-text <Rev. E text>`
- Outputs:
  - `pm_kit/out/audit_report.md` · fd3eee36ef6b · 35 pass, 0 fail, 7 notes
- Notes: none

## T-057 · 2026-11-29 · Flat well table (step 08)
- Goal: one CSV: every well with SMILES and pH 7 MORFEUS descriptors
- Inputs:
  - `pm_kit/out/wells.csv` · f07c98b19138
  - `pm_kit/out/well_compound.csv` · e8fa7ff6232e
  - `pm_kit/out/compounds.csv` · 65ddc59eeb8f
  - `pm_kit/out/descriptors_morfeus_v2.csv` · b096097aaffa
- Command: `python pm_kit/scripts/08_flat_table.py`
- Outputs:
  - `pm_kit/out/biolog_pm_wells_smiles_morfeus_ph7.csv` · 6d1f8176fedd · 960 wells, 720 with descriptors
- Notes: none

## T-058 · 2026-11-29 · Flat well table (step 08)
- Goal: one CSV: every well with SMILES, pH 7 MORFEUS and RDKit-2D descriptors
- Inputs:
  - `template_biolog/out/wells.csv` · f07c98b19138
  - `template_biolog/out/well_compound.csv` · e8fa7ff6232e
  - `template_biolog/out/compounds.csv` · 65ddc59eeb8f
  - `template_biolog/out/descriptors_morfeus_v2.csv` · b096097aaffa
  - `template_biolog/out/features_rdkit2d.csv` · 49efbb7c8d38
- Command: `python template_biolog/scripts/08_flat_table.py`
- Outputs:
  - `template_biolog/out/biolog_pm_wells_smiles_morfeus_ph7.csv` · 92e124998234 · 960 wells, 720 with descriptors
- Notes: none

## T-059 · 2026-11-29 · Flat well table (step 08)
- Goal: one CSV: every well with SMILES, pH 7 MORFEUS and RDKit-2D descriptors
- Inputs:
  - `template_biolog/out/wells.csv` · f07c98b19138
  - `template_biolog/out/well_compound.csv` · e8fa7ff6232e
  - `template_biolog/out/compounds.csv` · 65ddc59eeb8f
  - `template_biolog/out/descriptors_morfeus_v2.csv` · b096097aaffa
  - `template_biolog/out/features_rdkit2d.csv` · 49efbb7c8d38
- Command: `python template_biolog/scripts/08_flat_table.py`
- Outputs:
  - `template_biolog/out/biolog_pm_wells_smiles_morfeus_ph7.csv` · d8a64aab6d61 · 960 wells, 720 with descriptors
- Notes: none

## T-060 · 2026-11-29 · Well table (step 01)
- Goal: one row per PM1-PM10 well, in paste order, with modelling scope
- Inputs:
  - `template_biolog/inputs/pm_plate_maps.csv` · 08a4a1774422 · 960 wells, Rev. E
  - `template_biolog/inputs/pm_errata_biolog_pubs.csv` · b85a8274f467 · PM2A E09
- Command: `python template_biolog/scripts/01_wells.py`
- Outputs:
  - `template_biolog/out/wells.csv` · f07c98b19138 · 960 rows; 755 in scope
- Notes: No chemistry added. PM2A E09 carries the already-adjudicated erratum, label_pdf stays verbatim.

## T-061 · 2026-11-29 · Compound table (step 03)
- Goal: one adjudicated structure per compound, with route agreement
- Inputs:
  - `template_biolog/data/resolved_raw.json` · 8b4699b192ec
  - `template_biolog/data/manual_structures.csv` · f1ced8210489
  - `template_biolog/out/wells.csv` · f07c98b19138
  - `template_biolog/inputs/putida_manuscript_structures.csv` · 4536fa9f9449 · cross-reference only
- Command: `python template_biolog/scripts/03_compounds.py`
- Outputs:
  - `template_biolog/out/compounds.csv` · 65ddc59eeb8f · 642 rows, 612 descriptor-eligible
  - `template_biolog/out/well_compound.csv` · e8fa7ff6232e · 755 wells
  - `template_biolog/out/review_queue.csv` · 2001ea26c45a · 61 rows
- Notes: Confidence among eligible: {'A': 597, 'B': 8, 'D': 7}. Classes: {'organic': 612, 'inorganic': 13, 'polymer': 12, 'mixture': 2, 'metal_complex': 2, 'disputed_label': 1}. 130 eligible structures are also in the P. putida manuscript set.

## T-062 · 2026-11-29 · MORFEUS v2 descriptors (step 04)
- Goal: Boltzmann-weighted 3D/xTB descriptors under the manuscript protocol, for the PM1-PM8 compounds
- Inputs:
  - `template_biolog/out/compounds.csv` · 65ddc59eeb8f · 612 eligible structures
  - `template_biolog/vendor/10_descriptors.py` · 9982243d714e · protocol code, imported unmodified
- Command: `python template_biolog/scripts/04_descriptors.py --assemble-only`
- Outputs:
  - `template_biolog/out/descriptors_morfeus_v2.csv` · b096097aaffa · 612 rows
  - `template_biolog/out/descriptors_failures.csv` · 31534a157296 · 0 failed, 0 not computed
- Notes: 134 rows reuse a manuscript checkpoint (identical pH 7 species); 7.92 CPU-h recorded in checkpoints; window 10.0 kcal/mol, max 50 xTB conformers.

## T-063 · 2026-11-29 · Flat well table (step 08)
- Goal: one CSV: every well with SMILES, pH 7 MORFEUS and RDKit-2D descriptors
- Inputs:
  - `template_biolog/out/wells.csv` · f07c98b19138
  - `template_biolog/out/well_compound.csv` · e8fa7ff6232e
  - `template_biolog/out/compounds.csv` · 65ddc59eeb8f
  - `template_biolog/out/descriptors_morfeus_v2.csv` · b096097aaffa
  - `template_biolog/out/features_rdkit2d.csv` · 49efbb7c8d38
- Command: `python template_biolog/scripts/08_flat_table.py`
- Outputs:
  - `template_biolog/out/biolog_pm_wells_smiles_morfeus_ph7.csv` · d8a64aab6d61 · 960 wells, 720 with descriptors
- Notes: none

## T-064 · 2026-11-29 · Workbook (step 06)
- Goal: the Excel deliverable: reference sheets plus paste-in sheets
- Inputs:
  - `template_biolog/out/wells.csv` · f07c98b19138
  - `template_biolog/out/well_compound.csv` · e8fa7ff6232e
  - `template_biolog/out/compounds.csv` · 65ddc59eeb8f
  - `template_biolog/out/descriptors_morfeus_v2.csv` · b096097aaffa
  - `template_biolog/out/features_rdkit2d.csv` · 49efbb7c8d38
  - `template_biolog/out/sugar_forms.csv` · b3ca9d5c5fec
  - `template_biolog/out/descriptors_morfeus_v2_openchain.csv` · fdff86295c40
  - `template_biolog/out/features_rdkit2d_openchain.csv` · e4e8d047825a
  - `template_biolog/out/descriptor_dictionary.csv` · eeb08950eb3f
  - `template_biolog/out/review_queue.csv` · 2001ea26c45a
- Command: `python template_biolog/scripts/06_workbook.py --example`
- Outputs:
  - `template_biolog/out/template_biolog_template.xlsx` · 5ec92ef5ce24 · 960 wells; 720/755 in-scope wells with descriptors
  - `template_biolog/input/example_ECOLI_SCEREVISIAE.xlsx` · bdcf29a1af58 · ECOLI + SCEREVISIAE from inputs/phenotypes.csv
- Notes: 612 MORFEUS rows, 612 RDKit-2D rows, 61 review rows.

## T-065 · 2026-11-29 · Workbook (step 06)
- Goal: the Excel deliverable: reference sheets plus paste-in sheets
- Inputs:
  - `template_biolog/out/wells.csv` · f07c98b19138
  - `template_biolog/out/well_compound.csv` · e8fa7ff6232e
  - `template_biolog/out/compounds.csv` · 65ddc59eeb8f
  - `template_biolog/out/descriptors_morfeus_v2.csv` · b096097aaffa
  - `template_biolog/out/features_rdkit2d.csv` · 49efbb7c8d38
  - `template_biolog/out/sugar_forms.csv` · b3ca9d5c5fec
  - `template_biolog/out/descriptors_morfeus_v2_openchain.csv` · fdff86295c40
  - `template_biolog/out/features_rdkit2d_openchain.csv` · e4e8d047825a
  - `template_biolog/out/descriptor_dictionary.csv` · eeb08950eb3f
  - `template_biolog/out/review_queue.csv` · 2001ea26c45a
- Command: `python template_biolog/scripts/06_workbook.py --example`
- Outputs:
  - `template_biolog/out/biolog_pm_template.xlsx` · 4ada1ce83ace · 960 wells; 720/755 in-scope wells with descriptors
  - `template_biolog/input/example_ECOLI_SCEREVISIAE.xlsx` · 8ede08170a14 · ECOLI + SCEREVISIAE from inputs/phenotypes.csv
- Notes: 612 MORFEUS rows, 612 RDKit-2D rows, 61 review rows.

## T-066 · 2026-11-29 · Rename to template_biolog and make self-contained
- Goal: publish the kit on its own: local inputs/ and vendor/ copies instead of paths into the manuscript repository
- Inputs:
  - `template_biolog/vendor/PROVENANCE.md` · cc8844edb3cd
- Command: `mv pm_kit template_biolog; copy inputs/ and vendor/; re-run 01, 03, 04 --assemble-only, 08, 06 --example`
- Outputs:
  - `template_biolog/out/wells.csv` · f07c98b19138
  - `template_biolog/out/compounds.csv` · 65ddc59eeb8f
  - `template_biolog/out/descriptors_morfeus_v2.csv` · b096097aaffa
  - `template_biolog/out/biolog_pm_wells_smiles_morfeus_ph7.csv` · d8a64aab6d61
- Notes: wells, compounds, well_compound, review_queue and descriptors_morfeus_v2 came out byte-identical to the pre-rename files; the flat CSV gained the 200 RDKit-2D columns (rdkit2d_*). 12 superseded checkpoints moved to runs/superseded/ (not published). PLAN D-11.

## T-067 · 2026-11-29 · Audit (step 12)
- Goal: check wells, coverage, structures, descriptors and labels
- Inputs:
  - `template_biolog/out/wells.csv` · f07c98b19138
  - `template_biolog/out/compounds.csv` · 65ddc59eeb8f
  - `template_biolog/out/well_compound.csv` · e8fa7ff6232e
  - `template_biolog/out/descriptors_morfeus_v2.csv` · b096097aaffa
  - `template_biolog/out/features_rdkit2d.csv` · 49efbb7c8d38
  - `template_biolog/out/biolog_pm_template.xlsx` · 4ada1ce83ace
- Command: `python template_biolog/scripts/12_audit.py`
- Outputs:
  - `template_biolog/out/audit_report.md` · 114a57c21571 · 34 pass, 0 fail, 8 notes
- Notes: none

## T-068 · 2026-11-29 · Audit (step 12)
- Goal: check wells, coverage, structures, descriptors and labels
- Inputs:
  - `template_biolog/out/wells.csv` · f07c98b19138
  - `template_biolog/out/compounds.csv` · 65ddc59eeb8f
  - `template_biolog/out/well_compound.csv` · e8fa7ff6232e
  - `template_biolog/out/descriptors_morfeus_v2.csv` · b096097aaffa
  - `template_biolog/out/features_rdkit2d.csv` · 49efbb7c8d38
  - `template_biolog/out/biolog_pm_template.xlsx` · 4ada1ce83ace
- Command: `python template_biolog/scripts/12_audit.py --pdf-text <Rev. E text> --recompute 6`
- Outputs:
  - `template_biolog/out/audit_report.md` · 3ad7f64fd6a9 · 36 pass, 0 fail, 7 notes
- Notes: none
