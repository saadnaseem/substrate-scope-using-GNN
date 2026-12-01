"""Model comparison: tables, paired tests and the box-plot figure (spec 002 FR-013 … FR-018).

Joins the new cells (output/07_model_comparison/cells/) with the reused upstream Chemprop
predictions (input/upstream/oof_dmpnn.csv) and the no-molecule baselines on the same folds
(input/upstream/oof_baselines.csv). Refuses to run on an incomplete grid unless --allow-partial.

    ~/miniconda3/envs/substrate-gnn/bin/python analysis/08_model_comparison_summary.py
"""
from __future__ import annotations

import argparse
import itertools
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _ckpt import FOLDS, ROOT, cell_done, sha256, verify_folds  # noqa: E402

sys.path.insert(0, str(ROOT.parent / "analysis/putida/scripts"))
from _metrics import auprc, auroc, summarise  # noqa: E402  (numpy-only upstream metrics)

OUT = Path(os.environ.get("MC_OUT", ROOT / "output/07_model_comparison"))
CELLS = OUT / "cells"
UP = ROOT / "input/upstream"
MANIFEST = ROOT / "output/manifest_08_model_comparison.json"
SPLITS = ("random", "grouped")
ARMS = ["svm_morfeus", "rf_morfeus", "automl_morfeus", "chemprop_graph", "chemprop_rdkit"]
LABEL = {"source_prior": "No-molecule\nprior", "svm_morfeus": "SVM\nMORFEUS", "rf_morfeus": "RF\nMORFEUS",
         "automl_morfeus": "AutoML\nMORFEUS", "chemprop_graph": "Chemprop", "chemprop_rdkit": "Chemprop\n+ RDKit"}
SPLIT_LABEL = {"random": "Random split", "grouped": "Tanimoto-cluster split"}
COLOR = {"random": "#9aa1ab", "grouped": "#2c6fbb"}  # gray / blue as in the reference figure
REUSED = {("dmpnn_rdkit", "random"): "chemprop_rdkit", ("dmpnn_rdkit", "tanimoto_cluster"): "chemprop_rdkit",
          ("dmpnn_graph", "random"): "chemprop_graph"}
UP_SPLIT = {"random": "random", "tanimoto_cluster": "grouped"}
N_REP, N_FOLD = 5, 5


# ------------------------------------------------------------------ load


def load_oof(allow_partial: bool):
    frames, missing = [], []
    for arm in ARMS:
        d = CELLS / arm
        for s in SPLITS:
            if arm == "chemprop_rdkit" or (arm == "chemprop_graph" and s == "random"):
                continue  # reused upstream
            for r in range(N_REP):
                for k in range(N_FOLD):
                    c = f"{arm}__{s}__r{r}f{k}"
                    if cell_done(d, c):
                        frames.append(pd.read_csv(d / f"{c}.oof.csv"))
                    else:
                        missing.append(c)
    if missing and not allow_partial:
        raise SystemExit(f"{len(missing)} cells unfinished (e.g. {missing[:3]}); run the launcher first")
    new = pd.concat(frames, ignore_index=True).rename(columns={"model": "arm"})
    up = pd.read_csv(UP / "oof_dmpnn.csv")
    up = up[up.variant == "combined"]
    reused = []
    for (m, s), arm in REUSED.items():
        g = up[(up.model == m) & (up.split_type == s)]
        reused.append(g.assign(arm=arm, split_type=UP_SPLIT[s]))
    base = pd.read_csv(UP / "oof_baselines.csv")
    base = base[(base.variant == "combined") & base.model.isin(["source_prior_3level", "majority_class"])
                & base.split_type.isin(UP_SPLIT)]
    base = base.assign(arm=base.model.map({"source_prior_3level": "source_prior", "majority_class": "majority"}),
                       split_type=base.split_type.map(UP_SPLIT))
    cols = ["arm", "split_type", "repeat", "fold", "inchikey", "y_true", "y_score"]
    oof = pd.concat([new[cols], *[g[cols] for g in reused], base[cols]], ignore_index=True)
    # Every reused prediction must sit in the fold spec 001 assigns it (FR-003, FR-010).
    folds = pd.read_csv(FOLDS)
    chk = oof.merge(folds, on=["inchikey", "split_type", "repeat"], suffixes=("", "_pinned"))
    assert len(chk) == len(oof), "predictions for compounds or splits not in folds.csv"
    bad = chk[chk.fold != chk.fold_pinned]
    assert bad.empty, f"{len(bad)} predictions sit in a different fold than folds.csv"
    return oof, missing


def load_members():
    rows, weights = [], []
    for s in SPLITS:
        for r in range(N_REP):
            for k in range(N_FOLD):
                c = f"automl_morfeus__{s}__r{r}f{k}"
                d = CELLS / "automl_morfeus"
                if not cell_done(d, c):
                    continue
                rec = json.loads((d / f"{c}.json").read_text())
                m = pd.read_csv(d / f"{c}.members.csv")
                for col in m.columns[2:]:
                    rows.append(dict(split_type=s, repeat=r, fold=k, model=col,
                                     auroc=auroc(m.y_true.to_numpy(), m[col].to_numpy()),
                                     is_best=col == rec["best_model"]))
                for mod, w in rec["ensemble_weights"].items():
                    weights.append(dict(split_type=s, repeat=r, fold=k, model=mod, weight=w))
    return pd.DataFrame(rows), pd.DataFrame(weights)


# ------------------------------------------------------------------ tables


def per_fold_table(oof):
    rows = []
    for (a, s, r, k), g in oof.groupby(["arm", "split_type", "repeat", "fold"]):
        y, p = g.y_true.to_numpy(), g.y_score.to_numpy()
        rows.append(dict(arm=a, split_type=s, repeat=r, fold=k, n_test=len(g),
                         test_prevalence=round(float(y.mean()), 4), auroc=auroc(y, p), auprc=auprc(y, p)))
    return pd.DataFrame(rows)


def pooled_table(oof):
    rows = []
    for (a, s), g in oof.groupby(["arm", "split_type"]):
        piv = g.pivot_table(index="inchikey", columns="repeat", values="y_score")
        y = g.groupby("inchikey").y_true.first().reindex(piv.index).to_numpy()
        rows.append(dict(arm=a, split_type=s, **summarise(y, piv.to_numpy())))
    out = pd.DataFrame(rows)
    # REVIEW_CRITERIA: flag a model whose pooled AUROC lies inside the no-molecule prior's CI
    pri = out[out.arm == "source_prior"].set_index("split_type")
    out["auroc_within_prior_ci"] = [None if a in ("source_prior", "majority") else
                         bool(pri.loc[s, "auroc_ci_low"] <= v <= pri.loc[s, "auroc_ci_high"])
                         for a, s, v in zip(out.arm, out.split_type, out.auroc)]
    return out


def _holm(p: np.ndarray) -> np.ndarray:
    order = np.argsort(p)
    adj = np.maximum.accumulate((len(p) - np.arange(len(p))) * p[order]).clip(max=1)
    res = np.empty_like(adj)
    res[order] = adj
    return res


def paired_table(pf):
    """Per-fold AUROC differences, model vs model and model vs the no-molecule prior.

    Primary: Nadeau-Bengio corrected resampled t (repeated k-fold folds share training data, so
    the naive t is anti-conservative): var * (1/J + n_test/n_train), df = J - 1. Secondary:
    Wilcoxon signed-rank. Two Holm families are reported for model-vs-model rows: within a split
    (10 pairs) and across the whole grid (20 pairs, REVIEW_CRITERIA). Model-vs-prior rows form
    their own family (5 arms x 2 splits = 10 tests).
    """
    from scipy import stats
    rows = []
    for s in SPLITS:
        w = pf[pf.split_type == s].pivot_table(index=["repeat", "fold"], columns="arm", values="auroc")
        nt = pf[(pf.split_type == s) & (pf.arm == ARMS[0])].n_test.mean()
        ratio = nt / (226 - nt)
        pairs = [(a, b, "model_vs_model") for a, b in itertools.combinations(ARMS, 2)]
        pairs += [(a, "source_prior", "model_vs_prior") for a in ARMS]
        for a, b, kind in pairs:
            d = (w[a] - w[b]).to_numpy()
            J = len(d)
            se = np.sqrt(d.var(ddof=1) * (1 / J + ratio))
            t = d.mean() / se
            half = stats.t.ppf(0.975, J - 1) * se
            rows.append(dict(comparison=kind, split_type=s, arm_a=a, arm_b=b, n_folds=J,
                             mean_diff=d.mean(), ci_low=d.mean() - half, ci_high=d.mean() + half,
                             p_corrected_t=2 * stats.t.sf(abs(t), J - 1),
                             p_wilcoxon=stats.wilcoxon(d).pvalue, a_wins=int((d > 0).sum())))
    out = pd.DataFrame(rows)
    for col in ("p_corrected_t", "p_wilcoxon"):
        mm = out.comparison == "model_vs_model"
        for s in SPLITS:
            m = mm & (out.split_type == s)
            out.loc[m, col + "_holm_split"] = _holm(out.loc[m, col].to_numpy())
        out.loc[mm, col + "_holm_grid"] = _holm(out.loc[mm, col].to_numpy())
        mp = out.comparison == "model_vs_prior"
        out.loc[mp, col + "_holm_grid"] = _holm(out.loc[mp, col].to_numpy())
    return out.round(4)


def leaderboard(members, weights):
    g = members.groupby(["model", "split_type"]).auroc
    lb = pd.DataFrame(dict(median=g.median(), q25=g.quantile(.25), q75=g.quantile(.75), min=g.min(),
                           max=g.max(), n_folds=g.size())).reset_index()
    if not weights.empty:
        # a model absent from a fold's ensemble has weight 0 in that fold
        full = members[["model", "split_type", "repeat", "fold"]].merge(
            weights, on=["model", "split_type", "repeat", "fold"], how="left").fillna({"weight": 0})
        mw = full.groupby(["model", "split_type"]).weight.agg(["mean", lambda x: (x > 0).mean()])
        mw.columns = ["mean_weight", "share_of_folds_in_ensemble"]
        lb = lb.merge(mw.reset_index(), on=["model", "split_type"], how="left")
    best = members[members.is_best].groupby(["model", "split_type"]).size().rename("times_selected_best")
    lb = lb.merge(best.reset_index(), on=["model", "split_type"], how="left").fillna({"times_selected_best": 0})
    return lb.round(4)



def perm_null(pf) -> pd.DataFrame:
    """Permuted-label null (FR-019): per shuffle, the mean outer-fold AUROC over the 5 folds of
    repeat 0; the observed value is the same statistic from the real cells. p = (1 + #null >= obs)
    / (N + 1). The upstream 50-shuffle Chemprop + RDKit null (random split) is appended as is."""
    rows = []
    for scope, folder, tag in (("all", "cells_perm", "perm"), ("within_evidence_source", "cells_perm_within_source", "psrc")):
      for arm in ARMS[:3]:
        for s in SPLITS:
            vals = {}
            for f in (OUT / folder / arm).glob(f"{arm}__{s}__r0f*__{tag}*.json"):
                stem = f.name[:-5]
                if not cell_done(f.parent, stem):
                    continue
                rec = json.loads(f.read_text())
                vals.setdefault(rec["shuffle"], []).append(rec["outer_auroc"])
            null = np.array([np.mean(v) for v in vals.values() if len(v) == N_FOLD])
            if len(null) == 0:
                continue
            obs = float(pf[(pf.arm == arm) & (pf.split_type == s) & (pf.repeat == 0)].auroc.mean())
            rows.append(dict(arm=arm, split_type=s, shuffle_scope=scope, statistic="mean outer-fold AUROC, repeat 0",
                             observed=round(obs, 4), n_shuffles=len(null), null_mean=round(null.mean(), 4),
                             null_sd=round(null.std(ddof=1), 4), null_q95=round(np.quantile(null, 0.95), 4),
                             null_max=round(null.max(), 4),
                             p=round((1 + int((null >= obs).sum())) / (len(null) + 1), 4),
                             tuning_inside_shuffle=True,
                             source="this run" if len(null) == 20 else f"this run, INCOMPLETE ({len(null)}/20 shuffles)"))
    up = json.loads((UP / "permutation_null_dmpnn_summary.json").read_text())["combined"]
    rows.append(dict(arm="chemprop_rdkit", split_type="random", shuffle_scope="all",
                     statistic="mean outer-fold AUROC, repeat 0",
                     observed=up["observed_reduced_pipeline"], n_shuffles=up["n_shuffles"],
                     null_mean=up["null_mean"], null_sd=up["null_sd"], null_q95=up["null_q95"], null_max=None,
                     p=round(up["p"], 4), tuning_inside_shuffle=False,
                     source="upstream spec 031 (hyperparameters fixed per fold, not re-searched)"))
    return pd.DataFrame(rows)



TABLE_NAME = {"svm_morfeus": "SVM (MORFEUS)", "rf_morfeus": "Random forest (MORFEUS)",
              "automl_morfeus": "AutoML (MORFEUS)", "chemprop_graph": "Chemprop (graph)",
              "chemprop_rdkit": "Chemprop + RDKit 2D", "majority": "Majority class (baseline)"}


def manuscript_table(pooled, pf) -> pd.DataFrame:
    """Table for the paper (ADR-010: the evidence-source baseline is not shown)."""
    rows = []
    for arm in ARMS + ["majority"]:
        for s in SPLITS:
            p = pooled[(pooled.arm == arm) & (pooled.split_type == s)].iloc[0]
            f = pf[(pf.arm == arm) & (pf.split_type == s)].auroc
            rows.append({"Model": TABLE_NAME[arm], "Split": SPLIT_LABEL[s],
                         "AUROC (95% CI)": f"{p.auroc:.3f} ({p.auroc_ci_low:.3f}–{p.auroc_ci_high:.3f})",
                         "AUPRC (95% CI)": f"{p.auprc:.3f} ({p.auprc_ci_low:.3f}–{p.auprc_ci_high:.3f})",
                         "MCC": f"{p.mcc:.3f}", "Balanced accuracy": f"{p.balanced_accuracy:.3f}",
                         "Per-fold AUROC, median (IQR)":
                             f"{f.median():.3f} ({f.quantile(.25):.3f}–{f.quantile(.75):.3f})",
                         "Folds": int(f.size)})
    return pd.DataFrame(rows)



ARM_NAME = {a: TABLE_NAME[a] for a in ARMS}


def si_tables(pf, pooled, members, weights) -> dict:
    """Supplementary Tables S1-S8 (ADR-010: the evidence-source baseline is left out)."""
    keep = ARMS + ["majority"]
    split_name = lambda s: SPLIT_LABEL[s]
    out = {}
    # S1 folds: size, prevalence and nearest-neighbour similarity per fold
    sp = pd.read_csv(ROOT / "output/tables/split_summary.csv")
    sp = sp[sp.split_type.isin(SPLITS)].copy()
    sp["split_type"] = sp.split_type.map(split_name)
    out["S1"] = sp[["split_type", "repeat", "fold", "n_train", "n_test", "test_prevalence", "nn_sim_mean",
                    "nn_sim_median", "nn_sim_max", "frac_nn_ge_07", "frac_nn_ge_0999"]]
    # S2 pooled metrics, all of them
    po = pooled[pooled.arm.isin(keep)].copy()
    po.insert(0, "model", po.arm.map({**ARM_NAME, "majority": "Majority class (baseline)"}))
    po["split_type"] = po.split_type.map(split_name)
    out["S2"] = po.drop(columns=[c for c in ("arm", "auroc_within_prior_ci", "n_boot", "boot_seed") if c in po])
    # S3 per-fold AUROC and AUPRC
    f = pf[pf.arm.isin(ARMS)].copy()
    f.insert(0, "model", f.arm.map(ARM_NAME))
    f["split_type"] = f.split_type.map(split_name)
    out["S3"] = f.drop(columns="arm").round(4)
    # S4 pairwise comparisons (model vs model only)
    pr = paired_table(pf[pf.arm.isin(ARMS + ["source_prior"])])
    pr = pr[pr.comparison == "model_vs_model"].drop(columns="comparison").copy()
    pr["arm_a"], pr["arm_b"] = pr.arm_a.map(ARM_NAME), pr.arm_b.map(ARM_NAME)
    pr["split_type"] = pr.split_type.map(split_name)
    out["S4"] = pr.rename(columns={"arm_a": "model_a", "arm_b": "model_b", "a_wins": "folds_a_higher"})
    # S5 AutoML portfolio leaderboard
    lb = leaderboard(members, weights)
    lb["model"] = lb.model.map(pretty)
    lb["split_type"] = lb.split_type.map(split_name)
    out["S5"] = lb.sort_values(["split_type", "median"], ascending=[True, False])
    # S6 ensemble weights per fold
    w = weights.copy()
    w["model"] = w.model.map(pretty)
    w["split_type"] = w.split_type.map(split_name)
    out["S6"] = w.sort_values(["split_type", "repeat", "fold", "weight"], ascending=[True, True, True, False])
    # S7 permuted-label control
    nl = perm_null(pf)
    nl = nl[nl.get("shuffle_scope", "all") == "all"].copy() if "shuffle_scope" in nl else nl
    nl["arm"] = nl.arm.map(ARM_NAME)
    nl["split_type"] = nl.split_type.map(split_name)
    out["S7"] = nl.rename(columns={"arm": "model"}).drop(columns=["shuffle_scope"], errors="ignore")
    # S8 selected hyperparameters per outer fold
    rows = []
    for arm in ("svm_morfeus", "rf_morfeus", "chemprop_graph"):
        for f_ in sorted((CELLS / arm).glob(f"{arm}__*.json")):
            r = json.loads(f_.read_text())
            sel = r.get("selected") or r.get("selected_config")
            inner = r.get("inner_auroc", r.get("selected_inner_val_auroc"))
            rows.append(dict(model=ARM_NAME[arm], split_type=split_name(r["split_type"]), repeat=r["repeat"],
                             fold=r["fold"], selected=json.dumps(sel, sort_keys=True), inner_auroc=round(inner, 4)))
    up = pd.read_csv(UP / "dmpnn_hyperparams_per_fold.csv")
    up = up[(up.variant == "combined") & up.split_type.isin(["random", "tanimoto_cluster"])]
    for _, r in up.iterrows():
        arm = "chemprop_rdkit" if r.arm == "rdkit" else "chemprop_graph"
        if arm == "chemprop_graph" and r.split_type != "random":
            continue
        sel = dict(depth=int(r.depth), ffn_num_layers=int(r.ffn_num_layers), dropout=float(r.dropout),
                   hidden_size=int(r.hidden_size))
        rows.append(dict(model=ARM_NAME[arm], split_type=split_name(UP_SPLIT[r["split_type"]]), repeat=int(r["repeat"]),
                         fold=int(r["fold"]), selected=json.dumps(sel, sort_keys=True),
                         inner_auroc=round(float(r.selected_inner_val_auroc), 4)))
    for f_ in sorted((CELLS / "automl_morfeus").glob("automl_morfeus__*.json")):
        r = json.loads(f_.read_text())
        rows.append(dict(model=ARM_NAME["automl_morfeus"], split_type=split_name(r["split_type"]),
                         repeat=r["repeat"], fold=r["fold"],
                         selected=json.dumps({"model_best": r["best_model"]}), inner_auroc=round(r["score_val_best"], 4)))
    out["S8"] = pd.DataFrame(rows).sort_values(["model", "split_type", "repeat", "fold"])
    return out


# ------------------------------------------------------------------ figure


def pretty(m: str) -> str:
    if m.startswith("WeightedEnsemble"):
        return "Weighted ensemble"
    return m.replace("_BAG_L1", "")


HATCH = {"random": None, "grouped": "////"}  # second, non-colour cue for the split


def _boxes(ax, data_by_pos, color, vert=True, width=0.34, dots=True, hatch=None):
    pos = list(data_by_pos)
    bp = ax.boxplot([data_by_pos[p] for p in pos], positions=pos, widths=width, whis=(0, 100),
                    orientation="vertical" if vert else "horizontal", patch_artist=True, showfliers=False, manage_ticks=False,
                    medianprops=dict(color="#1d1f23", lw=1.2), whiskerprops=dict(color="#4a4f57", lw=0.8),
                    capprops=dict(color="#4a4f57", lw=0.8), boxprops=dict(edgecolor="#4a4f57", lw=0.8))
    for b in bp["boxes"]:
        b.set_facecolor(color)
        b.set_alpha(0.85)
        if hatch:
            b.set_hatch(hatch)
            b.set_hatch_linewidth(0.4) if hasattr(b, "set_hatch_linewidth") else None
    if not dots:
        return
    rng = np.random.default_rng(0)
    for p in pos:
        v = np.asarray(data_by_pos[p])
        jit = rng.uniform(-width * 0.3, width * 0.3, len(v))
        xy = (p + jit, v) if vert else (v, p + jit)
        ax.scatter(*xy, s=5, color="#1d1f23", alpha=0.55, lw=0, zorder=3)


def figure(pf, members, weights, metric: str, path_stem: Path, with_automl: bool,
           with_weights: bool = False):
    """Panels a (headline arms) and b (AutoML portfolio); panel c (ensemble weights) only
    when ``with_weights``. The weights say which portfolio member AutoGluon leaned on, which
    is a tuning detail, not a result: dropped from the manuscript figure, kept in Table S6
    (`si_tables/Table_S6_automl_ensemble_weights.csv`) and in `automl_leaderboard.csv`."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import Patch
    plt.rcParams.update({"font.size": 7.5, "axes.spines.top": False, "axes.spines.right": False,
                         "pdf.fonttype": 42, "font.family": "DejaVu Sans"})
    order = list(ARMS)  # evidence-source baseline not drawn (ADR-010)
    mm = 1 / 25.4
    if with_automl:
        fig = plt.figure(figsize=(180 * mm, 165 * mm))
        if with_weights:
            gs = fig.add_gridspec(2, 2, height_ratios=[1, 1.35], width_ratios=[2.2, 1],
                                  hspace=0.38, wspace=0.08)
        else:
            # Without panel c, b takes the full width; the taller b row keeps the 21 portfolio
            # rows from crowding now that they are no longer squeezed into 2.2/3.2 of the page.
            gs = fig.add_gridspec(2, 1, height_ratios=[1, 1.45], hspace=0.30)
        ax = fig.add_subplot(gs[0, :])
    else:
        fig, ax = plt.subplots(figsize=(180 * mm, 75 * mm))
    off = {"random": -0.19, "grouped": 0.19}
    for s in SPLITS:
        d = {i + off[s]: pf[(pf.arm == a) & (pf.split_type == s)][metric].to_numpy() for i, a in enumerate(order)}
        _boxes(ax, d, COLOR[s], hatch=HATCH[s])
    ax.set_xticks(range(len(order)), [LABEL[a] for a in order])
    ref = 0.5 if metric == "auroc" else float(pf[pf.arm == ARMS[0]].test_prevalence.mean())
    ax.axhline(ref, ls=":", color="#6b7079", lw=0.8)
    ax.set_xlim(-0.6, len(order) - 0.4)
    ax.set_ylabel("AUROC (per outer fold)" if metric == "auroc" else "AUPRC (per outer fold)")
    ax.grid(axis="y", color="#e3e5e8", lw=0.6)
    ax.set_axisbelow(True)
    ax.legend(handles=[Patch(facecolor=COLOR[s], edgecolor="#4a4f57", hatch=HATCH[s], label=SPLIT_LABEL[s])
                       for s in SPLITS],
              loc="lower right", bbox_to_anchor=(1.0, 1.0), frameon=False, ncol=2)
    if with_automl:
        ax.set_title("a", loc="left", fontweight="bold", fontsize=10, x=-0.07)
        g = members[members.split_type == "grouped"].groupby("model").auroc.median().sort_values()
        names = list(g.index)
        axb = fig.add_subplot(gs[1, 0])
        offb = {"random": -0.19, "grouped": 0.19}
        for s in SPLITS:
            d = {i + offb[s]: members[(members.model == n) & (members.split_type == s)].auroc.to_numpy()
                 for i, n in enumerate(names)}
            _boxes(axb, d, COLOR[s], vert=False, width=0.34, dots=False, hatch=HATCH[s])
        axb.set_yticks(range(len(names)), [pretty(n) for n in names])
        for t in axb.get_yticklabels():
            if t.get_text() == "Weighted ensemble":
                t.set_fontweight("bold")
        axb.axvline(0.5, ls=":", color="#6b7079", lw=0.8)
        axb.set_xlabel("AUROC on the outer test fold")
        axb.grid(axis="x", color="#e3e5e8", lw=0.6)
        axb.set_axisbelow(True)
        axb.set_ylim(-0.6, len(names) - 0.4)
        axb.set_title("b", loc="left", fontweight="bold", fontsize=10,
                      x=-0.42 if with_weights else -0.28)
        if with_weights:
            axc = fig.add_subplot(gs[1, 1], sharey=axb)
            full = members[["model", "split_type", "repeat", "fold"]].merge(
                weights, on=["model", "split_type", "repeat", "fold"], how="left").fillna({"weight": 0})
            mw = full.groupby(["model", "split_type"]).weight.mean()
            se = full.groupby(["model", "split_type"]).weight.sem()
            for s in SPLITS:
                vals = [mw.get((n, s), 0.0) for n in names]
                errs = [se.get((n, s), 0.0) for n in names]
                axc.barh(np.arange(len(names)) + offb[s], vals, height=0.34, color=COLOR[s], edgecolor="#4a4f57",
                         lw=0.4, hatch=HATCH[s], xerr=errs, error_kw=dict(lw=0.6, capsize=1.2, ecolor="#4a4f57"))
            axc.tick_params(axis="y", left=False, labelleft=False)
            axc.set_xlabel("Ensemble weight (mean ± SE, 25 folds)")
            axc.grid(axis="x", color="#e3e5e8", lw=0.6)
            axc.set_axisbelow(True)
            axc.set_title("c", loc="left", fontweight="bold", fontsize=10)
    fig.savefig(path_stem.with_suffix(".png"), dpi=300, bbox_inches="tight")
    fig.savefig(path_stem.with_suffix(".pdf"), bbox_inches="tight")
    plt.close(fig)



def provenance() -> dict:
    """Hashes of every script that produced or shaped these numbers, and the environments (D3)."""
    import subprocess
    here = Path(__file__).resolve().parent
    up = ROOT.parent / "analysis/putida/scripts"
    files = {f"analysis/{n}": here / n for n in ("06_classes_splits.py", "_ckpt.py", "07_model_comparison.py",
                                                "07b_chemprop_cells.py", "run_model_comparison.sh",
                                                "run_perm_null.sh")}
    files |= {f"../analysis/putida/scripts/{n}": up / n for n in ("13_automl_ladder.py", "21_dmpnn_harness.py",
                                                                  "_metrics.py", "_common.py")}
    out = {"files": {k: sha256(v) for k, v in files.items()}}
    git = lambda *a: subprocess.run(["git", "-C", str(ROOT.parent), *a], capture_output=True, text=True).stdout.strip()
    out["upstream_git_head"] = git("rev-parse", "HEAD")
    out["upstream_uncommitted"] = git("status", "--short", "--", "analysis/putida/scripts/13_automl_ladder.py",
                                      "analysis/putida/scripts/21_dmpnn_harness.py",
                                      "analysis/putida/scripts/_metrics.py",
                                      "analysis/putida/scripts/_common.py")
    envs = {}
    for name in ("substrate-gnn", "chemprop"):
        py = Path.home() / "miniconda3/envs" / name / "bin/python"
        freeze = subprocess.run([str(py), "-m", "pip", "freeze"], capture_output=True, text=True).stdout
        keep = [l for l in freeze.splitlines() if "autogluon" in l.lower() or l.split("=")[0].split(" @")[0].lower() in
                {"autogluon.tabular", "autogluon.core", "scikit-learn", "lightgbm", "xgboost", "catboost",
                 "chemprop", "torch", "hyperopt", "numpy", "pandas", "scipy", "rdkit", "matplotlib"}]
        ver = subprocess.run([str(py), "-c", "import importlib.metadata as m\nfor p in ('autogluon.tabular','chemprop'):\n"
                              "    try: print(p, m.version(p))\n    except Exception: pass"],
                             capture_output=True, text=True).stdout.strip().splitlines()
        envs[name] = {"python": subprocess.run([str(py), "-V"], capture_output=True, text=True).stdout.strip(),
                      "versions": ver,
                      "pip_freeze_sha256": __import__("hashlib").sha256(freeze.encode()).hexdigest(),
                      "key_packages": keep}
    out["environments"] = envs
    # the AutoML portfolio exactly as imported at summary time (the runner imports the same module)
    import importlib.util
    spec = importlib.util.spec_from_file_location("ladder13", up / "13_automl_ladder.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    out["automl_portfolio"] = mod.PORTFOLIO
    out["automl_fit"] = mod.AG_FIT
    return out


# ------------------------------------------------------------------ main


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--allow-partial", action="store_true", help="draft from unfinished grid (not for the paper)")
    args = ap.parse_args()
    verify_folds()
    oof, missing = load_oof(args.allow_partial)
    pf = per_fold_table(oof)
    pooled = pooled_table(oof)
    members, weights = load_members()
    paths = {}

    def save(df, name):
        p = OUT / name
        df.to_csv(p, index=False)
        paths[str(p.relative_to(ROOT)) if p.is_relative_to(ROOT) else str(p)] = sha256(p)

    save(pf, "per_fold.csv")
    save(pooled, "pooled.csv")
    if not missing:
        save(paired_table(pf[pf.arm.isin(ARMS + ["source_prior"])]), "paired.csv")
    if not members.empty:
        save(leaderboard(members, weights), "automl_leaderboard.csv")
    if not missing and not members.empty:
        names = {"S1": "folds_and_similarity", "S2": "pooled_metrics", "S3": "per_fold_metrics",
                 "S4": "pairwise_tests", "S5": "automl_portfolio", "S6": "automl_ensemble_weights",
                 "S7": "permuted_label_control", "S8": "selected_hyperparameters"}
        (OUT / "si_tables").mkdir(exist_ok=True)
        for k, df in si_tables(pf, pooled, members, weights).items():
            save(df, f"si_tables/Table_{k}_{names[k]}.csv")
    save(manuscript_table(pooled, pf), "Table_2_model_performance.csv")
    nulls = perm_null(pf)
    if len(nulls) > 1:
        save(nulls, "perm_null.csv")
        print(nulls[["arm", "split_type", "shuffle_scope", "observed", "n_shuffles", "null_mean", "null_q95", "p"]]
              .to_string(index=False))
    full_automl = not members.empty and members.groupby("split_type").fold.size().min() > 0
    figure(pf, members, weights, "auroc", OUT / "Figure_2_model_comparison_auroc", with_automl=full_automl)
    figure(pf, members, weights, "auprc", OUT / "Figure_S1_model_comparison_auprc", with_automl=False)
    for stem in ("Figure_2_model_comparison_auroc", "Figure_S1_model_comparison_auprc"):
        for ext in (".png", ".pdf"):
            p = OUT / f"{stem}{ext}"
            paths[str(p.relative_to(ROOT)) if p.is_relative_to(ROOT) else str(p)] = sha256(p)
    man = dict(step="08_model_comparison_summary",
               written_utc=datetime.now(timezone.utc).isoformat(timespec="seconds"),
               producer_sha256=sha256(Path(__file__)), partial=bool(missing), n_missing_cells=len(missing),
               producers=provenance(),
               inputs={f"input/upstream/{f}": sha256(UP / f) for f in ("oof_dmpnn.csv", "oof_baselines.csv",
                                                                       "permutation_null_dmpnn_summary.json",
                                                                       "dmpnn_hyperparams_per_fold.csv")}
               | {"input/folds.csv": sha256(FOLDS)},
               cell_records={str(p.relative_to(OUT)): sha256(p) for p in sorted(CELLS.glob("*/*.json"))},
               null_cell_records={str(p.relative_to(OUT)): sha256(p)
                                  for d in ("cells_perm", "cells_perm_within_source")
                                  for p in sorted((OUT / d).glob("*/*.json"))},
               outputs=paths)
    if not missing and not os.environ.get("MC_OUT"):
        MANIFEST.write_text(json.dumps(man, indent=1) + "\n")
    cols = ["arm", "split_type", "auroc", "auroc_ci_low", "auroc_ci_high", "auprc"]
    print(pooled[cols].sort_values(["split_type", "auroc"]).to_string(index=False))
    if missing:
        print(f"PARTIAL: {len(missing)} cells unfinished; draft only")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
