"""Cross-organism Chemprop + RDKit 2D cells (spec 003): S. cerevisiae and E. coli Nissle, two views.

Uses the upstream spec-031 harness imported unchanged (same protocol and seed rules as every Chemprop
cell in this paper); only its output locations are redirected. Model checkpoints stay on local disk;
each finished cell's small record goes to output/10_cross_organism/cells/<dataset>/ (record written
last, companions hash-checked). Rerunning skips finished cells, copies cells that finished locally but
were not yet recorded, and redoes partial ones.

Run with the chemprop interpreter, from 11222026/:
    ~/miniconda3/envs/chemprop/bin/python analysis/10_cross_organism_chemprop.py --workers 8
    ~/miniconda3/envs/chemprop/bin/python analysis/10_cross_organism_chemprop.py --status
Graph-only arm: prefix MC_ARM=graph (default MC_ARM=rdkit, graph + RDKit 2D).
Smoke (2 trials, 1 member, 2 epochs, separate folders):
    MC_SMOKE=1 ~/miniconda3/envs/chemprop/bin/python analysis/10_cross_organism_chemprop.py --limit 2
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

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _ckpt import LOCAL, ROOT, RunLock, cell_done, clear_cell, sha256, write_cell  # noqa: E402

SMOKE = os.environ.get("MC_SMOKE") == "1"
UPSTREAM = ROOT.parent / "analysis/putida/scripts"
DATA = ROOT / "input/cross_organism"
DATA_MANIFEST = ROOT / "output/manifest_09_cross_organism_data.json"
BASE = LOCAL / ("smoke" if SMOKE else "") / "cross_organism_chemprop"
OUT = (LOCAL / "smoke/out_xorg") if SMOKE else ROOT / "output/10_cross_organism"
DATASETS = ("S_cerevisiae_carbon", "E_coli_carbon", "E_coli_merged", "S_cerevisiae_merged")
SPLITS = ("random", "grouped")
# MC_ARM selects the model: rdkit = graph + RDKit 2D (default), graph = graph only (upstream harness arms)
ARM = os.environ.get("MC_ARM", "rdkit")
assert ARM in ("rdkit", "graph"), ARM
MODEL = f"chemprop_{ARM}"
N_REPEATS, N_FOLDS = 5, 5


def _load_harness():
    spec = importlib.util.spec_from_file_location("dmpnn_harness", UPSTREAM / "21_dmpnn_harness.py")
    h = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(h)
    h.ARCHIVE = BASE / "archive"
    h.SCRATCH = BASE / "scratch"

    def _local_only(p):
        p = Path(p).resolve()
        if BASE.resolve() not in p.parents and p != BASE.resolve():
            raise RuntimeError(f"refusing to write outside {BASE}: {p}")
        return p

    def _write_text(p, text):
        p = _local_only(p)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)
        return p

    h.safe_write_path = _local_only
    h.write_text = _write_text
    if SMOKE:
        h.N_TRIALS, h.N_STARTUP, h.ENSEMBLE, h.EPOCHS = 2, 1, 1, 2
    return h


H = _load_harness()


def data(dataset: str) -> pd.DataFrame:
    p = DATA / f"{dataset}.csv"
    want = json.loads(DATA_MANIFEST.read_text())["outputs"][str(p.relative_to(ROOT))]
    if sha256(p) != want:
        raise SystemExit(f"{p.name} differs from manifest_09; rerun 09_cross_organism_data.py")
    return pd.read_csv(p)


def cell_tuple(ds, split, r, k):
    return (ARM, ds, split, r, k)  # harness cell name: rdkit__<dataset>__<split>__r{r}f{k}


def our_name(ds, split, r, k):
    return f"{MODEL}__{ds}__{split}__r{r}f{k}"


def local_complete(c) -> bool:
    a = H.ARCHIVE / H.cell_name(c)
    try:
        meta = json.loads((a / "cell.json").read_text())
        n = len(pd.read_csv(a / "preds.csv"))
    except (OSError, ValueError, pd.errors.ParserError):
        return False
    return n == meta["n_inner_val"] + meta["n_test"]


def publish(ds, split, r, k) -> str:
    c = cell_tuple(ds, split, r, k)
    a = H.ARCHIVE / H.cell_name(c)
    meta = json.loads((a / "cell.json").read_text())
    preds = pd.read_csv(a / "preds.csv")
    te = preds[preds.role == "outer_test"]
    oof = pd.DataFrame(dict(model=MODEL, dataset=ds, split_type=split, repeat=r, fold=k,
                            inchikey=te.inchikey, y_true=te.y_true, y_score=te.y_score))
    rec = {**meta, "dataset": ds, "model": MODEL, "outer_auroc": meta["outer_test_auroc"], "smoke": SMOKE,
           "producer_sha256": sha256(Path(__file__)),
           "local_archive": str(a), "harness_sha256": sha256(UPSTREAM / "21_dmpnn_harness.py"),
           "data_sha256": sha256(DATA / f"{ds}.csv")}
    write_cell(OUT / "cells" / ds, our_name(ds, split, r, k), rec, {
        "oof.csv": oof, "preds_full.csv": (a / "preds.csv").read_bytes(),
        "hyperopt_trials.csv": (a / "hyperopt_trials.csv").read_bytes()})
    return f"{our_name(ds, split, r, k)}: test AUROC {meta['outer_test_auroc']:.3f} ({meta['wall_seconds']:.0f}s)"


def job(ds, split, r, k) -> str:
    name, cdir, c = our_name(ds, split, r, k), OUT / "cells" / ds, cell_tuple(ds, split, r, k)
    if cell_done(cdir, name):
        return f"{name}: done earlier"
    clear_cell(cdir, name)
    if local_complete(c):
        return publish(ds, split, r, k) + " [copied from local archive]"
    shutil.rmtree(H.ARCHIVE / H.cell_name(c), ignore_errors=True)
    df = data(ds)
    H.run_cell(c, df.smiles_canonical.tolist(), df.activity.to_numpy(), df.structure_key_flat.to_numpy(),
               df[f"{split}_r{r}"].to_numpy(), df.inchikey.tolist())
    return publish(ds, split, r, k)


def all_cells():
    return [(d, s, r, k) for d in DATASETS for s in SPLITS for r in range(N_REPEATS) for k in range(N_FOLDS)]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--datasets", nargs="+", default=list(DATASETS), choices=DATASETS)
    ap.add_argument("--status", action="store_true")
    args = ap.parse_args()
    todo = [c for c in all_cells() if c[0] in args.datasets]
    if args.status:
        for d in args.datasets:
            for s in SPLITS:
                n = sum(cell_done(OUT / "cells" / d, our_name(d, s, r, k)) for r in range(5) for k in range(5))
                print(f"{MODEL:15s} {d:22s} {s:8s} {n:2d}/25")
        return 0
    for d in args.datasets:
        data(d)  # fail fast on a hash mismatch
    todo = [c for c in todo if not cell_done(OUT / "cells" / c[0], our_name(*c))]
    if args.limit:
        todo = todo[: args.limit]
    for d in (H.ARCHIVE, H.SCRATCH, OUT):
        d.mkdir(parents=True, exist_ok=True)
    with RunLock("cross_organism_chemprop" + ("" if ARM == "rdkit" else f"_{ARM}") + ("_smoke" if SMOKE else "")):
        print(f"{len(todo)} {MODEL} cells to run, {args.workers} workers{' [SMOKE]' if SMOKE else ''}", flush=True)
        fails = 0
        with ProcessPoolExecutor(args.workers) as ex:
            futs = {ex.submit(job, *c): c for c in todo}
            for i, f in enumerate(as_completed(futs), 1):
                try:
                    msg = f.result()
                except Exception as exc:  # noqa: BLE001
                    fails += 1
                    msg = f"{our_name(*futs[f])}: FAILED {type(exc).__name__}: {exc}"
                line = f"{time.strftime('%Y-%m-%d %H:%M:%S')} [{i}/{len(todo)}] {msg}"
                print(line, flush=True)
                with open(OUT / "progress.log", "a") as fh:
                    fh.write(line + "\n")
    print(f"finished; {fails} failed (rerun the same command to retry them)")
    return 1 if fails else 0


if __name__ == "__main__":
    raise SystemExit(main())
