#!/usr/bin/env python
"""Spec 031 TG-02: chemprop 1.7.1 smoke test and CPU timing (FR-001, FR-009, FR-030, FR-031).

Not a result. Exercises the exact CLI forms the TG-03..TG-05 harness will use, confirms that
predetermined folds are honoured row-for-row, confirms the two v1.7.1 guard-rails, and times
one trial and one full-size fit so the coordinator can budget the nested run.

Stages (each can be selected with ``--stage``):

* ``train``    40 rows, ``--split_type predetermined --folds_file`` (3 explicit folds), RDKit
               features, 2 epochs; verifies saved splits == intended indices; then predict.
* ``guards``   negative checks: rdkit_2d_normalized without ``--no_features_scaling`` must fail;
               ``--val_fold_index 0`` with default split sizes must fail (falsy-index bug).
* ``hyperopt`` ``chemprop_hyperopt`` 2 iters x 4 epochs (search space needs epochs >= 4: warmup_epochs is
               always built as quniform(1, epochs // 2)) on the 40 rows, two forms:
               (a) predetermined (single inner split) and (b) index_predetermined (K inner folds).
* ``interpret`` ``chemprop_interpret`` on 5 rows (wiring only).
* ``timing``   one full-size fit: ~180 train rows of the canonical table, 30 epochs, hidden 300,
               depth 3, ensemble 1, RDKit features; with and without a thread limit.

All outputs under ``analysis/putida/runs/smoke/``; summary to ``out/chemprop_smoke.json``.
Run with the chemprop env::

    ~/miniconda3/envs/chemprop/bin/python analysis/putida/scripts/27_chemprop_smoke.py
"""

from __future__ import annotations

import argparse
import json
import os
import pickle
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import CANONICAL_LABELS, OUT_DIR, RUNS_DIR, safe_write_path, write_dataframe, write_text  # noqa: E402
from _common import check_not_overwritten, out_path  # noqa: E402  (ADR-034 version resolver)

BIN = Path.home() / "miniconda3" / "envs" / "chemprop" / "bin"
SMOKE = RUNS_DIR / "smoke"
RD = ["--features_generator", "rdkit_2d_normalized", "--no_features_scaling"]
COMMON = ["--dataset_type", "classification", "--metric", "auc", "--no_cuda", "--num_workers", "0"]


def write_pickle(obj, path: Path) -> Path:
    target = safe_write_path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    with open(target, "wb") as fh:
        pickle.dump(obj, fh)
    check_not_overwritten(target)  # ADR-034
    return target


def run(cmd: list[str], env_extra: dict | None = None, log: Path | None = None) -> dict:
    env = dict(os.environ, **(env_extra or {}))
    t0 = time.perf_counter()
    r = subprocess.run([str(c) for c in cmd], capture_output=True, text=True, env=env)
    dt = time.perf_counter() - t0
    if log is not None:
        write_text(log, "$ " + " ".join(map(str, cmd)) + "\n\n" + r.stdout + "\n--- stderr ---\n" + r.stderr)
    return {"rc": r.returncode, "seconds": round(dt, 2), "stdout": r.stdout, "stderr": r.stderr,
            "cmd": " ".join(str(c) for c in cmd)}


def rel(p: Path) -> str:
    return str(Path(p).relative_to(RUNS_DIR.parent.parent.parent))


def smoke_data() -> tuple[Path, pd.DataFrame]:
    lab = pd.read_csv(CANONICAL_LABELS, encoding="utf-8-sig")
    sub = pd.concat([lab[lab.ACTIVITY == c].sample(20, random_state=0) for c in (0, 1)]).sample(frac=1, random_state=0)
    sub = sub.reset_index(drop=True)
    p = write_dataframe(sub, SMOKE / "data_40.csv")
    return p, sub


def stage_train(res: dict) -> None:
    data, df = smoke_data()
    idx = np.arange(len(df))
    folds = [idx[:28].tolist(), idx[28:34].tolist(), idx[34:].tolist()]  # train / val / test
    ff = write_pickle(folds, SMOKE / "folds_3explicit.pkl")
    save = safe_write_path(SMOKE / "train")
    cmd = [BIN / "chemprop_train", "--data_path", data, *COMMON, "--split_type", "predetermined", "--folds_file", ff,
           "--val_fold_index", "1", "--test_fold_index", "2", *RD, "--epochs", "2", "--seed", "0", "--pytorch_seed", "0",
           "--save_dir", save, "--save_smiles_splits", "--extra_metrics", "prc-auc"]
    r = run(cmd, log=SMOKE / "train.log")
    out = {"cmd": r["cmd"], "rc": r["rc"], "seconds": r["seconds"]}
    if r["rc"] == 0:
        fold = save / "fold_0"
        got = {}
        for name, want in zip(("train", "val", "test"), folds):
            s = pd.read_csv(fold / f"{name}_full.csv").iloc[:, 0].tolist()
            got[name] = s == df.SMILES.iloc[want].tolist() or sorted(s) == sorted(df.SMILES.iloc[want].tolist())
        out["splits_match_intended"] = got
        with open(fold / "split_indices.pckl", "rb") as fh:
            si = pickle.load(fh)
        out["split_indices_match"] = [sorted(a) == sorted(b) for a, b in zip(si, folds)]
        out["test_scores"] = (save / "test_scores.csv").read_text()
        # predict on the test fold
        test_csv = write_dataframe(df.iloc[folds[2]][["SMILES"]], SMOKE / "test_fold.csv")
        pred = safe_write_path(SMOKE / "preds_test_fold.csv")
        pc = [BIN / "chemprop_predict", "--test_path", test_csv, "--checkpoint_dir", save, "--preds_path", pred, *RD,
              "--no_cuda", "--num_workers", "0"]
        rp = run(pc, log=SMOKE / "predict.log")
        out["predict"] = {"cmd": rp["cmd"], "rc": rp["rc"], "seconds": rp["seconds"],
                          "n_preds": len(pd.read_csv(pred)) if rp["rc"] == 0 else None}
    res["train"] = out


def stage_guards(res: dict) -> None:
    data, df = smoke_data()
    ff = SMOKE / "folds_3explicit.pkl"
    g = {}
    r = run([BIN / "chemprop_train", "--data_path", data, *COMMON, "--split_type", "predetermined", "--folds_file", ff,
             "--val_fold_index", "1", "--test_fold_index", "2", "--features_generator", "rdkit_2d_normalized",
             "--epochs", "1", "--save_dir", safe_write_path(SMOKE / "guard_scaling")], log=SMOKE / "guard_scaling.log")
    g["rdkit_norm_without_no_features_scaling"] = {"rc": r["rc"], "raises": "--no_features_scaling must be specified" in (r["stderr"] + r["stdout"])}
    idx = np.arange(len(df))
    folds_v0 = [idx[28:34].tolist(), idx[:28].tolist(), idx[34:].tolist()]  # val first
    ff0 = write_pickle(folds_v0, SMOKE / "folds_val_first.pkl")
    r = run([BIN / "chemprop_train", "--data_path", data, *COMMON, "--split_type", "predetermined", "--folds_file", ff0,
             "--val_fold_index", "0", "--test_fold_index", "2", *RD, "--epochs", "1",
             "--save_dir", safe_write_path(SMOKE / "guard_val0")], log=SMOKE / "guard_val0.log")
    g["val_fold_index_0_default_sizes"] = {"rc": r["rc"], "raises": "Test size must be zero" in (r["stderr"] + r["stdout"])}
    r = run([BIN / "chemprop_train", "--data_path", data, *COMMON, "--split_type", "predetermined", "--folds_file", ff0,
             "--val_fold_index", "0", "--test_fold_index", "2", "--split_sizes", "0.8", "0.2", "0", *RD, "--epochs", "1",
             "--save_dir", safe_write_path(SMOKE / "guard_val0_sizes")], log=SMOKE / "guard_val0_sizes.log")
    g["val_fold_index_0_with_split_sizes_0.8_0.2_0"] = {"rc": r["rc"]}
    res["guards"] = g


def trial_seconds(log_text: str) -> list[float]:
    import re
    return [float(h) * 3600 + float(m) * 60 + float(s) for h, m, s in re.findall(r"Elapsed time = (\d+):(\d+):([\d.]+)", log_text)]


def stage_hyperopt(res: dict) -> None:
    data, df = smoke_data()
    h = {}
    # (a) predetermined: one inner split (train/val/test folds); objective = inner test-fold AUC
    ff = SMOKE / "folds_3explicit.pkl"
    d = safe_write_path(SMOKE / "hyperopt_predetermined")
    cfg = safe_write_path(d / "best_config.json")
    cmd = [BIN / "chemprop_hyperopt", "--data_path", data, *COMMON, "--split_type", "predetermined", "--folds_file", ff,
           "--val_fold_index", "1", "--test_fold_index", "2", *RD, "--epochs", "4", "--num_iters", "2",
           "--search_parameter_keywords", "basic", "--hyperopt_seed", "0", "--config_save_path", cfg,
           "--save_dir", d / "trials", "--log_dir", d, "--hyperopt_checkpoint_dir", d / "hyperopt_checkpoints"]
    r = run(cmd, log=SMOKE / "hyperopt_predetermined.log")
    h["predetermined"] = {"cmd": r["cmd"], "rc": r["rc"], "seconds": r["seconds"],
                          "best_config": json.loads(cfg.read_text()) if cfg.exists() else None,
                          "files": sorted(str(p.relative_to(d)) for p in d.rglob("*") if p.is_file())[:40]}
    # (b) index_predetermined: K=3 inner folds as [train, val, test] triples -> true inner CV per trial
    idx = np.arange(len(df))
    k = np.array_split(idx, 3)
    triples = []
    for t in range(3):
        v = (t + 1) % 3
        tr = np.concatenate([k[i] for i in range(3) if i not in (t, v)])
        triples.append([tr.tolist(), k[v].tolist(), k[t].tolist()])
    cif = write_pickle(triples, SMOKE / "crossval_index_inner3.pkl")
    d = safe_write_path(SMOKE / "hyperopt_index_predetermined")
    cfg = safe_write_path(d / "best_config.json")
    cmd = [BIN / "chemprop_hyperopt", "--data_path", data, *COMMON, "--split_type", "index_predetermined",
           "--crossval_index_file", cif, *RD, "--epochs", "4", "--num_iters", "2", "--search_parameter_keywords", "basic",
           "--hyperopt_seed", "0", "--config_save_path", cfg, "--save_dir", d / "trials", "--log_dir", d,
           "--hyperopt_checkpoint_dir", d / "hyperopt_checkpoints"]
    r = run(cmd, log=SMOKE / "hyperopt_index_predetermined.log")
    trial_logs = sorted((d / "trials").glob("trial_seed_*/quiet.log")) if (d / "trials").exists() else []
    h["index_predetermined"] = {"cmd": r["cmd"], "rc": r["rc"], "seconds": r["seconds"],
                                "best_config": json.loads(cfg.read_text()) if cfg.exists() else None,
                                "n_trial_dirs": len(trial_logs),
                                "folds_per_trial": [t.read_text().count("Seed ") for t in trial_logs]}
    res["hyperopt"] = h


def stage_interpret(res: dict) -> None:
    data, df = smoke_data()
    sub = write_dataframe(df.head(5), SMOKE / "interpret_5.csv")
    ck = SMOKE / "train"
    out = safe_write_path(SMOKE / "interpret_5_out.csv")
    cmd = [BIN / "chemprop_interpret", "--data_path", sub, "--checkpoint_dir", ck, "--property_id", "1", *RD,
           "--rollout", "2", "--min_atoms", "8", "--max_atoms", "20", "--prop_delta", "0.5", "--no_cuda"]
    r = run(cmd, log=SMOKE / "interpret.log")
    if r["rc"] == 0:
        write_text(out, r["stdout"])
    res["interpret"] = {"cmd": r["cmd"] + f" > {rel(out)}", "rc": r["rc"], "seconds": r["seconds"],
                        "stdout_tail": r["stdout"].strip().splitlines()[-6:]}


def stage_timing(res: dict, threads: list[str], hidden: int = 300, depth: int = 3, ffn_layers: int = 2) -> None:
    lab = pd.read_csv(CANONICAL_LABELS, encoding="utf-8-sig")
    full = write_dataframe(lab, SMOKE / "timing_data_261.csv")
    rng = np.random.default_rng(0)
    perm = rng.permutation(len(lab))
    folds = [perm[:180].tolist(), perm[180:210].tolist(), perm[210:].tolist()]  # 180 train / 30 val / 51 test
    ff = write_pickle(folds, SMOKE / "timing_folds.pkl")
    t = res.get("timing", {})
    for th in threads:
        env = {} if th == "unset" else {"OMP_NUM_THREADS": th, "MKL_NUM_THREADS": th}
        key = f"threads_{th}__hidden{hidden}_depth{depth}_ffn{ffn_layers}"
        save = safe_write_path(SMOKE / f"timing_{key}")
        cmd = [BIN / "chemprop_train", "--data_path", full, *COMMON, "--split_type", "predetermined", "--folds_file", ff,
               "--val_fold_index", "1", "--test_fold_index", "2", *RD, "--epochs", "30", "--hidden_size", str(hidden),
               "--depth", str(depth), "--ffn_num_layers", str(ffn_layers), "--ensemble_size", "1", "--seed", "0", "--pytorch_seed", "0", "--save_dir", save, "--quiet"]
        r = run(cmd, env_extra=env, log=SMOKE / f"timing_{key}.log")
        t[key] = {"rc": r["rc"], "wall_seconds": r["seconds"], "cmd": ("OMP_NUM_THREADS=" + th + " " if th != "unset" else "") + r["cmd"],
                 "test_scores": (save / "test_scores.csv").read_text() if (save / "test_scores.csv").exists() else None}
    res["timing"] = t


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", nargs="+", default=["train", "guards", "hyperopt", "interpret", "timing"])
    ap.add_argument("--threads", nargs="+", default=["unset", "1", "4"])
    ap.add_argument("--timing-hidden", type=int, default=300)
    ap.add_argument("--timing-depth", type=int, default=3)
    ap.add_argument("--timing-ffn-layers", type=int, default=2)
    a = ap.parse_args()
    out_json = out_path("chemprop_smoke.json")
    res = json.loads(out_json.read_text()) if out_json.exists() else {}
    for s in a.stage:
        print(f"[stage] {s}", flush=True)
        if s == "timing":
            stage_timing(res, a.threads, a.timing_hidden, a.timing_depth, a.timing_ffn_layers)
        else:
            globals()[f"stage_{s}"](res)
        write_text(out_json, json.dumps(res, indent=2, default=str) + "\n")
    print(json.dumps(res, indent=2, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
