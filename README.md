# Substrate scope prediction for *Pseudomonas putida* KT2440

Predicting whether *P. putida* KT2440 can use a compound as a sole carbon source, from
molecular structure alone, and asking which molecular representation still works on
chemistry the model has not seen.

> **Manuscript: "Substrate prediction of *Pseudomonas putida* KT2440 via Graph Neural Networks".**
> Start with [`11222026/README.md`](11222026/README.md). It has the results, the step-by-step
> reproduction, the software setup and the data sources for the paper. Where numbers in this
> README differ from that folder, the folder's numbers are the ones in the manuscript.

This repository holds the code, data, derived results, figures and manuscript working
documents for that study. Every number in the manuscript is produced by a numbered script
here and recorded in a manifest with its inputs, outputs, parameters and SHA-256 hashes.

---

## The question

Phenotype microarrays are slow, and compounds that cannot be purchased or synthesised
cannot be assayed at all. A structure-only model removes that bottleneck — but only if it
generalises past the compounds it was trained on. Benchmarks are usually reported on random
splits, where a test compound often has a close structural analogue in training. This study
measures what happens when those analogues are removed.

## What was compared

**Five models in two families.**

| Family | Model | Representation |
|---|---|---|
| Fixed descriptors | SVM, random forest, AutoML (AutoGluon, 20-model portfolio) | 21 conformer-averaged MORFEUS 3D descriptors |
| Learned | Chemprop D-MPNN | 2D molecular graph |
| Learned | Chemprop + RDKit | 2D graph plus 200 normalised RDKit 2D descriptors |

Additional reference models are in the metrics tables: logistic regression on RDKit 2D,
gradient boosting on ECFP4, a kNN fingerprint panel, a majority-class baseline, and
source-prior confound probes.

**Four splitting schemes**, each 5 repeats × 5 stratified folds, group-aware so that
stereoisomers never straddle training and test:

| Split | Grouping | Role |
|---|---|---|
| `random` | compound (flat structure key) | primary |
| `scaffold` | Bemis–Murcko scaffold | secondary; ~2/3 of this library is acyclic, so it is close to a ring/no-ring partition |
| `class_holdout` | SMARTS chemical class | secondary |
| `tanimoto_cluster` | average-linkage cluster on the ECFP4 Tanimoto distance matrix | the substantive leakage stress test |

## Headline result

On the random split the five models are indistinguishable — pooled AUROC 0.759 to 0.838,
no pairwise difference surviving Holm correction of a paired *t*-test corrected for
cross-validation fold overlap. Holding out whole Tanimoto clusters separates them: the
MORFEUS models fall 0.07–0.10 to 0.690–0.713, while both Chemprop variants are unchanged at
0.834 and 0.838.

Read `analysis/putida/RESULTS.md` for the full account and
`analysis/putida/LIMITATIONS.md` for what is not established. Two things a reader should
know before quoting the headline:

* **Not every fixed-descriptor model collapses.** Logistic regression on RDKit 2D
  descriptors scores 0.823 under the same chemotype holdout against 0.821 on the random
  split, and gradient boosting on ECFP4 loses 0.023. The contrast the data supports is
  between whole-molecule 3D aggregates and substructure-aware features, not between fixed
  and learned representations in general. See `manuscript/literature/table_s8_caption.md`.
* **The D-MPNN is not better at everything.** On 14 stereoisomer activity-cliff pairs it
  ranks at chance (0.500, 95% CI 0.314–0.672) where the MORFEUS models reach 0.757. A 2D
  graph cannot see stereochemistry that a 3D conformer ensemble can.

## Cross-organism work, and one negative result

The same framework was applied to *E. coli* Nissle 1917 and *S. cerevisiae* S288c.

The *E. coli* result holds up: AUROC 0.75 against a source-plate prior of 0.537.

**The *S. cerevisiae* result does not, and is reported as confounded.** Its labels merge
four Biolog plates measuring carbon, nitrogen and phosphorus/sulfur utilization, with
prevalences from 0.135 to 0.698. Plate membership is inferable from structure — a phosphate
implies PM4A — so a prior that predicts each compound's source-plate prevalence and never
sees a molecule reaches AUROC 0.767 (95% CI 0.703–0.823), above the model's 0.753. Four
heteroatom counts alone reach 0.745. The full decision is in `analysis/sacc/VERDICT.md`.

## Layout

```
analysis/putida/     the main study: scripts, outputs, figures, reports
  scripts/           numbered pipeline, 00 through 36, plus shared _modules
  out/               every derived table and manifest (see SUPPLEMENTARY.md)
  figures/           manuscript and SI figures, PNG and PDF
  runs/              per-fold training logs, hyperparameters and run manifests
  RESULTS.md         narrative results
  REPRODUCE.md       how to regenerate everything from scratch
  LIMITATIONS.md     what is not established, numbered
  VERDICT.md         primary-claim adjudication
analysis/sacc/       cross-organism work and the S. cerevisiae label audit
pipeline/            the original per-organism Chemprop pipelines
Data/                source phenotype data
PM data/             Biolog plate definitions and ingest
pm_mining/           compound and descriptor mining for the PM panels
biolog_pubs/         literature mining over Biolog publications
template_biolog/     Biolog PM1-PM10 wells with structures and descriptors, as a reusable kit
sdd/                 specifications: requirements, plans and acceptance criteria
environment/         conda lockfiles
manuscript/          manuscript drafts, figures and working documents
scripts/             repository-level utilities
tools/name_to_smiles/  compound name -> SMILES -> 3D descriptors (OPSIN, PubChem, CACTUS)
SUPPLEMENTARY.md     what every CSV, table and figure contains
```

## Reproducing

```bash
conda create -n substrate-gnn --file environment/substrate-gnn-py312.lock
```

Then follow `analysis/putida/REPRODUCE.md`, which gives the script order, expected runtimes
and the manifest checks. Scripts are numbered in dependency order; each writes a
`manifest_NN_*.json` recording its git commit, parameters, inputs and output hashes, so a
rerun can be verified against the committed artefacts rather than eyeballed.

Three lockfiles are provided because the pipeline spans environments:
`substrate-gnn-py312.lock` for the analysis, `chemprop171.lock` for D-MPNN training, and
`model-py312.lock` for the descriptor and AutoML arm.

## Not in this repository

**Trained model checkpoints.** 1,069 files, 5.8 GB. They are regenerable with
`analysis/putida/scripts/21_dmpnn_harness.py` as described in `REPRODUCE.md`. If you need
the exact weights, open an issue and they can be deposited in a Zenodo archive with a DOI.

**Third-party publications.** Articles used as references are cited by DOI in
`manuscript/literature/ALL_CITATIONS.md` rather than redistributed. Published supplementary
*data tables* are included, with their sources attributed in `SUPPLEMENTARY.md`.

**Absolute paths are redacted.** Run logs and argument files recorded the machine they were
produced on. Those strings are replaced with `<REPO>`, `<HOME>` and `<TMPDIR>` in this
repository; nothing else in them is altered, and no manifest hashes a redacted file.

## Status

The manuscript is in preparation. Results in `analysis/putida/out/*.v2.csv` supersede their
unsuffixed counterparts, which are kept so that the change is auditable. Some manuscript
tables are still being regenerated from an in-progress run and may not yet match the
committed metrics; `manuscript/literature/` records each such discrepancy.

## Citing

Manuscript in preparation. Until it appears, cite this repository by its URL and commit.

## License

No license is set yet. Until one is added, default copyright applies and the material is
readable but not reusable — add a `LICENSE` file before relying on it. MIT or BSD-3-Clause
for the code and CC-BY-4.0 for the data are the usual choices for work of this kind.
