"""Cross-organism MORFEUS models: SVM, random forest and AutoML (spec 003 FR-009).

The fitting functions, feature list, tuning budget and seed rule are imported from
07_model_comparison.py (spec 002), unchanged; the folds are the spec-003 folds stored in each
dataset CSV (`random_r<r>`, `grouped_r<r>`). Structures whose descriptors failed (12_*, FR-008)
are left out of these models and counted in every cell record.

Each cell = (arm, dataset, split, repeat, fold) is written to
output/10_cross_organism/cells/<dataset>/<arm>__<dataset>__<split>__r<r>f<k>.* (record last,
companions hash-checked), next to the Chemprop cells. Rerunning skips finished cells.

    PY=~/miniconda3/envs/substrate-gnn/bin/python
    $PY analysis/13_cross_organism_morfeus.py --workers 8
    $PY analysis/13_cross_organism_morfeus.py --status
    MC_SMOKE=1 $PY analysis/13_cross_organism_morfeus.py --limit 3   (separate output folder)
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import shutil
import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _ckpt import LOCAL, ROOT, RunLock, cell_done, clear_cell, sha256, write_cell  # noqa: E402

SMOKE = os.environ.get("MC_SMOKE") == "1"
DATA = ROOT / "input/cross_organism"
# smoke: P. putida descriptors stand in (only the overlapping structures are used; no hash check)
DESC = (ROOT / "input/upstream/descriptors_morfeus_v2.csv") if SMOKE else DATA / "descriptors_morfeus_cross_organism.csv"
DESC_MANIFEST = ROOT / "output/manifest_12_cross_organism_descriptors.json"
DATA_MANIFEST = ROOT / "output/manifest_09_cross_organism_data.json"
OUT = (LOCAL / "smoke/out_xorg_morfeus") if SMOKE else ROOT / "output/10_cross_organism"
SCRATCH = LOCAL / ("smoke" if SMOKE else "") / "cross_organism_automl_scratch"
DATASETS = ("S_cerevisiae_carbon", "E_coli_carbon", "E_coli_merged", "S_cerevisiae_merged")
SPLITS = ("random", "grouped")
ARMS = ("svm_morfeus", "rf_morfeus", "automl_morfeus")
N_REPEATS, N_FOLDS = 5, 5


def _load_spec002():
    spec = importlib.util.spec_from_file_location("model_comparison07", ROOT / "analysis/07_model_comparison.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules["model_comparison07"] = mod
    spec.loader.exec_module(mod)
    return mod


M = _load_spec002()
FEATURES = M.FEATURES  # the 39 MORFEUS columns of Table 2


def data(ds: str):
    """Dataset rows that have descriptors, the feature matrix, and the number left out."""
    p = DATA / f"{ds}.csv"
    if sha256(p) != json.loads(DATA_MANIFEST.read_text())["outputs"][str(p.relative_to(ROOT))]:
        raise SystemExit(f"{p.name} differs from manifest_09; rerun 09_cross_organism_data.py")
    if not SMOKE and sha256(DESC) != json.loads(DESC_MANIFEST.read_text())["outputs"][str(DESC.relative_to(ROOT))]:
        raise SystemExit(f"{DESC.name} differs from manifest_12; rerun 12_cross_organism_descriptors.py")
    df = pd.read_csv(p)
    desc = pd.read_csv(DESC).set_index("inchikey")
    have = df.inchikey.isin(desc.index).to_numpy()
    df = df[have].reset_index(drop=True)
    X = desc.loc[df.inchikey, FEATURES].reset_index(drop=True)
    assert not X.isna().any().any(), "NaN in MORFEUS features"
    return df, X, int((~have).sum())


def cell_name(arm, ds, split, r, k):
    return f"{arm}__{ds}__{split}__r{r}f{k}"


def run_cell(arm, ds, split, r, k) -> str:
    os.environ.update(OMP_NUM_THREADS="1", MKL_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1")
    cell, cdir = cell_name(arm, ds, split, r, k), OUT / "cells" / ds
    if cell_done(cdir, cell):
        return f"{cell}: done earlier"
    clear_cell(cdir, cell)
    t0 = time.time()
    df, X, n_left_out = data(ds)
    f = df[f"{split}_r{r}"].to_numpy()
    tr, te = np.where(f != k)[0], np.where(f == k)[0]
    y, groups, keys = df.activity.to_numpy(), df.structure_key_flat.to_numpy(), df.inchikey.to_numpy()
    if len(set(y[tr])) < 2 or len(set(y[te])) < 2:
        raise RuntimeError(f"{cell}: single-class fold after leaving out structures without descriptors")
    seed = M.INNER_SEED + 100 * r + k  # spec-002 seed rule
    companions = {}
    if arm == "svm_morfeus":
        s, info = M.fit_svm(X.iloc[tr], y[tr], groups[tr], X.iloc[te], seed)
    elif arm == "rf_morfeus":
        s, info = M.fit_rf(X.iloc[tr], y[tr], groups[tr], X.iloc[te], seed)
    elif arm == "automl_morfeus":
        path = SCRATCH / cell
        shutil.rmtree(path, ignore_errors=True)
        try:
            s, info, members = M.fit_automl(X.iloc[tr].reset_index(drop=True), y[tr],
                                            X.iloc[te].reset_index(drop=True), seed, path)
        finally:
            shutil.rmtree(path, ignore_errors=True)
        members.insert(0, "inchikey", keys[te])
        members.insert(1, "y_true", y[te])
        companions["members.csv"] = members
    else:
        raise ValueError(arm)
    oof = pd.DataFrame(dict(model=arm, dataset=ds, split_type=split, repeat=r, fold=k, inchikey=keys[te],
                            y_true=y[te], y_score=s))
    info.update(cell=cell, model=arm, dataset=ds, split_type=split, repeat=r, fold=k, n_train=len(tr),
                n_test=len(te), n_left_out_no_descriptors=n_left_out, features=len(FEATURES), inner_seed=seed,
                outer_auroc=M.auroc(y[te], s), smoke=SMOKE, producer_sha256=sha256(Path(__file__)),
                spec002_sha256=sha256(ROOT / "analysis/07_model_comparison.py"),
                data_sha256=sha256(DATA / f"{ds}.csv"), descriptors_sha256=sha256(DESC),
                wall_seconds=round(time.time() - t0, 1))
    write_cell(cdir, cell, info, {"oof.csv": oof, **companions})
    return f"{cell}: outer AUROC {info['outer_auroc']:.3f} ({info['wall_seconds']:.0f}s)"


def _job(c):
    return run_cell(*c)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--arms", nargs="+", default=list(ARMS), choices=ARMS)
    ap.add_argument("--datasets", nargs="+", default=list(DATASETS), choices=DATASETS)
    ap.add_argument("--status", action="store_true")
    args = ap.parse_args()
    if args.status:
        for a in args.arms:
            for d in args.datasets:
                for s in SPLITS:
                    n = sum(cell_done(OUT / "cells" / d, cell_name(a, d, s, r, k))
                            for r in range(N_REPEATS) for k in range(N_FOLDS))
                    print(f"{a:15s} {d:22s} {s:8s} {n:2d}/25")
        return 0
    for d in args.datasets:
        _, _, n = data(d)  # fail fast on a hash mismatch
        if n:
            print(f"{d}: {n} structures without descriptors are left out of the MORFEUS models", flush=True)
    # AutoML first: it is the slowest arm, so long cells start early and the pool stays full
    order = sorted(args.arms, key=lambda a: ARMS.index(a) * -1)
    todo = [(a, d, s, r, k) for a in order for d in args.datasets for s in SPLITS
            for r in range(N_REPEATS) for k in range(N_FOLDS)]
    todo = [c for c in todo if not cell_done(OUT / "cells" / c[1], cell_name(*c))]
    if args.limit:
        todo = todo[: args.limit]
    SCRATCH.mkdir(parents=True, exist_ok=True)
    OUT.mkdir(parents=True, exist_ok=True)
    with RunLock("cross_organism_morfeus" + ("_smoke" if SMOKE else "")):
        print(f"{len(todo)} MORFEUS cells to run, {args.workers} workers{' [SMOKE]' if SMOKE else ''}", flush=True)
        fails = 0
        with ProcessPoolExecutor(args.workers) as ex:
            futs = {ex.submit(_job, c): c for c in todo}
            for i, f in enumerate(as_completed(futs), 1):
                try:
                    msg = f.result()
                except Exception as exc:  # noqa: BLE001
                    fails += 1
                    msg = f"{cell_name(*futs[f])}: FAILED {type(exc).__name__}: {exc}"
                line = f"{time.strftime('%Y-%m-%d %H:%M:%S')} [{i}/{len(todo)}] {msg}"
                print(line, flush=True)
                with open(OUT / "progress_morfeus.log", "a") as fh:
                    fh.write(line + "\n")
    print(f"finished; {fails} failed (rerun the same command to retry them)")
    return 1 if fails else 0


if __name__ == "__main__":
    raise SystemExit(main())
