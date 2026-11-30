#!/usr/bin/env python
"""Applicability domain on two axes, and baseline performance binned by similarity.

Serves: sdd/specs/029-putida-tanimoto-chemspace TG-06 (FR-031 … FR-033; CK-24, CK-25).
``ad_report.csv`` is also the per-prediction AD table that specs 030 and 031 reuse
(``tech-stack.md`` §7.10), so it covers every variant x split type x repeat x fold.

Fingerprint for every AD quantity (FR-033): **ECFP4 count vectors, 2048, achiral, MinMax
(generalised Tanimoto) similarity.** AD conclusions are fingerprint-dependent; this is the
field-default fingerprint, named in every column header and legend.

Axis 1 (FR-031): max similarity to the training fold.
Axis 2 (FR-032): mean similarity to the 3 nearest training compounds, and PCA leverage --
PCA fitted on the *training fold only* on log1p ECFP4 counts, components to 90% variance;
leverage h = sum_j t_j^2 / sum_train t_j^2 (Williams-plot convention), warning level
h* = 3(p + 1) / n_train.
In-domain flag: max similarity >= 0.5 AND h <= h*. The rule is fixed here, before any
model result is binned by it.
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.decomposition import PCA

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import (  # noqa: E402
    N_FOLDS, OUT_DIR, PRIMARY_SPLIT, SPLIT_TYPES, VARIANTS, fold_columns, load_splits,
    write_dataframe, write_manifest,
)
from _common import out_path  # noqa: E402  (ADR-034 version resolver)
from _metrics import auroc  # noqa: E402

AD_FP = "ecfp4__achiral"
AD_FP_LABEL = "ECFP4 counts (2048, achiral), MinMax similarity"
SIM_BINS = [0.0, 0.3, 0.5, 0.7, 1.0001]
BIN_LABELS = ["[0,0.3)", "[0.3,0.5)", "[0.5,0.7)", "[0.7,1]"]
IN_DOMAIN_SIM = 0.5
PCA_VAR = 0.90


def bin_of(x: np.ndarray) -> np.ndarray:
    return np.array(BIN_LABELS, dtype=object)[np.digitize(x, SIM_BINS[1:-1])]


def main() -> int:
    fp = np.load(out_path("fingerprints.npz"), allow_pickle=True)
    sim = np.load(out_path("similarity_minmax.npz"), allow_pickle=True)
    uidx = {k: i for i, k in enumerate(fp["inchikey"])}
    X_u = np.log1p(fp[AD_FP].astype(float))
    S_u = sim[AD_FP]
    rows = []
    for variant in VARIANTS:
        for split_type in SPLIT_TYPES:
            sp = load_splits(variant, split_type)
            idx = np.array([uidx[k] for k in sp.inchikey])
            S, X = S_u[np.ix_(idx, idx)], X_u[idx]
            for r, col in enumerate(fold_columns()):
                folds = sp[col].to_numpy()
                for k in range(N_FOLDS):
                    te, tr = np.where(folds == k)[0], np.where(folds != k)[0]
                    St = S[np.ix_(te, tr)]
                    top = np.sort(St, axis=1)[:, ::-1]
                    pca = PCA(n_components=PCA_VAR, svd_solver="full").fit(X[tr])
                    Ttr, Tte = pca.transform(X[tr]), pca.transform(X[te])
                    denom = (Ttr ** 2).sum(axis=0)
                    h = ((Tte ** 2) / denom).sum(axis=1)
                    p = pca.n_components_
                    hstar = 3 * (p + 1) / len(tr)
                    rows.append(pd.DataFrame(dict(
                        variant=variant, split_type=split_type, repeat=r, fold=k,
                        inchikey=sp.inchikey.to_numpy()[te], y_true=sp.activity.to_numpy()[te],
                        max_sim_ecfp4=top[:, 0], mean_top3_sim_ecfp4=top[:, :3].mean(axis=1),
                        nearest_train_inchikey=sp.inchikey.to_numpy()[tr][St.argmax(axis=1)],
                        pca_leverage=h, pca_leverage_warning=hstar, pca_components=p,
                        in_domain=(top[:, 0] >= IN_DOMAIN_SIM) & (h <= hstar),
                        sim_bin=bin_of(top[:, 0]), ad_fingerprint=AD_FP_LABEL)))
    ad = pd.concat(rows, ignore_index=True)

    # performance by similarity bin for the baselines (FR-031); spec 032 repeats it for all models
    oof = pd.read_csv(out_path("oof_baselines.csv"))
    oof = oof[oof.model.isin(["knn_nested_best", "source_prior_3level", "one_nn_label_copy"])]
    m = oof.merge(ad[["variant", "split_type", "repeat", "inchikey", "sim_bin", "in_domain"]],
                  on=["variant", "split_type", "repeat", "inchikey"], validate="many_to_one")
    strat = []
    for (model, v, st, b), g in m.groupby(["model", "variant", "split_type", "sim_bin"]):
        per = [auroc(x.y_true.to_numpy(), x.y_score.to_numpy()) for _, x in g.groupby("repeat")]
        strat.append(dict(model=model, variant=v, split_type=st, sim_bin=b,
                          n_predictions=len(g), n_per_repeat=round(len(g) / g.repeat.nunique(), 1),
                          prevalence=round(g.y_true.mean(), 4),
                          auroc=round(float(np.nanmean(per)), 4) if not np.all(np.isnan(per)) else np.nan,
                          ad_fingerprint=AD_FP_LABEL))
    strat = pd.DataFrame(strat)
    paths = {"ad_report": write_dataframe(ad, out_path("ad_report.csv")),
             "stratified": write_dataframe(strat, out_path("stratified_by_similarity_baselines.csv"))}
    write_manifest("06_applicability_domain",
                   inputs={"fingerprints": out_path("fingerprints.npz"),
                           "oof_baselines": out_path("oof_baselines.csv")},
                   outputs=paths,
                   params={"fingerprint": AD_FP_LABEL, "bins": BIN_LABELS, "in_domain_sim": IN_DOMAIN_SIM,
                           "pca_variance": PCA_VAR})
    prim = ad[ad.split_type == PRIMARY_SPLIT]
    print("AD summary, primary split (", AD_FP_LABEL, ")")
    print(prim.groupby("variant")[["max_sim_ecfp4", "mean_top3_sim_ecfp4", "pca_leverage"]].median().round(3))
    print(ad.groupby(["variant", "split_type"]).in_domain.mean().round(3).unstack())
    print(strat[(strat.split_type == PRIMARY_SPLIT)].to_string(index=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
