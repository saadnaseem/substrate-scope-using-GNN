#!/usr/bin/env python
"""Spec 029 figures, drawn only from committed artefacts (TG-09; FR-034 … FR-038, FR-037).

Figures (PNG + PDF; legends in figures/figure_legends.md):
  fig_dataset_composition     attrition and evidence-source composition (main)
  fig_chemical_space_pca      PCA, coloured by label and by pointwise LCMC (main; FR-034, FR-036h)
  si_umap_sweep               the 15-cell UMAP grid, main-text cell outlined (SI; FR-035)
  si_lcmc_trace               chance-corrected LCMC over K for every embedding (SI; FR-036g)
  si_shepard                  Shepard diagrams, PCA / MDS / UMAP (SI; FR-036e)
  si_leakage                  max similarity of held-out compounds to training, per split type (SI; FR-020)
  fig_similarity_floor        fingerprint panel AUROC with CIs, beside the source prior (main; FR-023, FR-029)
  si_null_controls            label-permutation null and random-fingerprint control (SI; FR-041, FR-043)

Usage:  python analysis/putida/scripts/09_figures.py [--check]
``--check`` verifies that no registered figure is stale and that every legend is
self-contained (states n and prevalence, FR-027). It draws nothing.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import OUT_DIR, PRIMARY_SPLIT, SPLIT_TYPES  # noqa: E402
from _common import out_path  # noqa: E402  (ADR-034 version resolver)
import _figlib as F  # noqa: E402
from _figlib import plt  # noqa: E402

SCRIPT = "analysis/putida/scripts/09_figures.py"
FOLDS = "5x5 repeated stratified group CV, seeds 20261011-20261015"
CAVEAT = ("Inter-cluster distances, cluster sizes and apparent densities in a 2D embedding are not quantitatively "
          "meaningful (Chari & Pachter 2023, doi:10.1371/journal.pcbi.1011288); the contrary position, that such "
          "embeddings do preserve interpretable structure, is argued by Lause et al. 2024 "
          "(doi:10.1101/2024.03.26.586728). The growth label is an independent experimental measurement, not a "
          "cluster assignment derived from these coordinates, so the selective-inference critique of "
          "clustering-then-testing does not apply.")


def dataset_info(variant):
    d = pd.read_csv(out_path(f"dataset_{variant}.csv"))
    return len(d), d.activity.mean()


def fig_dataset():
    att = pd.read_csv(out_path("attrition_putida.csv"))
    lab = pd.read_csv(out_path("labels_putida.csv"))
    fig, axes = plt.subplots(1, 2, figsize=(7.2, 2.9), gridspec_kw=dict(width_ratios=[1.35, 1]))
    ax = axes[0]
    steps = [("workbook rows\nwith SMILES", att.loc[att.step == 0, "n_rows"].item()),
             ("canonical file", att.loc[att.step == 1, "n_rows"].item())]
    for v, lbl in (("combined", "combined"), ("biolog_only", "Biolog-only")):
        a = att[att.variant == v]
        steps += [(f"{lbl}: in scope", a.loc[a.step == 3, "n_rows"].item()),
                  (f"{lbl}: conflicts\ndropped", a.loc[a.step == 4, "n_rows"].item()),
                  (f"{lbl}: modelled\n(structures)", a.loc[a.step == 6, "n_rows"].item())]
    y = np.arange(len(steps))[::-1]
    ax.barh(y, [s[1] for s in steps], color=[F.INK_3, F.INK_3] + [F.SEQ[2]] * 3 + [F.SEQ[5]] * 3,
            height=0.62, edgecolor="white", linewidth=1)
    for yy, (name, n) in zip(y, steps):
        ax.text(n + 3, yy, str(n), va="center", fontsize=7.5, color=F.INK)
    ax.set_yticks(y, [s[0] for s in steps], fontsize=7)
    ax.set_xlabel("rows")
    ax.set_xlim(0, 300)
    ax.grid(axis="y", visible=False)
    ax.set_title("Attrition to each modelling table", loc="left")
    F.panel_label(ax, "a")
    ax = axes[1]
    d = pd.read_csv(out_path("dataset_combined.csv"))
    groups = ["biolog", "both", "fitness_browser"]
    names = {"biolog": "Biolog only", "both": "both sources", "fitness_browser": "Fitness Browser\nonly"}
    pos = [int(((d.evidence_group == g) & (d.activity == 1)).sum()) for g in groups]
    neg = [int(((d.evidence_group == g) & (d.activity == 0)).sum()) for g in groups]
    x = np.arange(len(groups))
    ax.bar(x, neg, color=F.CLASS[0], width=0.6, label="no growth", edgecolor="white", linewidth=1)
    ax.bar(x, pos, bottom=neg, color=F.CLASS[1], width=0.6, label="growth", edgecolor="white", linewidth=1)
    for xi, p_, n_ in zip(x, pos, neg):
        ax.text(xi, p_ + n_ + 3, f"{p_ / (p_ + n_):.0%} growth\nn={p_ + n_}", ha="center", fontsize=7, color=F.INK)
    ax.set_xticks(x, [names[g] for g in groups], fontsize=7.5)
    ax.set_ylabel("structures (combined table)")
    ax.set_ylim(0, 190)
    ax.legend(loc="upper right")
    ax.grid(axis="x", visible=False)
    ax.set_title("Evidence source vs label", loc="left")
    F.panel_label(ax, "b")
    fig.tight_layout()
    n, prev = dataset_info("combined")
    nb, prevb = dataset_info("biolog_only")
    F.save(fig, "fig_dataset_composition", inputs=[out_path("attrition_putida.csv"), out_path("labels_putida.csv"),
                                                    out_path("dataset_combined.csv")], script=SCRIPT, panel_of="main",
           legend=(f"(a) Rows retained at each step from the raw workbook (271 rows with a SMILES) to the two modelling "
                   f"tables: combined n={n} structures (prevalence {prev:.3f}) and Biolog-only n={nb} (prevalence {prevb:.3f}). "
                   "Contradictory structures are dropped, never voted. (b) Combined table by evidence source: every "
                   "Fitness Browser compound is a positive by construction (the source records growth only), so the "
                   "source alone is a strong predictor of the label (ADR-023). No split or model is involved."))


def fig_chemical_space():
    pts = pd.read_csv(out_path("lcmc_pointwise.csv"))
    q = pd.read_csv(out_path("embedding_quality.csv"))
    fig, axes = plt.subplots(2, 2, figsize=(7.2, 6.4))
    for row, v in enumerate(("combined", "biolog_only")):
        p = pts[(pts.variant == v) & (pts.embedding == "pca")]
        qq = q[(q.variant == v) & (q.embedding == "pca")].iloc[0]
        ax = axes[row, 0]
        for c in (0, 1):
            s = p[p.activity == c]
            ax.scatter(s.x, s.y, s=14, color=F.CLASS[c], edgecolor="white", linewidth=0.5, label=F.CLASS_LABEL[c],
                       marker="o" if c == 1 else "s", alpha=0.9)
        ax.set_xlabel(f"PC1 ({qq.pc1_variance_explained:.1%} variance)")
        ax.set_ylabel(f"PC2 ({qq.pc2_variance_explained:.1%} variance)")
        ax.set_title(f"{'Combined' if v == 'combined' else 'Biolog-only'} (n={len(p)}): label", loc="left")
        ax.legend(loc="upper right")
        F.panel_label(ax, "ac"[row])
        ax = axes[row, 1]
        sc = ax.scatter(p.x, p.y, c=p.lcmc_pointwise_k10, s=14, cmap=matplotlib_cmap(), vmin=-0.05, vmax=0.8,
                        edgecolor="white", linewidth=0.4, marker="o")
        cb = fig.colorbar(sc, ax=ax, fraction=0.045, pad=0.02)
        cb.set_label("pointwise LCMC, K=10 (chance-corrected)", fontsize=7)
        cb.outline.set_visible(False)
        ax.set_xlabel("PC1")
        ax.set_ylabel("PC2")
        ax.set_title(f"local fidelity (mean LCMC {qq.lcmc_k10_mean:.2f}; T(10) {qq.trustworthiness_k10_mean:.2f}, "
                     f"C(10) {qq.continuity_k10_mean:.2f})", loc="left", fontsize=8)
        F.panel_label(ax, "bd"[row])
    fig.tight_layout()
    sep = json.loads((out_path("separation_test.json")).read_text())
    s, sb = sep["combined"], sep["biolog_only"]
    F.save(fig, "fig_chemical_space_pca", inputs=[out_path("lcmc_pointwise.csv"), out_path("embedding_quality.csv"),
                                                   out_path("separation_test.json")], script=SCRIPT, panel_of="main",
           legend=("PCA of log(1+x) ECFP4 count fingerprints (2048, achiral). (a, c) coloured by growth label; (b, d) the "
                   "same coordinates coloured by pointwise chance-corrected LCMC at K=10 (Chen & Buja 2009, "
                   "doi:10.1198/jasa.2009.0111): dark points have 2D neighbourhoods that match their fingerprint-space "
                   "neighbourhoods; pale points are placed unreliably. Separation was tested in full fingerprint space, "
                   f"never on these coordinates: PERMANOVA (9,999 permutations) combined pseudo-F {s['permanova']['pseudo_F']}, "
                   f"R² {s['permanova']['R2']}, p {s['permanova']['p']:.4f} with PERMDISP p {s['permdisp']['p']:.3f} "
                   f"({s['n_growth']} growth vs {s['n_no_growth']} no growth, prevalence {s['prevalence']}); Biolog-only "
                   f"R² {sb['permanova']['R2']}, p {sb['permanova']['p']:.4f}, PERMDISP p {sb['permdisp']['p']:.3f} "
                   f"(n={sb['n']}, prevalence {sb['prevalence']}). No split, fold or seed is involved (PCA is "
                   "deterministic). " + CAVEAT))


def matplotlib_cmap():
    from matplotlib.colors import LinearSegmentedColormap
    return LinearSegmentedColormap.from_list("seq_blue", F.SEQ)


def si_umap_sweep():
    sw = out_path("umap_sweep")
    q = pd.read_csv(out_path("embedding_quality.csv"))
    nn, md = (5, 10, 15, 30, 50), (0.0, 0.1, 0.5)
    fig, axes = plt.subplots(len(md), len(nn), figsize=(7.4, 4.8))
    inputs = [out_path("embedding_quality.csv")]
    for i, m in enumerate(md):
        for j, n in enumerate(nn):
            f = sw / f"combined_nn{n}_md{m}_s0.csv"
            inputs.append(f)
            d = pd.read_csv(f)
            ax = axes[i, j]
            for c in (0, 1):
                s = d[d.activity == c]
                ax.scatter(s.x, s.y, s=4, color=F.CLASS[c], linewidth=0, alpha=0.85)
            qq = q[(q.variant == "combined") & (q.embedding == f"umap_nn{n}_md{m}")].iloc[0]
            ax.set_title(f"nn={n}, md={m}\nT {qq.trustworthiness_k10_mean:.2f} · LCMC {qq.lcmc_k10_mean:.2f}", fontsize=6.5)
            ax.set_xticks([]); ax.set_yticks([]); ax.grid(False)
            main = (n, m) == (15, 0.1)
            for sp in ax.spines.values():
                sp.set_visible(True); sp.set_color(F.INK if main else F.GRID); sp.set_linewidth(1.6 if main else 0.6)
    from matplotlib.lines import Line2D
    fig.legend(handles=[Line2D([], [], marker="o", ls="", color=F.CLASS[1], label="growth"),
                        Line2D([], [], marker="o", ls="", color=F.CLASS[0], label="no growth"),
                        Line2D([], [], color=F.INK, lw=1.6, label="pre-specified main-text cell")],
               loc="lower center", ncol=3, bbox_to_anchor=(0.5, -0.03))
    fig.tight_layout(rect=(0, 0.04, 1, 1))
    F.save(fig, "si_umap_sweep", inputs=inputs, script=SCRIPT, panel_of="SI",
           legend=("UMAP parameter sweep on the combined table (n=226, prevalence 0.496): n_neighbors x min_dist, "
                   "random_state 0 shown; quality metrics (trustworthiness T and chance-corrected LCMC at k=10) are means "
                   "over random_state 0-4. Input: precomputed MinMax distance on ECFP4 counts (umap-learn's jaccard "
                   "would binarise counts); initialisation: classical-MDS coordinates passed as an array. No split, "
                   "folds or model seed is involved -- the sweep is unsupervised over the whole table, and "
                   "`random_state` 0-4 is its only randomness. The outlined "
                   "cell (15, 0.1) is the pre-specified main-text cell. Blue = growth, orange = no growth. " + CAVEAT))


def si_lcmc_trace():
    t = pd.read_csv(out_path("lcmc_trace.csv"))
    fig, axes = plt.subplots(1, 2, figsize=(7.2, 2.8), sharey=True)
    for ax, v in zip(axes, ("combined", "biolog_only")):
        tv = t[t.variant == v]
        for e, g in tv.groupby("embedding"):
            if e.startswith("umap") and e != "umap_nn15_md0.1":
                ax.plot(g.K, g.lcmc, color=F.GRID, lw=0.8, zorder=1)
        for e, col, lbl in (("pca", F.FAMILY["similarity"], "PCA"), ("mds", F.FAMILY["descriptor"], "classical MDS"),
                            ("umap_nn15_md0.1", F.FAMILY["dmpnn"], "UMAP (15, 0.1)")):
            g = tv[tv.embedding == e]
            ax.plot(g.K, g.lcmc, color=col, lw=1.6, label=lbl, zorder=3)
        ax.axhline(0, color=F.INK_3, lw=0.8)
        ax.set_xscale("log")
        ax.set_xlabel("neighbourhood size K")
        ax.set_title("Combined" if v == "combined" else "Biolog-only", loc="left")
    axes[0].set_ylabel("LCMC(K) = Q_NX(K) − K/(N−1)")
    axes[0].legend(loc="upper right")
    fig.tight_layout()
    notes = json.loads((out_path("embedding_notes.json")).read_text())
    dom = notes["lcmc_dominance"]["combined"]
    F.save(fig, "si_lcmc_trace", inputs=[out_path("lcmc_trace.csv"), out_path("embedding_notes.json")], script=SCRIPT,
           panel_of="SI",
           legend=("Chance-corrected LCMC trace for every embedding (grey: the other 14 UMAP sweep cells; UMAP values "
                   "are means over random_state 0-4; PCA and MDS are deterministic). The better embedding is judged by "
                   "dominance over a range of K, not at one K: on the combined table UMAP cells dominate up to K≈138 and "
                   "PCA dominates over " + "; ".join(f"K {d['K_from']}-{d['K_to']}" for d in dom if d['embedding'] == 'pca')
                   + ". Combined n=226 (prevalence 0.496), Biolog-only n=172 (0.302). Fingerprint: ECFP4 counts, MinMax distance."))


def si_shepard():
    s = pd.read_csv(out_path("shepard.csv"))
    q = pd.read_csv(out_path("embedding_quality.csv"))
    fig, axes = plt.subplots(1, 3, figsize=(7.2, 2.5), sharex=True)
    for ax, (e, lbl) in zip(axes, (("pca", "PCA"), ("mds", "classical MDS"), ("umap_nn15_md0.1", "UMAP (15, 0.1)"))):
        g = s[(s.variant == "combined") & (s.embedding == e)]
        qq = q[(q.variant == "combined") & (q.embedding == e)].iloc[0]
        ax.scatter(g.d_full, g.d_embedding, s=2, color=F.FAMILY["similarity"], alpha=0.35, linewidth=0)
        ax.set_title(f"{lbl}: ρ {qq.distance_spearman_mean:.2f}, stress-1 {qq.kruskal_stress1_mean:.2f}", loc="left", fontsize=8)
        ax.set_xlabel("MinMax distance (ECFP4 counts)")
    axes[0].set_ylabel("2D Euclidean distance")
    fig.tight_layout()
    F.save(fig, "si_shepard", inputs=[out_path("shepard.csv"), out_path("embedding_quality.csv")], script=SCRIPT, panel_of="SI",
           legend=("Shepard diagrams (3,000 random compound pairs, seed 1) for the combined table (n=226, prevalence "
                   "0.496): full-space MinMax distance against embedding distance. ρ = Spearman correlation of all pair "
                   "distances; stress-1 = Kruskal stress with optimal linear scaling. Deterministic for PCA/MDS; UMAP "
                   "random_state 0 shown, statistics are means over 0-4."))


def si_leakage():
    ad = pd.read_csv(out_path("ad_report.csv"))
    fig, axes = plt.subplots(1, 2, figsize=(7.2, 2.7), sharey=True)
    for ax, v in zip(axes, ("combined", "biolog_only")):
        data = [ad[(ad.variant == v) & (ad.split_type == st)].max_sim_ecfp4.to_numpy() for st in SPLIT_TYPES]
        bp = ax.boxplot(data, widths=0.5, patch_artist=True, showfliers=False,
                        medianprops=dict(color=F.INK, lw=1.2), whiskerprops=dict(color=F.INK_3),
                        capprops=dict(color=F.INK_3), boxprops=dict(edgecolor=F.INK_3))
        for patch in bp["boxes"]:
            patch.set_facecolor("#cde2fb")
        ax.set_xticks(range(1, 5), ["random\n(primary)", "scaffold", "class\nholdout", "Tanimoto\ncluster"])
        ax.axhline(0.7, color=F.INK_3, lw=0.8, ls="--")
        ax.set_title("Combined" if v == "combined" else "Biolog-only", loc="left")
    axes[0].set_ylabel("max similarity to training fold")
    fig.tight_layout()
    leak = pd.read_csv(out_path("leakage_report.csv"))
    s = leak.groupby(["variant", "split_type"])[["frac_ge_0_999", "frac_ge_0_7"]].mean().round(3)
    F.save(fig, "si_leakage", inputs=[out_path("ad_report.csv"), out_path("leakage_report.csv")], script=SCRIPT, panel_of="SI",
           legend=("Maximum ECFP4-count MinMax similarity of each held-out compound to its training fold, over all 25 "
                   f"folds ({FOLDS}). Dashed line: 0.7. Mean fraction of held-out compounds with similarity ≥0.999 / ≥0.7 "
                   "(combined): " + ", ".join(f"{st} {s.loc[('combined', st), 'frac_ge_0_999']}/{s.loc[('combined', st), 'frac_ge_0_7']}"
                                              for st in SPLIT_TYPES)
                   + ". Values ≥0.999 under the random split are distinct structures whose 2048-bit count vectors "
                     "collide (e.g. long homologous chains); stereoisomers are never split across folds. The scaffold "
                     "split places every acyclic compound (67%) in one fold, so it is a ring vs no-ring partition."))


def fig_similarity_floor():
    m = pd.read_csv(out_path("metrics_baselines.csv"))
    m = m[m.split_type == PRIMARY_SPLIT]
    order = [f"knn_{fp}__{c}" for fp in ("ecfp4", "ecfp6", "fcfp4", "rdkit_path", "atom_pair", "torsion", "avalon", "maccs")
             for c in ("achiral", "chiral")] + ["knn_nested_best", "one_nn_label_copy", "source_prior_3level", "majority_class"]
    fig, axes = plt.subplots(1, 2, figsize=(7.2, 4.4), sharey=True)
    for ax, v in zip(axes, ("combined", "biolog_only")):
        mv = m[m.variant == v].set_index("model").loc[order]
        y = np.arange(len(order))[::-1]
        pri = mv.loc["source_prior_3level"]
        ax.axvspan(pri.auroc_ci_low, pri.auroc_ci_high, facecolor="#f0efec", zorder=0, hatch="////", edgecolor="#d6d5cf", lw=0)
        ax.axvline(0.5, color=F.INK_3, lw=0.8)
        for yy, (name, r) in zip(y, mv.iterrows()):
            fam = "confound" if name.startswith("source") else ("trivial" if name == "majority_class" else "similarity")
            col = F.INK_3 if fam != "similarity" else F.FAMILY["similarity"]
            ax.plot([r.auroc_ci_low, r.auroc_ci_high], [yy, yy], color=col, lw=1.4, solid_capstyle="round")
            ax.plot(r.auroc, yy, "o", ms=5 if name != "knn_nested_best" else 7, color=col if name != "knn_nested_best" else F.INK,
                    mec="white", mew=0.8)
        ax.set_xlim(0.3, 1.0)
        ax.set_xlabel("AUROC (mean of 5 repeats, 95% bootstrap CI)")
        n, prev = dataset_info(v)
        ax.set_title(f"{'Combined' if v == 'combined' else 'Biolog-only'} (n={n}, prevalence {prev:.2f})", loc="left")
    labels = [o.replace("knn_", "").replace("__", " · ").replace("_", " ") for o in order]
    labels = [{"nested best": "nested-selected kNN (headline)", "one nn label copy": "1-NN label copy",
               "source prior 3level": "evidence-source prior", "majority class": "majority class"}.get(l, l) for l in labels]
    axes[0].set_yticks(np.arange(len(order))[::-1], labels, fontsize=7)
    fig.tight_layout()
    F.save(fig, "fig_similarity_floor", inputs=[out_path("metrics_baselines.csv")], script=SCRIPT, panel_of="main",
           legend=(f"The similarity floor. kNN (similarity-weighted, k ∈ {{1,3,5,7}} chosen on inner folds) for every "
                   "fingerprint × chirality setting, the nested-selected kNN whose fingerprint, chirality and k are all "
                   "chosen on inner folds (the pre-registered baseline), a 1-NN label copy, the majority class and the "
                   "no-molecule evidence-source prior (hatched band: its 95% CI). Random stratified group split, "
                   f"{FOLDS}; CIs from 2,000 class-stratified bootstrap resamples of compounds (seed 20261011). On the "
                   "combined table every *similarity-weighted kNN* falls inside the source prior's CI (confounded); the "
                   "1-NN label copy and the majority class fall **below** that band, i.e. worse than knowing only which "
                   "assay reported the compound. On Biolog-only the prior is uninformative by construction."))


def si_null_controls():
    null = pd.read_csv(out_path("permutation_null.csv"))
    summ = json.loads((out_path("null_controls_summary.json")).read_text())
    measured = all("p_observed_exceeds" in summ[v].get("within_class_null", {}) for v in summ)
    wc = pd.read_csv(out_path("within_class_null.csv")) if measured else None
    fig, axes = plt.subplots(1, 2, figsize=(7.2, 2.6), sharey=True)
    for ax, v in zip(axes, ("combined", "biolog_only")):
        x = null[null.variant == v].null_auroc
        ax.hist(x, bins=30, color="#9ec5f4", edgecolor="white", lw=0.5, label="label-permutation null")
        if measured:
            w = wc[wc.variant == v].null_auroc
            # Rubric 2: the two nulls were separated by hue alone and merge in greyscale,
            # exactly where the Biolog-only result lives (they overlap at 0.64-0.72). A hatch
            # separates them whatever the rendering.
            ax.hist(w, bins=30, color="#c9b3e6", edgecolor="white", lw=0.5, alpha=0.85,
                    hatch="///", label="within-class feature-permutation null")
        obs = summ[v]["observed_auroc_r0"]
        ax.axvline(obs, color=F.INK, lw=1.4)
        lab = f" observed {obs:.3f}\n label p={summ[v]['label_null']['p']:.3f}"
        if measured:
            lab += f"\n within-class p={summ[v]['within_class_null']['p_observed_exceeds']:.3f}"
        ax.text(obs, ax.get_ylim()[1] * 0.92, lab, fontsize=7, va="top")
        rc = summ[v]["random_fingerprint_control"]
        ax.axvline(rc["auroc"], color=F.FAMILY["descriptor"], lw=1.2, ls="--",
                   label=f"random-fingerprint control {rc['auroc']:.3f}")
        ax.legend(loc="upper left", fontsize=6.5)
        ax.set_xlabel("AUROC, nested kNN (repeat-0 folds)")
        ax.set_title(f"{'Combined' if v == 'combined' else 'Biolog-only'}", loc="left")
    axes[0].set_ylabel("shuffles")
    fig.tight_layout()
    head = ("Label-permutation null for the nested-selected kNN: 1,000 shuffles, the whole pipeline (inner-fold "
            "choice of fingerprint, chirality and k; outer scoring) re-run inside each, on the random split's "
            "repeat-0 folds (seed 20261011). Solid line: observed AUROC; dashed orange: the random-fingerprint "
            "negative control (structure-independent count vectors, all 5 repeats), whose 95% CI contains 0.5 in "
            "both variants (CK-34). ")
    if measured:
        n_w = summ["combined"]["within_class_null"]["n_shuffles"]
        legend = head + (
            f"Purple hatched histogram (hatched so the two nulls stay apart in greyscale): the within-class feature-permutation null (FR-042; a modified, fit-point-only "
            f"version of Ojala & Garriga 2010's test 2, whose train/test mismatch can lower the null), "
            f"{n_w} shuffles on the same folds. Each fingerprint column is permuted within class among the rows "
            "being fitted on only, rebuilt at every inner split and outer fold, so held-out rows keep their own "
            "features (ADR-030's fix, ADR-035); p is discrete with a floor of "
            f"1/{n_w + 1}. Per-variant readings: "
            + "; ".join(f"{'combined' if v == 'combined' else 'Biolog-only'}: null mean "
                        f"{summ[v]['within_class_null']['mean']:.3f}, p "
                        f"{summ[v]['within_class_null']['p_observed_exceeds']:.3f}" for v in summ)
            + ". Combined n=226 (prevalence 0.496); Biolog-only n=172 (0.302).")
        inputs = [out_path("permutation_null.csv"), out_path("within_class_null.csv"),
                  out_path("null_controls_summary.json")]
    else:
        legend = head + (
            "The within-class feature-permutation null (FR-042) is **withdrawn**, not plotted: its first "
            "implementation permuted using the full label vector, so held-out rows carried their own class into "
            "the test fold (ADR-030). Combined n=226 (prevalence 0.496); Biolog-only n=172 (0.302).")
        inputs = [out_path("permutation_null.csv"), out_path("null_controls_summary.json")]
    # Rubric §5: loop 1 scored this figure 3 (two nulls separated by colour alone, merging
    # in greyscale). Loop 2 hatched them, but §4 wants an adversarial re-score of the fix
    # before the bar lifts, and it is not recorded yet (ADR-040) -- so the legend says so.
    barred = ("**Below the rubric bar — not for the manuscript.** Rubric loop 1 scored this "
              "figure below 4 (`RUBRIC_SCORES.md`, \"The adversarial re-score\"); loop 2 fixed "
              "the defect, but the adversarial re-score of loop 2 that rubric §4 requires is "
              "not yet recorded, so it stays barred (ADR-040). ")
    F.save(fig, "si_null_controls", inputs=inputs, script=SCRIPT, panel_of="SI",
           legend=barred + legend)


def main() -> int:
    if "--check" in sys.argv:
        stale = F.check_manifest()
        thin = F.check_legends()
        print("stale figures:", stale or "none")
        print("legends missing n or prevalence (FR-027):", thin or "none")
        return 1 if (stale or thin) else 0
    for f in (fig_dataset, fig_chemical_space, si_umap_sweep, si_lcmc_trace, si_shepard, si_leakage,
              fig_similarity_floor, si_null_controls):
        f()
        print("drew", f.__name__, flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
