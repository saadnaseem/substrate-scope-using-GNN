# Environments

Two pinned interpreters, per `sdd/product/tech-stack.md` §1 and ADR-005.

## `substrate-gnn` — Python 3.12.15 — descriptors, AutoML, analysis (specs 029, 030, 032)

AutoGluon **1.6.4.dev0**, installed editable from the GitHub clone at `vendor/autogluon`
(commit `8e375c1`), per the user's request to pull from source rather than PyPI.

```bash
~/miniconda3/bin/conda create -y -n substrate-gnn python=3.12
cd vendor/autogluon
# ORDER MATTERS: core depends on features, tabular depends on core.
# Installing core before features fails — pip tries to resolve
# autogluon.features==1.6.4.dev0 from PyPI, where the .dev0 version
# does not exist.
for m in common features core tabular; do
  ~/miniconda3/envs/substrate-gnn/bin/python -m pip install -e "$m"
done
~/miniconda3/envs/substrate-gnn/bin/python -m pip install rdkit umap-learn matplotlib seaborn
```

Verified 2026-10-11: autogluon.tabular 1.6.4.dev0, TabularPredictor imports,
rdkit 2026.09.1, scikit-learn 1.9.1, umap-learn present.

Still to add for spec 030: `xtb`, `morfeus-ml`, and a protonation tool (Dimorphite-DL).

## `chemprop` — Python 3.11 — the D-MPNN (spec 031)

chemprop **1.7.1** with RDKit, already present. Pinned deliberately: chemprop 1.7.1 does not
support Python 3.13, and v2 is a rewrite with changed defaults and incompatible checkpoints
(spec 031 FR-031).

## Why two

`chemprop` 1.7.1 and a current AutoGluon do not share a dependency solution. Keeping them apart
avoids silently downgrading either. Spec 032 consumes only the CSV outputs of both, so they never
need to coexist in one interpreter.
