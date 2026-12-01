"""Model comparison, Chemprop arm: graph-only D-MPNN on the grouped split (spec 002 FR-008, FR-010).

The other Chemprop cells already exist upstream (graph + RDKit on both splits, graph only on the
random split) and are reused. This script runs the 25 missing cells -- graph only, Tanimoto-
cluster split -- with the upstream spec-031 harness *imported unchanged*, so every Chemprop cell
in the comparison shares one protocol and one seed rule. Only its output locations are redirected:
the harness writes model checkpoints to local disk (NFR-005), and each finished cell's small
record is copied into output/07_model_comparison/cells/chemprop_graph/ (NFR-001).

Resume rules per cell: a valid record in the Drive folder -> skip; a complete local archive whose
record was not yet copied -> copy only (EC-3); anything else -> wipe and refit.

Run with the chemprop interpreter, from 11222026/:
    ~/miniconda3/envs/chemprop/bin/python analysis/07b_chemprop_cells.py --workers 8
Smoke (2 trials, 1 member, 2 epochs, separate folders):
    MC_SMOKE=1 ~/miniconda3/envs/chemprop/bin/python analysis/07b_chemprop_cells.py --limit 2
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
FOLD_FILE = ROOT / "input/upstream/splits_combined_tanimoto_cluster.csv"  # pinned, upstream row order
FOLD_MANIFEST = ROOT / "output/manifest_06_classes_splits.json"
BASE = LOCAL / ("smoke" if SMOKE else "") / "chemprop"
OUT = Path(os.environ.get("MC_OUT", ROOT / "output/07_model_comparison"))
if SMOKE:
    OUT = LOCAL / "smoke/out"
CELLS = OUT / "cells" / "chemprop_graph"
ARM, VARIANT, UP_SPLIT, SPLIT = "graph", "combined", "tanimoto_cluster", "grouped"
N_REPEATS, N_FOLDS = 5, 5


def _load_harness():
    """Import upstream 21_dmpnn_harness.py and point its writes at local disk (CON-001)."""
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


H = _load_harness()  # module level: spawned workers re-import this file and get the same setup


def cell_tuple(r, k):
    return (ARM, VARIANT, UP_SPLIT, r, k)


def our_name(r, k):
    return f"chemprop_graph__{SPLIT}__r{r}f{k}"


def folds_frame() -> pd.DataFrame:
    want = json.loads(FOLD_MANIFEST.read_text())["inputs"][str(FOLD_FILE.relative_to(ROOT))]
    if sha256(FOLD_FILE) != want:
        raise SystemExit(f"FR-003: {FOLD_FILE.name} differs from manifest_06")
    return pd.read_csv(FOLD_FILE)


def local_complete(r, k) -> bool:
    """A harness archive is complete if cell.json and preds.csv agree on the row count."""
    a = H.ARCHIVE / H.cell_name(cell_tuple(r, k))
    try:
        meta = json.loads((a / "cell.json").read_text())
        n = len(pd.read_csv(a / "preds.csv"))
    except (OSError, ValueError, pd.errors.ParserError):
        return False
    return n == meta["n_inner_val"] + meta["n_test"]


def publish(r, k) -> str:
    """Copy one finished local archive into the Drive cell folder; record written last."""
    a = H.ARCHIVE / H.cell_name(cell_tuple(r, k))
    meta = json.loads((a / "cell.json").read_text())
    preds = pd.read_csv(a / "preds.csv")
    te = preds[preds.role == "outer_test"]
    oof = pd.DataFrame(dict(model="chemprop_graph", split_type=SPLIT, repeat=r, fold=k,
                            inchikey=te.inchikey, y_true=te.y_true, y_score=te.y_score))
    rec = {**meta, "arm": "chemprop_graph", "split_type": SPLIT, "upstream_split": UP_SPLIT,
           "outer_auroc": meta["outer_test_auroc"], "smoke": SMOKE,
           "local_archive": str(a), "harness_sha256": sha256(UPSTREAM / "21_dmpnn_harness.py")}
    write_cell(CELLS, our_name(r, k), rec, {
        "oof.csv": oof,
        "preds_full.csv": (a / "preds.csv").read_bytes(),          # inner-val + test, members
        "hyperopt_trials.csv": (a / "hyperopt_trials.csv").read_bytes(),
    })
    return f"{our_name(r, k)}: test AUROC {meta['outer_test_auroc']:.3f} ({meta['wall_seconds']:.0f}s)"


def job(r, k) -> str:
    name = our_name(r, k)
    if cell_done(CELLS, name):
        return f"{name}: done earlier"
    clear_cell(CELLS, name)
    if local_complete(r, k):
        return publish(r, k) + " [copied from local archive]"
    shutil.rmtree(H.ARCHIVE / H.cell_name(cell_tuple(r, k)), ignore_errors=True)  # partial archive
    sp = folds_frame()
    H.run_cell(cell_tuple(r, k), sp.smiles_canonical.tolist(), sp.activity.to_numpy(),
               sp.structure_key_flat.to_numpy(), sp[f"fold_r{r}"].to_numpy(), sp.inchikey.tolist())
    return publish(r, k)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--status", action="store_true")
    args = ap.parse_args()
    todo = [(r, k) for r in range(N_REPEATS) for k in range(N_FOLDS)]
    if args.status:
        print(f"chemprop_graph grouped: {sum(cell_done(CELLS, our_name(*c)) for c in todo)}/25 finished")
        return 0
    folds_frame()  # fail fast
    todo = [c for c in todo if not cell_done(CELLS, our_name(*c))]
    if args.limit:
        todo = todo[: args.limit]
    for d in (H.ARCHIVE, H.SCRATCH, CELLS):
        d.mkdir(parents=True, exist_ok=True)
    log = OUT / "progress.log"
    with RunLock("model_comparison_chemprop" + ("_smoke" if SMOKE else "")):
        print(f"{len(todo)} chemprop cells to run, {args.workers} workers"
              f"{' [SMOKE]' if SMOKE else ''}; finished cells are skipped", flush=True)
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
                with open(log, "a") as fh:
                    fh.write(line + "\n")
    print(f"finished; {fails} failed (rerun the same command to retry them)")
    return 1 if fails else 0


if __name__ == "__main__":
    raise SystemExit(main())
