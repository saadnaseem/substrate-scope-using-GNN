#!/usr/bin/env python
"""Spec 030 controls: calibration of the nested AutoML arm, label-shuffle nulls, and AD.

Serves: sdd/specs/030-putida-descriptors-automl TG-08 (FR-028 … FR-031; NFR-007; ADR-025).

* **AutoML arm**: the nested ``ag_nested_best`` arm, whose rung is chosen per outer fold by
  AutoGluon's inner validation score (13_automl_ladder.NESTED_ARM). It replaced a single rung
  picked by outer AUROC, which was selection on the test folds.
* **Calibration** (FR-028): reliability table (10 equal-width bins), ECE and Brier on the
  pooled out-of-fold probabilities, per repeat, mean +/- SD; both variants.
* **Label-shuffle null** (FR-029, ADR-025): 100 shuffles, whole pipeline inside each, for
  ``lr_rdkit2d`` (including its inner-CV choice of C) and a fixed-configuration LightGBM on
  ``combined`` features as the AutoGluon proxy. Primary split, repeat-0 folds.
* **AD per prediction** (FR-030): spec 029's ``ad_report.csv`` joined to every OOF prediction.

Outputs: out/calibration_descriptors.csv, out/calibration_descriptors_summary.csv,
out/permutation_null_descriptors.csv, out/permutation_null_descriptors_summary.json,
out/oof_descriptors_with_ad.csv.gz
"""

from __future__ import annotations

import importlib
import json
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import GZIP, N_FOLDS, OUT_DIR, PRIMARY_SPLIT, VARIANTS, load_splits, write_dataframe, write_manifest, write_text  # noqa: E402
from _common import out_path  # noqa: E402  (ADR-034 version resolver)
from _metrics import auroc, brier, ece, reliability_table  # noqa: E402

N_SHUFFLES = 100
SEED = 30150
WORKERS = 6
LGBM = dict(n_estimators=300, learning_rate=0.05, num_leaves=15, min_child_samples=5, subsample=0.8,
            subsample_freq=1, colsample_bytree=0.8, reg_lambda=1.0, n_jobs=1, verbose=-1)
_S: dict = {}


def _init(state):
    os.environ.update(OMP_NUM_THREADS="1")
    _S.update(state)


def _pipeline(kind: str, y: np.ndarray) -> np.ndarray:
    lad = importlib.import_module("13_automl_ladder")
    X, g, folds = _S[kind], _S["groups"], _S["folds"]
    s = np.empty(len(y))
    for k in range(N_FOLDS):
        te, tr = np.where(folds == k)[0], np.where(folds != k)[0]
        if kind == "lr_rdkit2d":
            s[te], _ = lad.fit_lr(X.iloc[tr], y[tr], g[tr], X.iloc[te], SEED + k)
        else:
            from lightgbm import LGBMClassifier
            s[te] = LGBMClassifier(random_state=SEED + k, **LGBM).fit(X.iloc[tr], y[tr]).predict_proba(X.iloc[te])[:, 1]
    return s


def _job(args):
    kind, i = args
    yp = np.random.default_rng(SEED + i).permutation(_S["y"])
    return auroc(yp, _pipeline(kind, yp))


def main() -> int:
    oof = pd.read_csv(out_path("oof_descriptors.csv"))
    met = pd.read_csv(out_path("metrics_descriptors.csv"))
    # The AutoML arm is the nested one (13_automl_ladder.NESTED_ARM): its rung is chosen per
    # outer fold from AutoGluon's inner score. Picking "the best rung" here by outer AUROC
    # would be selection on the test folds.
    best = "ag_nested_best"
    if best not in set(met.model):
        raise SystemExit(f"{best} missing from metrics_descriptors; run 13_automl_ladder.py --summarise")
    print("AutoML arm (nested, inner-score selection):", best)

    cal_rows, cal_sum = [], []
    for variant in VARIANTS:
        g = oof[(oof.model == best) & (oof.variant == variant) & (oof.split_type == PRIMARY_SPLIT)]
        e, b = [], []
        for r, gr in g.groupby("repeat"):
            yy, pp = gr.y_true.to_numpy(), gr.y_score.to_numpy()
            e.append(ece(yy, pp))
            b.append(brier(yy, pp))
            for row in reliability_table(yy, pp):
                cal_rows.append(dict(model=best, variant=variant, split_type=PRIMARY_SPLIT, repeat=r, **row))
        cal_sum.append(dict(model=best, variant=variant, split_type=PRIMARY_SPLIT, ece_mean=round(np.mean(e), 4),
                            ece_sd=round(np.std(e, ddof=1), 4), brier_mean=round(np.mean(b), 4),
                            brier_sd=round(np.std(b, ddof=1), 4), n_bins=10, prevalence=round(g.y_true.mean(), 4)))

    lad = importlib.import_module("13_automl_ladder")
    null_rows, null_sum = [], {}
    for variant in VARIANTS:
        sp = load_splits(variant, PRIMARY_SPLIT)
        state = dict(y=sp.activity.to_numpy(), groups=sp.structure_key_flat.to_numpy(), folds=sp.fold_r0.to_numpy(),
                     lr_rdkit2d=lad.feature_matrix("rdkit2d").loc[sp.inchikey].reset_index(drop=True),
                     lgbm_combined=lad.feature_matrix("combined").loc[sp.inchikey].reset_index(drop=True))
        _init(state)
        null_sum[variant] = {}
        for kind in ("lr_rdkit2d", "lgbm_combined"):
            obs = auroc(state["y"], _pipeline(kind, state["y"]))
            with ProcessPoolExecutor(WORKERS, initializer=_init, initargs=(state,)) as ex:
                null = np.array(list(ex.map(_job, [(kind, i) for i in range(N_SHUFFLES)])))
            null_rows.append(pd.DataFrame(dict(variant=variant, pipeline=kind, shuffle=range(N_SHUFFLES), null_auroc=null)))
            null_sum[variant][kind] = dict(
                observed_auroc_r0=round(obs, 4), n_shuffles=N_SHUFFLES, null_mean=round(float(null.mean()), 4),
                null_sd=round(float(null.std(ddof=1)), 4), null_q95=round(float(np.percentile(null, 95)), 4),
                p=float((1 + (null >= obs).sum()) / (N_SHUFFLES + 1)),
                note=("whole pipeline incl. inner-CV C selection" if kind == "lr_rdkit2d" else
                      "fixed-config LightGBM on combined 2D+3D features: AutoGluon proxy (ADR-025)"))
            print(variant, kind, null_sum[variant][kind], flush=True)

    ad = pd.read_csv(out_path("ad_report.csv"))
    joined = oof.merge(ad.drop(columns=["y_true", "fold"]), on=["variant", "split_type", "repeat", "inchikey"],
                       how="left", validate="many_to_one")
    paths = {
        "calibration": write_dataframe(pd.DataFrame(cal_rows), out_path("calibration_descriptors.csv")),
        "calibration_summary": write_dataframe(pd.DataFrame(cal_sum), out_path("calibration_descriptors_summary.csv")),
        "null": write_dataframe(pd.concat(null_rows), out_path("permutation_null_descriptors.csv")),
        "null_summary": write_text(out_path("permutation_null_descriptors_summary.json"),
                                   json.dumps(dict(best_rung=best, **null_sum), indent=2) + "\n"),
        # 6.6 MB uncompressed and fully regenerable from oof_descriptors.csv + ad_report.csv.
        # pandas reads the .gz transparently, so consumers need no change.
        "oof_with_ad": write_dataframe(joined, out_path("oof_descriptors_with_ad.csv.gz"),
                                       compression=GZIP),
    }
    # Every file this script reads, not just the first: a manifest that lists one of three
    # inputs cannot tell a reader whether the result is stale.
    write_manifest("15_descriptor_controls",
                   inputs={"oof": out_path("oof_descriptors.csv"),
                           "metrics": out_path("metrics_descriptors.csv"),
                           "applicability_domain": out_path("ad_report.csv")},
                   outputs=paths,
                   params=dict(n_shuffles=N_SHUFFLES, seed=SEED, best=best))
    print(pd.DataFrame(cal_sum).to_string(index=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
