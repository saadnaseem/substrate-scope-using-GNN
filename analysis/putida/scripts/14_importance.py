#!/usr/bin/env python
"""Feature importance by correlation cluster: interventional TreeSHAP + LOCO drop-cluster refits.

Serves: sdd/specs/030-putida-descriptors-automl TG-07 (FR-015, FR-025 … FR-027).

Why clusters: the descriptor sets are highly collinear (SASA area and volume, dispersion area
and volume, IP and HOMO …). Per-descriptor importance splits credit arbitrarily among
correlated columns, so importance is attributed to clusters of descriptors with |Spearman rho|
>= 0.8 (complete linkage, fitted on the training fold's features only), never to a single
column (FR-025).

Why a separate model: the AutoGluon ensemble is not a single tree model, so TreeSHAP cannot be
applied to it exactly. Importance is computed for a fixed-configuration LightGBM -- the
ensemble's strongest single family in the ladder's leaderboards -- on the identical outer folds.
Every number here describes **that model's** use of the descriptors; none of it is a statement
about biochemical mechanism (spec 030 §9).

Two methods, both on held-out folds (FR-026):
* interventional TreeSHAP (``feature_perturbation="interventional"``), background = 100
  training-fold rows; mean |SHAP| on the test fold, summed within cluster;
* LOCO: refit without the whole cluster, pooled outer-fold AUROC drop.
Where the two rank the top clusters differently, the disagreement is reported (FR-027).
Naive permutation importance is not used.

Feature sets: ``morfeus3d`` and ``combined`` (2D + 3D); primary split; both variants.
Outputs: out/importance_clusters.csv, out/importance_shap.csv, out/importance_loco.csv,
out/importance_agreement.csv
"""

from __future__ import annotations

import sys
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.cluster.hierarchy import fcluster, linkage
from scipy.spatial.distance import squareform

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import N_FOLDS, OUT_DIR, PRIMARY_SPLIT, VARIANTS, fold_columns, load_splits, write_dataframe, write_manifest  # noqa: E402
from _common import out_path  # noqa: E402  (ADR-034 version resolver)
from _metrics import auroc  # noqa: E402

RHO = 0.8
SEED = 30140
LGBM = dict(n_estimators=300, learning_rate=0.05, num_leaves=15, min_child_samples=5, subsample=0.8,
            subsample_freq=1, colsample_bytree=0.8, reg_lambda=1.0, n_jobs=4, verbose=-1)
FEATURE_SETS = {"morfeus3d": "features_morfeus3d.csv", "combined": "features_combined.csv"}
TOP = 10


def clusters_of(X: pd.DataFrame) -> dict[str, int]:
    X = X.loc[:, X.std() > 0]
    rho = X.corr(method="spearman").fillna(0.0).to_numpy()
    D = 1 - np.abs(rho)
    np.fill_diagonal(D, 0)
    lab = fcluster(linkage(squareform(D, checks=False), method="complete"), t=1 - RHO, criterion="distance")
    return dict(zip(X.columns, lab))


def main() -> int:
    import shap
    from lightgbm import LGBMClassifier
    cl_rows, shap_rows, loco_rows, agree_rows = [], [], [], []
    for fs, fname in FEATURE_SETS.items():
        F = pd.read_csv(out_path(fname)).set_index("inchikey")
        # descriptive clustering on all rows, for the published cluster table only
        full = clusters_of(F)
        cl_rows.append(pd.DataFrame(dict(feature_set=fs, descriptor=list(full), cluster=list(full.values()))))
        for variant in VARIANTS:
            sp = load_splits(variant, PRIMARY_SPLIT)
            X = F.loc[sp.inchikey].reset_index(drop=True)
            y = sp.activity.to_numpy()
            # cluster definition fixed per feature set from repeat-0 fold-0 training rows, so that
            # clusters are comparable across folds; refitted per fold would rename them
            tr0 = np.where(sp.fold_r0.to_numpy() != 0)[0]
            cmap = clusters_of(X.iloc[tr0])
            cols = list(cmap)
            members = pd.Series(cmap).groupby(lambda c: cmap[c]).apply(lambda s: list(s.index))
            name = {k: (v[0] if len(v) == 1 else f"{v[0]} (+{len(v) - 1})") for k, v in members.items()}
            shap_acc = {k: [] for k in members.index}
            base_scores = {r: np.empty(len(y)) for r in range(len(fold_columns()))}
            loco_scores = {k: {r: np.empty(len(y)) for r in base_scores} for k in members.index}
            for r, col in enumerate(fold_columns()):
                folds = sp[col].to_numpy()
                for k in range(N_FOLDS):
                    te, tr = np.where(folds == k)[0], np.where(folds != k)[0]
                    m = LGBMClassifier(random_state=SEED + 10 * r + k, **LGBM).fit(X.iloc[tr][cols], y[tr])
                    base_scores[r][te] = m.predict_proba(X.iloc[te][cols])[:, 1]
                    bg = X.iloc[tr][cols].sample(min(100, len(tr)), random_state=SEED + r)
                    with warnings.catch_warnings():
                        warnings.simplefilter("ignore")
                        ex = shap.TreeExplainer(m, data=bg, feature_perturbation="interventional",
                                                model_output="raw")
                        sv = ex.shap_values(X.iloc[te][cols], check_additivity=False)
                    sv = sv[1] if isinstance(sv, list) else sv
                    absmean = np.abs(sv).mean(axis=0)
                    for c, v in zip(cols, absmean):
                        shap_acc[cmap[c]].append((r, k, c, v))
                    for cid, mem in members.items():
                        keep = [c for c in cols if c not in mem]
                        mm = LGBMClassifier(random_state=SEED + 10 * r + k, **LGBM).fit(X.iloc[tr][keep], y[tr])
                        loco_scores[cid][r][te] = mm.predict_proba(X.iloc[te][keep])[:, 1]
                print(f"  {fs}/{variant} repeat {r} done", flush=True)
            base = np.mean([auroc(y, base_scores[r]) for r in base_scores])
            srows = []
            for cid, items in shap_acc.items():
                df = pd.DataFrame(items, columns=["repeat", "fold", "descriptor", "mean_abs_shap"])
                per_fold = df.groupby(["repeat", "fold"]).mean_abs_shap.sum()
                srows.append(dict(feature_set=fs, variant=variant, cluster=cid, cluster_label=name[cid],
                                  n_members=len(members[cid]), members=" | ".join(members[cid]),
                                  shap_cluster_importance=float(per_fold.mean()),
                                  shap_cluster_importance_sd=float(per_fold.std())))
            sdf = pd.DataFrame(srows).sort_values("shap_cluster_importance", ascending=False)
            sdf["shap_rank"] = np.arange(1, len(sdf) + 1)
            lrows = []
            for cid in members.index:
                per_rep = [auroc(y, base_scores[r]) - auroc(y, loco_scores[cid][r]) for r in base_scores]
                lrows.append(dict(feature_set=fs, variant=variant, cluster=cid, cluster_label=name[cid],
                                  baseline_auroc=round(base, 4), auroc_drop_mean=float(np.mean(per_rep)),
                                  auroc_drop_sd=float(np.std(per_rep, ddof=1))))
            ldf = pd.DataFrame(lrows).sort_values("auroc_drop_mean", ascending=False)
            ldf["loco_rank"] = np.arange(1, len(ldf) + 1)
            shap_rows.append(sdf)
            loco_rows.append(ldf)
            ts = set(sdf.cluster.head(TOP))
            tl = set(ldf.cluster.head(TOP))
            both = sdf.merge(ldf[["cluster", "loco_rank", "auroc_drop_mean"]], on="cluster")
            agree_rows.append(dict(
                feature_set=fs, variant=variant, n_clusters=len(members), top_k=TOP,
                top_k_overlap=len(ts & tl),
                spearman_rank_agreement=round(float(both[["shap_rank", "loco_rank"]].corr(method="spearman").iloc[0, 1]), 4),
                shap_top=" ; ".join(sdf.cluster_label.head(5)),
                loco_top=" ; ".join(ldf.cluster_label.head(5)),
                disagreement=" ; ".join(sorted(name[c] for c in ts ^ tl)) or "none",
                lgbm_baseline_auroc=round(base, 4),
                note="importance describes the LightGBM model's use of descriptors, not mechanism"))
            print(agree_rows[-1], flush=True)
    paths = {
        "importance_clusters": write_dataframe(pd.concat(cl_rows), out_path("importance_clusters.csv")),
        "importance_shap": write_dataframe(pd.concat(shap_rows), out_path("importance_shap.csv")),
        "importance_loco": write_dataframe(pd.concat(loco_rows), out_path("importance_loco.csv")),
        "importance_agreement": write_dataframe(pd.DataFrame(agree_rows), out_path("importance_agreement.csv")),
    }
    write_manifest("14_importance", inputs={k: out_path(v) for k, v in FEATURE_SETS.items()}, outputs=paths,
                   params=dict(rho=RHO, lgbm=LGBM, seed=SEED, top=TOP))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
