#!/usr/bin/env python3
"""
04_benchmark_baselines.py — feature-matched baselines across every committed split.

Serves: sdd/specs/024-sacc-honest-rebenchmark
Reads : analysis/sacc/out/dataset_*.csv, analysis/sacc/out/splits_*.csv
Writes: analysis/sacc/out/metrics_baselines.csv    one row per (dataset, split, model, fold)
        analysis/sacc/out/oof_baselines.csv        out-of-fold prediction per compound
        analysis/sacc/out/metrics_pooled.csv       pooled OOF metric + bootstrap 95% CI

Every model consumes the identical fold assignment from `splits_*.csv`, which satisfies the
"same split for every comparator" rule in sdd/product/tech-stack.md §7 and mission M4.

The comparator set is chosen to answer one question per model:

  plate_prior      Can the reported number be explained WITHOUT looking at the molecule?
                   Predicts each compound's source-plate prevalence. This is the confound
                   probe; if it wins, the result is about plate identity, not biology.
  heteroatom_lr    Can four integers (P, S, N, heavy-atom count) do it? The floor.
  tanimoto_1nn     Can nearest-neighbour similarity do it? The similarity floor the
                   manuscript's headline claim is measured against.
  ecfp_logreg      Fingerprint + linear model.
  ecfp_gbm         Fingerprint + boosted trees.
  rdkit2d_gbm      The SAME ~200 RDKit 2D descriptors that chemprop is given via
                   `--features_generator rdkit_2d_normalized`, so the D-MPNN comparison
                   isolates architecture rather than feature budget (mission M4, roadmap F2.1).
"""
from __future__ import annotations

import json
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from rdkit import Chem, DataStructs, RDLogger
from rdkit.Chem import AllChem, Descriptors
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

RDLogger.DisableLog("rdApp.*")
warnings.filterwarnings("ignore")

OUT = Path(__file__).resolve().parents[1] / "out"
SEED = 20260908
N_BOOT = 2000

DATASETS = ["merged_as_published", "carbon_only", "carbon_only_strict"]
SPLITS = ["random", "scaffold", "class"]


# ----------------------------------------------------------------------- features
def ecfp(smiles: list[str]) -> np.ndarray:
    return np.array([
        np.array(AllChem.GetMorganFingerprintAsBitVect(Chem.MolFromSmiles(s), 2, nBits=2048))
        for s in smiles])


def ecfp_bits(smiles: list[str]):
    return [AllChem.GetMorganFingerprintAsBitVect(Chem.MolFromSmiles(s), 2, nBits=2048)
            for s in smiles]


def rdkit2d(smiles: list[str]) -> np.ndarray:
    names = [n for n, _ in Descriptors.descList]
    calc = Descriptors.CalcMolDescriptors
    rows = []
    for s in smiles:
        d = calc(Chem.MolFromSmiles(s))
        rows.append([d.get(n, np.nan) for n in names])
    x = np.array(rows, dtype=float)
    return np.where(np.isfinite(x), x, np.nan)


def heteroatoms(smiles: list[str]) -> np.ndarray:
    rows = []
    for s in smiles:
        m = Chem.MolFromSmiles(s)
        cnt = {}
        for a in m.GetAtoms():
            cnt[a.GetSymbol()] = cnt.get(a.GetSymbol(), 0) + 1
        rows.append([cnt.get("P", 0), cnt.get("S", 0), cnt.get("N", 0), m.GetNumHeavyAtoms()])
    return np.array(rows, dtype=float)


# ------------------------------------------------------------------------- models
def fit_predict(model: str, tr: pd.DataFrame, te: pd.DataFrame,
                cache: dict) -> np.ndarray:
    ytr = tr.activity.values

    if model == "plate_prior":
        # Confound probe. Uses ONLY the source-plate category, never the structure.
        prior = tr.groupby("categories").activity.mean()
        overall = float(ytr.mean())
        return te.categories.map(prior).fillna(overall).values

    if model == "tanimoto_1nn":
        ftr = [cache["fp"][i] for i in tr.index]
        act = [f for f, y in zip(ftr, ytr) if y == 1]
        if not act:
            return np.full(len(te), float(ytr.mean()))
        return np.array([max(DataStructs.BulkTanimotoSimilarity(cache["fp"][i], act))
                         for i in te.index])

    X = cache[{"heteroatom_lr": "het", "ecfp_logreg": "ecfp",
               "ecfp_gbm": "ecfp", "rdkit2d_gbm": "rdkit2d"}[model]]
    Xtr, Xte = X[tr.index.values], X[te.index.values]

    if model == "heteroatom_lr":
        clf = make_pipeline(StandardScaler(), LogisticRegression(max_iter=5000))
    elif model == "ecfp_logreg":
        clf = LogisticRegression(max_iter=5000, C=0.1, class_weight="balanced")
    elif model == "ecfp_gbm":
        clf = HistGradientBoostingClassifier(max_iter=300, learning_rate=0.06,
                                             random_state=SEED)
    else:  # rdkit2d_gbm — same feature budget chemprop receives
        clf = make_pipeline(SimpleImputer(strategy="median"),
                            HistGradientBoostingClassifier(max_iter=300, learning_rate=0.06,
                                                           random_state=SEED))
    clf.fit(Xtr, ytr)
    return clf.predict_proba(Xte)[:, 1]


MODELS = ["plate_prior", "heteroatom_lr", "tanimoto_1nn",
          "ecfp_logreg", "ecfp_gbm", "rdkit2d_gbm"]


def boot_ci(y: np.ndarray, p: np.ndarray, fn, seed: int = SEED) -> tuple[float, float]:
    rng = np.random.default_rng(seed)
    vals = []
    for _ in range(N_BOOT):
        i = rng.integers(0, len(y), len(y))
        if len(np.unique(y[i])) < 2:
            continue
        vals.append(fn(y[i], p[i]))
    if not vals:
        return (np.nan, np.nan)
    return (float(np.percentile(vals, 2.5)), float(np.percentile(vals, 97.5)))


def main() -> int:
    fold_rows, oof_rows, pooled_rows = [], [], []

    for ds in DATASETS:
        df = pd.read_csv(OUT / f"dataset_{ds}.csv").reset_index(drop=True)
        smiles = df.smiles.tolist()
        print(f"\n=== {ds}: n={len(df)} prevalence={df.activity.mean():.3f} "
              f"positives={int(df.activity.sum())} ===")
        cache = {"fp": ecfp_bits(smiles), "ecfp": ecfp(smiles),
                 "rdkit2d": rdkit2d(smiles), "het": heteroatoms(smiles)}

        for sp in SPLITS:
            folds = pd.read_csv(OUT / f"splits_{ds}_{sp}.csv")
            assert (folds.smiles.values == df.smiles.values).all(), \
                f"split file {ds}/{sp} is not row-aligned with the dataset"
            fold = folds.fold.values

            for model in MODELS:
                if model == "plate_prior" and df.categories.nunique() < 2:
                    continue  # single-category dataset: the probe is vacuous
                oof = np.full(len(df), np.nan)
                for k in sorted(set(fold)):
                    tr = df[fold != k]
                    te = df[fold == k]
                    if te.empty or tr.activity.nunique() < 2:
                        continue
                    pred = fit_predict(model, tr, te, cache)
                    oof[te.index.values] = pred
                    if te.activity.nunique() > 1:
                        fold_rows.append(dict(
                            dataset=ds, split=sp, model=model, fold=k,
                            n_test=len(te), prevalence=round(float(te.activity.mean()), 4),
                            auroc=roc_auc_score(te.activity, pred),
                            auprc=average_precision_score(te.activity, pred)))

                ok = ~np.isnan(oof)
                y, p = df.activity.values[ok], oof[ok]
                for i in np.where(ok)[0]:
                    oof_rows.append(dict(dataset=ds, split=sp, model=model,
                                         smiles=df.smiles[i], activity=int(df.activity[i]),
                                         categories=df.categories[i],
                                         chem_class=folds.chem_class[i],
                                         fold=int(fold[i]), pred=float(oof[i])))
                auroc = roc_auc_score(y, p)
                auprc = average_precision_score(y, p)
                lo_r, hi_r = boot_ci(y, p, roc_auc_score)
                lo_p, hi_p = boot_ci(y, p, average_precision_score)
                pooled_rows.append(dict(
                    dataset=ds, split=sp, model=model, n=int(ok.sum()),
                    prevalence=round(float(y.mean()), 4),
                    auroc=round(auroc, 4), auroc_lo=round(lo_r, 4), auroc_hi=round(hi_r, 4),
                    auprc=round(auprc, 4), auprc_lo=round(lo_p, 4), auprc_hi=round(hi_p, 4)))
                print(f"  {sp:9s} {model:15s} AUROC {auroc:.3f} [{lo_r:.3f},{hi_r:.3f}]   "
                      f"AUPRC {auprc:.3f} [{lo_p:.3f},{hi_p:.3f}]  (chance {y.mean():.3f})")

    pd.DataFrame(fold_rows).to_csv(OUT / "metrics_baselines.csv", index=False)
    pd.DataFrame(oof_rows).to_csv(OUT / "oof_baselines.csv", index=False)
    pd.DataFrame(pooled_rows).to_csv(OUT / "metrics_pooled.csv", index=False)
    print(f"\nwrote metrics_baselines.csv / oof_baselines.csv / metrics_pooled.csv to {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
