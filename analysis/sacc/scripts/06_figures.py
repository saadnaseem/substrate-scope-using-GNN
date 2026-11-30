#!/usr/bin/env python3
"""
06_figures.py — every figure for the Saccharomyces section, generated from committed outputs.

Serves: sdd/specs/026-sacc-figures-and-report
Reads : analysis/sacc/out/{labels,attrition,leakage_report,metrics_pooled,oof_*}.csv
        the original published artefacts in pipeline/biolog_data_V9_saccromyces_09242025 copy/
Writes: analysis/sacc/figures/F<n>_<slug>.{png,pdf}
        analysis/sacc/figures/figure_manifest.json

Every figure is script-generated from a committed CSV — no figure is hand-assembled, so
`git checkout && python 06_figures.py` regenerates the whole set (mission M3).

Style rules (tech-stack.md §"figures", roadmap F3.1): colourblind-safe palette, legible in
greyscale, no red/green pairing carrying meaning, chance level drawn on every PR-style panel,
CI bars on every point estimate, and every axis labelled with units.
"""
from __future__ import annotations

import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.lines import Line2D

ANALYSIS = Path(__file__).resolve().parents[1]
OUT = ANALYSIS / "out"
FIG = ANALYSIS / "figures"
PIPE = ANALYSIS.parents[1] / "pipeline/biolog_data_V9_saccromyces_09242025 copy"

# Okabe-Ito: colourblind-safe, distinct in greyscale by luminance ordering.
C = {
    "grey": "#999999", "orange": "#E69F00", "skyblue": "#56B4E9",
    "green": "#009E73", "yellow": "#F0E442", "blue": "#0072B2",
    "vermillion": "#D55E00", "purple": "#CC79A7", "black": "#000000",
}
MODEL_COLOR = {
    "plate_prior": C["vermillion"], "heteroatom_lr": C["grey"],
    "tanimoto_1nn": C["orange"], "ecfp_logreg": C["skyblue"],
    "ecfp_gbm": C["blue"], "rdkit2d_gbm": C["green"], "dmpnn": C["purple"],
}
MODEL_LABEL = {
    "plate_prior": "plate prior (no structure)", "heteroatom_lr": "heteroatom counts",
    "tanimoto_1nn": "Tanimoto 1-NN", "ecfp_logreg": "ECFP4 + logistic",
    "ecfp_gbm": "ECFP4 + GBM", "rdkit2d_gbm": "RDKit-2D + GBM (feature-matched)",
    "dmpnn": "D-MPNN (chemprop)",
}
MODEL_ORDER = list(MODEL_LABEL)
PUBLISHED = {"auroc": 0.7529761904761905, "auprc": 0.6046345082507237, "n": 73}

plt.rcParams.update({
    "figure.dpi": 140, "savefig.dpi": 300, "savefig.bbox": "tight",
    "font.size": 9, "axes.titlesize": 10, "axes.labelsize": 9,
    "axes.spines.top": False, "axes.spines.right": False,
    "axes.grid": True, "grid.alpha": 0.25, "grid.linewidth": 0.5,
    "legend.frameon": False, "legend.fontsize": 8,
})

MANIFEST: dict[str, dict] = {}


def save(fig, slug: str, caption: str) -> None:
    FIG.mkdir(parents=True, exist_ok=True)
    for ext in ("png", "pdf"):
        fig.savefig(FIG / f"{slug}.{ext}")
    plt.close(fig)
    MANIFEST[slug] = {"caption": caption}
    print(f"  {slug}.png / .pdf")


def load(name: str) -> pd.DataFrame | None:
    p = OUT / name
    return pd.read_csv(p) if p.exists() else None


def all_metrics() -> pd.DataFrame:
    """Pooled baseline metrics plus the D-MPNN, in one frame."""
    base = load("metrics_pooled.csv")
    rows = [base] if base is not None else []
    oof = load("oof_dmpnn.csv")
    if oof is not None:
        from sklearn.metrics import average_precision_score, roc_auc_score
        rng = np.random.default_rng(20260908)
        recs = []
        for (ds, sp), g in oof.groupby(["dataset", "split"]):
            if g.activity.nunique() < 2:
                continue
            y, p = g.activity.values, g.pred.values
            bs = []
            for _ in range(2000):
                i = rng.integers(0, len(y), len(y))
                if len(np.unique(y[i])) < 2:
                    continue
                bs.append((roc_auc_score(y[i], p[i]), average_precision_score(y[i], p[i])))
            bs = np.array(bs)
            recs.append(dict(
                dataset=ds, split=sp, model="dmpnn", n=len(g),
                prevalence=round(float(y.mean()), 4),
                auroc=roc_auc_score(y, p),
                auroc_lo=np.percentile(bs[:, 0], 2.5), auroc_hi=np.percentile(bs[:, 0], 97.5),
                auprc=average_precision_score(y, p),
                auprc_lo=np.percentile(bs[:, 1], 2.5), auprc_hi=np.percentile(bs[:, 1], 97.5)))
        rows.append(pd.DataFrame(recs))
    return pd.concat([r for r in rows if r is not None], ignore_index=True)


# ------------------------------------------------------------------ F1  the confound
def fig1_prevalence_by_plate(labels: pd.DataFrame) -> None:
    g = (labels.groupby(["plate", "category"]).activity
         .agg(n="size", pos="sum", prev="mean").reset_index())
    fig, (ax, ax2) = plt.subplots(1, 2, figsize=(8.4, 3.2),
                                  gridspec_kw={"width_ratios": [1.15, 1]})
    short = {"Carbon": "carbon", "Nitrogen": "nitrogen", "Phosphorus_Sulfur": "P / S"}
    lbl = [f"{r.plate}\n{short[r.category]}" for r in g.itertuples()]
    cols = [C["blue"] if r.category == "Carbon" else
            C["orange"] if r.category == "Nitrogen" else C["vermillion"]
            for r in g.itertuples()]
    bars = ax.bar(lbl, g.prev, color=cols, edgecolor="black", linewidth=0.6)
    pooled = labels.activity.mean()
    ax.axhline(pooled, ls="--", lw=1.2, color=C["black"])
    ax.text(0.02, pooled + 0.018, f"pooled = {pooled:.3f}", fontsize=8,
            transform=ax.get_yaxis_transform(), clip_on=False)
    for b, r in zip(bars, g.itertuples()):
        ax.text(b.get_x() + b.get_width() / 2, r.prev + 0.015,
                f"{r.prev:.3f}\n({r.pos}/{r.n})", ha="center", fontsize=7.5)
    ax.set_ylabel("fraction of wells scored positive")
    ax.set_ylim(0, 0.85)
    ax.set_title("A · Prevalence differs 5-fold across the merged plates")

    # the amino-acid illustration of why labels contradict
    ax2.axis("off")
    conf = load("audit_label_conflicts.csv")
    txt = ("The four plates were merged into one `Activity` column.\n"
           "Because a compound's label depends on which nutrient\n"
           "it was tested as, the same structure carries both labels:\n")
    if conf is not None and len(conf):
        ex = conf[conf.categories.astype(str).str.contains(";")].head(6)
        for r in ex.itertuples():
            names = str(r.names).split(" | ")[0][:34]
            txt += f"\n   • {names:<34s}  {str(r.categories).replace('_',' ')}"
    txt += (f"\n\n{len(conf) if conf is not None else '?'} structures carry contradictory "
            "labels;\n84% of them span more than one nutrient category.")
    ax2.text(0, 1, txt, va="top", family="monospace", fontsize=7.4)
    ax2.set_title("B · Why the merge makes the target ill-defined", loc="left")
    save(fig, "F1_plate_confound",
         "Prevalence of a positive call by Biolog plate for S. cerevisiae S288c. The published "
         "model was trained on all four plates pooled into a single binary target, so plate "
         "identity — which is readable from structure — carries most of the label signal.")


# ------------------------------------------------------------- F2  attrition
def fig2_attrition(att: pd.DataFrame) -> None:
    fig, ax = plt.subplots(figsize=(7.2, 3.6))
    y = np.arange(len(att))[::-1]
    ax.barh(y, att.n, color=C["skyblue"], edgecolor="black", linewidth=0.6)
    for yi, r in zip(y, att.itertuples()):
        ax.text(r.n + 4, yi, str(r.n), va="center", fontsize=8)
    ax.set_yticks(y)
    ax.set_yticklabels([s.replace(" (", "\n(") for s in att.step], fontsize=7.6)
    ax.set_xlabel("count")
    ax.set_xlim(0, att.n.max() * 1.14)
    ax.set_title("Attrition: 384 wells → 23 usable positive carbon structures")
    save(fig, "F2_attrition",
         "Reduction from the 384 wells published in Supplementary Data 1 to the compounds that "
         "can actually train a carbon-source model. The binding constraint is positives, not "
         "compounds.")


# --------------------------------------------------------------- F3  leakage
def fig3_leakage(leak: pd.DataFrame) -> None:
    fig, (ax, ax2) = plt.subplots(1, 2, figsize=(8.4, 3.2))
    sub = leak[leak.dataset == "carbon_only"]
    order = ["random", "scaffold", "class"]
    x = np.arange(len(order))
    w = 0.38
    fi = [sub[sub.split == s].frac_identical.mean() for s in order]
    f7 = [sub[sub.split == s].frac_ge_0_7.mean() for s in order]
    ax.bar(x - w / 2, fi, w, label="identical (T = 1.00)", color=C["vermillion"],
           edgecolor="black", linewidth=0.6)
    ax.bar(x + w / 2, f7, w, label="near-analogue (T ≥ 0.7)", color=C["orange"],
           edgecolor="black", linewidth=0.6)
    # the published partition, measured directly
    ax.axhline(27 / 73, ls="--", lw=1.3, color=C["black"])
    ax.text(2.42, 27 / 73 + 0.012, "published 80/20 split:\n37% identical",
            ha="right", fontsize=7.6)
    ax.set_xticks(x)
    ax.set_xticklabels(order)
    ax.set_ylabel("fraction of held-out compounds")
    ax.set_ylim(0, 0.45)
    ax.legend(loc="upper right")
    ax.set_title("A · Train/test leakage by split type (carbon_only)")

    for s, col in zip(order, [C["grey"], C["blue"], C["green"]]):
        v = sub[sub.split == s].median_max_tanimoto
        ax2.scatter([s] * len(v), v, s=26, color=col, edgecolor="black", linewidth=0.5, zorder=3)
        ax2.hlines(v.mean(), *(np.array([-0.24, 0.24]) + order.index(s)),
                   color=col, lw=2)
    ax2.set_ylabel("median max Tanimoto to training set")
    ax2.set_ylim(0, 0.7)
    ax2.set_title("B · Per-fold similarity to training (5 folds each)")
    save(fig, "F3_leakage",
         "Structural leakage from training into the held-out set. The published single 80/20 "
         "partition placed a structurally identical compound in training for 37% of its test "
         "set; the scaffold and class splits remove identical-structure leakage entirely.")


# ------------------------------------------------ F4  the headline: confound vs models
def fig4_confound_vs_models(met: pd.DataFrame) -> None:
    ds = "merged_as_published"
    fig, axes = plt.subplots(1, 2, figsize=(9.2, 3.6), sharey=True)
    for ax, metric, lo, hi in [(axes[0], "auroc", "auroc_lo", "auroc_hi"),
                               (axes[1], "auprc", "auprc_lo", "auprc_hi")]:
        sub = met[met.dataset == ds]
        models = [m for m in MODEL_ORDER if m in set(sub.model)]
        y = np.arange(len(models))[::-1]
        for off, (sp, mk) in zip([0.26, 0, -0.26],
                                 [("random", "o"), ("scaffold", "s"), ("class", "^")]):
            s = sub[sub.split == sp].set_index("model")
            for yi, m in zip(y, models):
                if m not in s.index:
                    continue
                r = s.loc[m]
                ax.errorbar(r[metric], yi + off,
                            xerr=[[r[metric] - r[lo]], [r[hi] - r[metric]]],
                            fmt=mk, ms=4.6, color=MODEL_COLOR[m], ecolor=MODEL_COLOR[m],
                            elinewidth=1.1, capsize=2, zorder=3)
        chance = 0.5 if metric == "auroc" else sub.prevalence.iloc[0]
        ax.axvline(chance, ls=":", color=C["black"], lw=1.2)
        ax.text(chance, 0.012, f" chance = {chance:.2f}", fontsize=7.5, va="bottom",
                transform=ax.get_xaxis_transform())
        ax.axvline(PUBLISHED[metric], ls="--", color=C["vermillion"], lw=1.3)
        ax.text(PUBLISHED[metric], 0.60, f" published {PUBLISHED[metric]:.3f}",
                fontsize=7.4, color=C["vermillion"], rotation=90, va="center",
                transform=ax.get_xaxis_transform())
        ax.set_yticks(y)
        ax.set_yticklabels([MODEL_LABEL[m] for m in models], fontsize=8)
        ax.set_xlabel(metric.upper())
        ax.set_xlim(0.25, 1.0)
    axes[0].set_title("A · AUROC", loc="left")
    axes[1].set_title("B · AUPRC", loc="left")
    handles = [Line2D([], [], marker=mk, ls="", color=C["black"], ms=5, label=sp)
               for sp, mk in [("random", "o"), ("scaffold", "s"), ("class", "^")]]
    axes[1].legend(handles=handles, title="split", loc="lower right", title_fontsize=8)
    fig.suptitle("merged_as_published — a model that sees no molecule matches the published result",
                 fontsize=10, y=1.03)
    save(fig, "F4_confound_vs_models",
         "Pooled out-of-fold performance on the four-plate merged target, with bootstrap 95% "
         "CIs. The plate-prior comparator uses no molecular information at all, yet its CI "
         "contains the published AUROC of 0.753 — so the published number does not evidence "
         "structure-based prediction of carbon utilization.")


# ------------------------------------------------------- F5  carbon-only, the real task
def fig5_carbon_only(met: pd.DataFrame) -> None:
    fig, axes = plt.subplots(1, 2, figsize=(9.2, 3.6), sharey=True)
    sub = met[met.dataset == "carbon_only"]
    models = [m for m in MODEL_ORDER if m in set(sub.model)]
    for ax, metric, lo, hi in [(axes[0], "auroc", "auroc_lo", "auroc_hi"),
                               (axes[1], "auprc", "auprc_lo", "auprc_hi")]:
        y = np.arange(len(models))[::-1]
        for off, (sp, mk) in zip([0.26, 0, -0.26],
                                 [("random", "o"), ("scaffold", "s"), ("class", "^")]):
            s = sub[sub.split == sp].set_index("model")
            for yi, m in zip(y, models):
                if m not in s.index:
                    continue
                r = s.loc[m]
                ax.errorbar(r[metric], yi + off,
                            xerr=[[r[metric] - r[lo]], [r[hi] - r[metric]]],
                            fmt=mk, ms=4.6, color=MODEL_COLOR[m], ecolor=MODEL_COLOR[m],
                            elinewidth=1.1, capsize=2, zorder=3)
        chance = 0.5 if metric == "auroc" else sub.prevalence.iloc[0]
        ax.axvline(chance, ls=":", color=C["black"], lw=1.2)
        ax.text(chance, 0.012, f" chance = {chance:.2f}", fontsize=7.5, va="bottom",
                transform=ax.get_xaxis_transform())
        ax.set_yticks(y)
        ax.set_yticklabels([MODEL_LABEL[m] for m in models], fontsize=8)
        ax.set_xlabel(metric.upper())
    axes[0].set_xlim(0.2, 1.02)
    axes[1].set_xlim(0, 0.78)
    axes[0].set_title("A · AUROC", loc="left")
    axes[1].set_title("B · AUPRC", loc="left")
    handles = [Line2D([], [], marker=mk, ls="", color=C["black"], ms=5, label=sp)
               for sp, mk in [("random", "o"), ("scaffold", "s"), ("class", "^")]]
    axes[1].legend(handles=handles, title="split", loc="upper right", title_fontsize=8)
    n = int(sub.n.iloc[0])
    npos = int(round(sub.prevalence.iloc[0] * n))
    fig.suptitle(f"carbon_only (PM1 + PM2A) — n = {n}, {npos} positives: a weak signal that "
                 "survives scaffold AND chemical-class holdout",
                 fontsize=9.6, y=1.03)
    save(fig, "F5_carbon_only",
         "The mission-scope task: carbon-source utilization only, deduplicated, contradictory "
         "labels removed. A modest signal survives every split type, including "
         "chemical-class holdout: the best models reach AUROC ~0.70-0.75 with CI lower bounds "
         "above 0.5. AUPRC is 2-3x the 0.128 chance level, and the Tanimoto 1-NN baseline "
         "overlaps every learned model, so at n=156 no model can be ranked above similarity.")


# ------------------------------------------------------------ F6  ROC / PR curves
def fig6_curves() -> None:
    from sklearn.metrics import precision_recall_curve, roc_curve
    oof = load("oof_baselines.csv")
    if oof is None:
        return
    dm = load("oof_dmpnn.csv")
    if dm is not None:
        oof = pd.concat([oof, dm[["dataset", "split", "model", "smiles", "activity", "pred"]]],
                        ignore_index=True)
    fig, axes = plt.subplots(2, 2, figsize=(8.6, 7.0))
    for row, ds in enumerate(["merged_as_published", "carbon_only"]):
        sub = oof[(oof.dataset == ds) & (oof.split == "scaffold")]
        if sub.empty:
            continue
        for m, g in sub.groupby("model"):
            if g.activity.nunique() < 2 or m not in MODEL_COLOR:
                continue
            fpr, tpr, _ = roc_curve(g.activity, g.pred)
            axes[row, 0].plot(fpr, tpr, color=MODEL_COLOR[m], lw=1.5,
                              label=MODEL_LABEL[m])
            pr, rc, _ = precision_recall_curve(g.activity, g.pred)
            axes[row, 1].plot(rc, pr, color=MODEL_COLOR[m], lw=1.5)
        prev = sub.activity.mean()
        axes[row, 0].plot([0, 1], [0, 1], ls=":", color=C["black"], lw=1)
        axes[row, 1].axhline(prev, ls=":", color=C["black"], lw=1)
        axes[row, 1].text(0.02, prev + 0.02, f"chance = {prev:.3f}", fontsize=7.5)
        axes[row, 0].set(xlabel="false positive rate", ylabel="true positive rate")
        axes[row, 1].set(xlabel="recall", ylabel="precision")
        axes[row, 0].set_title(f"{ds} · scaffold split · ROC", fontsize=9)
        axes[row, 1].set_title(f"{ds} · scaffold split · PR", fontsize=9)
    axes[0, 0].legend(loc="lower right", fontsize=7)
    save(fig, "F6_roc_pr_curves",
         "Pooled out-of-fold ROC and precision-recall curves under the scaffold-held-out split. "
         "The PR panels carry the prevalence line, which is the only honest reference for AUPRC "
         "under imbalance.")


# -------------------------------------------------------- F7  calibration
def fig7_calibration() -> None:
    oof = load("oof_baselines.csv")
    dm = load("oof_dmpnn.csv")
    if oof is None:
        return
    if dm is not None:
        oof = pd.concat([oof, dm[["dataset", "split", "model", "smiles", "activity", "pred"]]],
                        ignore_index=True)
    fig, axes = plt.subplots(1, 2, figsize=(8.6, 3.5))
    for ax, ds in zip(axes, ["merged_as_published", "carbon_only"]):
        sub = oof[(oof.dataset == ds) & (oof.split == "scaffold")]
        ax.plot([0, 1], [0, 1], ls=":", color=C["black"], lw=1, label="perfect")
        for m in ["dmpnn", "rdkit2d_gbm", "ecfp_logreg"]:
            g = sub[sub.model == m]
            if g.empty:
                continue
            bins = np.linspace(0, 1, 7)
            idx = np.clip(np.digitize(g.pred, bins) - 1, 0, len(bins) - 2)
            xs, ys, ece, n_tot = [], [], 0.0, len(g)
            for b in range(len(bins) - 1):
                sel = idx == b
                if sel.sum() < 3:
                    continue
                conf, acc = g.pred[sel].mean(), g.activity[sel].mean()
                xs.append(conf); ys.append(acc)
                ece += sel.sum() / n_tot * abs(conf - acc)
            if xs:
                ax.plot(xs, ys, "o-", ms=4, lw=1.4, color=MODEL_COLOR[m],
                        label=f"{MODEL_LABEL[m]} (ECE {ece:.3f})")
        ax.set(xlabel="mean predicted probability", ylabel="observed fraction positive",
               xlim=(0, 1), ylim=(0, 1))
        ax.set_title(f"{ds} · scaffold split", fontsize=9)
        ax.legend(loc="upper left", fontsize=7)
    save(fig, "F7_calibration",
         "Reliability curves with expected calibration error, pooled out-of-fold under the "
         "scaffold split. A predicted 0.8 should be right 80% of the time; departures bound how "
         "a probability from this model may be used to rank compounds.")


# ------------------------------------------- F8  applicability domain
def fig8_applicability_domain() -> None:
    from sklearn.metrics import roc_auc_score
    oof = load("oof_baselines.csv")
    dm = load("oof_dmpnn.csv")
    if oof is None:
        return
    if dm is not None:
        oof = pd.concat([oof, dm[["dataset", "split", "model", "smiles", "activity", "pred"]]],
                        ignore_index=True)
    ds = pd.read_csv(OUT / "dataset_carbon_only.csv")
    from rdkit import Chem, DataStructs, RDLogger
    from rdkit.Chem import AllChem
    RDLogger.DisableLog("rdApp.*")
    fp = {s: AllChem.GetMorganFingerprintAsBitVect(Chem.MolFromSmiles(s), 2, 2048)
          for s in ds.smiles}
    folds = pd.read_csv(OUT / "splits_carbon_only_scaffold.csv")
    maxsim = {}
    for k in sorted(folds.fold.unique()):
        tr = [fp[s] for s in folds.smiles[folds.fold != k]]
        for s in folds.smiles[folds.fold == k]:
            maxsim[s] = max(DataStructs.BulkTanimotoSimilarity(fp[s], tr))

    fig, (ax, ax2) = plt.subplots(1, 2, figsize=(8.6, 3.4))
    v = np.array(list(maxsim.values()))
    ax.hist(v, bins=18, color=C["skyblue"], edgecolor="black", linewidth=0.6)
    ax.axvline(0.4, ls="--", color=C["vermillion"], lw=1.3)
    ax.text(0.41, ax.get_ylim()[1] * 0.9, "domain\nthreshold\nT = 0.4", fontsize=7.4,
            color=C["vermillion"])
    ax.set(xlabel="max Tanimoto to training set", ylabel="compounds",
           title="A · Applicability domain (carbon_only, scaffold)")

    sub = oof[(oof.dataset == "carbon_only") & (oof.split == "scaffold")].copy()
    sub["maxsim"] = sub.smiles.map(maxsim)
    rows = []
    for m, g in sub.groupby("model"):
        if m not in MODEL_COLOR:
            continue
        for name, sel in [("in domain\nT ≥ 0.4", g.maxsim >= 0.4),
                          ("out of domain\nT < 0.4", g.maxsim < 0.4)]:
            gg = g[sel]
            if gg.activity.nunique() < 2:
                continue
            rows.append(dict(model=m, domain=name, n=len(gg),
                             auroc=roc_auc_score(gg.activity, gg.pred)))
    if rows:
        r = pd.DataFrame(rows)
        doms = list(dict.fromkeys(r.domain))
        models = [m for m in MODEL_ORDER if m in set(r.model)]
        w = 0.8 / max(len(models), 1)
        for i, m in enumerate(models):
            g = r[r.model == m].set_index("domain").reindex(doms)
            ax2.bar(np.arange(len(doms)) + i * w - 0.4 + w / 2, g.auroc, w,
                    color=MODEL_COLOR[m], edgecolor="black", linewidth=0.5,
                    label=MODEL_LABEL[m])
        ax2.axhline(0.5, ls=":", color=C["black"], lw=1.2)
        ax2.set_xticks(range(len(doms)))
        ax2.set_xticklabels(doms, fontsize=8)
        ax2.set(ylabel="AUROC", ylim=(0, 1),
                title="B · Performance stratified by domain")
        ax2.legend(fontsize=6.4, ncol=2, loc="upper center")
    save(fig, "F8_applicability_domain",
         "Applicability domain for the carbon-only scaffold split. Panel A: how structurally "
         "close each held-out compound is to its training set. Panel B: AUROC inside and "
         "outside a Tanimoto 0.4 domain, which bounds where a prediction may be trusted.")


# ----------------------------------- F9  chemical space, coloured by plate
def fig9_chemical_space(labels: pd.DataFrame) -> None:
    from rdkit import Chem, RDLogger
    from rdkit.Chem import AllChem
    from sklearn.decomposition import PCA
    RDLogger.DisableLog("rdApp.*")
    d = labels.dropna(subset=["smiles"]).copy()
    X, keep = [], []
    for i, s in enumerate(d.smiles):
        m = Chem.MolFromSmiles(s)
        if m is None:
            continue
        X.append(np.array(AllChem.GetMorganFingerprintAsBitVect(m, 2, 2048)))
        keep.append(i)
    X = np.array(X)
    d = d.iloc[keep]
    p = PCA(n_components=2, random_state=0).fit(X)
    Z = p.transform(X)
    fig, (ax, ax2) = plt.subplots(1, 2, figsize=(8.8, 3.6))
    cmap = {"Carbon": C["blue"], "Nitrogen": C["orange"],
            "Phosphorus_Sulfur": C["vermillion"]}
    for cat, g in d.groupby("category"):
        sel = (d.category == cat).values
        ax.scatter(Z[sel, 0], Z[sel, 1], s=15, alpha=0.75, color=cmap[cat],
                   edgecolor="none", label=f"{cat.replace('_',' / ')} (n={sel.sum()})")
    ax.legend(fontsize=7.4)
    ax.set(xlabel=f"PC1 ({p.explained_variance_ratio_[0]*100:.0f}%)",
           ylabel=f"PC2 ({p.explained_variance_ratio_[1]*100:.0f}%)",
           title="A · ECFP4 space is separable by plate")
    car = d.category == "Carbon"
    ax2.scatter(Z[~car.values, 0], Z[~car.values, 1], s=12, color=C["grey"], alpha=0.3,
                edgecolor="none", label="non-carbon plates")
    for act, col, lab in [(0, C["skyblue"], "not used"), (1, C["green"], "used as C source")]:
        sel = (car & (d.activity == act)).values
        ax2.scatter(Z[sel, 0], Z[sel, 1], s=24, color=col, edgecolor="black",
                    linewidth=0.4, label=f"carbon: {lab} (n={sel.sum()})")
    ax2.legend(fontsize=7.2)
    ax2.set(xlabel="PC1", ylabel="PC2",
            title="B · Within carbon, the classes are entangled")
    save(fig, "F9_chemical_space",
         "PCA of ECFP4 fingerprints for all 363 resolved compounds. Panel A: the three nutrient "
         "categories occupy distinguishable regions, which is why a structure-only model can "
         "infer the source plate and inherit its prevalence. Panel B: within the carbon plates "
         "the used and unused compounds are not separated, which is the actual difficulty.")


# --------------------------------- F10  reproduction of the published result
def fig10_published_reproduction() -> None:
    from sklearn.metrics import (average_precision_score, precision_recall_curve,
                                 roc_auc_score, roc_curve)
    pr = PIPE / "test_20_results_rdkit.csv"
    tr = PIPE / "activity_20.csv"
    if not (pr.exists() and tr.exists()):
        return
    p = pd.read_csv(pr).Activity.values
    y = pd.read_csv(tr).Activity.values
    labels = pd.read_csv(OUT / "labels_sacc.csv")
    lut = (labels.dropna(subset=["smiles"]).groupby("smiles").category
           .agg(lambda s: s.mode()[0]))
    smi = pd.read_csv(pr).SMILES
    cat = smi.map(lut)

    fig, axes = plt.subplots(1, 3, figsize=(11.0, 3.3))
    fpr, tpr, _ = roc_curve(y, p)
    axes[0].plot(fpr, tpr, color=C["purple"], lw=1.8,
                 label=f"as published, AUROC {roc_auc_score(y,p):.3f}")
    axes[0].plot([0, 1], [0, 1], ls=":", color=C["black"], lw=1)
    axes[0].legend(fontsize=7.6)
    axes[0].set(xlabel="false positive rate", ylabel="true positive rate",
                title="A · Published test set (n=73)")

    rng = np.random.default_rng(0)
    bs = []
    for _ in range(2000):
        i = rng.integers(0, len(y), len(y))
        if len(np.unique(y[i])) < 2:
            continue
        bs.append(roc_auc_score(y[i], p[i]))
    axes[1].hist(bs, bins=32, color=C["skyblue"], edgecolor="black", linewidth=0.5)
    for q, ls in [(2.5, "--"), (97.5, "--")]:
        axes[1].axvline(np.percentile(bs, q), ls=ls, color=C["vermillion"], lw=1.3)
    axes[1].axvline(0.5, ls=":", color=C["black"], lw=1.2)
    axes[1].set(xlabel="AUROC (bootstrap)", ylabel="resamples",
                title=f"B · 95% CI [{np.percentile(bs,2.5):.3f}, {np.percentile(bs,97.5):.3f}]")

    rows = []
    for c, g in pd.DataFrame({"y": y, "p": p, "cat": cat}).groupby("cat"):
        if g.y.nunique() < 2:
            continue
        rows.append((c, len(g), roc_auc_score(g.y, g.p), g.p.mean(), g.y.mean()))
    r = pd.DataFrame(rows, columns=["cat", "n", "auroc", "mean_pred", "mean_true"])
    x = np.arange(len(r))
    axes[2].bar(x - 0.2, r.mean_pred, 0.4, label="mean predicted probability",
                color=C["purple"], edgecolor="black", linewidth=0.6)
    axes[2].bar(x + 0.2, r.mean_true, 0.4, label="observed prevalence",
                color=C["grey"], edgecolor="black", linewidth=0.6)
    axes[2].set_xticks(x)
    axes[2].set_xticklabels([f"{c.replace('_',' / ')}\n(n={n})"
                             for c, n in zip(r.cat, r.n)], fontsize=7.4)
    axes[2].legend(fontsize=7)
    axes[2].set(ylabel="probability",
                title="C · The model tracks the plate prior")
    save(fig, "F10_published_reproduction",
         "The published S. cerevisiae result re-examined on its own predictions. Panel B adds "
         "the bootstrap CI that was not reported. Panel C shows the model's mean predicted "
         "probability per source plate tracking that plate's observed prevalence, which is the "
         "signature of the plate confound.")


def main() -> int:
    FIG.mkdir(parents=True, exist_ok=True)
    labels = pd.read_csv(OUT / "labels_sacc.csv")
    print("writing figures:")
    fig1_prevalence_by_plate(labels)
    fig2_attrition(pd.read_csv(OUT / "attrition_sacc.csv"))
    fig3_leakage(pd.read_csv(OUT / "leakage_report.csv"))
    met = all_metrics()
    met.to_csv(OUT / "metrics_all_models.csv", index=False)
    fig4_confound_vs_models(met)
    fig5_carbon_only(met)
    fig6_curves()
    fig7_calibration()
    fig8_applicability_domain()
    fig9_chemical_space(labels)
    fig10_published_reproduction()
    (FIG / "figure_manifest.json").write_text(json.dumps(MANIFEST, indent=2))
    print(f"\n{len(MANIFEST)} figures -> {FIG}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
