# Requirements — 003-cross-organism-chemprop

> Status: approved (scope: user, 2026-11-29, ADR-011) · Last updated: 2026-11-29 (FR-008…010 added)

## 1. Summary
Replace the earlier single-split cross-organism Chemprop numbers for *S. cerevisiae* and
*E. coli* Nissle 1917 with estimates made the same way as this paper's *P. putida* results, under two
label views (merged plates; carbon only), with a no-molecule plate prior beside the merged view.

## 2. Functional requirements
- FR-001 Datasets (built by `analysis/09_cross_organism_data.py`):
  S_cerevisiae_merged (271 structures, 99 grow), S_cerevisiae_carbon (156, 20),
  E_coli_merged (182, 86), E_coli_carbon (149, 64). Negative controls dropped; one row per
  canonical isomeric SMILES; contradictory labels dropped; plate category kept per structure.
- FR-002 E. coli plate provenance by positional alignment with the source Table S2, with every
  label checked against the Nissle growth call (286/286 agree) and every name compared.
- FR-003 Folds: 5 repeats × 5 folds, seeds 20261011–20261015, StratifiedGroupKFold; random =
  stereo-stripped structure groups; grouped = ECFP4 Tanimoto average-linkage clusters cut at 0.65.
  No test fold may be single-label (0 found).
- FR-004 Models (user, 2026-11-29: also graph only): Chemprop 1.7.1 D-MPNN on the graph alone, and with RDKit 2D (`rdkit_2d_normalized`, no feature scaling),
  run with the upstream spec-031 harness unchanged (20 TPE trials, hidden ≤ 600, 5-member ensemble,
  30 epochs, seed rules), inner 80/20 split grouped by stereo group.
- FR-005 Baselines on the same folds: majority class; plate prior (training-fold prevalence of the
  structure's plate category) for the merged views.
- FR-006 Outputs: per-fold AUROC/AUPRC, pooled AUROC/AUPRC with 2,000-resample stratified
  bootstrap CIs, the cross-organism table, an SI figure, an SI table, Methods text.
- FR-008 (user, 2026-11-29: "determine the morfeus descriptors of the yeast and ecoli … SVM / RF /
  AutoML (MORFEUS), random and Tanimoto-cluster split") MORFEUS/xTB descriptors for every structure
  of the four datasets, computed by the upstream spec-030 protocol imported unchanged
  (`10_descriptors.py`: pH-7 dominant species, ETKDGv3 + MMFF94, GFN2-xTB ALPB(water) window
  10 kcal/mol, cap 50, Boltzmann means and SDs). A structure already computed for *P. putida* is
  reused only when its pH-7 species is identical (the upstream reuse rule). A structure that fails
  is recorded with its reason and never imputed.
- FR-009 SVM, random forest and AutoML on the same 39 MORFEUS features as Table 2, with the spec-002
  fitting functions imported unchanged (20-config nested tuning; AutoGluon portfolio, seeded), on
  the same folds as FR-003. Structures without descriptors (FR-008 failures) are left out of these
  three models only, and the count is reported per dataset.
- FR-010 The cross-organism table and SI figure report all five models (three MORFEUS, two Chemprop)
  and the plate prior, AUROC and AUPRC, on both splits.
- FR-007 Checkpointing and keep-awake as in spec 002 (NFR-001…003): per-cell records, written
  atomically and verified by hash; lock; caffeinate launcher.

## 3. Out of scope
P. putida (Table 2 already reports it). Permutation controls for these organisms.

## 4. Known limitations to report
Small positive counts (yeast carbon: 20 positives); one structure corrected; inner CV grouped by
stereo group; name-based SMILES resolution (LLM-assisted web lookup) inherited from the sources.
