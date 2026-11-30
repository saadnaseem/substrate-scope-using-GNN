#!/usr/bin/env python3
"""
05_benchmark_dmpnn.py — re-run the chemprop D-MPNN on the committed splits.

Serves: sdd/specs/024-sacc-honest-rebenchmark
Reads : analysis/sacc/out/dataset_*.csv, analysis/sacc/out/splits_*.csv
        the D-MPNN hyperparameters actually used in the original run, copied verbatim from
        pipeline/biolog_data_V9_saccromyces_09242025 copy/chemprop/hyperparameters.json
Writes: analysis/sacc/out/oof_dmpnn.csv        out-of-fold prediction per compound
        analysis/sacc/out/metrics_dmpnn.csv    per-fold metrics
        analysis/sacc/runs/<tag>/              chemprop's own logs + checkpoints

What is different from the original run
---------------------------------------
The original run (checkpoints_rdkit/0..9) called `chemprop_train` on `activity_80.csv` with
`--split_type random --split_sizes 0.8 0.1 0.1`, letting chemprop choose its own internal
partition per seed, then predicted `test_20.csv`. That means: an unseeded outer 80/20 split
(made in a notebook with `df.sample` and no `random_state`), a different inner split per
seed, and no leakage control.

Here the outer partition comes from the hashed `splits_*.csv` files, chemprop is handed
explicit `--separate_val_path` / `--separate_test_path`, and `--split_type` never fires.
Architecture, features and epoch count are unchanged, so any difference in the metric is
attributable to the split and the target definition — not to the model.

Usage
-----
    python 05_benchmark_dmpnn.py                     # all datasets x all splits
    python 05_benchmark_dmpnn.py --datasets carbon_only --splits scaffold
    python 05_benchmark_dmpnn.py --epochs 5 --smoke   # fast wiring check
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score, roc_auc_score

ANALYSIS = Path(__file__).resolve().parents[1]
OUT = ANALYSIS / "out"
RUNS = ANALYSIS / "runs"
PIPELINE = ANALYSIS.parents[1] / "pipeline/biolog_data_V9_saccromyces_09242025 copy"

# Verbatim from the original run's hyperparameters.json / args.json.
HPARAMS = {"depth": 3, "dropout": 0.05, "ffn_hidden_size": 1500,
           "ffn_num_layers": 3, "hidden_size": 1500}
BATCH_SIZE = 50
SEED = 20260908
VAL_FRACTION = 0.1  # carved out of the training folds, seeded, stratified


def run_fold(ds: str, sp: str, k: int, df: pd.DataFrame, fold: np.ndarray,
             epochs: int, workdir: Path) -> pd.DataFrame | None:
    """Train on folds != k, predict fold k. Returns a frame of (smiles, activity, pred)."""
    train_idx = np.where(fold != k)[0]
    test_idx = np.where(fold == k)[0]
    if len(test_idx) == 0 or len(train_idx) == 0:
        return None
    ytr = df.activity.values[train_idx]
    if len(np.unique(ytr)) < 2 or len(np.unique(df.activity.values[test_idx])) < 2:
        print(f"    fold {k}: single-class train or test, skipped")
        return None

    # Stratified, seeded validation carve-out. chemprop needs a val set for early stopping;
    # taking it from the TRAINING folds only keeps the test fold untouched.
    rng = np.random.default_rng(SEED + k)
    val_idx = []
    for cls in (0, 1):
        pool = train_idx[ytr == cls]
        n_val = max(1, int(round(len(pool) * VAL_FRACTION)))
        val_idx += list(rng.choice(pool, size=min(n_val, len(pool) - 1), replace=False))
    val_idx = np.array(sorted(val_idx))
    fit_idx = np.array(sorted(set(train_idx) - set(val_idx)))

    workdir.mkdir(parents=True, exist_ok=True)
    cols = ["smiles", "activity"]
    df.iloc[fit_idx][cols].to_csv(workdir / "train.csv", index=False)
    df.iloc[val_idx][cols].to_csv(workdir / "val.csv", index=False)
    df.iloc[test_idx][cols].to_csv(workdir / "test.csv", index=False)
    (workdir / "hyperparameters.json").write_text(json.dumps(HPARAMS, indent=2))

    # chemprop_predict does not accept --target_columns, so the shared block holds only
    # the arguments both entry points understand.
    common = ["--smiles_columns", "smiles",
              "--features_generator", "rdkit_2d_normalized", "--no_features_scaling"]
    train_cmd = [
        "chemprop_train",
        "--data_path", str(workdir / "train.csv"),
        "--separate_val_path", str(workdir / "val.csv"),
        "--separate_test_path", str(workdir / "test.csv"),
        "--dataset_type", "classification",
        "--config_path", str(workdir / "hyperparameters.json"),
        "--save_dir", str(workdir / "ckpt"),
        "--epochs", str(epochs),
        "--batch_size", str(BATCH_SIZE),
        "--metric", "prc-auc", "--extra_metrics", "auc",
        "--seed", str(SEED), "--pytorch_seed", str(SEED),
        "--num_workers", "0", "--quiet",
        "--target_columns", "activity",
        *common,
    ]
    t0 = time.time()
    r = subprocess.run(train_cmd, capture_output=True, text=True)
    if r.returncode != 0:
        print(f"    fold {k}: TRAIN FAILED\n{r.stdout[-1500:]}\n{r.stderr[-2500:]}")
        return None

    preds_path = workdir / "preds.csv"
    pred_cmd = [
        "chemprop_predict",
        "--test_path", str(workdir / "test.csv"),
        "--checkpoint_dir", str(workdir / "ckpt"),
        "--preds_path", str(preds_path),
        "--num_workers", "0",
        *common,
    ]
    r = subprocess.run(pred_cmd, capture_output=True, text=True)
    if r.returncode != 0:
        print(f"    fold {k}: PREDICT FAILED\n{r.stdout[-1500:]}\n{r.stderr[-2500:]}")
        return None

    preds = pd.read_csv(preds_path)
    truth = df.iloc[test_idx].reset_index(drop=True)
    out = pd.DataFrame(dict(
        dataset=ds, split=sp, model="dmpnn", fold=k,
        smiles=truth.smiles, activity=truth.activity,
        categories=truth.categories,
        pred=preds["activity"].values))
    print(f"    fold {k}: n_fit={len(fit_idx)} n_val={len(val_idx)} n_test={len(test_idx)} "
          f"AUROC {roc_auc_score(out.activity, out.pred):.3f} "
          f"AUPRC {average_precision_score(out.activity, out.pred):.3f} "
          f"({time.time()-t0:.0f}s)")
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--datasets", nargs="+",
                    default=["merged_as_published", "carbon_only", "carbon_only_strict"])
    ap.add_argument("--splits", nargs="+", default=["random", "scaffold", "class"])
    ap.add_argument("--epochs", type=int, default=30)
    ap.add_argument("--smoke", action="store_true",
                    help="one fold per (dataset, split) — wiring check only")
    ap.add_argument("--keep-runs", action="store_true",
                    help="keep chemprop checkpoints (large); default deletes them")
    a = ap.parse_args()

    if shutil.which("chemprop_train") is None:
        print("chemprop_train not on PATH. Activate the modelling environment first "
              "(see sdd/specs/024-sacc-honest-rebenchmark/plan.md step 0).", file=sys.stderr)
        return 2

    all_oof, all_fold = [], []
    for ds in a.datasets:
        df = pd.read_csv(OUT / f"dataset_{ds}.csv").reset_index(drop=True)
        for sp in a.splits:
            folds = pd.read_csv(OUT / f"splits_{ds}_{sp}.csv")
            assert (folds.smiles.values == df.smiles.values).all(), \
                f"split {ds}/{sp} not row-aligned with dataset"
            fold = folds.fold.values
            ks = sorted(set(fold))[: 1 if a.smoke else None]
            print(f"\n=== D-MPNN  {ds}  {sp}  ({len(ks)} folds, {a.epochs} epochs) ===")
            for k in ks:
                wd = RUNS / f"{ds}__{sp}__fold{k}"
                res = run_fold(ds, sp, k, df, fold, a.epochs, wd)
                if res is None:
                    continue
                all_oof.append(res)
                all_fold.append(dict(
                    dataset=ds, split=sp, model="dmpnn", fold=k, n_test=len(res),
                    prevalence=round(float(res.activity.mean()), 4),
                    auroc=roc_auc_score(res.activity, res.pred),
                    auprc=average_precision_score(res.activity, res.pred)))
                if not a.keep_runs:
                    shutil.rmtree(wd / "ckpt", ignore_errors=True)

    if not all_oof:
        print("no folds completed", file=sys.stderr)
        return 1
    oof = pd.concat(all_oof, ignore_index=True)
    suffix = "_smoke" if a.smoke else ""
    oof.to_csv(OUT / f"oof_dmpnn{suffix}.csv", index=False)
    pd.DataFrame(all_fold).to_csv(OUT / f"metrics_dmpnn{suffix}.csv", index=False)

    print("\n=== pooled out-of-fold D-MPNN ===")
    for (ds, sp), g in oof.groupby(["dataset", "split"]):
        if g.activity.nunique() < 2:
            continue
        print(f"  {ds:22s} {sp:9s} n={len(g):3d} AUROC {roc_auc_score(g.activity,g.pred):.3f} "
              f"AUPRC {average_precision_score(g.activity,g.pred):.3f} "
              f"(chance {g.activity.mean():.3f})")
    print(f"\nwrote oof_dmpnn{suffix}.csv / metrics_dmpnn{suffix}.csv to {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
