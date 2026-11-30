#!/usr/bin/env python
"""Nested-CV harness for the chemprop 1.7.1 D-MPNN on spec 029's committed folds.

Serves: sdd/specs/031-putida-chemprop-dmpnn TG-03 … TG-05, TG-08 archival (FR-001 … FR-013,
FR-016, FR-020, FR-028 … FR-030; NFR-001 … NFR-005, NFR-009). Run with the **chemprop**
interpreter (Python 3.11):

    ~/miniconda3/envs/chemprop/bin/python analysis/putida/scripts/21_dmpnn_harness.py [--workers 8]

Protocol (ADR-024)
------------------
For each cell = (arm, variant, split type, repeat, outer fold):

1. Outer train/test come from the committed fold file, hash-verified (``load_splits``).
   ``--num_folds`` is never passed: in 1.7.1 it re-splits at ``seed + fold`` (FR-001).
2. The outer training fold is split once, stratified and grouped by ``structure_key_flat``,
   into inner-train / inner-validation (80/20).
3. 20 TPE trials (10 random start-up, then TPE; FR-005) over the basic space with hidden size
   capped at 600 (FR-006): depth 2-6, ffn_num_layers 1-3, dropout 0-0.4, hidden 300-600. Each
   trial trains on inner-train and is scored by AUROC on inner-validation. The cap is why this
   is a Python driver: ``chemprop_hyperopt`` hard-codes 300-2400.
4. The winning configuration is retrained as a 5-member ensemble (FR-007) on inner-train with
   inner-validation for checkpoint selection; ``--class_balance`` is never passed (FR-008).
5. One ``chemprop_predict`` call scores inner-validation and outer-test compounds with
   individual ensemble predictions. Inner-validation predictions are used only by the
   calibration step (FR-020); outer-test predictions are the OOF scores.

Arms: ``rdkit`` = ``--features_generator rdkit_2d_normalized --no_features_scaling`` (FR-009);
``graph`` = no extra features (FR-010). Primary split: both arms x both variants. Scaffold and
tanimoto_cluster: the pre-registered ``rdkit`` arm, both variants.

Seeds (FR-028): ``--seed`` = 0 (irrelevant under predetermined folds, recorded) and
``--pytorch_seed`` = 1000*repeat + 10*fold + trial-or-member index. CPU only (FR-030).

Heavy scratch lives on local disk (``PHASE_P_SCRATCH``, default under the system temp dir) so
Google Drive does not sync thousands of transient files; each finished cell's archive
(args.json, checkpoints, saved SMILES splits, trial log, selected config, predictions) is
copied under ``analysis/putida/runs/dmpnn/`` through the write guard (FR-029).
"""

from __future__ import annotations

import argparse
import json
import os
import pickle
import shutil
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from functools import partial
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import (  # noqa: E402
    N_FOLDS, OUT_DIR, PHASE_P_ROOT, PRIMARY_SPLIT, fold_columns, load_splits, safe_write_path,
    write_text,
)
from _metrics import auroc  # noqa: E402

BIN = Path(sys.executable).parent
N_TRIALS = 20
N_STARTUP = 10
ENSEMBLE = 5
EPOCHS = 30
INNER_SEED = 31031
ARCHIVE = PHASE_P_ROOT / "runs" / "dmpnn"
SCRATCH = Path(os.environ.get("PHASE_P_SCRATCH", Path(tempfile.gettempdir()) / "phaseP_dmpnn"))
RD = ["--features_generator", "rdkit_2d_normalized", "--no_features_scaling"]
COMMON = ["--dataset_type", "classification", "--metric", "auc",
          "--extra_metrics", "prc-auc", "--no_cuda", "--num_workers", "0", "--quiet"]
ENV = {**os.environ, "OMP_NUM_THREADS": "1", "MKL_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1"}


def cells(only_primary: bool = False) -> list[tuple]:
    out = []
    plan = [(arm, v, PRIMARY_SPLIT) for arm in ("rdkit", "graph") for v in ("combined", "biolog_only")]
    if not only_primary:
        plan += [("rdkit", v, s) for s in ("scaffold", "tanimoto_cluster") for v in ("combined", "biolog_only")]
    for arm, v, s in plan:
        for r in range(len(fold_columns())):
            for k in range(N_FOLDS):
                out.append((arm, v, s, r, k))
    return out


def cell_name(c) -> str:
    arm, v, s, r, k = c
    return f"{arm}__{v}__{s}__r{r}f{k}"


def inner_split(tr: np.ndarray, y: np.ndarray, groups: np.ndarray, seed: int):
    from sklearn.model_selection import StratifiedGroupKFold
    sgkf = StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=seed)
    itr, iva = next(iter(sgkf.split(tr, y[tr], groups[tr])))
    return tr[itr], tr[iva]


def run(cmd: list[str], log: Path) -> subprocess.CompletedProcess:
    r = subprocess.run(cmd, capture_output=True, text=True, env=ENV)
    log.write_text("$ " + " ".join(map(str, cmd)) + "\n\n" + r.stdout + "\n--- stderr ---\n" + r.stderr[-20000:])
    if r.returncode != 0:
        raise RuntimeError(f"command failed ({r.returncode}); see {log}")
    return r


def train(data: Path, folds: Path, save: Path, cfg: dict, arm: str, pt_seed: int, ens: int) -> float:
    cmd = [str(BIN / "chemprop_train"), "--data_path", str(data), *COMMON,
           "--split_type", "predetermined", "--folds_file", str(folds),
           "--val_fold_index", "1", "--test_fold_index", "2",
           "--epochs", str(EPOCHS), "--hidden_size", str(cfg["hidden_size"]), "--depth", str(cfg["depth"]),
           "--ffn_num_layers", str(cfg["ffn_num_layers"]), "--dropout", str(cfg["dropout"]),
           "--ensemble_size", str(ens), "--seed", "0", "--pytorch_seed", str(pt_seed),
           "--save_smiles_splits", "--save_dir", str(save)]
    if arm == "rdkit":
        cmd += RD
    run(cmd, save.with_suffix(".log"))
    sc = pd.read_csv(save / "test_scores.csv")
    return float(sc.filter(like="Mean auc").iloc[0, 0])


def run_cell(c, smiles: list[str], y: np.ndarray, groups: np.ndarray, folds_col: np.ndarray,
             inchikeys: list[str]) -> str:
    from hyperopt import STATUS_OK, Trials, fmin, hp, tpe

    arm, variant, split_type, r, k = c
    name = cell_name(c)
    archive = ARCHIVE / name
    if (archive / "preds.csv").is_file():
        return f"{name}: cached"
    t0 = time.time()
    work = SCRATCH / name
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir(parents=True)
    data = work / "data.csv"
    pd.DataFrame(dict(smiles=smiles, activity=y)).to_csv(data, index=False)

    te = np.where(folds_col == k)[0]
    tr = np.where(folds_col != k)[0]
    if len(set(y[tr])) < 2 or len(set(y[te])) < 2:
        return f"{name}: ABORT single-class fold"
    itr, iva = inner_split(tr, y, groups, INNER_SEED + 100 * r + k)
    assert not set(iva) & set(te) and not set(itr) & set(te)
    folds = work / "inner_folds.pkl"
    with open(folds, "wb") as fh:
        pickle.dump([list(map(int, itr)), list(map(int, iva)), list(map(int, iva))], fh)

    space = {
        "depth": hp.quniform("depth", 2, 6, 1),
        "ffn_num_layers": hp.quniform("ffn_num_layers", 1, 3, 1),
        "dropout": hp.quniform("dropout", 0.0, 0.4, 0.05),
        "hidden_size": hp.quniform("hidden_size", 300, 600, 100),
    }
    log: list[dict] = []

    def objective(p):
        cfg = dict(depth=int(p["depth"]), ffn_num_layers=int(p["ffn_num_layers"]),
                   dropout=round(float(p["dropout"]), 2), hidden_size=int(p["hidden_size"]))
        i = len(log)
        try:
            score = train(data, folds, work / f"trial_{i:02d}", cfg, arm, 1000 * r + 10 * k + i, 1)
        except RuntimeError as exc:
            score = float("nan")
            cfg["error"] = str(exc)
        shutil.rmtree(work / f"trial_{i:02d}", ignore_errors=True)  # trial checkpoints are not kept
        log.append(dict(trial=i, inner_val_auroc=score, **cfg))
        return {"loss": 1.0 - score if np.isfinite(score) else 1.0, "status": STATUS_OK}

    fmin(objective, space, algo=partial(tpe.suggest, n_startup_jobs=N_STARTUP), max_evals=N_TRIALS,
         trials=Trials(), rstate=np.random.default_rng(INNER_SEED + 1000 * r + 10 * k), show_progressbar=False)
    trials = pd.DataFrame(log)
    best = trials.loc[trials.inner_val_auroc.idxmax()]
    cfg = {key: (int(best[key]) if key != "dropout" else float(best[key]))
           for key in ("depth", "ffn_num_layers", "dropout", "hidden_size")}

    final = work / "final"
    pt_seed = 1000 * r + 10 * k + 500
    train(data, folds, final, cfg, arm, pt_seed, ENSEMBLE)

    pred_idx = np.concatenate([iva, te])
    pin = work / "predict_in.csv"
    pd.DataFrame(dict(smiles=[smiles[i] for i in pred_idx])).to_csv(pin, index=False)
    pout = work / "predict_out.csv"
    cmd = [str(BIN / "chemprop_predict"), "--test_path", str(pin), "--checkpoint_dir", str(final),
           "--preds_path", str(pout), "--individual_ensemble_predictions", "--no_cuda", "--num_workers", "0"]
    if arm == "rdkit":
        cmd += RD
    run(cmd, work / "predict.log")
    P = pd.read_csv(pout)
    if len(P) != len(pred_idx) or list(P.smiles) != [smiles[i] for i in pred_idx]:
        raise RuntimeError(f"{name}: chemprop_predict dropped or reordered rows")
    member_cols = [c_ for c_ in P.columns if "model_" in c_]
    preds = pd.DataFrame(dict(
        inchikey=[inchikeys[i] for i in pred_idx], row=pred_idx,
        role=["inner_val"] * len(iva) + ["outer_test"] * len(te),
        y_true=y[pred_idx], y_score=P[P.columns[1]].to_numpy(),
    ))
    for j, col in enumerate(member_cols):
        preds[f"member_{j}"] = P[col].to_numpy()
    preds["ensemble_var"] = preds[[f"member_{j}" for j in range(len(member_cols))]].var(axis=1, ddof=0)

    meta = dict(cell=name, arm=arm, variant=variant, split_type=split_type, repeat=r, fold=k,
                n_outer_train=len(tr), n_inner_train=len(itr), n_inner_val=len(iva), n_test=len(te),
                selected_config=cfg, selected_inner_val_auroc=float(best.inner_val_auroc),
                config_at_boundary={kk: (cfg[kk] in {"depth": (2, 6), "ffn_num_layers": (1, 3),
                                                     "dropout": (0.0, 0.4), "hidden_size": (300, 600)}[kk])
                                    for kk in cfg},
                n_trials=N_TRIALS, n_startup=N_STARTUP, ensemble_size=ENSEMBLE, epochs=EPOCHS,
                seed=0, pytorch_seed_final=pt_seed, pytorch_seed_trials=f"{1000 * r + 10 * k}+trial",
                inner_seed=INNER_SEED + 100 * r + k, class_balance=False, cuda=False,
                outer_test_auroc=auroc(y[te], preds.loc[preds.role == "outer_test", "y_score"].to_numpy()),
                wall_seconds=round(time.time() - t0, 1))

    # archive (FR-029): everything except the bulky scratch data file, through the write guard
    safe_write_path(archive)
    if archive.exists():
        shutil.rmtree(archive)
    shutil.copytree(final, archive / "final")
    shutil.copy(folds, archive / "inner_folds.pkl")
    shutil.copy(final.with_suffix(".log"), archive / "final_train.log")
    shutil.copy(work / "predict.log", archive / "predict.log")
    trials.to_csv(archive / "hyperopt_trials.csv", index=False)
    write_text(archive / "cell.json", json.dumps(meta, indent=2) + "\n")
    preds.to_csv(archive / "preds.csv", index=False)  # written last: marks the cell complete
    shutil.rmtree(work, ignore_errors=True)
    return f"{name}: test AUROC {meta['outer_test_auroc']:.3f}  cfg {cfg}  {meta['wall_seconds']:.0f}s"


def _job(c):
    arm, v, s, r, k = c
    sp = load_splits(v, s)  # hash-verified in every worker (CK-18, NFR-001)
    return run_cell(c, sp.smiles_canonical.tolist(), sp.activity.to_numpy(),
                    sp.structure_key_flat.to_numpy(), sp[f"fold_r{r}"].to_numpy(), sp.inchikey.tolist())


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--primary-only", action="store_true")
    ap.add_argument("--limit", type=int, default=0, help="run only the first N cells (smoke)")
    args = ap.parse_args()
    todo = cells(args.primary_only)
    if args.limit:
        todo = todo[: args.limit]
    SCRATCH.mkdir(parents=True, exist_ok=True)
    ARCHIVE.mkdir(parents=True, exist_ok=True)
    freeze = subprocess.run([str(BIN / "python"), "-m", "pip", "freeze"], capture_output=True, text=True).stdout
    write_text(ARCHIVE / "pip_freeze.txt", freeze)
    print(f"{len(todo)} cells, {args.workers} workers, scratch {SCRATCH}", flush=True)
    failures = 0
    with ProcessPoolExecutor(args.workers) as ex:
        futs = {ex.submit(_job, c): c for c in todo}
        for i, f in enumerate(as_completed(futs), 1):
            try:
                print(f"[{i}/{len(todo)}] {f.result()}", flush=True)
            except Exception as exc:  # noqa: BLE001 -- report and continue; rerun resumes
                failures += 1
                print(f"[{i}/{len(todo)}] {cell_name(futs[f])}: FAILED {exc}", flush=True)
    print(f"done; {failures} failures")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
