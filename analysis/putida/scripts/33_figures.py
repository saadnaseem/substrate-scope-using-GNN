#!/usr/bin/env python
"""Spec 032 figures -- the model comparison -- from committed artefacts only (TG-07; FR-025 … FR-030).

  fig_model_comparison     headline models, AUROC + CI, both variants, beside the no-molecule prior (main)
  fig_roc_pr               ROC and PR curves, pooled out-of-fold, both variants (main)
  fig_pairwise             paired AUROC differences with BCa CIs; primary comparison marked (main)
  fig_confound             every structural model: combined vs Biolog-only, against the prior (main)
  fig_similarity_stratified AUROC by similarity to training, with CIs (main)
  fig_subgroup_deltas      D-MPNN minus baselines by ring/acyclic subgroup and similarity bin (main)
  fig_calibration          reliability curves, D-MPNN raw / Platt and the best descriptor model (main)
  fig_importance           descriptor importance by correlation cluster, TreeSHAP vs LOCO (main)
  si_split_types           AUROC under every split type (SI)
  si_uncertainty           ensemble uncertainty vs error; seed vs repeat variance (SI)
  si_nulls                 label-permutation nulls for each family (SI)

A figure whose inputs do not exist is skipped with a message, never drawn from partial data.
Usage:  python analysis/putida/scripts/33_figures.py [--check]
"""

from __future__ import annotations

import json
import textwrap
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import OUT_DIR, PRIMARY_SPLIT, SPLIT_TYPES  # noqa: E402
from _common import out_path  # noqa: E402  (ADR-034 version resolver)
import _figlib as F  # noqa: E402
from _figlib import plt  # noqa: E402

SCRIPT = "analysis/putida/scripts/33_figures.py"
FOLDS = "5x5 repeated stratified group CV (seeds 20261011-20261015)"
BOOT = "95% CIs: 2,000 class-stratified bootstrap resamples of compounds (seed 20261011)"
VN = {"combined": "Combined", "biolog_only": "Biolog-only"}
NICE = {"dmpnn_rdkit": "D-MPNN + RDKit 2D", "dmpnn_graph": "D-MPNN graph only", "knn_nested_best": "kNN similarity (nested)",
        "lr_rdkit2d": "logistic, RDKit 2D", "gbm_ecfp4": "LightGBM, ECFP4", "ag_rdkit2d": "AutoGluon, RDKit 2D", "ag_nested_best": "AutoGluon, nested rung",
        "ag_morfeus3d": "AutoGluon, Morfeus 3D", "ag_combined": "AutoGluon, 2D + 3D",
        "ag_morfeus3d_neutral": "AutoGluon, 3D neutral (ablation)", "ag_morfeus3d_minconf": "AutoGluon, 3D min-conf (ablation)",
        "source_prior_3level": "evidence-source prior (no molecule)", "majority_class": "majority class",
        "one_nn_label_copy": "1-NN label copy"}
from _barred import UNSCORED_MODELS, barred_note  # noqa: E402

#: Every headline arm. The AutoGluon rungs are listed, then filtered out by `scorable()`: the
#: ladder scores 3 on reproducibility, and rubric §5 bars a sub-4 deliverable from the
#: manuscript -- which has to mean the figures too, or the number re-enters through a panel.
#: `fig_model_comparison` was drawing AutoGluon RDKit 2D at 0.851, the highest structural AUROC
#: on the combined table, while every report said that value was withheld.
HEADLINE = ["dmpnn_rdkit", "dmpnn_graph", "ag_combined", "ag_morfeus3d", "ag_rdkit2d", "lr_rdkit2d", "gbm_ecfp4",
            "knn_nested_best", "source_prior_3level", "majority_class"]


def scorable(models) -> list:
    """``models`` with every barred arm removed, order preserved."""
    return [m for m in models if m not in UNSCORED_MODELS]


class MainFigureInputMissing(RuntimeError):
    """Raised when a main-text figure's input is absent (it must not silently not exist)."""


def need(*files, main: bool = True):
    """Are these inputs present? Abort instead of skipping when the figure is main-text.

    `run_all.sh` does not read this script's stdout, so a printed "skip" meant a main-text
    figure could quietly fail to be drawn and the run would still look clean. An SI figure
    whose upstream step has not been run is a legitimate skip; a main-text one is not.
    """
    missing = [f for f in files if not (out_path(f)).is_file() or (out_path(f)).stat().st_size < 5]
    if missing and main:
        raise MainFigureInputMissing(
            f"main-text figure input(s) missing: {missing}. Run the step that writes them "
            "before 33_figures.py, or mark the figure as SI with need(..., main=False).")
    if missing:
        print("  skip (SI figure): missing", missing)
        return False
    return True


def fam_color(family):
    return F.FAMILY.get(family, F.INK_3)


def ds(v):
    d = pd.read_csv(out_path(f"dataset_{v}.csv"))
    return len(d), d.activity.mean()


def best_desc(met):
    """The AutoML arm: the nested one (rung chosen per outer fold on AutoGluon's inner score).

    Fixed in advance rather than picked here by outer AUROC, which would be selection on test.
    """
    return "ag_nested_best" if "ag_nested_best" in set(met.model) else None


def fig_model_comparison():
    if not need("metrics_all_models.csv"):
        return
    met = pd.read_csv(out_path("metrics_all_models.csv"))
    met = met[met.split_type == PRIMARY_SPLIT]
    models = scorable([m for m in HEADLINE if m in set(met.model)])
    fig, axes = plt.subplots(1, 2, figsize=(7.2, 0.33 * len(models) + 1.3), sharey=True)
    for ax, v in zip(axes, VN):
        mv = met[met.variant == v].set_index("model")
        pri = mv.loc["source_prior_3level"]
        ax.axvspan(pri.auroc_ci_low, pri.auroc_ci_high, facecolor="#f0efec", hatch="////", edgecolor="#d6d5cf", lw=0, zorder=0)
        ax.axvline(0.5, color=F.INK_3, lw=0.8)
        y = np.arange(len(models))[::-1]
        for yy, m in zip(y, models):
            if m not in mv.index:
                continue
            r = mv.loc[m]
            col = fam_color(r.family)
            ax.plot([r.auroc_ci_low, r.auroc_ci_high], [yy, yy], color=col, lw=1.6, solid_capstyle="round")
            conf = r.get("confounded") is True or r.get("confounded") == "True"
            ax.plot(r.auroc, yy, "o", ms=6, mfc="white" if conf else col, mec=col, mew=1.4)
            ax.text(1.0, yy, f"{r.auroc:.3f}", fontsize=6.5, va="center", ha="right", color=F.INK_2)
        n, prev = ds(v)
        ax.set_xlim(0.35, 1.0)
        ax.set_xlabel("AUROC (pooled out-of-fold, mean of 5 repeats)")
        ax.set_title(f"{VN[v]} (n={n}, prevalence {prev:.2f})", loc="left")
    axes[0].set_yticks(np.arange(len(models))[::-1], [NICE[m] for m in models], fontsize=7)
    from matplotlib.lines import Line2D
    fig.legend(handles=[Line2D([], [], marker="o", ls="", color=F.FAMILY[f], label=l) for f, l in
                        (("dmpnn", "D-MPNN"), ("descriptor", "descriptor models"), ("similarity", "similarity floor"))]
               + [Line2D([], [], marker="o", ls="", mfc="white", mec=F.INK_2, label="confounded (inside prior CI)")],
               loc="lower center", ncol=4, bbox_to_anchor=(0.5, -0.06))
    fig.tight_layout(rect=(0, 0.05, 1, 1))
    F.save(fig, "fig_model_comparison", inputs=[out_path("metrics_all_models.csv")], script=SCRIPT,
           legend=("Markers are the **pooled out-of-fold AUROC within each repeat, averaged over the 5 repeats** (`auroc` in `out/metrics_all_models.v2.csv`), which is what the bootstrap CI is computed on. The per-fold mean is a different estimator and is in the same table as `auroc_fold_mean`, with their difference as `auroc_pooling_gap`. The AutoGluon rungs are **not drawn**: the ladder scores 3 on reproducibility (`RUBRIC_SCORES.md`; its fits ignored their seed), and rubric §5 bars a deliverable below 4 from the manuscript, figures included. Their values stay in `out/metrics_all_models.v2.csv`. "
                   f"Every headline model on the identical committed folds: random stratified group split (primary), {FOLDS}; "
                   f"{BOOT}. Hatched band: 95% CI of the evidence-source prior, which sees only which assay reported the "
                   "compound. Open markers: point estimate inside that band (confounded, tech-stack §7.14). The D-MPNN "
                   "runs 20 TPE trials and a 5-member ensemble; the kNN 64 inner-selected candidates. **The inner loops "
                   "are not matched:** the D-MPNN's 20 trials were scored "
                   "on a single grouped 80/20 inner split, while the kNN, logistic and LightGBM arms selected on 5-fold "
                   "inner CV (ADR-024), so the D-MPNN's selection is the noisier of the two. Feature budgets are matched "
                   "only for the RDKit-2D arms (D-MPNN + 200 RDKit-2D descriptors = the logistic arm's 200 features); "
                   "the kNN arms use 2048-bit fingerprints, so "
                   "those rows are not feature-budget comparable."))


# Rubric 2: a figure must stay legible in greyscale and must not encode meaning by colour
# alone. Wherever several models share one axis, the series carry their own dash pattern and
# marker as well as their family colour, in plotting order, and the legend names the style.
SERIES_DASH = ("-", (0, (5, 1.6)), (0, (1, 1.3)), (0, (6, 1.4, 1, 1.4)), (0, (3, 1.2, 1, 1.2, 1, 1.2)))
SERIES_MARKER = ("o", "s", "^", "D", "v")
DASH_NAMES = ("solid", "long-dashed", "dotted", "dash-dotted", "dash-dot-dotted")
MARKER_NAMES = ("circles", "squares", "triangles", "diamonds", "down-triangles")


def style_key(models, nice, marker=True) -> str:
    """"solid circles X, long-dashed squares Y, ..." -- the legend's greyscale key."""
    return ", ".join(
        f"{DASH_NAMES[i % len(DASH_NAMES)]}"
        + (f" {MARKER_NAMES[i % len(MARKER_NAMES)]}" if marker else "")
        + f" {nice.get(m, m)}" for i, m in enumerate(models))


def ci(r, m="auroc"):
    """point [lo, hi] from a metrics row, in the same form the reports use."""
    return f"{r[m]:.3f} [{r[m + '_ci_low']:.3f}, {r[m + '_ci_high']:.3f}]"


def fig_roc_pr():
    if not need("oof_all_models.csv.gz", "metrics_all_models.csv"):
        return
    oof = pd.read_csv(out_path("oof_all_models.csv.gz"))
    met = pd.read_csv(out_path("metrics_all_models.csv"))
    bd = best_desc(met)
    models = scorable([m for m in ("dmpnn_rdkit", bd, "knn_nested_best", "source_prior_3level") if m])
    fam = dict(zip(met.model, met.family))
    from sklearn.metrics import precision_recall_curve, roc_curve
    fig, axes = plt.subplots(2, 2, figsize=(7.2, 6.2))
    for row, v in enumerate(VN):
        for m in models:
            g = oof[(oof.model == m) & (oof.variant == v) & (oof.split_type == PRIMARY_SPLIT)]
            if g.empty:
                continue
            col = fam_color(fam[m])
            # Rubric 2: a figure must not encode meaning by colour alone, and must stay
            # legible in greyscale. Four curves sharing one line style were distinguishable
            # only by hue; each model now carries its own dash pattern, named in the legend.
            ls = SERIES_DASH[models.index(m) % len(SERIES_DASH)]
            fpr, tpr, _ = roc_curve(g.y_true, g.y_score)
            axes[row, 0].plot(fpr, tpr, color=col, ls=ls, lw=1.6, label=NICE[m])
            p, r, _ = precision_recall_curve(g.y_true, g.y_score)
            axes[row, 1].plot(r, p, color=col, ls=ls, lw=1.6, label=NICE[m])
        n, prev = ds(v)
        axes[row, 0].plot([0, 1], [0, 1], color=F.INK_3, lw=0.8)
        axes[row, 1].axhline(prev, color=F.INK_3, lw=0.8)
        axes[row, 0].set(xlabel="false-positive rate", ylabel="true-positive rate")
        axes[row, 1].set(xlabel="recall", ylabel="precision", ylim=(0, 1.02))
        axes[row, 0].set_title(f"{VN[v]} ROC (n={n})", loc="left")
        axes[row, 1].set_title(f"{VN[v]} precision-recall (prevalence {prev:.2f})", loc="left")
        F.panel_label(axes[row, 0], "ac"[row])
        F.panel_label(axes[row, 1], "bd"[row])
        # Rubric 2: "error bars or intervals are present wherever a quantity is estimated".
        # The curves are estimates and carried no interval at all -- the CIs sat in the metrics
        # table while every other estimate figure in this set draws its own. Each panel now
        # states the summary statistic it integrates, with its 95% bootstrap interval.
        for k, (metric, lab) in enumerate((("auroc", "AUROC"), ("auprc", "AUPRC"))):
            lines = []
            for m in models:
                r = met[(met.model == m) & (met.variant == v) & (met.split_type == PRIMARY_SPLIT)]
                if len(r):
                    lines.append(f"{NICE.get(m, m)}: {lab} {ci(r.iloc[0], metric)}")
            if lines:
                axes[row, k].text(0.985, 0.03, "\n".join(lines), transform=axes[row, k].transAxes,
                                  ha="right", va="bottom", fontsize=5.2, color=F.INK_2,
                                  linespacing=1.35)
    axes[0, 0].legend(loc="upper left", fontsize=6.5)
    fig.tight_layout()
    F.save(fig, "fig_roc_pr", inputs=[out_path("oof_all_models.csv.gz"), out_path("metrics_all_models.csv")], script=SCRIPT,
           legend=("The AutoGluon rungs are **not drawn**: the ladder scores 3 on reproducibility (`RUBRIC_SCORES.md`; its fits ignored their seed), and rubric §5 bars a deliverable below 4 from the manuscript, figures included. Their values stay in `out/metrics_all_models.v2.csv`. "
                   "**Below the rubric bar — not for the manuscript.** Rubric loop 1 scored this figure below 4 (`RUBRIC_SCORES.md`, \"The adversarial re-score\"); loop 2 fixed the defect, but the adversarial re-score of loop 2 that rubric §4 requires is not yet recorded, so it stays barred (ADR-040). " 
                   "ROC and precision-recall curves from out-of-fold predictions pooled over the 5 repeats (each compound "
                   f"appears once per repeat), random stratified group split, {FOLDS}. Grey: chance (ROC diagonal; PR "
                   "line at prevalence). The descriptor curve is the nested AutoML arm "
                   f"({NICE.get(bd, bd)}: in each outer fold, the pH 7 AutoGluon rung with the best inner "
                   "validation score), an arm the reports mark unscored. Each panel states every curve's "
                   "AUROC or AUPRC with its 95% bootstrap interval, so the estimates carry their "
                   "uncertainty in the figure rather than only in the table. **On the combined "
                   "panels the no-molecule prior is not beaten**: its AUROC interval contains "
                   "every model's and its AUPRC is the highest of the four, which is what makes "
                   "that table confounded (ADR-023); the Biolog-only panels are the de-confounded "
                   "reading. Each curve carries its own dash pattern, so the panels read in "
                   "greyscale and colour is never the only cue: "
                   + style_key(models, NICE, marker=False)
                   + ". AUROC and AUPRC with 95% CIs "
                   "(2,000 class-stratified bootstrap resamples, seed 20261011) are in out/metrics_all_models.v2.csv. Pooling across folds can depress AUROC for "
                   "scores that are constant within a fold (Forman & Scholz 2010, doi:10.1145/1882471.1882479)."))


def fig_pairwise():
    if not need("pairwise_tests.csv"):
        return
    pw = pd.read_csv(out_path("pairwise_tests.csv"))
    pw = pw[pw.split_type == PRIMARY_SPLIT]
    qs = list(dict.fromkeys(pw.question))
    fig, axes = plt.subplots(1, 2, figsize=(7.6, 0.36 * len(qs) + 1.4), sharey=True, sharex=True)
    for ax, v in zip(axes, VN):
        g = pw[pw.variant == v].set_index("question")
        y = np.arange(len(qs))[::-1]
        ax.axvline(0, color=F.INK_3, lw=0.8)
        for yy, q in zip(y, qs):
            if q not in g.index:
                continue
            r = g.loc[q]
            prim = str(r.role).startswith("PRIMARY")
            sig = r.delta_ci_low_bca > 0 or r.delta_ci_high_bca < 0
            col = F.INK if (prim or sig) else F.NEUTRAL
            ax.plot([r.delta_ci_low_bca, r.delta_ci_high_bca], [yy, yy], color=col, lw=2.2 if prim else 1.5)
            ax.plot(r.delta_auroc, yy, "D" if prim else "o", ms=6 if prim else 4.5, color=col, mec="white", mew=0.6)
            ax.text(1.02, yy, f"q={r.bootstrap_p_bh:.3f}", transform=ax.get_yaxis_transform(), fontsize=6, ha="left",
                    va="center", color=F.INK_2, clip_on=False)
        ax.set_xlabel("ΔAUROC (A − B), 95% BCa CI")
        ax.set_title(VN[v], loc="left")
    axes[0].set_yticks(np.arange(len(qs))[::-1], [q for q in qs], fontsize=6.8)
    fig.tight_layout(w_pad=3.5)
    F.save(fig, "fig_pairwise", inputs=[out_path("pairwise_tests.csv")], script=SCRIPT,
           legend=("Paired differences in repeat-averaged AUROC on shared out-of-fold predictions (random stratified group "
                   f"split, {FOLDS}): class-stratified paired bootstrap over compounds, B = 2,000 (seed 20261011), BCa "
                   "interval. Diamond: the pre-registered primary comparison (D-MPNN + RDKit vs nested kNN, combined; "
                   "sdd/specs/032 plan §1). Dark: CI excludes 0; light grey: CI spans 0. "
                   "q: Benjamini–Hochberg-adjusted bootstrap p across the full comparison grid (all variants and split "
                   "types). Nadeau–Bengio corrected t-tests are in out/pairwise_tests.v2.csv."))


def fig_confound():
    if not need("metrics_all_models.csv"):
        return
    met = pd.read_csv(out_path("metrics_all_models.csv"))
    met = met[met.split_type == PRIMARY_SPLIT]
    models = scorable([m for m in HEADLINE if m in set(met.model) and m != "majority_class"])
    fig, ax = plt.subplots(figsize=(5.6, 0.34 * len(models) + 1.2))
    y = np.arange(len(models))[::-1]
    for yy, m in zip(y, models):
        a = met[(met.model == m) & (met.variant == "combined")]
        b = met[(met.model == m) & (met.variant == "biolog_only")]
        if a.empty or b.empty:
            continue
        col = fam_color(a.family.iloc[0])
        ax.plot([b.auroc.item(), a.auroc.item()], [yy, yy], color=F.GRID, lw=3, zorder=1)
        # The figure's claim is that the prior reaches the level of the structural models.
        # That is a claim about overlap, so it cannot be read off point estimates alone.
        for row, mark, kw in ((a, "o", dict(color=col)),
                              (b, "s", dict(mfc="white", mec=col, mew=1.4))):
            ax.errorbar(row.auroc.item(), yy,
                        xerr=[[row.auroc.item() - row.auroc_ci_low.item()],
                              [row.auroc_ci_high.item() - row.auroc.item()]],
                        fmt=mark, ms=6, zorder=2, elinewidth=0.9, capsize=2,
                        ecolor=col, **kw)
    prior = met[(met.model == "source_prior_3level") & (met.variant == "combined")]
    if not prior.empty:
        ax.axvspan(prior.auroc_ci_low.item(), prior.auroc_ci_high.item(), color=F.GRID, alpha=0.45,
                   zorder=0, label="no-molecule prior, 95% CI (combined)")
        ax.axvline(prior.auroc.item(), color=F.INK_2, lw=0.9, ls=":", zorder=1)
    ax.axvline(0.5, color=F.INK_3, lw=0.8)
    ax.set_yticks(y, [NICE[m] for m in models], fontsize=7)
    ax.set_xlabel("AUROC, random split")
    from matplotlib.lines import Line2D
    from matplotlib.patches import Patch
    ax.legend(handles=[Line2D([], [], marker="o", ls="", color=F.INK_2, label="combined (n=226, prev 0.50)"),
                       Line2D([], [], marker="s", ls="", mfc="white", mec=F.INK_2, label="Biolog-only (n=172, prev 0.30)"),
                       Patch(facecolor=F.GRID, alpha=0.45, label="no-molecule prior 95% CI (combined)")],
              loc="upper center", bbox_to_anchor=(0.45, -0.22), ncol=2, fontsize=6.8)
    ax.set_xlim(0.45, 0.95)
    ax.set_title("What survives when the positive-only source is removed", loc="left")
    fig.tight_layout()
    F.save(fig, "fig_confound", inputs=[out_path("metrics_all_models.csv")], script=SCRIPT,
           legend=("The AutoGluon rungs are **not drawn**: the ladder scores 3 on reproducibility (`RUBRIC_SCORES.md`; its fits ignored their seed), and rubric §5 bars a deliverable below 4 from the manuscript, figures included. Their values stay in `out/metrics_all_models.v2.csv`. "
                   "The evidence-source confound. Each model's AUROC on the combined table (filled) and on the Biolog-only "
                   "subset (open), where every compound comes from one assay and the no-molecule prior is uninformative by "
                   f"construction. Random stratified group split, {FOLDS} (5 outer folds per repeat). Horizontal bars are 95% CIs from "
                   "2,000 class-stratified bootstrap resamples of compounds (seed 20261011); the shaded band is the "
                   "no-molecule prior's own 95% CI on the combined table (0.779-0.880, dotted line at its point "
                   "estimate 0.831). On the combined table the prior alone (it knows only whether the Fitness Browser, "
                   "which records growth only, reported the compound) reaches the level of the structural models -- "
                   "every filled marker lies inside that band -- and the drop to the Biolog-only point is an "
                   "**upper bound** on the share of apparent performance that the assembly of the dataset supplies "
                   "(ADR-023). Only an upper bound, because the two points are not the same cohort: Biolog-only "
                   "drops 54 compounds and its prevalence is 0.302 against 0.496, so part of the drop is the "
                   "smaller, less balanced task rather than the confound. **The tuning budgets behind these "
                   "markers are not matched** (tech-stack 7.6; the `tuning_budget` column of "
                   "`out/metrics_all_models.v2.csv` records each): the D-MPNN's 20 TPE trials were scored on a "
                   "single grouped 80/20 inner split, while the kNN, logistic and LightGBM arms selected on "
                   "5-fold inner CV. A gap "
                   "between two markers is therefore a gap between pipelines as configured, not between "
                   "representations at equal tuning effort."))


def fig_similarity_stratified():
    if not need("stratified_by_similarity.csv"):
        return
    s = pd.read_csv(out_path("stratified_by_similarity.csv"))
    s = s[(s.split_type == PRIMARY_SPLIT)]
    models = scorable([m for m in ("dmpnn_rdkit", "ag_combined", "lr_rdkit2d", "knn_nested_best", "source_prior_3level") if m in set(s.model)])
    met = pd.read_csv(out_path("metrics_all_models.csv"))
    fam = dict(zip(met.model, met.family))
    bins = ["[0,0.3)", "[0.3,0.5)", "[0.5,0.7)", "[0.7,1]"]
    fig, axes = plt.subplots(1, 2, figsize=(7.2, 3.0), sharey=True)
    for ax, v in zip(axes, VN):
        for i, m in enumerate(models):
            g = s[(s.model == m) & (s.variant == v)].set_index("group").reindex(bins)
            x = np.arange(len(bins)) + (i - len(models) / 2) * 0.07
            col = fam_color(fam.get(m))
            ax.plot(x, g.auroc, marker=SERIES_MARKER[i % len(SERIES_MARKER)], color=col, ms=4, lw=1.3,
                    label=NICE[m], ls=SERIES_DASH[i % len(SERIES_DASH)])
            ax.vlines(x, g.auroc_ci_low, g.auroc_ci_high, color=col, lw=1.0, alpha=0.8)
        g0 = s[(s.model == models[0]) & (s.variant == v)].set_index("group").reindex(bins)
        ax.set_xticks(range(len(bins)), [f"{b}\nn={int(n) if np.isfinite(n) else 0}" for b, n in zip(bins, g0.n_compounds)], fontsize=6.8)
        ax.axhline(0.5, color=F.INK_3, lw=0.8)
        ax.set_xlabel("max ECFP4-count similarity to the training fold")
        ax.set_title(VN[v], loc="left")
    axes[0].set_ylabel("AUROC within bin")
    axes[0].legend(fontsize=6.3, loc="lower right")
    fig.tight_layout()
    # Each point is a bin, not the table: a bin of 6 compounds must not be read against the
    # table's n. The per-bin counts are in the artefact, so the legend quotes those.
    _cs = (s[s.model == models[0]]
           .assign(group=lambda d: d.variant.str.replace("_", "-") + " " + d.group))
    F.save(fig, "fig_similarity_stratified", inputs=[out_path("stratified_by_similarity.csv"), out_path("metrics_all_models.csv")],
           script=SCRIPT, cohort=F.subset_cohort(_cs, what="similarity bins"), legend=("The AutoGluon rungs are **not drawn**: the ladder scores 3 on reproducibility (`RUBRIC_SCORES.md`; its fits ignored their seed), and rubric §5 bars a deliverable below 4 from the manuscript, figures included. Their values stay in `out/metrics_all_models.v2.csv`. "
                   "**Below the rubric bar — not for the manuscript.** Rubric loop 1 scored this figure below 4 (`RUBRIC_SCORES.md`, \"The adversarial re-score\"); loop 2 fixed the defect, but the adversarial re-score of loop 2 that rubric §4 requires is not yet recorded, so it stays barred (ADR-040). " 
                   "Series carry their own dash pattern and marker as well as their family colour, so the "
                   f"panel reads in greyscale: {style_key(models, NICE)}. "
                   "Performance binned by each held-out compound's maximum similarity to its own training fold "
                                  "(ECFP4 counts, 2048, achiral, MinMax). n under each bin: distinct compounds (a compound's "
                                  f"bin can differ between repeats). Random stratified group split, {FOLDS}; {BOOT}. Bins with "
                                  "few compounds, especially below 0.3, have wide or undefined intervals."))


def fig_subgroup_deltas():
    if not need("subgroup_deltas.csv"):
        return
    d = pd.read_csv(out_path("subgroup_deltas.csv"))
    if d.empty:
        print("  skip: no deltas")
        return
    order = [("all", "all"), ("ring_containing", "acyclic"), ("ring_containing", "ring_containing"),
             ("similarity_bin", "[0.3,0.5)"), ("similarity_bin", "[0.5,0.7)"), ("similarity_bin", "[0.7,1]")]
    bases = [b for b in ("knn_nested_best", "lr_rdkit2d", "source_prior_3level") if b in set(d.model_b)]
    fig, axes = plt.subplots(1, 2, figsize=(7.2, 3.2), sharey=True)
    for ax, v in zip(axes, VN):
        y0 = np.arange(len(order))[::-1]
        for i, b in enumerate(bases):
            g = d[(d.variant == v) & (d.model_b == b)].set_index(["grouping", "group"])
            col = (F.FAMILY["similarity"], F.FAMILY["descriptor"], F.NEUTRAL)[i]
            for yy, key in zip(y0, order):
                if key not in g.index:
                    continue
                r = g.loc[key]
                yv = yy + (i - 1) * 0.22
                ax.plot([r.ci_low, r.ci_high], [yv, yv], color=col, lw=1.4)
                ax.plot(r.delta_auroc, yv, "o", color=col, ms=4.5, label=f"− {NICE[b]}" if yy == y0[0] else None)
        ax.axvline(0, color=F.INK_3, lw=0.8)
        ax.set_title(f"{VN[v]}: D-MPNN + RDKit minus …", loc="left")
        ax.set_xlabel("ΔAUROC, paired bootstrap 95% CI")
    lab = {"all": "all compounds", "acyclic": "acyclic", "ring_containing": "ring-containing",
           "[0.3,0.5)": "similarity 0.3-0.5", "[0.5,0.7)": "similarity 0.5-0.7", "[0.7,1]": "similarity ≥ 0.7"}
    axes[0].set_yticks(np.arange(len(order))[::-1], [lab[k[1]] for k in order], fontsize=7)
    axes[0].legend(fontsize=6.3, loc="lower left")
    fig.tight_layout()
    sub = pd.read_csv(out_path("annotations_putida.csv"))
    cnt = sub.groupby(["variant", "subgroup_ring"]).activity.agg(["size", "mean"]).round(2)
    # Same reason as the stratified figure: every row is a subgroup, so the legend gives each
    # subgroup's own n and prevalence rather than the table's.
    _ss = (d[d.model_b == bases[0]]
           .assign(group=lambda f: f.variant.str.replace("_", "-") + " " + f.group))
    F.save(fig, "fig_subgroup_deltas", inputs=[out_path("subgroup_deltas.csv"), out_path("annotations_putida.csv")], script=SCRIPT,
           cohort=F.subset_cohort(_ss, what="subgroups"),
           legend=("Where the D-MPNN's margin lies (spec 032 FR-009a/b): AUROC difference between D-MPNN + RDKit and each "
                   "baseline, overall, by ring-containing vs acyclic, and by similarity-to-training bin. Random stratified "
                   f"group split, {FOLDS}; paired class-stratified bootstrap over compounds, B = 2,000 (seed 20261011). "
                   "Subgroup sizes (n, prevalence): " + "; ".join(f"{v} {g} {int(r['size'])}, {r['mean']}" for (v, g), r in cnt.iterrows())
                   + ". The ring/acyclic subgroups partition the table; the **similarity bins do not** "
                   "— a compound's maximum similarity to its training fold changes with the fold, so a "
                   "compound falls in different bins across the 5 repeats and the bin sizes sum to more "
                   "than n. Intervals are uncorrected across the cells shown. Subgroup results are "
                   "**pre-registered secondaries** (plan.md §1 names \"subgroup and similarity-bin "
                   "differences (FR-009a/b)\"), not post hoc, but they are still secondary and are not "
                   "generalised beyond their own subgroup "
                   "(FR-009c)."))


def wilson(k: float, n: float, z: float = 1.96) -> tuple[float, float]:
    """Wilson score interval for an observed rate.

    Reliability-diagram bins hold very different numbers of compounds -- on the Biolog-only
    panel some hold one or two -- and a bare point makes a bin of 1 look like the same
    evidence as a bin of 40. Wilson rather than normal-approximation because it stays inside
    [0, 1] and behaves at rates of 0 and 1, which is exactly where the sparse bins sit.
    """
    if n <= 0:
        return (np.nan, np.nan)
    phat, d = k / n, 1 + z**2 / n
    centre = (phat + z**2 / (2 * n)) / d
    half = z * np.sqrt(phat * (1 - phat) / n + z**2 / (4 * n**2)) / d
    return (max(0.0, centre - half), min(1.0, centre + half))


def fig_calibration():
    if not need("calibration_dmpnn.csv", "calibration_dmpnn_summary.csv"):
        return
    c = pd.read_csv(out_path("calibration_dmpnn.csv"))
    cd = pd.read_csv(out_path("calibration_descriptors.csv")) if (out_path("calibration_descriptors.csv")).is_file() else None
    MIN_BIN_N = 10   # below this a bin is one or two compounds per repeat; flagged in the legend
    sparse: dict[str, set[int]] = {}   # per panel: bins are sparse in one variant, not both
    fig, axes = plt.subplots(1, 2, figsize=(7.2, 3.3), sharey=True)
    for ax, v in zip(axes, VN):
        ax.plot([0, 1], [0, 1], color=F.INK_3, lw=0.8)
        for kind, ls in (("raw", "--"), ("platt", "-")):
            g = c[(c.model == "dmpnn_rdkit") & (c.variant == v) & (c.split_type == PRIMARY_SPLIT) & (c.calibration == kind)]
            agg = g.groupby("bin").apply(lambda x: pd.Series(dict(p=np.average(x.mean_predicted.fillna(0), weights=x.n + 1e-9),
                                                                 o=np.average(x.observed_rate.fillna(0), weights=x.n + 1e-9),
                                                                 n=x.n.sum())), include_groups=False)
            agg = agg[agg.n > 0]
            lo, hi = zip(*[wilson(o * n, n) for o, n in zip(agg.o, agg.n)])
            ax.errorbar(agg.p, agg.o, yerr=[agg.o - np.array(lo), np.array(hi) - agg.o],
                        ls=ls, marker="o", ms=3.5, color=F.FAMILY["dmpnn"], elinewidth=0.8,
                        capsize=1.5, ecolor=F.FAMILY["dmpnn"], alpha=0.95,
                        label=f"D-MPNN {'Platt (inner-fold fit)' if kind == 'platt' else 'raw'}")
            sparse.setdefault(VN[v], set()).update(int(b) for b, n in zip(agg.index, agg.n) if n < MIN_BIN_N)
        if cd is not None:
            g = cd[cd.variant == v]
            agg = g.groupby("bin").apply(lambda x: pd.Series(dict(p=np.average(x.mean_predicted.fillna(0), weights=x.n + 1e-9),
                                                                 o=np.average(x.observed_rate.fillna(0), weights=x.n + 1e-9),
                                                                 n=x.n.sum())), include_groups=False)
            agg = agg[agg.n > 0]
            lo, hi = zip(*[wilson(o * n, n) for o, n in zip(agg.o, agg.n)])
            ax.errorbar(agg.p, agg.o, yerr=[agg.o - np.array(lo), np.array(hi) - agg.o],
                        ls="-", marker="s", ms=3.5, color=F.FAMILY["descriptor"], elinewidth=0.8,
                        capsize=1.5, ecolor=F.FAMILY["descriptor"], alpha=0.95,
                        label=f"{NICE.get(g.model.iloc[0], 'descriptor')}")
            sparse.setdefault(VN[v], set()).update(int(b) for b, n in zip(agg.index, agg.n) if n < MIN_BIN_N)
        n, prev = ds(v)
        ax.set(xlabel="mean predicted probability", xlim=(0, 1), ylim=(0, 1))
        ax.set_title(f"{VN[v]} (n={n}, prevalence {prev:.2f})", loc="left")
        ax.legend(fontsize=6.3, loc="upper left")
    axes[0].set_ylabel("observed growth rate")
    fig.tight_layout()
    def _bins(bs):
        sb = sorted(bs)
        return (f"bin {sb[0]}" if len(sb) == 1 else
                f"bins {sb[0]}-{sb[-1]}" if sb == list(range(sb[0], sb[-1] + 1)) else
                "bins " + ", ".join(str(b) for b in sb))
    _sparse = {p: bs for p, bs in sparse.items() if bs}
    sparse_note = ("The widest intervals are in bins holding fewer than "
                   f"{MIN_BIN_N} predictions per curve, which should not be read as miscalibration: "
                   + "; ".join(f"{p}: {_bins(bs)}" for p, bs in _sparse.items()) + "."
                   if _sparse else f"Every bin holds at least {MIN_BIN_N} predictions.")
    cal_inputs = [out_path("calibration_dmpnn.csv")]
    # The descriptor curve is drawn from this table, so it must be hashed as well or
    # `09_figures.py --check` cannot tell when that curve goes stale.
    if cd is not None:
        cal_inputs += [out_path("calibration_descriptors.csv")]
    F.save(fig, "fig_calibration", inputs=cal_inputs,
           script=SCRIPT, legend=("Reliability curves (10 equal-width bins, pooled over 5 repeats) on out-of-fold predictions, "
                                  f"random stratified group split, {FOLDS}. Platt scaling was fitted in every outer fold on that "
                                  "fold's inner-validation compounds only and applied to the held-out fold. No ECE or Brier "
                                  "value is printed: no bootstrap interval was computed for them (tables: "
                                  "out/calibration_dmpnn_summary.csv, out/calibration_descriptors_summary.csv). "
                                  "Markers are bin means pooled over repeats; error bars are 95% Wilson score intervals "
                                  "on the observed rate in each bin, so a bin holding one or two compounds is visibly "
                                  "wider than a well-populated one. " + sparse_note + " The diagonal is perfect "
                                  "calibration."))


def fig_importance():
    if not need("importance_shap.csv", "importance_loco.csv", "importance_agreement.csv"):
        return
    sh = pd.read_csv(out_path("importance_shap.csv"))
    lo = pd.read_csv(out_path("importance_loco.csv"))
    ag = pd.read_csv(out_path("importance_agreement.csv"))
    fig, axes = plt.subplots(2, 2, figsize=(7.4, 6.0))
    for row, v in enumerate(VN):
        s = sh[(sh.feature_set == "combined") & (sh.variant == v)].head(10)[::-1]
        l = lo[(lo.feature_set == "combined") & (lo.variant == v)].head(10)[::-1]
        axes[row, 0].barh(s.cluster_label, s.shap_cluster_importance, xerr=s.shap_cluster_importance_sd, color=F.FAMILY["descriptor"],
                          height=0.6, error_kw=dict(ecolor=F.INK_3, lw=0.8))
        axes[row, 1].barh(l.cluster_label, l.auroc_drop_mean, xerr=l.auroc_drop_sd, color=F.SEQ[4], height=0.6,
                          error_kw=dict(ecolor=F.INK_3, lw=0.8))
        axes[row, 1].axvline(0, color=F.INK_3, lw=0.8)
        a = ag[(ag.feature_set == "combined") & (ag.variant == v)].iloc[0]
        axes[row, 0].set_title(f"{VN[v]}: TreeSHAP, top 10 clusters", loc="left", fontsize=8.5)
        axes[row, 1].set_title(f"LOCO drop (top-10 overlap {a.top_k_overlap}/10, ρ {a.spearman_rank_agreement:.2f})", loc="left", fontsize=8.5)
        axes[row, 0].set_xlabel("mean |SHAP| summed over cluster")
        axes[row, 1].set_xlabel("AUROC lost when the cluster is removed")
        for ax in axes[row]:
            ax.tick_params(axis="y", labelsize=6.3)
            ax.grid(axis="y", visible=False)
    fig.tight_layout()
    F.save(fig, "fig_importance", inputs=[out_path("importance_shap.csv"), out_path("importance_loco.csv"), out_path("importance_agreement.csv")],
           script=SCRIPT, legend=("Importance of descriptor clusters (RDKit-2D + Morfeus-3D features grouped at |Spearman ρ| ≥ 0.8; "
                                  "a label names the cluster's first member and the count of the others) for a fixed-configuration "
                                  "LightGBM on the identical folds (random stratified group split, "
                                  f"{FOLDS}). Left: interventional TreeSHAP on held-out folds (background: 100 training rows). "
                                  "Right: leave-one-cluster-out refits. Bars: mean ± SD over folds / repeats. Where the two "
                                  "rankings disagree, both are reported (out/importance_agreement.csv). Importance describes the "
                                  "model's use of the descriptors, not biochemical mechanism."))


def si_split_types():
    if not need("metrics_all_models.csv", main=False):
        return
    met = pd.read_csv(out_path("metrics_all_models.csv"))
    models = [m for m in ("dmpnn_rdkit", "lr_rdkit2d", "gbm_ecfp4", "knn_nested_best", "source_prior_3level")
              if met[met.model == m].split_type.nunique() >= 3]
    fig, axes = plt.subplots(1, 2, figsize=(7.2, 3.0), sharey=True)
    for ax, v in zip(axes, VN):
        for i, m in enumerate(models):
            g = met[(met.model == m) & (met.variant == v)].set_index("split_type").reindex(list(SPLIT_TYPES))
            x = np.arange(4) + (i - len(models) / 2) * 0.1
            col = fam_color(g.family.dropna().iloc[0])
            mk = SERIES_MARKER[i % len(SERIES_MARKER)]
            ax.errorbar(x, g.auroc, yerr=[g.auroc - g.auroc_ci_low, g.auroc_ci_high - g.auroc], fmt=mk, ms=4, color=col,
                        mfc="white" if m.startswith("source") else col, elinewidth=1, label=NICE[m])
        ax.set_xticks(range(4), ["random\n(primary)", "scaffold\n(ring/no-ring)", "class\nholdout", "Tanimoto\ncluster"], fontsize=7)
        ax.axhline(0.5, color=F.INK_3, lw=0.8)
        ax.set_title(VN[v], loc="left")
    axes[0].set_ylabel("AUROC (95% CI)")
    axes[0].legend(fontsize=6.3, loc="lower left")
    fig.tight_layout()
    F.save(fig, "si_split_types", inputs=[out_path("metrics_all_models.csv")], script=SCRIPT, panel_of="SI",
           legend=(f"AUROC under every committed split type, {FOLDS}, {BOOT}. Series carry their own marker as well "
                   f"as their family colour, so the panel reads in greyscale: {style_key(models, NICE)}; an open "
                   "marker is the no-molecule prior. Scaffold: Bemis-Murcko groups, which on this "
                   "chemotype (67% acyclic, one shared empty scaffold) is a ring vs no-ring partition, not evidence of scaffold "
                   "generalization. Tanimoto cluster: average-linkage clusters cut at ECFP4 distance 0.65, the substantive "
                   "leakage stress test. AutoGluon arms ran on the primary split only (ADR-025) and are not shown."))


def si_uncertainty():
    if not need("uncertainty_dmpnn.csv", "dmpnn_seed_variance.csv", main=False):
        return
    u = pd.read_csv(out_path("uncertainty_dmpnn.csv"))
    sv = pd.read_csv(out_path("dmpnn_seed_variance.csv"))
    fig, axes = plt.subplots(1, 2, figsize=(7.2, 3.0))
    for v, mk in (("combined", "o"), ("biolog_only", "s")):
        g = u[(u.model == "dmpnn_rdkit") & (u.variant == v) & (u.split_type == PRIMARY_SPLIT)].copy()
        g["q"] = pd.qcut(g.ensemble_sd, 8, duplicates="drop")
        a = g.groupby("q", observed=True).agg(sd=("ensemble_sd", "mean"), err=("abs_error", "mean"))
        axes[0].plot(a.sd, a.err, "-" + mk, ms=4, color=F.FAMILY["dmpnn"], mfc="white" if v == "biolog_only" else F.FAMILY["dmpnn"], label=VN[v])
    axes[0].set(xlabel="ensemble SD (5 members), octile mean", ylabel="mean |y − p|")
    axes[0].legend(fontsize=6.8)
    axes[0].set_title("Uncertainty vs error, D-MPNN + RDKit", loc="left", fontsize=8.5)
    s = sv[sv.split_type == PRIMARY_SPLIT]
    labels = [f"{NICE.get(m, m)}\n{VN[v]}" for m, v in zip(s.model, s.variant)]
    x = np.arange(len(s))
    axes[1].bar(x - 0.18, s.seed_sd_auroc_folds_fixed, 0.36, color=F.FAMILY["dmpnn"], label="seed only (folds fixed)")
    axes[1].bar(x + 0.18, s.repeat_sd_auroc, 0.36, color=F.SEQ[2], label="across repeats (folds + seeds)")
    axes[1].set_xticks(x, labels, fontsize=6)
    axes[1].set_ylabel("SD of AUROC")
    axes[1].legend(fontsize=6.3)
    axes[1].grid(axis="x", visible=False)
    axes[1].set_title("Variance components", loc="left", fontsize=8.5)
    fig.tight_layout()
    F.save(fig, "si_uncertainty", inputs=[out_path("uncertainty_dmpnn.csv"), out_path("dmpnn_seed_variance.csv")], script=SCRIPT,
           panel_of="SI", legend=("Left: held-out absolute error against the 5-member ensemble's predictive SD (octiles), D-MPNN "
                                  f"+ RDKit, random stratified group split, {FOLDS}. Right: SD of single-model AUROC across the "
                                  "5 ensemble seeds with folds fixed, against SD of the ensemble's AUROC across repeats. No "
                                  "uncertainty-quantification method is established as consistently superior; the principal "
                                  "comparative study evaluated regression only (Hirschfeld et al. 2020, doi:10.1021/acs.jcim.0c00502)."))


def dmpnn_null_replicated() -> bool:
    """Has the D-MPNN null been reproduced within its declared tolerance (ADR-031)?"""
    f = out_path("dmpnn_null_replication.json")
    return f.is_file() and bool(json.loads(f.read_text()).get("within_tolerance"))


def si_nulls():
    files = {"similarity floor (nested kNN, 1,000 shuffles)": ("permutation_null.csv", None),
             "descriptor: logistic RDKit 2D (100)": ("permutation_null_descriptors.csv", "lr_rdkit2d"),
             "descriptor: LightGBM 2D+3D, AutoGluon proxy (100)": ("permutation_null_descriptors.csv", "lgbm_combined"),
             "D-MPNN + RDKit, per-fold config (50)": ("permutation_null_dmpnn.csv", None)}
    # The D-MPNN panel is drawn only once the null has been shown to replicate. chemprop
    # sets no deterministic algorithms, so that step cannot reproduce its own hashes; the
    # stand-in is a second run under identical seeds inside a declared tolerance
    # (24_dmpnn_controls.py --replicate). Until that artefact exists the deliverable scores 3
    # and rubric §5 keeps it out of the manuscript -- which has to mean the figure too, or
    # the number re-enters through the SI.
    have = {k: v for k, v in files.items()
            if (out_path(v[0])).is_file()
            and (v[0] != "permutation_null_dmpnn.csv" or dmpnn_null_replicated())}
    if not have:
        return
    sums = {"permutation_null.csv": "null_controls_summary.json",
            "permutation_null_descriptors.csv": "permutation_null_descriptors_summary.json",
            "permutation_null_dmpnn.csv": "permutation_null_dmpnn_summary.json"}
    # Rubric D5: every panel names its axes, and the column titles get their own band so
    # they cannot overprint each other (they were drawn at y=1.22 over the panel titles).
    fig, axes = plt.subplots(2, len(have), figsize=(2.15 * len(have) + 0.8, 5.0), squeeze=False)
    inputs = []
    for j, (title, (f, pipe)) in enumerate(have.items()):
        d = pd.read_csv(out_path(f))
        sm = json.loads((out_path(sums[f])).read_text())
        inputs += [out_path(f), out_path(sums[f])]
        for i, v in enumerate(VN):
            ax = axes[i, j]
            g = d[d.variant == v]
            if pipe:
                g = g[g.pipeline == pipe]
            col = "null_auroc" if "null_auroc" in g.columns else "mean_fold_auroc"
            if "shuffle" in g.columns and col == "mean_fold_auroc":
                g = g[g.shuffle >= 0]
            ax.hist(g[col], bins=20, color="#9ec5f4", edgecolor="white", lw=0.4)
            if f == "permutation_null.csv":
                obs, p = sm[v]["observed_auroc_r0"], sm[v]["label_null"]["p"]
            elif f == "permutation_null_dmpnn.csv":
                obs, p = sm[v]["observed_reduced_pipeline"], sm[v]["p"]
            else:
                obs, p = sm[v][pipe]["observed_auroc_r0"], sm[v][pipe]["p"]
            ax.axvline(obs, color=F.INK, lw=1.3)
            # p is discrete: with n shuffles the smallest value the design can report is
            # 1/(n+1). Printing 0.001 or 0.020 without that is printing a design constant as
            # though it were a measurement, so the panel says "= floor" where it is one.
            n_shuf = int(len(g))
            floor = 1.0 / (n_shuf + 1) if n_shuf else float("nan")
            at_floor = " (= floor)" if n_shuf and abs(p - floor) < 1e-9 else ""
            ax.set_title(f"{VN[v]}: obs {obs:.2f}, p={p:.3f}{at_floor}", fontsize=6.8, loc="left")
            ax.tick_params(labelsize=6)
            ax.set_xlabel("AUROC under permuted labels", fontsize=6.4)
            if j == 0:
                ax.set_ylabel("shuffles", fontsize=6.4)
    fig.tight_layout()
    # Column headers go in their own reserved band, wrapped, centred over each column. Drawn
    # into the panel at y=1.22 they ran into each other horizontally and hid the top row's
    # own obs/p line; a reserved band cannot overprint whatever the panels draw.
    fig.subplots_adjust(top=0.82, hspace=0.55)
    for j, title in enumerate(have):
        box = axes[0, j].get_position()
        fig.text(box.x0 + box.width / 2, 0.955, "\n".join(textwrap.wrap(title, 30)),
                 ha="center", va="top", fontsize=6.8, color=F.INK)
    F.save(fig, "si_nulls", inputs=inputs, script=SCRIPT, panel_of="SI",
           legend=("**Below the rubric bar — not for the manuscript.** Rubric loop 1 scored this figure below 4 (`RUBRIC_SCORES.md`, \"The adversarial re-score\"); loop 2 fixed the defect, but the adversarial re-score of loop 2 that rubric §4 requires is not yet recorded, so it stays barred (ADR-040). " 
                   "Label-permutation nulls with the pipeline re-run inside every shuffle. Random stratified group split, "
                   "**repeat-0 folds only, 5 outer folds** (not the full 5x5: a null repeats the whole pipeline per "
                   "shuffle). Shuffle counts and seeds differ by family because their pipelines differ in cost: "
                   "**kNN 1,000 shuffles (seed 20261011)**, full nested selection of fingerprint, chirality and k; "
                   "**logistic and LightGBM 100 shuffles (seed 30150, `manifest_15`)**, the logistic including its "
                   "inner-CV choice of C"
                   + ("; **D-MPNN 50 shuffles (seed 31240, inner seed 31031, `manifest_24`)**. "
                      if dmpnn_null_replicated() else ". ")
                   + "LightGBM on 2D+3D features stands in for AutoGluon, whose full portfolio inside 100 shuffles "
                     "is infeasible on this hardware (ADR-025). "
                   + ("The D-MPNN panel is rubric loop 2 (ADR-031): each outer fold re-runs **its own** selected "
                      "configuration, not one modal configuration pooled across folds, the manifest is written "
                      "during the run, and a second run under the same seeds reproduces the reported quantities "
                      "within the tolerance declared in `out/dmpnn_null_replication.json`. The search is still "
                      "not repeated inside each shuffle (ADR-024), so its p is mildly anti-conservative. "
                      if dmpnn_null_replicated() else
                      "**The D-MPNN has no panel here** (ADR-031): its label-shuffle null was run, but chemprop "
                      "sets no deterministic algorithms and the replication that stands in for hash-level "
                      "determinism (`24_dmpnn_controls.py --replicate`) has not been completed, so the "
                      "deliverable scores 3 and rubric §5 keeps it out. ")
                   + "Black line: the same pipeline on the true labels."))


def main() -> int:
    if "--check" in sys.argv:
        stale = F.check_manifest()
        print("stale figures:", stale or "none")
        return 1 if stale else 0
    for f in (fig_model_comparison, fig_roc_pr, fig_pairwise, fig_confound, fig_similarity_stratified, fig_subgroup_deltas,
              fig_calibration, fig_importance, si_split_types, si_uncertainty, si_nulls):
        print("figure", f.__name__, flush=True)
        f()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
