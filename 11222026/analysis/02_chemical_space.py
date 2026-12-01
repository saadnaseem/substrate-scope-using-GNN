"""Chemical-space maps of the 226 P. putida compounds, coloured by chemical class and growth.

Step 1 (user request 2026-11-29): t-SNE of structure space. Each compound is an ECFP4
count fingerprint (radius 2, 2048, stereo-blind -- same definition as the GNN manuscript's
annotations); distance is MinMax (generalised Tanimoto). Points are coloured by chemical class
and by growth (1 = grows, 0 = does not).

Step 2: the same question on the 18 MORFEUS v2 descriptors (z-scored), embedded three ways --
PCA, ICA and t-SNE -- and scored on numbers rather than by eye:
  * trustworthiness / neighbourhood preservation (k = 10): does the 2-D map keep the
    neighbours the compound has in the full space?
  * growth kNN AUROC (k = 10, leave-one-out): if you look at a compound's 10 nearest
    neighbours on the map, does the fraction that grow rank growers above non-growers?
    Compared with the same score in the full space (what a 2-D map can at most keep) and with
    a label-permutation null.
  * class kNN accuracy (k = 10): do chemical classes form clusters?
  * evidence-source kNN AUROC: how well the map separates Fitness-Browser compounds (all
    growers) from the rest -- a check on the source confound, not a model feature (ADR-002).
No embedding is used as a model input. t-SNE is transductive and its axes and inter-cluster
distances have no meaning, so it is scored over a perplexity sweep and five seeds.

ICA note: FastICA with 2 components on whitened data is a rotation of the PC1-PC2 plane
(rescaled to unit variance), so "ICA-2" shows the same information as PCA. "ICA-k" therefore
fits k components (k = PCs reaching 90 % variance) and shows the two with the largest
|excess kurtosis| -- an unsupervised choice that does not look at the labels.

Inputs: input/analysis_table.csv (T-003), input/upstream/annotations_putida.csv (chem_class,
pinned copy of the GNN manuscript's SMARTS classes, analysis/putida/scripts/03_splits.py).
Run from 11222026/:
    ~/miniconda3/envs/substrate-gnn/bin/python analysis/02_chemical_space.py
"""
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.lines import Line2D
from rdkit import Chem, RDLogger
from rdkit.Chem import rdFingerprintGenerator
from scipy.stats import kurtosis
from sklearn.decomposition import PCA, FastICA
from sklearn.manifold import TSNE, trustworthiness
from sklearn.metrics import roc_auc_score, pairwise_distances

RDLogger.DisableLog("rdApp.*")
ROOT = Path(__file__).resolve().parents[1]
TABLE = ROOT / "input/analysis_table.csv"
ANN = ROOT / "input/upstream/annotations_putida.csv"
OUT = ROOT / "output/02_chemical_space"
OUT.mkdir(parents=True, exist_ok=True)

DESCRIPTORS = [
    "sasa_area", "sasa_volume", "disp_area", "disp_volume",
    "disp_p_int", "disp_p_max", "disp_p_min", "buried_volume_frac",
    "xtb_homo_ev", "xtb_lumo_ev", "xtb_gap_ev", "xtb_ip_ev", "xtb_ea_ev",
    "xtb_electrophilicity", "xtb_nucleophilicity",
    "xtb_electrofugality", "xtb_nucleofugality", "xtb_dipole_debye",
]
K = 10
SEEDS = [0, 1, 2, 3, 4]
PERPLEXITIES = [5, 15, 30, 50]
MAIN_PERPLEXITY = 30
N_PERM = 1000
N_BOOT = 2000
RNG = np.random.default_rng(20261129)

# Colour: growth uses categorical slots 1-2; classes use slots 1-8 in fixed order by size,
# phosphate (n=4) and sulfur_species (n=2) fold into a grey "other" (small multiples show them).
GROW_COL = {1: "#2a78d6", 0: "#eb6834"}
GROW_LBL = {1: "grows (1)", 0: "no growth (0)"}
CLASS_ORDER = ["carboxylic_acid", "amine_amide", "polyol", "sugar", "amino_acid",
               "aromatic", "alcohol_carbonyl", "nucleoside"]
CLASS_COL = dict(zip(CLASS_ORDER, ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4",
                                   "#008300", "#6250d6", "#e34948"]))
OTHER_COL = "#9a9890"
SRC_COL = {"fitness_browser": "#2a78d6", "biolog": "#eb6834", "both": "#1baf7a"}
INK, INK2, GRID = "#0b0b0b", "#52514e", "#e1e0d9"

plt.rcParams.update({
    "font.size": 8, "axes.edgecolor": INK2, "axes.labelcolor": INK, "xtick.color": INK2,
    "ytick.color": INK2, "axes.spines.top": False, "axes.spines.right": False,
    "axes.titlesize": 9, "axes.titleweight": "bold", "legend.frameon": False,
    "savefig.dpi": 300, "figure.facecolor": "white",
})


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


# ---------- data ----------
df = pd.read_csv(TABLE)
ann = pd.read_csv(ANN)
ann = ann[ann.variant == "combined"][["inchikey", "chem_class", "activity"]]
df = df.merge(ann, on="inchikey", how="left", suffixes=("", "_ann"))
assert len(df) == 226 and df.chem_class.notna().all()
assert (df.activity == df.activity_ann).all(), "label mismatch with annotation file"
df = df.drop(columns="activity_ann")
y = df.activity.to_numpy()
cls = df.chem_class.to_numpy()
src_fb = (df.evidence_group == "fitness_browser").astype(int).to_numpy()
cls_plot = np.where(np.isin(cls, CLASS_ORDER), cls, "other")


# ---------- metric helpers ----------
def knn_idx(D, k=K):
    D = D.copy()
    np.fill_diagonal(D, np.inf)
    # stable sort so tied distances (identical fingerprints) resolve the same way every run
    return np.argsort(D, axis=1, kind="stable")[:, :k]


def knn_auroc(nn, labels):
    return roc_auc_score(labels, labels[nn].mean(axis=1))


def knn_class_acc(nn, labels):
    hits = 0
    for i, row in enumerate(nn):
        vals, counts = np.unique(labels[row], return_counts=True)
        hits += vals[np.argmax(counts)] == labels[i]
    return hits / len(labels)


def neigh_pres(nn_hi, nn_lo):
    return np.mean([len(set(a) & set(b)) / K for a, b in zip(nn_hi, nn_lo)])


def perm_null(nn, labels, n=N_PERM):
    return np.array([knn_auroc(nn, RNG.permutation(labels)) for _ in range(n)])


def score(name, space, emb, D_hi, nn_hi, extra=None):
    D_lo = pairwise_distances(emb)
    nn_lo = knn_idx(D_lo)
    row = dict(
        space=space, method=name,
        trustworthiness_k10=trustworthiness(D_hi, emb, n_neighbors=K, metric="precomputed"),
        neighbourhood_preservation_k10=neigh_pres(nn_hi, nn_lo),
        growth_knn_auroc=knn_auroc(nn_lo, y),
        class_knn_acc=knn_class_acc(nn_lo, cls),
        source_fb_knn_auroc=knn_auroc(nn_lo, src_fb),
    )
    row.update(extra or {})
    return row, nn_lo


# ---------- step 1: structure space (ECFP4 counts, MinMax distance) ----------
gen = rdFingerprintGenerator.GetMorganGenerator(radius=2, fpSize=2048, includeChirality=False)
FP = np.array([gen.GetCountFingerprintAsNumPy(Chem.MolFromSmiles(s)) for s in df.smiles_canonical],
              dtype=float)
mins = np.minimum(FP[:, None, :], FP[None, :, :]).sum(-1)
maxs = np.maximum(FP[:, None, :], FP[None, :, :]).sum(-1)
D_fp = 1.0 - mins / maxs
np.fill_diagonal(D_fp, 0.0)
nn_fp = knn_idx(D_fp)
n_identical_pairs = int(((D_fp == 0).sum() - len(D_fp)) / 2)

rows, coords = [], {}
ref = dict(space="ECFP4", method="full space (reference)", trustworthiness_k10=1.0,
           neighbourhood_preservation_k10=1.0, growth_knn_auroc=knn_auroc(nn_fp, y),
           class_knn_acc=knn_class_acc(nn_fp, cls), source_fb_knn_auroc=knn_auroc(nn_fp, src_fb))
rows.append(ref)
null_fp = perm_null(nn_fp, y)
for p in PERPLEXITIES:
    for s in SEEDS:
        emb = TSNE(n_components=2, perplexity=p, metric="precomputed", init="random",
                   learning_rate="auto", max_iter=2000, random_state=s).fit_transform(D_fp)
        r, _ = score("t-SNE", "ECFP4", emb, D_fp, nn_fp, dict(perplexity=p, seed=s))
        rows.append(r)
        if p == MAIN_PERPLEXITY and s == 0:
            coords["fp_tsne"] = emb

# ---------- step 2: MORFEUS v2 descriptor space ----------
X = df[DESCRIPTORS].to_numpy(float)
Z = (X - X.mean(0)) / X.std(0, ddof=0)
D_z = pairwise_distances(Z)
nn_z = knn_idx(D_z)
rows.append(dict(space="MORFEUS", method="full space (reference)", trustworthiness_k10=1.0,
                 neighbourhood_preservation_k10=1.0, growth_knn_auroc=knn_auroc(nn_z, y),
                 class_knn_acc=knn_class_acc(nn_z, cls), source_fb_knn_auroc=knn_auroc(nn_z, src_fb)))
null_z = perm_null(nn_z, y)

pca = PCA().fit(Z)
P = pca.transform(Z)
evr = pca.explained_variance_ratio_
k90 = int(np.searchsorted(np.cumsum(evr), 0.90) + 1)
coords["pca"] = P[:, :2]
r, nn_pca = score("PCA", "MORFEUS", P[:, :2], D_z, nn_z)
rows.append(r)

ica2 = FastICA(n_components=2, whiten="unit-variance", random_state=0, max_iter=5000)
S2 = ica2.fit_transform(Z)
coords["ica2"] = S2
rows.append(score("ICA-2", "MORFEUS", S2, D_z, nn_z)[0])

icak = FastICA(n_components=k90, whiten="unit-variance", random_state=0, max_iter=5000)
Sk = icak.fit_transform(Z)
kurt = kurtosis(Sk, axis=0)
top2 = np.argsort(-np.abs(kurt))[:2]
coords["icak"] = Sk[:, top2]
rows.append(score(f"ICA-{k90} (top-2 by kurtosis)", "MORFEUS", Sk[:, top2], D_z, nn_z,
                  dict(ica_kurtosis=";".join(f"{kurt[i]:.2f}" for i in top2)))[0])

for p in PERPLEXITIES:
    for s in SEEDS:
        emb = TSNE(n_components=2, perplexity=p, init="pca", learning_rate="auto",
                   max_iter=2000, random_state=s).fit_transform(Z)
        rows.append(score("t-SNE", "MORFEUS", emb, D_z, nn_z, dict(perplexity=p, seed=s))[0])
        if p == MAIN_PERPLEXITY and s == 0:
            coords["mf_tsne"] = emb

metrics = pd.DataFrame(rows)
metrics.to_csv(OUT / "embedding_metrics_all.csv", index=False, float_format="%.4f")

# summary: one line per method (t-SNE rows -> main perplexity mean +/- sd over seeds,
# plus the min/max of the per-perplexity means)
MCOLS = ["trustworthiness_k10", "neighbourhood_preservation_k10", "growth_knn_auroc",
         "class_knn_acc", "source_fb_knn_auroc"]
summ = []
for (space, method), g in metrics.groupby(["space", "method"], sort=False):
    if method == "t-SNE":
        main = g[g.perplexity == MAIN_PERPLEXITY]
        per_p = g.groupby("perplexity")[MCOLS].mean()
        rec = dict(space=space, method=f"t-SNE (perplexity {MAIN_PERPLEXITY}, 5 seeds)")
        for c in MCOLS:
            rec[c] = main[c].mean()
            rec[c + "_sd"] = main[c].std(ddof=1)
            rec[c + "_range_over_perplexity"] = f"{per_p[c].min():.3f}-{per_p[c].max():.3f}"
    else:
        rec = g.iloc[0][["space", "method"] + MCOLS].to_dict()
    summ.append(rec)
summary = pd.DataFrame(summ)
null_tbl = {"ECFP4": null_fp, "MORFEUS": null_z}
summary["growth_auroc_perm_null_95pct"] = summary.space.map(lambda s: np.quantile(null_tbl[s], 0.95))
summary.to_csv(OUT / "embedding_metrics_summary.csv", index=False, float_format="%.4f")

# null for each 2-D map at the growth score (same neighbours, shuffled labels)
null_2d = {}
for key, emb in coords.items():
    nn = knn_idx(pairwise_distances(emb))
    obs = knn_auroc(nn, y)
    nl = perm_null(nn, y)
    null_2d[key] = dict(observed=round(obs, 4), null_mean=round(nl.mean(), 4),
                        null_95pct=round(np.quantile(nl, 0.95), 4),
                        p_perm=round((1 + (nl >= obs).sum()) / (1 + N_PERM), 4))

# ---------- which descriptors carry growth signal ----------
def boot_auc(v, lab):
    idx = RNG.integers(0, len(v), (N_BOOT, len(v)))
    out = []
    for b in idx:
        if lab[b].min() != lab[b].max():
            out.append(roc_auc_score(lab[b], v[b]))
    return np.quantile(out, [0.025, 0.975])

desc_rows = []
for j, d in enumerate(DESCRIPTORS):
    auc = roc_auc_score(y, X[:, j])
    lo, hi = boot_auc(X[:, j], y)
    desc_rows.append(dict(descriptor=d, auroc_growth=auc, ci_lo=lo, ci_hi=hi,
                          loading_pc1=pca.components_[0, j], loading_pc2=pca.components_[1, j],
                          loading_pc3=pca.components_[2, j]))
for j in range(min(5, P.shape[1])):
    auc = roc_auc_score(y, P[:, j])
    lo, hi = boot_auc(P[:, j], y)
    desc_rows.append(dict(descriptor=f"PC{j+1} ({evr[j]*100:.1f}% var)", auroc_growth=auc,
                          ci_lo=lo, ci_hi=hi))
for n, i in enumerate(top2):
    auc = roc_auc_score(y, Sk[:, i])
    lo, hi = boot_auc(Sk[:, i], y)
    desc_rows.append(dict(descriptor=f"IC{n+1} of ICA-{k90} (kurtosis {kurt[i]:.1f})",
                          auroc_growth=auc, ci_lo=lo, ci_hi=hi))
desc = pd.DataFrame(desc_rows)
# Check: is the size signal only "sugars and polyols are big and rarely grow"? Same AUROC with
# those two classes removed (descriptive check, not a separate analysis set).
keep = ~np.isin(cls, ["sugar", "polyol"])
desc["auroc_growth_without_sugar_polyol"] = [
    roc_auc_score(y[keep], X[keep, DESCRIPTORS.index(d)]) if d in DESCRIPTORS else np.nan
    for d in desc.descriptor]
desc["n_without_sugar_polyol"] = int(keep.sum())
desc.to_csv(OUT / "descriptor_growth_auroc.csv", index=False, float_format="%.4f")

# coordinates for every map shown
cdf = df[["inchikey", "compound_name", "chem_class", "activity", "evidence_group"]].copy()
for key, emb in coords.items():
    cdf[f"{key}_1"], cdf[f"{key}_2"] = emb[:, 0], emb[:, 1]
cdf.to_csv(OUT / "embedding_coordinates.csv", index=False, float_format="%.5f")


# ---------- figures ----------
def style_ax(ax, title, xl="", yl="", ticks=False):
    ax.set_title(title, loc="left", color=INK)
    ax.set_xlabel(xl, color=INK2)
    ax.set_ylabel(yl, color=INK2)
    if not ticks:
        ax.set_xticks([]); ax.set_yticks([])
        for sp in ax.spines.values():
            sp.set_visible(False)


def scatter_class(ax, emb, show_growth=True):
    for c in CLASS_ORDER + ["other"]:
        col = CLASS_COL.get(c, OTHER_COL)
        for g in (1, 0):
            m = (cls_plot == c) & (y == g)
            if not m.any():
                continue
            if g == 1 or not show_growth:
                ax.scatter(emb[m, 0], emb[m, 1], s=22, c=col, edgecolors="white", linewidths=0.6)
            else:
                ax.scatter(emb[m, 0], emb[m, 1], s=22, facecolors="white", edgecolors=col,
                           linewidths=1.2)


def scatter_growth(ax, emb):
    for g in (0, 1):
        m = y == g
        ax.scatter(emb[m, 0], emb[m, 1], s=22, c=GROW_COL[g], edgecolors="white", linewidths=0.6,
                   label=GROW_LBL[g])


def scatter_source(ax, emb):
    for s_, col in SRC_COL.items():
        m = (df.evidence_group == s_).to_numpy()
        ax.scatter(emb[m, 0], emb[m, 1], s=22, c=col, edgecolors="white", linewidths=0.6)


def class_legend(fig_or_ax, **kw):
    hs = [Line2D([], [], marker="o", ls="", ms=6, mfc=CLASS_COL[c], mec="white", label=
                 f"{c.replace('_', ' ')} (n={int((cls == c).sum())})") for c in CLASS_ORDER]
    hs.append(Line2D([], [], marker="o", ls="", ms=6, mfc=OTHER_COL, mec="white",
                     label=f"other: phosphate, sulfur (n={int((cls_plot == 'other').sum())})"))
    hs.append(Line2D([], [], marker="o", ls="", ms=6, mfc=INK2, mec="white", label="filled = grows"))
    hs.append(Line2D([], [], marker="o", ls="", ms=6, mfc="white", mec=INK2, mew=1.2,
                     label="hollow = no growth"))
    return fig_or_ax.legend(handles=hs, **kw)


def save(fig, name):
    for ext in ("png", "pdf"):
        fig.savefig(OUT / f"{name}.{ext}", bbox_inches="tight")
    plt.close(fig)


# Fig 1 -- structure t-SNE: class / growth / source
e = coords["fp_tsne"]
fig, axs = plt.subplots(1, 3, figsize=(12, 4.3))
scatter_class(axs[0], e)
style_ax(axs[0], "a  Chemical class (fill = growth)", "t-SNE 1", "t-SNE 2")
scatter_growth(axs[1], e)
style_ax(axs[1], "b  Growth label", "t-SNE 1")
axs[1].legend(loc="lower left", bbox_to_anchor=(0, -0.2), ncol=2)
scatter_source(axs[2], e)
style_ax(axs[2], "c  Evidence source (confound check)", "t-SNE 1")
axs[2].legend(handles=[Line2D([], [], marker="o", ls="", ms=6, mfc=c, mec="white",
              label=f"{k.replace('_', ' ')} (n={int((df.evidence_group == k).sum())})")
              for k, c in SRC_COL.items()], loc="lower left", bbox_to_anchor=(0, -0.2), ncol=3)
class_legend(fig, loc="lower center", bbox_to_anchor=(0.5, -0.17), ncol=6, fontsize=7)
fig.suptitle(f"Structure space: t-SNE of ECFP4 counts, MinMax distance (perplexity {MAIN_PERPLEXITY}, "
             f"n = 226; {int(y.sum())} grow / {int((1-y).sum())} no growth)", x=0.01, ha="left",
             fontsize=9, color=INK)
save(fig, "fig1_structure_tsne")

# Fig 2 -- structure t-SNE small multiples per class
classes_all = list(pd.Series(cls).value_counts().index)
fig, axs = plt.subplots(2, 5, figsize=(12, 5.2))
for ax, c in zip(axs.flat, classes_all):
    ax.scatter(e[:, 0], e[:, 1], s=8, c=GRID, linewidths=0)
    for g in (0, 1):
        m = (cls == c) & (y == g)
        ax.scatter(e[m, 0], e[m, 1], s=22, c=GROW_COL[g], edgecolors="white", linewidths=0.6)
    n = int((cls == c).sum())
    style_ax(ax, f"{c.replace('_', ' ')}\n{int(y[cls == c].sum())}/{n} grow")
fig.legend(handles=[Line2D([], [], marker="o", ls="", ms=6, mfc=GROW_COL[g], mec="white",
           label=GROW_LBL[g]) for g in (1, 0)] +
           [Line2D([], [], marker="o", ls="", ms=5, mfc=GRID, mec=GRID, label="other classes")],
           loc="lower center", ncol=3, bbox_to_anchor=(0.5, -0.03))
fig.suptitle("Structure t-SNE, one panel per chemical class (same map as Fig 1)", x=0.01,
             ha="left", fontsize=9, color=INK)
save(fig, "fig2_structure_tsne_by_class")

# Fig 3 -- MORFEUS: PCA / ICA-2 / ICA-k / t-SNE, by growth (top) and class (bottom)
panels = [("pca", f"PCA  (PC1 {evr[0]*100:.0f}%, PC2 {evr[1]*100:.0f}% var)", "PC1", "PC2", True),
          ("ica2", "ICA-2  (= rotated PC plane)", "IC1", "IC2", True),
          ("icak", f"ICA-{k90}, top-2 ICs by kurtosis", "IC a", "IC b", True),
          ("mf_tsne", f"t-SNE  (perplexity {MAIN_PERPLEXITY})", "t-SNE 1", "t-SNE 2", False)]
fig, axs = plt.subplots(2, 4, figsize=(14, 7))
for j, (key, title, xl, yl, ticks) in enumerate(panels):
    emb = coords[key]
    scatter_growth(axs[0, j], emb)
    auc = null_2d[key]["observed"]
    style_ax(axs[0, j], f"{title}\ngrowth kNN AUROC {auc:.2f}", xl, yl, ticks)
    scatter_class(axs[1, j], emb)
    style_ax(axs[1, j], "", xl, yl, ticks)
    for ax in axs[:, j]:
        if ticks:
            ax.grid(color=GRID, lw=0.5); ax.set_axisbelow(True)
fig.legend(handles=[Line2D([], [], marker="o", ls="", ms=6, mfc=GROW_COL[g], mec="white",
           label=GROW_LBL[g]) for g in (1, 0)], loc="upper right", ncol=2, fontsize=8,
           bbox_to_anchor=(0.99, 1.0))
class_legend(fig, loc="lower center", bbox_to_anchor=(0.5, -0.06), ncol=6, fontsize=7)
fig.suptitle("MORFEUS v2 descriptor space (18 descriptors, z-scored): top = growth label, "
             "bottom = chemical class (filled = grows, hollow = no growth)", x=0.01, ha="left",
             fontsize=9, color=INK)
save(fig, "fig3_morfeus_pca_ica_tsne")

# Fig 4 -- scorecard
order = [("ECFP4", "t-SNE"), ("MORFEUS", "PCA"), ("MORFEUS", "ICA-2"),
         ("MORFEUS", f"ICA-{k90} (top-2 by kurtosis)"), ("MORFEUS", "t-SNE")]
labels_ = ["Structure t-SNE", "MORFEUS PCA", "MORFEUS ICA-2", f"MORFEUS ICA-{k90}", "MORFEUS t-SNE"]
mtitles = [("trustworthiness_k10", "Trustworthiness (k=10)\nkeeps true neighbours"),
           ("neighbourhood_preservation_k10", "Neighbourhood preservation\n(k=10)"),
           ("growth_knn_auroc", "Growth kNN AUROC\n(neighbours predict label)"),
           ("class_knn_acc", "Chemical-class kNN accuracy"),
           ("source_fb_knn_auroc", "Evidence-source kNN AUROC\n(confound; lower = less)")]
fig, axs = plt.subplots(1, 5, figsize=(14, 3.2), sharey=True)
ypos = np.arange(len(order))[::-1]
for ax, (mc, mt) in zip(axs, mtitles):
    for yy, (sp, me) in zip(ypos, order):
        g = metrics[(metrics.space == sp) & (metrics.method == me)]
        col = "#2a78d6" if sp == "MORFEUS" else INK2
        if me == "t-SNE":
            pm = g.groupby("perplexity")[mc].mean()
            ax.hlines(yy, pm.min(), pm.max(), color=col, lw=2, alpha=0.45)
            ax.plot(g[g.perplexity == MAIN_PERPLEXITY][mc].mean(), yy, "o", ms=7, color=col,
                    mec="white")
        else:
            ax.plot(g[mc].iloc[0], yy, "o", ms=7, color=col, mec="white")
    if mc in ("growth_knn_auroc", "class_knn_acc", "source_fb_knn_auroc"):
        for sp, ls in (("ECFP4", ":"), ("MORFEUS", "--")):
            refv = metrics[(metrics.space == sp) & (metrics.method == "full space (reference)")][mc].iloc[0]
            ax.axvline(refv, color="#2a78d6" if sp == "MORFEUS" else INK2, ls=ls, lw=1)
    if mc == "growth_knn_auroc":
        ax.axvspan(0.5 - 0.001, max(np.quantile(null_fp, .95), np.quantile(null_z, .95)),
                   color=GRID, zorder=0)
    ax.set_title(mt, fontsize=8, loc="left")
    ax.grid(axis="x", color=GRID, lw=0.5); ax.set_axisbelow(True)
axs[0].set_yticks(ypos, labels_)
fig.text(0.01, -0.1, f"Dot = value (t-SNE: perplexity {MAIN_PERPLEXITY}, mean of 5 seeds); bar = range "
         f"of t-SNE means over perplexity {PERPLEXITIES}. Dashed / dotted line = same score in the full "
         "MORFEUS / ECFP4 space. Grey band = 95th percentile of a label-permutation null.",
         fontsize=7, color=INK2)
save(fig, "fig4_embedding_scorecard")

# Fig 5 -- what drives growth: PCA loadings (heatmap) + per-descriptor AUROC, same row order
from matplotlib.colors import LinearSegmentedColormap
dd = desc[desc.descriptor.isin(DESCRIPTORS)].sort_values("auroc_growth").reset_index(drop=True)
div = LinearSegmentedColormap.from_list("div", ["#eb6834", "#f0efec", "#2a78d6"])
fig, axs = plt.subplots(1, 2, figsize=(11, 5.4), sharey=True,
                        gridspec_kw=dict(width_ratios=[0.55, 1], wspace=0.05))
ax = axs[0]
L3 = dd[["loading_pc1", "loading_pc2", "loading_pc3"]].to_numpy()
im = ax.imshow(L3, cmap=div, vmin=-0.55, vmax=0.55, aspect="auto", origin="lower")
for (i, j), v in np.ndenumerate(L3):
    ax.text(j, i, f"{v:+.2f}", ha="center", va="center", fontsize=6.5, color=INK)
ax.set_xticks(range(3), [f"PC{k+1}\n{evr[k]*100:.0f}% var" for k in range(3)])
ax.set_yticks(range(len(dd)), dd.descriptor)
ax.set_title("a  PCA loadings", loc="left")
for sp in ax.spines.values():
    sp.set_visible(False)
cb = fig.colorbar(im, ax=ax, orientation="horizontal", fraction=0.04, pad=0.1)
cb.set_label("loading", color=INK2); cb.outline.set_visible(False)
ax = axs[1]
yy = np.arange(len(dd))
ax.hlines(yy, dd.ci_lo, dd.ci_hi, color="#2a78d6", lw=2, alpha=0.5)
ax.plot(dd.auroc_growth, yy, "o", color="#2a78d6", mec="white", ms=6)
ax.axvline(0.5, color=INK2, lw=0.8)
ax.set_title("b  Single-descriptor AUROC for growth (95% bootstrap CI)", loc="left")
ax.set_xlabel("AUROC  (<0.5: higher value -> fewer growers;  >0.5: more growers)", color=INK2)
ax.grid(axis="x", color=GRID, lw=0.5); ax.set_axisbelow(True)
ax.tick_params(axis="y", length=0)
save(fig, "fig5_morfeus_drivers")

# ---------- manifest ----------
manifest = dict(
    step="02_chemical_space", run_utc=datetime.now(timezone.utc).isoformat(timespec="seconds"),
    producer=dict(path="analysis/02_chemical_space.py", sha256=sha(__file__)),
    inputs={str(p.relative_to(ROOT)): sha(p) for p in (TABLE, ANN)},
    outputs={str(p.relative_to(ROOT)): sha(p) for p in sorted(OUT.glob("*")) if p.suffix in
             (".csv", ".png", ".pdf")},
    settings=dict(fingerprint="ECFP4 counts, radius 2, 2048, includeChirality=False; MinMax distance",
                  descriptors=DESCRIPTORS, scaling="z-score (population sd)", k=K, seeds=SEEDS,
                  perplexities=PERPLEXITIES, main_perplexity=MAIN_PERPLEXITY, n_perm=N_PERM,
                  n_boot=N_BOOT, ica_k=k90, ica_top2_kurtosis=[round(float(kurt[i]), 3) for i in top2]),
    facts=dict(n=len(df), n_grow=int(y.sum()), n_identical_fingerprint_pairs=n_identical_pairs,
               pca_explained_variance=[round(float(v), 4) for v in evr[:5]],
               growth_null_full_space={"ECFP4_95pct": round(float(np.quantile(null_fp, .95)), 4),
                                       "MORFEUS_95pct": round(float(np.quantile(null_z, .95)), 4)},
               growth_auroc_2d_with_null=null_2d),
)
(ROOT / "output/manifest_02_chemical_space.json").write_text(json.dumps(manifest, indent=2))
print(summary.to_string())
print(json.dumps(manifest["facts"], indent=1))
print(desc.round(3).to_string())
