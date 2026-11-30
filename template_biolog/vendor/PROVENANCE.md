# Provenance of vendored code and input tables

Copied on 2026-11-30 from the private GNN manuscript repository (parent commit `bd9df85`, working-tree versions), so template_biolog runs on its own.

| here | copied from | how | SHA-256 of the source at copy time |
|---|---|---|---|
| `vendor/10_descriptors.py` | `analysis/putida/scripts/10_descriptors.py` | verbatim | `9982243d714e6c9582fe6a6dfbf40f6e01c9f606f541bd27b5fe4d994fa43eef` |
| `vendor/_features.py` | `analysis/putida/scripts/_features.py` | verbatim | `7c394200a2492ef9fc7f6c0076657129ba3c238e4a76dfeb19a36b403ba707e0` |
| `vendor/automl_portfolio.py` | `analysis/putida/scripts/13_automl_ladder.py` | N_CONFIGS, PORTFOLIO, AG_FIT, fit_ag copied verbatim | `6e0c1f890ff1623e9016b2393a5156382f3b8d48d9d58acb4a5e20014f899f43` |
| `vendor/_common.py` | `analysis/putida/scripts/_common.py` | canonical_smiles copied verbatim; everything else a stub | `09bac65ca2198680c0941a1ea84237f516121821f9e7c6ae25eb36274bb9080a` |
| `inputs/pm_plate_maps.csv` | `PM data/pm_plate_maps.csv` | verbatim | `08a4a177442238dccef94a068b249ae0c52e80218de3ae5a30c947e7a85caee4` |
| `inputs/phenotypes.csv` | `PM data/phenotypes.csv` | verbatim | `2af4675beaf8e1637c65a338c6df801601f46ea3ddb58d85b3fd3f65bb9ea61b` |
| `inputs/organisms.csv` | `PM data/organisms.csv` | verbatim | `8af9b0e55cb1875797fb996e6ea22ffd76f0cb7d9400cfc9c3a2c43243c266fd` |
| `inputs/pm_plate_reference_PM1-PM8.csv` | `biolog_pubs/pm_plate_reference_PM1-PM8.csv` | verbatim | `b9cd4ee33e3c860e4ef72d3905533baee865e7486d98e48c1b6b6867da84673b` |
| `inputs/pm_errata_biolog_pubs.csv` | `biolog_pubs/data/pm_errata_biolog_pubs.csv` | verbatim | `b85a8274f4670e0136f5331b78500d99fc98860a13e246d185b216dcde06b8a0` |
| `inputs/putida_manuscript_structures.csv` | `analysis/putida/out/dataset_combined.csv` | the `smiles_canonical` column only (226 structures, no labels); used only for the `in_putida_manuscript_set` cross-reference flag | see source repo |
