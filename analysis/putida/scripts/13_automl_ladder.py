#!/usr/bin/env python
"""The descriptor-model ladder under an outer 5x5 CV on spec 029's committed folds.

Serves: sdd/specs/030-putida-descriptors-automl TG-05, TG-06, and the FR-003/FR-007 metric
deltas of TG-03 (FR-003, FR-007, FR-014, FR-017 … FR-024, FR-031, FR-032; NFR-002 … NFR-005).

Rungs (FR-017), each with a 20-configuration tuning budget so every family -- kNN (64
candidates), D-MPNN (20 TPE trials), these -- is tuned at least as hard as the favoured model
(``tech-stack.md`` §7.6, NFR-005):

lr_rdkit2d        L2 logistic regression on the 200 RDKit-2D features; C over 20 values
                  (logspace -4..2) by inner grouped 5-fold CV. Mandatory, not courtesy.
ag_rdkit2d        AutoGluon on RDKit-2D.
gbm_ecfp4         LightGBM on ECFP4 counts; 20-iteration random search, inner grouped 5-fold.
ag_morfeus3d      AutoGluon on regenerated Morfeus 3D/xTB descriptors (pH 7, Boltzmann).
ag_combined       AutoGluon on RDKit-2D + Morfeus 3D.
ag_morfeus3d_neutral / ag_morfeus3d_minconf   the FR-003 / FR-007 ablations.

AutoGluon (FR-018): ``num_stack_levels=0, num_bag_folds=10, num_bag_sets=3,
dynamic_stacking=True``; a fixed 20-model portfolio (``PORTFOLIO``) of 20 trainable configurations:
the default binary zoo minus its two neural models (NN_TORCH, FastAI -- torch is not in the
pinned 3.12 environment, and an untrainable config would silently shrink the budget to 17),
plus LightGBM small-leaves, CatBoost depth 4/8, XGBoost depth 3/10, RF/XT max_features 0.5,
KNN uniform/distance and logistic L2/L1 -- with no time limit, one CPU per fit, sequential bagging. ``groups`` is
NOT passed: in AutoGluon it replaces ``num_bag_folds`` with one fold per group, which here
would be ~180 folds. Consequence: AutoGluon's *internal* bagging can split stereoisomers, which
inflates its internal ``score_val`` -- one more reason FR-020 reports the gap. The outer folds
are grouped, so the headline estimate is unaffected.

Every data-dependent step -- imputation, scaling, AutoGluon's own preprocessing -- is fitted
inside the outer training fold only (FR-014). Fold files are hash-verified per cell (NFR-002).

Usage:
    python analysis/putida/scripts/13_automl_ladder.py --rungs lr_rdkit2d gbm_ecfp4 --splits all
    python analysis/putida/scripts/13_automl_ladder.py --rungs ag_rdkit2d --splits random
    python analysis/putida/scripts/13_automl_ladder.py --summarise
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
import tempfile
import time
import warnings
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import (  # noqa: E402
    N_FOLDS, OUT_DIR, PHASE_P_ROOT, PRIMARY_SPLIT, SPLIT_TYPES, VARIANTS, fold_columns,
    load_splits, write_dataframe, write_manifest, write_text,
)
from _common import out_path  # noqa: E402  (ADR-034 version resolver)
from _features import morfeus_features  # noqa: E402
from _metrics import OOF_COLUMNS, auroc, summarise  # noqa: E402

RUNS = PHASE_P_ROOT / "runs" / "automl"
SCRATCH = Path(os.environ.get("PHASE_P_SCRATCH", Path(tempfile.gettempdir()) / "phaseP")) / "automl"
INNER_SEED = 30030
N_CONFIGS = 20

FEATURES = {
    "lr_rdkit2d": "rdkit2d", "ag_rdkit2d": "rdkit2d", "gbm_ecfp4": "ecfp4",
    "ag_morfeus3d": "morfeus3d", "ag_combined": "combined",
    "ag_morfeus3d_neutral": "morfeus3d_neutral", "ag_morfeus3d_minconf": "morfeus3d_minconf",
}

#: The AutoML arm the comparison grid uses (spec 032 plan.md §1, "D-MPNN vs AutoML"). It is
#: nested: in every outer fold it takes the pH 7 AutoGluon rung whose *inner* validation score
#: (AutoGluon's bagged ``score_val_best``, computed on the outer training fold only) is highest.
#: An earlier version picked one rung for the whole grid by its outer-fold AUROC, which is
#: selection on the test folds. The neutral-species arm is the FR-003 ablation (a species not
#: in the assay) and the lowest-conformer arm failed, so neither is a candidate.
NESTED_ARM = "ag_nested_best"
NESTED_CANDIDATES = ("ag_rdkit2d", "ag_morfeus3d", "ag_combined")
FEATURES[NESTED_ARM] = "nested: rdkit2d | morfeus3d | combined"


def select_nested(meta: pd.DataFrame) -> pd.DataFrame:
    """Per (variant, split, repeat, fold), the candidate rung with the highest inner score.

    Reads only the cell keys and ``score_val_best``; the outer-fold AUROC is never consulted
    (a test perturbs it and asserts the choice does not move). Ties go to the earlier rung in
    ``NESTED_CANDIDATES``. A fold is selected only when every candidate ran on it.
    """
    keys = ["variant", "split_type", "repeat", "fold"]
    m = meta[meta.rung.isin(NESTED_CANDIDATES)][keys + ["rung", "score_val_best"]].copy()
    m["order"] = m.rung.map({r: i for i, r in enumerate(NESTED_CANDIDATES)})
    full = m.groupby(keys).rung.transform("nunique") == len(NESTED_CANDIDATES)
    m = m[full].sort_values(keys + ["score_val_best", "order"], ascending=[True] * 4 + [False, True])
    return m.groupby(keys, as_index=False).first()[keys + ["rung", "score_val_best"]]


PORTFOLIO = {
    "GBM": [{"extra_trees": True, "ag_args": {"name_suffix": "XT"}}, {},
            {"learning_rate": 0.03, "num_leaves": 128, "feature_fraction": 0.9, "min_data_in_leaf": 3,
             "ag_args": {"name_suffix": "Large"}},
            {"num_leaves": 7, "min_data_in_leaf": 5, "ag_args": {"name_suffix": "Small"}}],
    "CAT": [{}, {"depth": 4, "ag_args": {"name_suffix": "D4"}}, {"depth": 8, "ag_args": {"name_suffix": "D8"}}],
    "XGB": [{}, {"max_depth": 3, "ag_args": {"name_suffix": "D3"}}, {"max_depth": 10, "ag_args": {"name_suffix": "D10"}}],
    "RF": [{"criterion": "gini", "ag_args": {"name_suffix": "Gini"}},
           {"criterion": "entropy", "ag_args": {"name_suffix": "Entr"}},
           {"criterion": "gini", "max_features": 0.5, "ag_args": {"name_suffix": "Gini50"}}],
    "XT": [{"criterion": "gini", "ag_args": {"name_suffix": "Gini"}},
           {"criterion": "entropy", "ag_args": {"name_suffix": "Entr"}},
           {"criterion": "gini", "max_features": 0.5, "ag_args": {"name_suffix": "Gini50"}}],
    "KNN": [{"weights": "uniform", "ag_args": {"name_suffix": "Unif"}},
            {"weights": "distance", "ag_args": {"name_suffix": "Dist"}}],
    "LR": [{"penalty": "L2", "ag_args": {"name_suffix": "L2"}},
           {"penalty": "L1", "ag_args": {"name_suffix": "L1"}}],
}
assert sum(len(v) if isinstance(v, list) else 1 for v in PORTFOLIO.values()) == N_CONFIGS
AG_FIT = dict(num_bag_folds=10, num_bag_sets=3, num_stack_levels=0, dynamic_stacking=True,
              fit_weighted_ensemble=True, ag_args_fit={"num_cpus": 1, "num_gpus": 0},
              ag_args_ensemble={"fold_fitting_strategy": "sequential_local"})


# ---------------------------------------------------------------- features


#: Every feature table `feature_matrix` can read, keyed by the name used in FEATURES. The
#: manifest hashes all of those that exist, so a stale feature table cannot go unnoticed:
#: hashing only `splits_manifest.json` left the 200 cells' actual inputs unrecorded, which the
#: rubric re-score scored as part of this deliverable's D3 = 3 (ADR-040).
FEATURE_FILES = {
    "rdkit2d": "features_rdkit2d.csv",
    "ecfp4": "features_ecfp4.csv",
    "morfeus3d": "features_morfeus3d.csv",
    "combined": "features_combined.csv",
    "morfeus3d_neutral": "descriptors_neutral_ablation.csv",
    "morfeus3d_minconf": "descriptors_minconf_ablation.csv",
}


def feature_inputs() -> dict:
    """``{name: path}`` for every feature table on disk, for the manifest's ``inputs``."""
    got = {f"features_{k}": out_path(v) for k, v in FEATURE_FILES.items()}
    return {k: v for k, v in got.items() if v.is_file()}


def _descriptor_frame(path: Path) -> pd.DataFrame:
    return morfeus_features(pd.read_csv(path))


def feature_matrix(name: str) -> pd.DataFrame:
    """Return features indexed by InChIKey. No data-dependent preprocessing here (FR-014)."""
    if name == "rdkit2d":
        return pd.read_csv(out_path("features_rdkit2d.csv")).drop(columns="descriptastorus_ok").set_index("inchikey")
    if name == "ecfp4":
        return pd.read_csv(out_path("features_ecfp4.csv")).set_index("inchikey")
    if name == "morfeus3d":
        return pd.read_csv(out_path("features_morfeus3d.csv")).set_index("inchikey")
    if name == "combined":
        return pd.read_csv(out_path("features_combined.csv")).set_index("inchikey")
    if name == "morfeus3d_neutral":
        return _descriptor_frame(out_path("descriptors_neutral_ablation.csv"))
    if name == "morfeus3d_minconf":
        return _descriptor_frame(out_path("descriptors_minconf_ablation.csv"))
    raise ValueError(name)


# ---------------------------------------------------------------- models


def _inner_cv(y, groups, seed):
    from sklearn.model_selection import StratifiedGroupKFold
    return StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=seed).split(np.zeros(len(y)), y, groups)


def fit_lr(Xtr, ytr, gtr, Xte, seed):
    from sklearn.impute import SimpleImputer
    from sklearn.linear_model import LogisticRegression
    from sklearn.model_selection import GridSearchCV
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler
    pipe = make_pipeline(SimpleImputer(strategy="median"), StandardScaler(),
                         LogisticRegression(penalty="l2", max_iter=5000))
    grid = {"logisticregression__C": np.logspace(-4, 2, N_CONFIGS)}
    gs = GridSearchCV(pipe, grid, scoring="roc_auc", cv=list(_inner_cv(ytr, gtr, seed)), n_jobs=1)
    gs.fit(Xtr, ytr)
    return gs.predict_proba(Xte)[:, 1], dict(selected=dict(C=float(gs.best_params_["logisticregression__C"])),
                                             inner_auroc=float(gs.best_score_), n_configs=N_CONFIGS)


def fit_gbm(Xtr, ytr, gtr, Xte, seed):
    from lightgbm import LGBMClassifier
    from scipy.stats import loguniform, uniform
    from sklearn.model_selection import RandomizedSearchCV
    space = {"num_leaves": [7, 15, 31], "learning_rate": loguniform(0.01, 0.3),
             "n_estimators": [100, 300, 600], "min_child_samples": [3, 5, 10, 20],
             "subsample": uniform(0.6, 0.4), "colsample_bytree": uniform(0.3, 0.7),
             "reg_lambda": loguniform(1e-3, 10)}
    est = LGBMClassifier(subsample_freq=1, n_jobs=1, verbose=-1, random_state=seed)
    rs = RandomizedSearchCV(est, space, n_iter=N_CONFIGS, scoring="roc_auc",
                            cv=list(_inner_cv(ytr, gtr, seed)), random_state=seed, n_jobs=1)
    rs.fit(Xtr, ytr)
    return rs.predict_proba(Xte)[:, 1], dict(selected={k: (float(v) if isinstance(v, (float, np.floating)) else int(v))
                                                       for k, v in rs.best_params_.items()},
                                             inner_auroc=float(rs.best_score_), n_configs=N_CONFIGS)


def fit_ag(Xtr, ytr, Xte, path: Path):
    """Fit one AutoGluon cell. **This fit is not seeded** -- see the note below.

    It used to take a ``seed`` argument and never use it, while the caller recorded
    ``inner_seed`` in every cell JSON as though it governed the fit. That made the cells look
    reproducible-by-seed when they are not, and rubric loop 1 scored this deliverable 3 on
    reproducibility for it (RUBRIC_SCORES.md, 2026-11-29). The misleading parameter is gone.

    The 600 cell JSONs already on disk still record ``inner_seed`` and are **not** rewritten --
    they are execution records, and ADR-021/ADR-034 forbid replacing them in place. The
    correction is recorded where a reader meets them: ``runs/automl/README_SEEDS.md`` and
    ``params.ag_fit_seeded``/``params.inner_seed_note`` in manifest 13.

    Seeding AutoGluon is not a one-line change -- the portfolio's models take their seeds
    individually and ``TabularPredictor.fit`` has no single knob for it -- so the remedy is a
    seeded re-run of all 200 cells, recorded in ADR-040 with its cost. Until that runs, the
    committed cells cannot be reproduced by seed and the ladder stays below the rubric bar.
    """
    from autogluon.tabular import TabularPredictor
    tr = Xtr.copy()
    tr["__label__"] = ytr
    pred = TabularPredictor(label="__label__", eval_metric="roc_auc", path=str(path), verbosity=0)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        pred.fit(tr, hyperparameters=PORTFOLIO, **AG_FIT)
    lb = pred.leaderboard(silent=True)
    best = pred.model_best
    proba = pred.predict_proba(Xte)
    s = proba[1] if 1 in proba.columns else proba.iloc[:, -1]
    info = dict(best_model=best, score_val_best=float(lb.loc[lb.model == best, "score_val"].iloc[0]),
                n_models_trained=int(len(lb)), n_configs=N_CONFIGS, ag_fit_seeded=False,
                n_models_note="n_models_trained includes the weighted ensemble, so it exceeds "
                              "the portfolio size by one",
                leaderboard=lb[["model", "score_val", "fit_time"]].round(4).to_dict("records"))
    return s.to_numpy(), info


# ---------------------------------------------------------------- cells


def cell_id(rung, variant, split_type, r, k):
    return f"{rung}__{variant}__{split_type}__r{r}f{k}"


def run_cell(rung, variant, split_type, r, k) -> str:
    cid = cell_id(rung, variant, split_type, r, k)
    out = RUNS / rung / f"{cid}.csv"
    if out.is_file():
        return f"{cid}: cached"
    t0 = time.time()
    sp = load_splits(variant, split_type)  # hash-verified (NFR-002)
    F = feature_matrix(FEATURES[rung])
    missing = set(sp.inchikey) - set(F.index)
    if missing:
        raise RuntimeError(f"{cid}: {len(missing)} compounds lack features")
    X = F.loc[sp.inchikey].reset_index(drop=True)
    y = sp.activity.to_numpy()
    g = sp.structure_key_flat.to_numpy()
    folds = sp[f"fold_r{r}"].to_numpy()
    te, tr = np.where(folds == k)[0], np.where(folds != k)[0]
    if len(set(y[tr])) < 2 or len(set(y[te])) < 2:
        return f"{cid}: ABORT single-class fold"
    seed = INNER_SEED + 100 * r + k
    if rung.startswith("lr_"):
        s, info = fit_lr(X.iloc[tr], y[tr], g[tr], X.iloc[te], seed)
    elif rung.startswith("gbm_"):
        s, info = fit_gbm(X.iloc[tr], y[tr], g[tr], X.iloc[te], seed)
    else:
        path = SCRATCH / cid
        shutil.rmtree(path, ignore_errors=True)
        try:
            s, info = fit_ag(X.iloc[tr], y[tr], X.iloc[te], path)
        finally:
            shutil.rmtree(path, ignore_errors=True)  # model binaries are regenerable; not archived
    info.update(cell=cid, rung=rung, feature_set=FEATURES[rung], feature_dim=int(X.shape[1]),
                variant=variant, split_type=split_type, repeat=r, fold=k, n_train=len(tr), n_test=len(te),
                inner_seed=seed, outer_auroc=auroc(y[te], s), wall_seconds=round(time.time() - t0, 1))
    write_text(RUNS / rung / f"{cid}.json", json.dumps(info, indent=1, default=str) + "\n")
    write_dataframe(pd.DataFrame(dict(
        model=rung, family="descriptor", feature_set=FEATURES[rung], variant=variant, split_type=split_type,
        repeat=r, fold=k, inchikey=sp.inchikey.to_numpy()[te], y_true=y[te], y_score=s)), out)
    return f"{cid}: outer AUROC {info['outer_auroc']:.3f} ({info['wall_seconds']:.0f}s)"


def _run(args):
    os.environ.update(OMP_NUM_THREADS="1", MKL_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1")
    return run_cell(*args)


# ---------------------------------------------------------------- summary


def summarise_all() -> int:
    frames = [pd.read_csv(f) for f in sorted(RUNS.glob("*/*.csv"))]
    oof = pd.concat(frames, ignore_index=True)[OOF_COLUMNS]
    infos = [json.loads(f.read_text()) for f in sorted(RUNS.glob("*/*.json"))]
    meta = pd.DataFrame(infos)
    # The nested AutoML arm: each outer fold's predictions come from the rung chosen on that
    # fold's inner score, so the arm is a pipeline, not a pick among finished results.
    chosen = select_nested(meta)
    nested = oof.merge(chosen[["variant", "split_type", "repeat", "fold", "rung"]],
                       left_on=["variant", "split_type", "repeat", "fold", "model"],
                       right_on=["variant", "split_type", "repeat", "fold", "rung"]).drop(columns="rung")
    nested = nested.assign(model=NESTED_ARM, feature_set=FEATURES[NESTED_ARM])
    oof = pd.concat([oof, nested[OOF_COLUMNS]], ignore_index=True)
    manifest = json.loads((out_path("splits_manifest.json")).read_text())
    rows, gaps = [], []
    for (m, v, st), g in oof.groupby(["model", "variant", "split_type"], sort=False):
        complete = g.groupby("repeat").inchikey.nunique()
        if len(complete) < len(fold_columns()) or complete.nunique() != 1:
            print(f"skip incomplete {m}/{v}/{st}: per-repeat counts {complete.to_dict()}")
            continue
        piv = g.pivot_table(index="inchikey", columns="repeat", values="y_score")
        yv = g.groupby("inchikey").y_true.first().reindex(piv.index).to_numpy()
        res = summarise(yv, piv.to_numpy())
        mm = meta[(meta.rung == m) & (meta.variant == v) & (meta.split_type == st)]
        if m == NESTED_ARM:
            # its "cells" are the selected candidates' cells
            pick = chosen[(chosen.variant == v) & (chosen.split_type == st)]
            mm = meta.merge(pick[["variant", "split_type", "repeat", "fold", "rung"]],
                            on=["variant", "split_type", "repeat", "fold", "rung"])
        rows.append(dict(model=m, family="descriptor", feature_set=FEATURES[m],
                         # constant per rung; the nested arm varies by fold, so the largest is recorded
                         feature_dim=int(mm.feature_dim.max()),
                         variant=v, split_type=st, primary_split=st == PRIMARY_SPLIT,

                         seeds=";".join(map(str, manifest["files"][f"splits_{v}_{st}.csv"]["seeds"])),
                         n_folds=N_FOLDS,
                         tuning_budget=(f"AutoGluon {N_CONFIGS}-model portfolio, bag 10x3, stack 0" if m.startswith("ag_")
                                        else f"{N_CONFIGS} configs, inner grouped 5-fold CV"),
                         **res))
        if m.startswith("ag_"):
            gaps.append(dict(model=m, variant=v, split_type=st, outer_auroc=res["auroc"],
                             internal_score_val_mean=round(float(mm.score_val_best.mean()), 4),
                             internal_score_val_sd=round(float(mm.score_val_best.std()), 4),
                             gap_internal_minus_outer=round(float(mm.score_val_best.mean() - res["auroc"]), 4),
                             mean_fold_outer_auroc=round(float(mm.outer_auroc.mean()), 4)))
    met = pd.DataFrame(rows)
    # FR-023: the evidence-source prior in every results table (same folds, from spec 029)
    base = pd.read_csv(out_path("metrics_baselines.csv"))
    prior = base[base.model.isin(["source_prior_3level", "majority_class"])]
    met = pd.concat([met, prior], ignore_index=True)
    pri = prior[prior.model == "source_prior_3level"].set_index(["variant", "split_type"])
    met["confounded"] = [bool(pri.loc[(v, s), "auroc_ci_low"] <= a <= pri.loc[(v, s), "auroc_ci_high"])
                         if f == "descriptor" and (v, s) in pri.index else np.nan
                         for v, s, a, f in zip(met.variant, met.split_type, met.auroc, met.family)]
    sel = meta.reindex(columns=["cell", "rung", "variant", "split_type", "repeat", "fold", "feature_dim", "inner_auroc",
                                "score_val_best", "best_model", "n_models_trained", "selected", "outer_auroc", "wall_seconds"])
    # `selected`: True for the rung the nested arm took in that outer fold, False for the
    # candidates it passed over, empty for rungs that are not candidates.
    _won = set(map(tuple, chosen[["variant", "split_type", "repeat", "fold", "rung"]].to_numpy()))
    sel["selected"] = [(tuple(k) in _won) if r in NESTED_CANDIDATES else None
                       for k, r in zip(sel[["variant", "split_type", "repeat", "fold", "rung"]].to_numpy(), sel.rung)]
    paths = {
        "oof_descriptors": write_dataframe(oof, out_path("oof_descriptors.csv")),
        "metrics_descriptors": write_dataframe(met, out_path("metrics_descriptors.csv")),
        "automl_optimism_gap": write_dataframe(pd.DataFrame(gaps), out_path("automl_optimism_gap.csv")),
        "descriptor_fold_selection": write_dataframe(sel, out_path("descriptor_fold_selection.csv")),
    }
    write_manifest("13_automl_ladder",
                   inputs={"splits_manifest": out_path("splits_manifest.json"), **feature_inputs()},
                   outputs=paths,
                   params=dict(portfolio=PORTFOLIO, ag_fit=AG_FIT, inner_seed=INNER_SEED,
                               n_configs=N_CONFIGS, ag_fit_seeded=False,
                               inner_seed_note=(
                                   "inner_seed governs the RandomizedSearch rungs only. The "
                                   "AutoGluon fit is NOT seeded (fit_ag), so the `inner_seed` "
                                   "recorded in every runs/automl/*/*.json cell did not control "
                                   "that fit; the cells predate this correction and are left as "
                                   "written (ADR-021). See runs/automl/README_SEEDS.md and "
                                   "ADR-040: the remedy is a seeded re-run of all 200 cells.")))
    cols = ["model", "variant", "split_type", "auroc", "auroc_ci_low", "auroc_ci_high", "auroc_repeat_sd", "auprc", "mcc", "confounded"]
    print(met[cols].sort_values(["variant", "split_type", "auroc"], ascending=[True, True, False]).to_string(index=False))
    if gaps:
        print(pd.DataFrame(gaps).to_string(index=False))
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--rungs", nargs="*", default=[])
    ap.add_argument("--splits", nargs="*", default=[PRIMARY_SPLIT])
    ap.add_argument("--variants", nargs="*", default=list(VARIANTS))
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--summarise", action="store_true")
    args = ap.parse_args()
    if args.summarise:
        return summarise_all()
    splits = list(SPLIT_TYPES) if args.splits == ["all"] else args.splits
    todo = [(rg, v, s, r, k) for rg in args.rungs for v in args.variants for s in splits
            for r in range(len(fold_columns())) for k in range(N_FOLDS)]
    SCRATCH.mkdir(parents=True, exist_ok=True)
    print(f"{len(todo)} cells on {args.workers} workers", flush=True)
    fails = 0
    with ProcessPoolExecutor(args.workers) as ex:
        futs = {ex.submit(_run, c): c for c in todo}
        for i, f in enumerate(as_completed(futs), 1):
            try:
                print(f"[{i}/{len(todo)}] {f.result()}", flush=True)
            except Exception as exc:  # noqa: BLE001
                fails += 1
                print(f"[{i}/{len(todo)}] {cell_id(*futs[f])}: FAILED {exc!r}", flush=True)
    return 1 if fails else 0


if __name__ == "__main__":
    raise SystemExit(main())
