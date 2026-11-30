#!/usr/bin/env python
"""Aggregate the D-MPNN cells into OOF predictions and metrics, and calibrate them.

Serves: sdd/specs/031-putida-chemprop-dmpnn TG-05 (metrics, OOF; FR-012, FR-016 … FR-018) and
TG-06 (FR-019, FR-020). Run with the substrate-gnn interpreter after ``21_dmpnn_harness.py``.

Calibration is Platt scaling fitted per cell on that cell's **inner-validation** predictions
only -- compounds from the outer training fold -- and applied to the outer-test predictions.
No calibration parameter ever sees an evaluation compound (FR-020). AUROC is invariant to the
monotone Platt map; ECE and Brier are reported raw and calibrated.

Outputs: out/oof_dmpnn.csv (y_score raw; y_score_platt), out/metrics_dmpnn.csv,
out/dmpnn_hyperparams_per_fold.csv, out/calibration_dmpnn.csv, out/calibration_dmpnn_summary.csv
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import N_FOLDS, OUT_DIR, PHASE_P_ROOT, PRIMARY_SPLIT, write_dataframe, write_manifest  # noqa: E402
from _common import out_path  # noqa: E402  (ADR-034 version resolver)
from _metrics import OOF_COLUMNS, brier, ece, reliability_table, summarise  # noqa: E402

ARCHIVE = PHASE_P_ROOT / "runs" / "dmpnn"
FEATURE_SET = {"rdkit": "graph + rdkit_2d_normalized (200)", "graph": "graph only"}
EPS = 1e-6


def logit(p):
    p = np.clip(p, EPS, 1 - EPS)
    return np.log(p / (1 - p))


def main() -> int:
    cells = sorted(ARCHIVE.glob("*/preds.csv"))
    oof_rows, hp_rows = [], []
    for f in cells:
        meta = json.loads((f.parent / "cell.json").read_text())
        P = pd.read_csv(f)
        val, te = P[P.role == "inner_val"], P[P.role == "outer_test"]
        platt = LogisticRegression(C=1e6, max_iter=1000).fit(logit(val.y_score.to_numpy())[:, None], val.y_true)
        cal = platt.predict_proba(logit(te.y_score.to_numpy())[:, None])[:, 1]
        oof_rows.append(pd.DataFrame(dict(
            model=f"dmpnn_{meta['arm']}", family="dmpnn", feature_set=FEATURE_SET[meta["arm"]],
            variant=meta["variant"], split_type=meta["split_type"], repeat=meta["repeat"], fold=meta["fold"],
            inchikey=te.inchikey, y_true=te.y_true, y_score=te.y_score, y_score_platt=cal,
            ensemble_var=te.ensemble_var)))
        hp_rows.append(dict(cell=meta["cell"], arm=meta["arm"], variant=meta["variant"], split_type=meta["split_type"],
                            repeat=meta["repeat"], fold=meta["fold"], **meta["selected_config"],
                            selected_inner_val_auroc=round(meta["selected_inner_val_auroc"], 4),
                            any_at_boundary=any(meta["config_at_boundary"].values()),
                            boundary_params=";".join(k for k, v in meta["config_at_boundary"].items() if v),
                            platt_a=float(platt.coef_[0, 0]), platt_b=float(platt.intercept_[0]),
                            n_inner_val=meta["n_inner_val"], n_test=meta["n_test"],
                            pytorch_seed_final=meta["pytorch_seed_final"], wall_seconds=meta["wall_seconds"]))
    oof = pd.concat(oof_rows, ignore_index=True)
    hp = pd.DataFrame(hp_rows)

    manifest = json.loads((out_path("splits_manifest.json")).read_text())
    rows, cal_rows, cal_sum = [], [], []
    for (m, v, st), g in oof.groupby(["model", "variant", "split_type"]):
        per = g.groupby("repeat").inchikey.nunique()
        if len(per) < 5 or g.groupby(["repeat", "fold"]).ngroups < 5 * N_FOLDS:
            print(f"incomplete: {m}/{v}/{st} has {g.groupby(['repeat', 'fold']).ngroups}/25 cells")
            continue
        piv = g.pivot_table(index="inchikey", columns="repeat", values="y_score")
        yv = g.groupby("inchikey").y_true.first().reindex(piv.index).to_numpy()
        res = summarise(yv, piv.to_numpy())
        rows.append(dict(model=m, family="dmpnn", feature_set=g.feature_set.iloc[0],
                         feature_dim=200 if m.endswith("rdkit") else 0, variant=v, split_type=st,
                         primary_split=st == PRIMARY_SPLIT,
                         seeds=";".join(map(str, manifest["files"][f"splits_{v}_{st}.csv"]["seeds"])), n_folds=N_FOLDS,
                         tuning_budget="20 TPE trials (10 random start), hidden<=600, one grouped 80/20 inner split; ensemble 5",
                         **res))
        e_raw, e_cal, b_raw, b_cal = [], [], [], []
        for r, gr in g.groupby("repeat"):
            yy = gr.y_true.to_numpy()
            e_raw.append(ece(yy, gr.y_score.to_numpy()))
            e_cal.append(ece(yy, gr.y_score_platt.to_numpy()))
            b_raw.append(brier(yy, gr.y_score.to_numpy()))
            b_cal.append(brier(yy, gr.y_score_platt.to_numpy()))
            for kind, col in (("raw", "y_score"), ("platt", "y_score_platt")):
                for row in reliability_table(yy, gr[col].to_numpy()):
                    cal_rows.append(dict(model=m, variant=v, split_type=st, repeat=r, calibration=kind, **row))
        cal_sum.append(dict(model=m, variant=v, split_type=st, ece_raw=round(np.mean(e_raw), 4), ece_raw_sd=round(np.std(e_raw, ddof=1), 4),
                            ece_platt=round(np.mean(e_cal), 4), ece_platt_sd=round(np.std(e_cal, ddof=1), 4),
                            brier_raw=round(np.mean(b_raw), 4), brier_platt=round(np.mean(b_cal), 4),
                            prevalence=round(float(yv.mean()), 4),
                            calibration_fit_on="inner-validation compounds of each outer training fold (FR-020)"))
    met = pd.DataFrame(rows)
    base = pd.read_csv(out_path("metrics_baselines.csv"))
    pri = base[base.model == "source_prior_3level"].set_index(["variant", "split_type"])
    if not met.empty:
        met["confounded"] = [bool(pri.loc[(v, s), "auroc_ci_low"] <= a <= pri.loc[(v, s), "auroc_ci_high"])
                             for v, s, a in zip(met.variant, met.split_type, met.auroc)]
    paths = {
        "oof_dmpnn": write_dataframe(oof[OOF_COLUMNS + ["y_score_platt", "ensemble_var"]], out_path("oof_dmpnn.csv")),
        "metrics_dmpnn": write_dataframe(met, out_path("metrics_dmpnn.csv")),
        "hyperparams": write_dataframe(hp, out_path("dmpnn_hyperparams_per_fold.csv")),
        "calibration": write_dataframe(pd.DataFrame(cal_rows), out_path("calibration_dmpnn.csv")),
        "calibration_summary": write_dataframe(pd.DataFrame(cal_sum), out_path("calibration_dmpnn_summary.csv")),
    }
    write_manifest("22_dmpnn_calibration", inputs={"splits_manifest": out_path("splits_manifest.json")},
                   outputs=paths, params=dict(n_cells=len(cells)))
    if not met.empty:
        print(met[["model", "variant", "split_type", "auroc", "auroc_ci_low", "auroc_ci_high", "auroc_repeat_sd", "auprc", "mcc", "confounded"]].to_string(index=False))
        print(pd.DataFrame(cal_sum).to_string(index=False))
    print("configs at a search-space boundary:", int(hp.any_at_boundary.sum()), "/", len(hp))
    print(hp.groupby(["arm", "variant"])[["depth", "ffn_num_layers", "dropout", "hidden_size"]].agg(lambda s: s.value_counts().index[0]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
