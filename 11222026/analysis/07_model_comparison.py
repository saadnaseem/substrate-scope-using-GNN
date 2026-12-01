"""Model comparison, MORFEUS arms: SVM, random forest and AutoML (spec 002, roadmap F12).

Each cell = (arm, split, repeat, fold) is one outer-fold fit, written to
output/07_model_comparison/cells/<arm>/ as soon as it finishes (spec 002 NFR-001). Rerunning the
same command skips finished cells and redoes partial ones, so an interrupted run resumes from the
last finished fold. The Chemprop arm runs in its own environment (07b_chemprop_cells.py).

    PY=~/miniconda3/envs/substrate-gnn/bin/python
    $PY analysis/07_model_comparison.py run --arms svm_morfeus rf_morfeus automl_morfeus
    $PY analysis/07_model_comparison.py status
    $PY analysis/07_model_comparison.py determinism --arm automl_morfeus --cell grouped,0,0

Run from 11222026/. Use analysis/run_model_comparison.sh for the full, keep-awake launch.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import shutil
import sys
import time
import warnings
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _ckpt import (  # noqa: E402
    CLASSES, FOLDS, LOCAL, ROOT, TABLE, RunLock, cell_done, clear_cell, sha256, verify_folds,
    write_cell,
)

UPSTREAM = ROOT.parent / "analysis/putida/scripts"
OUT = Path(os.environ.get("MC_OUT", ROOT / "output/07_model_comparison"))
CELLS = OUT / "cells"
SCRATCH = LOCAL / "automl_scratch"
SPLITS = ("random", "grouped")
N_REPEATS, N_FOLDS, N_CONFIGS = 5, 5, 20
INNER_SEED = 30030  # upstream rule: 30030 + 100*repeat + fold (spec 002 FR-009)
ARMS = ("svm_morfeus", "rf_morfeus", "automl_morfeus")

DESCRIPTORS = [
    "sasa_area", "sasa_volume", "disp_area", "disp_volume", "disp_p_int", "disp_p_max", "disp_p_min",
    "buried_volume_frac", "xtb_homo_ev", "xtb_lumo_ev", "xtb_gap_ev", "xtb_ip_ev", "xtb_ea_ev",
    "xtb_electrophilicity", "xtb_nucleophilicity", "xtb_electrofugality", "xtb_nucleofugality",
    "xtb_dipole_debye",
]
FEATURES = ["net_charge", "n_charged_atoms", "is_zwitterion"] + [
    c for d in DESCRIPTORS for c in (d, f"{d}_sd")]  # 39 columns = upstream features_morfeus3d (FR-002)


def _upstream_ladder():
    """The upstream AutoGluon portfolio and fit settings, imported (not copied) so they match."""
    spec = importlib.util.spec_from_file_location("ladder13", UPSTREAM / "13_automl_ladder.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.PORTFOLIO, mod.AG_FIT


# ------------------------------------------------------------------ data


def load_data():
    verify_folds()
    table = pd.read_csv(TABLE).set_index("inchikey")
    classes = pd.read_csv(CLASSES).set_index("inchikey")
    assert "evidence_group" not in FEATURES
    keys = table.index.to_numpy()  # sorted by InChIKey (01_build_table)
    X = table.loc[keys, FEATURES]
    y = table.loc[keys, "activity"].to_numpy()
    groups = classes.loc[keys, "structure_key_flat"].to_numpy()
    folds = pd.read_csv(FOLDS)
    return keys, X, y, groups, folds


def fold_index(folds, keys, split, r, k):
    f = folds[(folds.split_type == split) & (folds.repeat == r)].set_index("inchikey").loc[keys, "fold"]
    f = f.to_numpy()
    return np.where(f != k)[0], np.where(f == k)[0]


def auroc(y, s):
    from sklearn.metrics import roc_auc_score
    return float(roc_auc_score(y, s))


def _inner_cv(y, groups, seed):
    from sklearn.model_selection import StratifiedGroupKFold
    return list(StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=seed)
                .split(np.zeros(len(y)), y, groups))


def _clean(params):
    return {k: (v if isinstance(v, (str, type(None))) else float(v) if isinstance(v, (float, np.floating))
                else int(v)) for k, v in params.items()}


# ------------------------------------------------------------------ models


def fit_svm(Xtr, ytr, gtr, Xte, seed):
    from scipy.stats import loguniform
    from sklearn.impute import SimpleImputer
    from sklearn.model_selection import RandomizedSearchCV
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler
    from sklearn.svm import SVC
    from sklearn.calibration import CalibratedClassifierCV
    pipe = make_pipeline(SimpleImputer(strategy="median"), StandardScaler(), SVC(kernel="rbf"))
    space = {"svc__C": loguniform(1e-2, 1e3), "svc__gamma": loguniform(1e-4, 1e0)}
    inner = _inner_cv(ytr, gtr, seed)
    rs = RandomizedSearchCV(pipe, space, n_iter=N_CONFIGS, scoring="roc_auc",  # ranks by margin
                            cv=inner, random_state=seed, n_jobs=1)
    rs.fit(Xtr, ytr)
    # Platt probabilities for the selected SVM, fitted on the same grouped inner folds
    # (sklearn's replacement for the deprecated SVC(probability=True)).
    cal = CalibratedClassifierCV(rs.best_estimator_, method="sigmoid", cv=inner, ensemble=False)
    cal.fit(Xtr, ytr)
    return cal.predict_proba(Xte)[:, 1], dict(selected=_clean(rs.best_params_),
                                              inner_auroc=float(rs.best_score_), n_configs=N_CONFIGS,
                                              probability="Platt sigmoid, grouped inner folds")


def fit_rf(Xtr, ytr, gtr, Xte, seed):
    from sklearn.ensemble import RandomForestClassifier
    from sklearn.model_selection import RandomizedSearchCV
    space = {"n_estimators": [300, 500, 1000], "max_features": ["sqrt", 0.3, 0.5, 0.8, 1.0],
             "min_samples_leaf": [1, 2, 3, 5, 10], "max_depth": [None, 5, 10, 20],
             "class_weight": [None, "balanced"]}
    rs = RandomizedSearchCV(RandomForestClassifier(random_state=seed, n_jobs=1), space,
                            n_iter=N_CONFIGS, scoring="roc_auc", cv=_inner_cv(ytr, gtr, seed),
                            random_state=seed, n_jobs=1)
    rs.fit(Xtr, ytr)  # no NaN in the MORFEUS table (01_build_table asserts it)
    return rs.predict_proba(Xte)[:, 1], dict(selected=_clean(rs.best_params_),
                                             inner_auroc=float(rs.best_score_), n_configs=N_CONFIGS)


def fit_automl(Xtr, ytr, Xte, seed, path: Path):
    """AutoGluon, upstream portfolio and settings, with an explicit seed (FR-007, FR-012)."""
    from autogluon.tabular import TabularPredictor
    portfolio, ag_fit = _upstream_ladder()
    ag_fit = json.loads(json.dumps(ag_fit))
    ag_fit["ag_args_ensemble"].update(model_random_seed=seed, vary_seed_across_folds=True)
    tr = Xtr.copy()
    tr["__label__"] = ytr
    pred = TabularPredictor(label="__label__", eval_metric="roc_auc", path=str(path), verbosity=0)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        pred.fit(tr, hyperparameters=portfolio, **ag_fit)
    lb = pred.leaderboard(silent=True)
    best = pred.model_best
    multi = pred.predict_proba_multi(data=Xte, models=list(lb.model), as_multiclass=False)
    members = pd.DataFrame({m: np.asarray(s, dtype=float) for m, s in multi.items()})
    ens_name = next(m for m in lb.model if m.startswith("WeightedEnsemble"))
    weights = pred._trainer.load_model(ens_name)._get_model_weights()
    proba = pred.predict_proba(Xte)
    s = (proba[1] if 1 in proba.columns else proba.iloc[:, -1]).to_numpy()
    info = dict(best_model=best, ensemble_model=ens_name,
                score_val_best=float(lb.loc[lb.model == best, "score_val"].iloc[0]),
                n_models_trained=int(len(lb)), n_configs=N_CONFIGS, ag_fit_seeded=True,
                model_random_seed=seed, vary_seed_across_folds=True,
                ensemble_weights={k: round(float(v), 6) for k, v in weights.items()},
                leaderboard=lb[["model", "score_val", "fit_time"]].round(6).to_dict("records"))
    return s, info, members


# ------------------------------------------------------------------ cells


CELLS_PERM = OUT / "cells_perm"
PERM_SEED = 770000  # shuffle seed = PERM_SEED + 1000*shuffle + 100*repeat + fold
N_SHUFFLES, PERM_REPEAT = 20, 0


def cell_name(arm, split, r, k, perm=None):
    return f"{arm}__{split}__r{r}f{k}" + ("" if perm is None else f"__perm{perm:02d}")


def run_cell(arm, split, r, k, out_cells: Path = CELLS, perm: int | None = None) -> str:
    """One outer-fold fit. With ``perm`` set, the training labels are shuffled first (spec 002
    FR-019): the whole pipeline -- tuning included -- runs on the shuffled labels, and the score
    is taken against the true test labels."""
    os.environ.update(OMP_NUM_THREADS="1", MKL_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1")
    cell = cell_name(arm, split, r, k, perm)
    if perm is not None and out_cells == CELLS:
        out_cells = CELLS_PERM
    cdir = out_cells / arm
    if cell_done(cdir, cell):
        return f"{cell}: done earlier"
    clear_cell(cdir, cell)  # discard any partial files (EC-1, EC-2)
    t0 = time.time()
    keys, X, y, groups, folds = load_data()
    tr, te = fold_index(folds, keys, split, r, k)
    if len(set(y[tr])) < 2 or len(set(y[te])) < 2:
        return f"{cell}: ABORT single-class fold"
    seed = INNER_SEED + 100 * r + k
    ytr = y[tr]
    perm_seed = None
    if perm is not None:
        perm_seed = PERM_SEED + 1000 * perm + 100 * r + k
        ytr = np.random.default_rng(perm_seed).permutation(ytr)  # keeps class counts
    companions = {}
    if arm == "svm_morfeus":
        s, info = fit_svm(X.iloc[tr], ytr, groups[tr], X.iloc[te], seed)
    elif arm == "rf_morfeus":
        s, info = fit_rf(X.iloc[tr], ytr, groups[tr], X.iloc[te], seed)
    elif arm == "automl_morfeus":
        path = SCRATCH / cell
        shutil.rmtree(path, ignore_errors=True)
        try:
            s, info, members = fit_automl(X.iloc[tr].reset_index(drop=True), ytr,
                                          X.iloc[te].reset_index(drop=True), seed, path)
        finally:
            shutil.rmtree(path, ignore_errors=True)  # binaries are regenerable from the seed
        if perm is None:  # the null needs only the final score
            members.insert(0, "inchikey", keys[te])
            members.insert(1, "y_true", y[te])
            companions["members.csv"] = members
    else:
        raise ValueError(arm)
    oof = pd.DataFrame(dict(model=arm, split_type=split, repeat=r, fold=k, inchikey=keys[te],
                            y_true=y[te], y_score=s))
    companions = {"oof.csv": oof, **companions}
    info.update(cell=cell, arm=arm, split_type=split, repeat=r, fold=k, n_train=len(tr), n_test=len(te),
                features=len(FEATURES), inner_seed=seed, outer_auroc=auroc(y[te], s),
                shuffle=perm, shuffle_seed=perm_seed,
                wall_seconds=round(time.time() - t0, 1))
    write_cell(cdir, cell, info, companions)  # record written last
    return f"{cell}: outer AUROC {info['outer_auroc']:.3f} ({info['wall_seconds']:.0f}s)"


def _job(args):
    return run_cell(*args)


# ------------------------------------------------------------------ commands


def cmd_run(args) -> int:
    if args.perm:
        todo = [(a, s, PERM_REPEAT, k, CELLS_PERM, p) for a in args.arms for s in args.splits
                for p in range(N_SHUFFLES) for k in range(N_FOLDS)]
        todo = [c for c in todo if not cell_done(CELLS_PERM / c[0], cell_name(c[0], c[1], c[2], c[3], c[5]))]
    else:
        todo = [(a, s, r, k) for a in args.arms for s in args.splits
                for r in range(N_REPEATS) for k in range(N_FOLDS)]
        todo = [c for c in todo if not cell_done(CELLS / c[0], cell_name(*c))]
    if args.limit:
        todo = todo[: args.limit]
    load_data()  # fail fast on a fold-hash mismatch
    SCRATCH.mkdir(parents=True, exist_ok=True)
    log = OUT / "progress.log"
    log.parent.mkdir(parents=True, exist_ok=True)
    with RunLock("model_comparison_morfeus"):  # one MORFEUS runner at a time, real or null
        print(f"{len(todo)} cells to run, {args.workers} workers; finished cells are skipped", flush=True)
        fails = 0
        with ProcessPoolExecutor(args.workers) as ex:
            futs = {ex.submit(_job, c): c for c in todo}
            for i, f in enumerate(as_completed(futs), 1):
                try:
                    msg = f.result()
                except Exception as exc:  # noqa: BLE001 -- report, keep going; a rerun retries it
                    fails += 1
                    c = futs[f]
                    msg = f"{cell_name(*c[:4], *(c[5:] or [None]))}: FAILED {type(exc).__name__}: {exc}"
                line = f"{time.strftime('%Y-%m-%d %H:%M:%S')} [{i}/{len(todo)}] {msg}"
                print(line, flush=True)
                with open(log, "a") as fh:
                    fh.write(line + "\n")
    print(f"finished; {fails} failed (rerun the same command to retry them)")
    return 1 if fails else 0


def cmd_status(_args) -> int:
    rows = []
    for arm in sorted({p.name for p in CELLS.glob("*") if p.is_dir()} | set(ARMS)):
        for s in SPLITS:
            done = sum(cell_done(CELLS / arm, cell_name(arm, s, r, k))
                       for r in range(N_REPEATS) for k in range(N_FOLDS))
            rows.append(dict(arm=arm, split=s, done=done, of=N_REPEATS * N_FOLDS))
    for arm in ARMS:
        for s in SPLITS:
            done = sum(cell_done(CELLS_PERM / arm, cell_name(arm, s, PERM_REPEAT, k, p))
                       for p in range(N_SHUFFLES) for k in range(N_FOLDS))
            if done:
                rows.append(dict(arm=f"{arm} [null]", split=s, done=done, of=N_SHUFFLES * N_FOLDS))
    print(pd.DataFrame(rows).to_string(index=False))
    return 0


def cmd_determinism(args) -> int:
    """NFR-004: refit one finished cell from scratch elsewhere and compare predictions."""
    split, r, k = args.cell.split(",")
    r, k = int(r), int(k)
    cell = cell_name(args.arm, split, r, k)
    ref = CELLS / args.arm / f"{cell}.oof.csv"
    if not cell_done(CELLS / args.arm, cell):
        raise SystemExit(f"{cell} is not finished; nothing to compare")
    alt = LOCAL / "determinism_check"
    shutil.rmtree(alt, ignore_errors=True)
    print(run_cell(args.arm, split, r, k, out_cells=alt))
    a = pd.read_csv(ref).y_score.to_numpy()
    b = pd.read_csv(alt / args.arm / f"{cell}.oof.csv").y_score.to_numpy()
    diff = float(np.max(np.abs(a - b)))
    print(f"{cell}: max |difference| between two independent fits = {diff:.3g}")
    return 0 if diff <= 1e-6 else 1


def main() -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--arms", nargs="+", default=list(ARMS), choices=ARMS)
    r.add_argument("--splits", nargs="+", default=list(SPLITS), choices=SPLITS)
    r.add_argument("--workers", type=int, default=8)
    r.add_argument("--limit", type=int, default=0, help="run only the first N unfinished cells")
    r.add_argument("--perm", action="store_true",
                   help=f"permuted-label null: {N_SHUFFLES} shuffles x {N_FOLDS} folds of repeat {PERM_REPEAT}")
    sub.add_parser("status")
    d = sub.add_parser("determinism")
    d.add_argument("--arm", required=True, choices=ARMS)
    d.add_argument("--cell", required=True, help="split,repeat,fold e.g. grouped,0,0")
    args = ap.parse_args()
    return {"run": cmd_run, "status": cmd_status, "determinism": cmd_determinism}[args.cmd](args)


if __name__ == "__main__":
    raise SystemExit(main())
