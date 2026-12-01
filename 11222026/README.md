# Substrate prediction of *Pseudomonas putida* KT2440 via Graph Neural Networks

This folder has everything behind the manuscript: input data, code, results tables, figures, the
graphical abstract and the manuscript text drafts. It is the paper's working folder, named by the
date it was started (22 Nov 2026).

**The question.** Can we predict from structure alone whether *P. putida* KT2440 grows on a compound?
And does the prediction still hold for chemistry the model has never seen?

**The answer in one paragraph.** We compared five models on 226 compounds (112 support growth), with
growth calls from Biolog plates and the Fitness Browser:
- three descriptor models (SVM, random forest, AutoML), which read 39 quantum-chemical 3D descriptors
  (MORFEUS/xTB);
- two graph neural networks (Chemprop), which read the 2D molecular graph.

On a random split all five models score AUROC 0.76–0.84. When whole groups of similar compounds are
held out (the Tanimoto-cluster split), the descriptor models drop by 0.07–0.10 AUROC. The graph models
do not drop (0.83–0.84). The same pipeline, run unchanged on public Biolog data for *S. cerevisiae*
and *E. coli* Nissle 1917, reaches AUROC up to 0.74. Chemprop + RDKit is the best or joint-best model
in 3 of the 4 datasets. A plate-only baseline shows where plate membership, rather than chemistry,
explains growth.

---

## Contents

1. [Where to find the results](#1-where-to-find-the-results)
2. [How the pipeline works](#2-how-the-pipeline-works)
3. [Set up the software](#3-set-up-the-software)
4. [Reproduce the paper, step by step](#4-reproduce-the-paper-step-by-step)
5. [Trained models](#5-trained-models)
6. [Data and where it came from](#6-data-and-where-it-came-from)
7. [Folder map](#7-folder-map)
8. [Checking a rerun](#8-checking-a-rerun)
9. [Caveats a reader should know](#9-caveats-a-reader-should-know)

---

## 1. Where to find the results

If you only want the numbers and figures, nothing needs to be run.

| What | File |
|---|---|
| **Table 2**: five models on *P. putida*, both splits | `output/07_model_comparison/Table_2_model_performance.csv` |
| **Table 3**: five models + baselines on yeast and *E. coli* | `output/10_cross_organism/Table_3_cross_organism.csv` |
| **Figure 2**: per-fold AUROC, *P. putida* | `output/07_model_comparison/Figure_2_model_comparison_auroc.{png,pdf}` |
| Figure S1: per-fold AUPRC, *P. putida* | `output/07_model_comparison/Figure_S1_model_comparison_auprc.{png,pdf}` |
| Figures S2 and S3: cross-organism AUROC and AUPRC | `output/10_cross_organism/Figure_S2_*`, `Figure_S3_*` (`_v2` = without the plate prior) |
| Chemical-space figures and Table 1 | `output/02_chemical_space/` |
| SI Tables S1–S8 (*P. putida*) | `output/07_model_comparison/si_tables/` |
| SI Tables S9–S11 (cross-organism) | `output/10_cross_organism/si_tables/` |
| What every SI table holds | `output/07_model_comparison/SUPPLEMENTARY_tables.md` |
| Graphical abstract (SVG, PNG, PDF) and its caption | `output/graphical_abstract/` (caption in `graphical_abstract_spec.md` §5) |

**Manuscript text drafts:**
- `output/02_chemical_space/manuscript_text_chemical_space.md`
- `output/07_model_comparison/manuscript_text_model_comparison.md`
- `output/07_model_comparison/RESULTS_model_comparison.md`
- `output/10_cross_organism/manuscript_text_cross_organism.md`

The full manuscript is a Google Doc and is not in the repository.

### Headline numbers

*P. putida* KT2440, pooled out-of-fold AUROC over 5 × 5 cross-validation (Table 2):

| Model | Random split | Tanimoto-cluster split | Change |
|---|---|---|---|
| SVM (MORFEUS) | 0.759 | 0.690 | −0.069 |
| Random forest (MORFEUS) | 0.811 | 0.713 | −0.098 |
| AutoML (MORFEUS) | 0.805 | 0.706 | −0.099 |
| Chemprop (graph) | 0.825 | 0.834 | +0.009 |
| Chemprop + RDKit 2D | 0.838 | 0.838 | 0.000 |

Cross-organism, random split, AUROC (Table 3; the cluster split is in the same table):

| Dataset | Compounds (grow) | Best model | Plate prior (no molecule) |
|---|---|---|---|
| *S. cerevisiae*, all plates | 271 (99) | Chemprop / + RDKit 0.74 | **0.77** |
| *S. cerevisiae*, carbon plates | 156 (20) | AutoML / RF 0.68; Chemprop + RDKit 0.66 | 0.46 |
| *E. coli* Nissle, all plates | 182 (86) | Chemprop + RDKit 0.72 | 0.52 |
| *E. coli* Nissle, carbon plates | 149 (64) | Chemprop + RDKit 0.69 | **0.73** |

The bold rows are where the plate a compound sits on predicts growth as well as any model or better.
See [section 9](#9-caveats-a-reader-should-know).

---

## 2. How the pipeline works

```
 Biolog plates + Fitness Browser                       public yeast and E. coli Biolog tables
 (repo root: Data/, PM data/)                          (repo root: Data/, analysis/sacc/)
          │                                                         │
          ▼                                                         │
 analysis/putida/  (the upstream pipeline in this repo)              │
   • well name → SMILES, labels, evidence source                    │
   • MORFEUS/xTB descriptors (pH 7, conformer ensembles)            │
   • 5 × 5 cross-validation folds                                    │
   • Chemprop runs for 3 of the 4 graph-model cells                 │
          │  pinned copies, checked by SHA-256                      │
          ▼                                                         ▼
 11222026/input/upstream/  ────────────────►  11222026/analysis/  (this folder, scripts 01–14)
                                                 01  analysis table
                                                 02–05  chemical-space maps, Table 1
                                                 06  classes, clusters, folds
                                                 07, 07b  train and test the five models
                                                 08  Table 2, Figure 2, SI tables, statistics
                                                 09  yeast and E. coli datasets and folds
                                                 10  Chemprop on yeast and E. coli
                                                 12  MORFEUS descriptors for yeast and E. coli
                                                 13  SVM / RF / AutoML on yeast and E. coli
                                                 11  Table 3, Figures S2–S3, SI tables
                                                 14  graphical abstract
```

**Representations.**
- **3D (MORFEUS).**
  1. The dominant pH 7 species is chosen with Dimorphite-DL.
  2. Conformers are generated with RDKit ETKDGv3 and optimised with MMFF94.
  3. The conformers are re-optimised with GFN2-xTB in implicit water (ALPB), keeping those within
     10 kcal/mol of the lowest (at most 50).
  4. 18 MORFEUS/xTB descriptors are averaged over the conformers with Boltzmann weights, and both
     their means and their standard deviations are kept. Three charge features are added, for
     39 features in total.
- **2D (Chemprop 1.7.1).** A directed message-passing neural network on the molecular graph, run
  either alone or with 200 normalised RDKit 2D descriptors. Each model uses 20 hyperopt trials, an
  ensemble of 5 and 30 epochs.

**Evaluation.**
- 5 repeats × 5 folds of `StratifiedGroupKFold`, with seeds 20261011–20261015. Every model is scored
  on the same committed folds.
- Two splits:
  - *Random*: groups are stereoisomer groups, so stereoisomers never straddle training and test.
  - *Tanimoto-cluster*: groups are average-linkage clusters of ECFP4 Tanimoto distance, cut at 0.65,
    so whole chemotypes are held out.
- Metrics are pooled out-of-fold AUROC and AUPRC (the repeat-mean), with 2000-sample stratified
  bootstrap 95% CIs. Paired tests use a correction for fold overlap. A permuted-label null serves as
  a control.

**Baselines.**
- *Majority class.*
- *Plate prior.* Every test compound is given the training-fold growth rate of its plate or nutrient
  category, so this baseline never sees a molecule. It can score below 0.5, because training-fold and
  test-fold prevalence are anti-correlated.

The design decisions are logged as ADRs in `sdd/product/decisions.md`. The requirements and
acceptance checks for each step are in `sdd/specs/00N-*/`. A dated log of every run, its inputs and
its outputs is in `TRACE.md`.

---

## 3. Set up the software

The pipeline uses **two conda environments**, because Chemprop 1.7.1 and the current AutoGluon have
no shared dependency solution. All runs were made on macOS (Apple M1 Max, 10 cores, 64 GB), on CPU.

The scripts and launchers expect the interpreters at `~/miniconda3/envs/substrate-gnn/bin/python`
and `~/miniconda3/envs/chemprop/bin/python`. The simplest setup is Miniconda in `~/miniconda3` with
those two environment names. Otherwise, edit the `SG=` / `CP=` lines at the top of each
`analysis/run_*.sh` file.

### `substrate-gnn`: Python 3.12, for descriptors, SVM, RF, AutoML, statistics and figures

```bash
conda create -y -n substrate-gnn python=3.12
conda install -y -n substrate-gnn -c conda-forge xtb=6.7.1
~/miniconda3/envs/substrate-gnn/bin/python -m pip install -r environment/model-py312.lock
```

Run these commands from the repository root. `environment/model-py312.lock` pins every package,
including:
- rdkit 2026.09.1, scikit-learn 1.9.1, morfeus-ml 0.8.0 and dimorphite_dl 2.1.0;
- AutoGluon 1.6.4.dev0 from GitHub commit `8e375c1`.

If pip cannot install the AutoGluon `-e git+…` lines, install AutoGluon from that commit by hand, in
the order `common`, `features`, `core`, `tabular`. `environment/README.md` explains why the order
matters.

### `chemprop`: Python 3.11, for the graph neural networks

```bash
conda create -y -n chemprop python=3.11
git clone --branch v1.7.1 https://github.com/chemprop/chemprop.git ~/chemprop-1.7.1
cd ~/chemprop-1.7.1 && git apply <repo>/environment/chemprop171_local.patch
~/miniconda3/envs/chemprop/bin/python -m pip install torch==2.9.0 rdkit==2025.9.1 descriptastorus==2.8.0 hyperopt==0.2.7
~/miniconda3/envs/chemprop/bin/python -m pip install -e ~/chemprop-1.7.1
```

**The patch is required.**
- With torch ≥ 2.6, `torch.load` refuses Chemprop 1.7.1 checkpoints unless it is told
  `weights_only=False`. The patch adds this argument and relaxes `python_requires`.
- It is the exact patch used for every run: its md5, `2a757bf9…`, matches the one recorded in
  `environment/chemprop171.lock`.
- `chemprop171.lock` lists the full environment as captured, for reference.
- A bare `import torch` can abort with "OMP Error #15". Import numpy (or chemprop) before torch, and
  do not set `KMP_DUPLICATE_LIB_OK`.

### Tests

```bash
cd 11222026 && ~/miniconda3/envs/substrate-gnn/bin/python -m pytest tests -q
```

The tests check the statistics and the guards in the model-comparison code.

---

## 4. Reproduce the paper, step by step

Run every command from inside `11222026/`. Each step writes `output/manifest_NN_*.json`, which records
its inputs, outputs, parameters and SHA-256 hashes ([section 8](#8-checking-a-rerun)).

Shorthand used below:
```bash
SG=~/miniconda3/envs/substrate-gnn/bin/python
CP=~/miniconda3/envs/chemprop/bin/python
```

### Part A. *P. putida* (Table 1, Table 2, Figures 1–2, SI Tables S1–S8)

| Step | Command | What it does | Time* |
|---|---|---|---|
| 01 | `$SG analysis/01_build_table.py` | Joins labels and MORFEUS descriptors on InChIKey → `input/analysis_table.csv` (226 compounds) | seconds |
| 02 | `$SG analysis/02_chemical_space.py` | t-SNE of structures; PCA/ICA/t-SNE of descriptors; embedding scores | ~1.5 min |
| 03–05 | `$SG analysis/03_fig1a_structure_tsne_class.py` (then 04, 05) | Figure 1a, Table 1, the three-panel t-SNE figure | seconds |
| 06 | `$SG analysis/06_classes_splits.py` | Pins chemical classes, Tanimoto clusters and the 5 × 5 folds → `input/folds.csv`, `input/classes_clusters.csv` | seconds |
| 07 + 07b | `zsh analysis/run_model_comparison.sh` | Trains SVM, RF and AutoML on MORFEUS (`07_model_comparison.py`) and the missing Chemprop graph-only cluster-split cells (`07b_chemprop_cells.py`) | ~1 h |
| null | `zsh analysis/run_perm_null.sh` | Permuted-label null for the MORFEUS models (Table S7) | ~2 h |
| 08 | `$SG analysis/08_model_comparison_summary.py` | Table 2, Figure 2, Figure S1, SI tables, paired tests | ~1 min |

### Part B. *S. cerevisiae* and *E. coli* Nissle 1917 (Table 3, Figures S2–S3, SI Tables S9–S11)

| Step | Command | What it does | Time* |
|---|---|---|---|
| 09 | `$SG analysis/09_cross_organism_data.py` | Builds 4 datasets (2 organisms × all plates / carbon plates only) and their folds → `input/cross_organism/*.csv` | seconds |
| 10 | `zsh analysis/run_cross_organism.sh` | Chemprop + RDKit 2D, 200 cells | ~2.8 h |
| 10 | `zsh analysis/run_cross_organism_graph.sh` | Chemprop graph only, 200 cells (starts after the run above) | ~2.3 h |
| 12 + 13 | `zsh analysis/run_cross_organism_morfeus.sh` | MORFEUS/xTB descriptors for 427 structures (84 reused from *P. putida*), then SVM / RF / AutoML, 600 cells | ~3 h |
| 11 | `$SG analysis/11_cross_organism_summary.py` | Table 3, plate-prior and majority baselines, Figures S2–S3 (both versions), SI tables | ~1 min |
| 14 | `$SG analysis/14_graphical_abstract.py` | Graphical abstract SVG; numbers read from Tables 2 and 3 | seconds |

\* Wall-clock time with 8 workers on the machine above.

**About the long runs.**
- **Resumable.** Each `run_*.sh` launcher can be stopped and started again. Every model fit (a
  *cell*: one model × split × repeat × fold) is saved as soon as it finishes, together with a record
  that holds the hashes of its files, and finished cells are skipped on a rerun. Use `--status` on a
  script to see progress.
- **macOS-specific.** The launchers use `zsh` and `caffeinate` to keep the Mac awake. On Linux, run
  the Python commands they contain directly.
- **Fewer workers.** Set the number of parallel workers with `WORKERS=4 zsh analysis/run_….sh`.
- **Where checkpoints go.** Model checkpoints are written outside the repository, to
  `~/gnn_runs/11222026/`. Change this with the environment variable `GNN_RUNS_LOCAL`. Only the small
  per-cell records (predictions and metrics) are written into `output/`.
- **Smoke test.** `MC_SMOKE=1` runs a quick version (2 trials, 1 model, 2 epochs) into separate
  folders. Use it to check an install before a full run.

**The upstream *P. putida* steps.** These are labels, descriptors, folds and three of the four Chemprop
arms. They are not rerun by default: their outputs are pinned in `input/upstream/`, so Part A starts
from step 01. To regenerate them from raw data as well, follow `analysis/putida/REPRODUCE.md` in this
repository. Steps 07, 07b, 10 and 12 import that pipeline's code from `analysis/putida/scripts/`
unchanged, so keep this folder at the repository root, next to `analysis/`.

---

## 5. Trained models

The Chemprop checkpoints are too large for git. The *P. putida* checkpoints used in Table 2 are
attached to the GitHub release
[**paper-models-v1**](https://github.com/saadnaseem/substrate-scope-using-GNN/releases/tag/paper-models-v1),
as one zip per model × split:

| Zip | Model | Split | Cells |
|---|---|---|---|
| `putida_chemprop_graph_random.zip` | Chemprop (graph) | random | 25 |
| `putida_chemprop_graph_cluster.zip` | Chemprop (graph) | Tanimoto-cluster | 25 |
| `putida_chemprop_rdkit_random.zip` | Chemprop + RDKit 2D | random | 25 |
| `putida_chemprop_rdkit_cluster.zip` | Chemprop + RDKit 2D | Tanimoto-cluster | 25 |

**What each cell folder holds.** One outer fold:
- the 5-model ensemble (`final/fold_0/model_*/model.pt`) and `final/args.json`;
- the train, validation and test compounds;
- the hyperopt trials;
- the test-set predictions (`preds.csv`).

Absolute paths recorded inside the checkpoints and argument files were replaced with `<HOME>` or
`<REPO>`. The weights were not changed.

**These are cross-validation models.** Each one is trained on 4/5 of the data, so the 25 cells of a
zip cover every compound once per repeat. To predict new compounds, use them as an ensemble, or
train one model on all 226 compounds with the selected hyperparameters
(`input/upstream/dmpnn_hyperparams_per_fold.csv`).

Example prediction with one cell:
```bash
~/miniconda3/envs/chemprop/bin/chemprop_predict --test_path new.csv --smiles_columns smiles \
    --checkpoint_dir <cell>/final --preds_path preds_new.csv \
    --features_generator rdkit_2d_normalized --no_features_scaling   # last two flags: + RDKit models only
```

**Not released.**
- The MORFEUS models (SVM, RF, AutoML) refit in minutes.
- The yeast and *E. coli* Chemprop checkpoints (6.9 GB) are regenerated by step 10.

All per-fold predictions are in `output/*/cells/`, so every number in the tables can be recomputed
without any checkpoint.

---

## 6. Data and where it came from

| Data | File(s) here | Source |
|---|---|---|
| *P. putida* growth labels (226 compounds, 112 grow) | `input/upstream/dataset_combined.csv` → `input/analysis_table.csv` | This study. Biolog phenotype plates plus Fitness Browser growth conditions, built by `analysis/putida/` from `Data/` and `PM data/`. `evidence_group` records the source and is never a model feature |
| *P. putida* MORFEUS/xTB descriptors | `input/upstream/descriptors_morfeus_v2.csv` | This study (`analysis/putida/scripts/10_descriptors.py`) |
| Folds, classes, clusters | `input/folds.csv`, `input/classes_clusters.csv`, `input/upstream/splits_*` | This study (step 06, from the upstream folds) |
| Upstream Chemprop predictions and hyperparameters | `input/upstream/oof_dmpnn.csv`, `dmpnn_hyperparams_per_fold.csv` | This study (`analysis/putida/scripts/21_dmpnn_harness.py`) |
| *S. cerevisiae* growth labels | `input/upstream/cross_organism/labels_sacc.csv`, `dataset_*.csv` | Lu H. et al. (2019) Yeast8, *Nat. Commun.* 10, 3586, [doi:10.1038/s41467-019-11581-3](https://doi.org/10.1038/s41467-019-11581-3), Supplementary Data 4. Resolved to structures in `analysis/sacc/` |
| *E. coli* Nissle 1917 phenotypes | `input/upstream/cross_organism/Nissle_TableS2.xlsx` | Table S2, "Phenotypic comparison of Nissle 1917 and K-12 MG1655". Recorded as Kim D. et al. (2021), *Int. J. Mol. Sci.* 22, 2122, [doi:10.3390/ijms22042122](https://doi.org/10.3390/ijms22042122). *Attribution still to be confirmed against the published supplement* |
| *E. coli* activity table with structures | `input/upstream/cross_organism/Ecoli_substrate_utilization.xlsx` | This study's earlier name → SMILES resolution of the same data. All 286 labels agree with the Nissle calls in Table S2 |
| Cross-organism datasets and descriptors | `input/cross_organism/` | This study (steps 09 and 12) |

The third-party tables are published supplementary data. They are included so that the analysis
runs without downloads; please cite the original papers when you use them. The original files are
also at the repository root in `Data/` (see `SUPPLEMENTARY.md` §13).

---

## 7. Folder map

```
11222026/
├── README.md                this file
├── TRACE.md                 dated log of every step: inputs, commands, outputs, hashes, decisions
├── analysis/                the pipeline, scripts 01–14 (run in number order) and run_*.sh launchers
│   └── _ckpt.py             atomic, hash-checked cell records (shared by the runners)
├── input/
│   ├── analysis_table.csv   226 P. putida compounds: name, SMILES, label, 39 MORFEUS features
│   ├── folds.csv            the committed 5 × 5 folds for both splits
│   ├── classes_clusters.csv chemical class and Tanimoto cluster per compound
│   ├── cross_organism/      the 4 yeast / E. coli datasets with folds, and their descriptors
│   └── upstream/            pinned, hash-checked copies of upstream and third-party inputs
├── output/
│   ├── 02_chemical_space/   Figure 1, Table 1, embedding scores, text draft
│   ├── 07_model_comparison/ Table 2, Figures 2 and S1, SI Tables S1–S8, per-cell results, text
│   ├── 10_cross_organism/   Table 3, Figures S2–S3, SI Tables S9–S11, per-cell results, text
│   ├── graphical_abstract/  SVG, PNG (600 dpi), PDF (180 × 90 mm), spec and caption
│   ├── tables/              dataset, class and split summaries; descriptor failures
│   └── manifest_*.json      one per step: inputs, outputs, parameters, hashes
├── sdd/                     specification: mission, decisions (ADRs), per-feature requirements
└── tests/                   pytest checks for the statistics and guards
```

---

## 8. Checking a rerun

Every step writes `output/manifest_NN_*.json`. Each manifest records:
- the SHA-256 of the producing script;
- the SHA-256 of every input and every output;
- the parameters and seeds.

To check a rerun, compare the output hashes in the new manifest with the committed one:

```bash
git diff output/manifest_09_cross_organism_data.json
```

**What should match exactly, and what should not:**
- **Exact matches.** Data steps (01, 06, 09) are deterministic, as are the summary steps (08, 11)
  when given the same cells.
- **Run-to-run variation.** Model training can vary slightly from run to run (thread scheduling in
  AutoGluon and PyTorch). Compare the metrics in Tables 2 and 3, not the bytes.
- **Redaction.** For the public repository, the home-folder prefix in recorded local paths was
  replaced with `<HOME>`. The hashes in `manifest_08` and `manifest_11` were updated to match, and
  each manifest says so in `redaction_note`.

---

## 9. Caveats a reader should know

- **Plate membership can stand in for chemistry.**
  - *Yeast, all plates.* This dataset merges carbon, nitrogen and phosphorus/sulfur plates, whose
    growth rates range from 12% to 70%. The plate-only baseline (0.77) beats every model (≤ 0.74).
  - *E. coli, carbon plates.* PM1 and PM2 differ in growth rate (71% vs 19%). The plate prior (0.73)
    matches the best model (0.69).
  - *Elsewhere.* In the other two datasets the plate prior is at chance, and every model beats it.
- **Class imbalance.** Yeast carbon has only 20 growers among 156 compounds (13%). Its AUPRC
  (0.18–0.27) should be read against that 0.13 base rate.
- **Missing descriptors.** MORFEUS descriptors failed for 5 yeast structures. The descriptor models
  leave them out, and Table 3 gives the compounds scored per model
  (`output/tables/cross_organism_descriptor_failures.csv`).
- **The source confound in *P. putida*.** Fitness Browser compounds are growth-positive by
  construction. The evidence source is kept for description only and is never used as a feature
  (ADR-002).
- **Superseded numbers.** Some earlier numbers elsewhere in this repository were produced with
  different labels and splits: the repository-root README and `analysis/sacc/`. For example, the
  root README gives a single 80/20 *E. coli* result. For the manuscript, the numbers in this folder
  supersede them.
- **Open items.**
  - The *E. coli* source attribution needs confirming (section 6).
  - A within-source null (spec 002 FR-020) was not run.

---

**Questions.** Please open a GitHub issue about the code or the data.
