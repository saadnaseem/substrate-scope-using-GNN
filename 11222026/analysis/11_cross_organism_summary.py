"""Cross-organism summary (spec 003 FR-005, FR-006, FR-010): table, per-fold and pooled metrics, SI figures.

Model cells (two Chemprop, three MORFEUS) come from output/10_cross_organism/cells/. Two baselines are computed here on
the same folds, with no model fitting:
  majority     every test compound gets the training-fold prevalence (per-fold AUROC 0.5)
  plate prior  every test compound gets the training-fold prevalence of its plate group:
               the nutrient category (carbon / nitrogen / phosphorus-sulfur, or a combination) in the
               merged view; the plate (PM1 / PM2A, PM1 / PM2, or both) in the carbon view.

    ~/miniconda3/envs/substrate-gnn/bin/python analysis/11_cross_organism_summary.py [--allow-partial]
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _ckpt import ROOT, cell_done, sha256  # noqa: E402

sys.path.insert(0, str(ROOT.parent / "analysis/putida/scripts"))
from _metrics import auprc, auroc, summarise  # noqa: E402

OUT = Path(os.environ.get("MC_OUT_XORG", ROOT / "output/10_cross_organism"))
DATA = ROOT / "input/cross_organism"
DATASETS = ["S_cerevisiae_merged", "S_cerevisiae_carbon", "E_coli_merged", "E_coli_carbon"]
SPLITS = ("random", "grouped")
SPLIT_LABEL = {"random": "Random split", "grouped": "Tanimoto-cluster split"}
ORG = {"S_cerevisiae": "S. cerevisiae", "E_coli": "E. coli Nissle 1917"}
VIEW = {"merged": "All plates (merged)", "carbon": "Carbon plates only"}
MODELS = ("svm_morfeus", "rf_morfeus", "automl_morfeus", "chemprop_graph", "chemprop_rdkit")
SHOWN = MODELS + ("plate_prior",)
MODEL_LABEL = {"svm_morfeus": "SVM (MORFEUS)", "rf_morfeus": "Random forest (MORFEUS)",
               "automl_morfeus": "AutoML (MORFEUS)",
               "chemprop_graph": "Chemprop (graph)", "chemprop_rdkit": "Chemprop + RDKit 2D",
               "plate_prior": "Plate prior (no molecule)",
               "majority": "Majority class"}
EARLIER = {"S_cerevisiae": dict(auroc=0.753, auprc=0.605, n_test=73), "E_coli": dict(auroc=0.760, auprc=0.788, n_test=57)}


def load(allow_partial: bool):
    frames, missing = [], []
    for ds in DATASETS:
        df = pd.read_csv(DATA / f"{ds}.csv")
        for s in SPLITS:
            for r in range(5):
                for k in range(5):
                    d = OUT / "cells" / ds
                    for model in MODELS:
                        name = f"{model}__{ds}__{s}__r{r}f{k}"
                        if cell_done(d, name):
                            frames.append(pd.read_csv(d / f"{name}.oof.csv"))
                        else:
                            missing.append(name)
                    # baselines on the same fold
                    f = df[f"{s}_r{r}"].to_numpy()
                    tr, te = f != k, f == k
                    group = df.category if ds.endswith("merged") else df.plates
                    prev = df.activity[tr].mean()
                    gprev = df[tr].groupby(group[tr]).activity.mean()
                    pri = group[te].map(gprev).fillna(prev).to_numpy()
                    for model, score in (("plate_prior", pri), ("majority", np.full(te.sum(), prev))):
                        frames.append(pd.DataFrame(dict(model=model, dataset=ds, split_type=s, repeat=r, fold=k,
                                                        inchikey=df.inchikey[te], y_true=df.activity[te],
                                                        y_score=score)))
    if missing and not allow_partial:
        raise SystemExit(f"{len(missing)} model cells unfinished (e.g. {missing[0]})")
    return pd.concat(frames, ignore_index=True), missing


def per_fold(oof):
    rows = []
    for (m, ds, s, r, k), g in oof.groupby(["model", "dataset", "split_type", "repeat", "fold"]):
        y, p = g.y_true.to_numpy(), g.y_score.to_numpy()
        rows.append(dict(model=m, dataset=ds, split_type=s, repeat=r, fold=k, n_test=len(g),
                         test_prevalence=round(float(y.mean()), 4), auroc=auroc(y, p), auprc=auprc(y, p)))
    return pd.DataFrame(rows)


def pooled(oof):
    rows = []
    for (m, ds, s), g in oof.groupby(["model", "dataset", "split_type"]):
        if g.groupby("repeat").inchikey.nunique().nunique() != 1 or g.repeat.nunique() != 5:
            continue  # incomplete
        piv = g.pivot_table(index="inchikey", columns="repeat", values="y_score")
        y = g.groupby("inchikey").y_true.first().reindex(piv.index).to_numpy()
        rows.append(dict(model=m, dataset=ds, split_type=s, **summarise(y, piv.to_numpy())))
    return pd.DataFrame(rows)


def main_table(po, pf):
    """One row per dataset x model; AUROC and AUPRC (95% CI) for each split side by side."""
    rows = []
    for ds in DATASETS:
        org, view = ds.rsplit("_", 1)
        df = pd.read_csv(DATA / f"{ds}.csv")
        for m in SHOWN:
            row = {"Organism": ORG[org], "Labels": VIEW[view], "Compounds": len(df),
                   "Growth-positive": int(df.activity.sum()), "Model": MODEL_LABEL[m]}
            for s in SPLITS:
                p = po[(po.model == m) & (po.dataset == ds) & (po.split_type == s)]
                f = pf[(pf.model == m) & (pf.dataset == ds) & (pf.split_type == s)].auroc
                tag = SPLIT_LABEL[s]
                if len(p):
                    p = p.iloc[0]
                    row[f"{tag} AUROC (95% CI)"] = f"{p.auroc:.2f} ({p.auroc_ci_low:.2f}–{p.auroc_ci_high:.2f})"
                    row[f"{tag} AUPRC (95% CI)"] = f"{p.auprc:.2f} ({p.auprc_ci_low:.2f}–{p.auprc_ci_high:.2f})"
                    row[f"{tag} per-fold AUROC, median"] = f"{f.median():.2f}" if len(f) == 25 else "pending"
                    row[f"{tag} compounds scored"] = int(p.n)
                else:
                    row[f"{tag} AUROC (95% CI)"] = row[f"{tag} AUPRC (95% CI)"] = "pending"
                    row[f"{tag} per-fold AUROC, median"] = "pending"
                    row[f"{tag} compounds scored"] = ""
            rows.append(row)
    return pd.DataFrame(rows)


def figure(pf, stem: Path, metric="auroc", shown=SHOWN):
    """Per-fold boxes; `shown=MODELS` gives the V2 figures without the plate prior."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import Patch
    plt.rcParams.update({"font.size": 7.5, "axes.spines.top": False, "axes.spines.right": False,
                         "pdf.fonttype": 42, "font.family": "DejaVu Sans"})
    color = {"random": "#9aa1ab", "grouped": "#2c6fbb"}
    hatch = {"random": None, "grouped": "////"}
    ticks = ["SVM\n(MORFEUS)", "RF\n(MORFEUS)", "AutoML\n(MORFEUS)", "Chemprop\n(graph)",
             "Chemprop\n+ RDKit", "Plate\nprior"]
    fig, axes = plt.subplots(2, 2, figsize=(180 / 25.4, 130 / 25.4), sharey=True)
    for n, (ax, ds) in enumerate(zip(axes.flat, DATASETS)):
        org, view = ds.rsplit("_", 1)
        df = pd.read_csv(DATA / f"{ds}.csv")
        for i, m in enumerate(shown):
            for s, off in (("random", -0.19), ("grouped", 0.19)):
                v = pf[(pf.model == m) & (pf.dataset == ds) & (pf.split_type == s)][metric].dropna().to_numpy()
                if not len(v):
                    continue
                bp = ax.boxplot([v], positions=[i + off], widths=0.34, whis=(0, 100), patch_artist=True,
                                showfliers=False, manage_ticks=False, medianprops=dict(color="#1d1f23", lw=1.1),
                                whiskerprops=dict(color="#4a4f57", lw=0.7), capprops=dict(color="#4a4f57", lw=0.7),
                                boxprops=dict(edgecolor="#4a4f57", lw=0.7))
                bp["boxes"][0].set_facecolor(color[s])
                bp["boxes"][0].set_alpha(0.85)
                if hatch[s]:
                    bp["boxes"][0].set_hatch(hatch[s])
                jit = np.random.default_rng(0).uniform(-0.1, 0.1, len(v))
                ax.scatter(i + off + jit, v, s=3, color="#1d1f23", alpha=0.5, lw=0, zorder=3)
        if "plate_prior" in shown:
            ax.axvline(4.5, color="#c9ccd1", lw=0.6)  # no-molecule baseline on the right
        ax.set_xticks(range(len(shown)), ticks[: len(shown)], fontsize=6)
        ax.set_xlim(-0.6, len(shown) - 0.4)
        ref = 0.5 if metric == "auroc" else df.activity.mean()
        ax.axhline(ref, ls=":", color="#6b7079", lw=0.8)
        short = {"S_cerevisiae": "S. cerevisiae", "E_coli": "E. coli Nissle"}[org]
        ax.set_title(f"{'abcd'[n]}  {short}, {VIEW[view].lower()} (n = {len(df)}; {int(df.activity.sum())} grow)",
                     fontsize=7.5, loc="left")
        ax.grid(axis="y", color="#e3e5e8", lw=0.6)
        ax.set_axisbelow(True)
    for ax in axes[:, 0]:
        ax.set_ylabel("AUROC (per outer fold)" if metric == "auroc" else "AUPRC (per outer fold)")
    fig.legend(handles=[Patch(facecolor=color[s], edgecolor="#4a4f57", hatch=hatch[s], label=SPLIT_LABEL[s])
                        for s in SPLITS], loc="upper center", ncol=2, frameon=False, fontsize=7,
               bbox_to_anchor=(0.5, 1.03))
    fig.tight_layout()
    fig.savefig(stem.with_suffix(".png"), dpi=300, bbox_inches="tight")
    fig.savefig(stem.with_suffix(".pdf"), bbox_inches="tight")
    plt.close(fig)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--allow-partial", action="store_true")
    args = ap.parse_args()
    oof, missing = load(args.allow_partial)
    pf, po = per_fold(oof), pooled(oof)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "si_tables").mkdir(exist_ok=True)
    paths = {}

    def save(df, name):
        p = OUT / name
        df.to_csv(p, index=False)
        paths[name] = sha256(p)

    save(main_table(po, pf), "Table_3_cross_organism.csv")
    s9 = po.copy()
    s9.insert(0, "model_label", s9.model.map(MODEL_LABEL))
    save(s9.drop(columns=["n_boot", "boot_seed"], errors="ignore"), "si_tables/Table_S10_cross_organism_pooled.csv")
    save(pf.round(4), "si_tables/Table_S11_cross_organism_per_fold.csv")
    ds_summary = pd.read_csv(ROOT / "output/tables/cross_organism_datasets.csv")
    save(ds_summary, "si_tables/Table_S9_cross_organism_datasets.csv")
    figs = [("Figure_S2_cross_organism_auroc", "auroc", SHOWN), ("Figure_S3_cross_organism_auprc", "auprc", SHOWN),
            ("Figure_S2_cross_organism_auroc_v2", "auroc", MODELS),  # V2: models only, no plate prior
            ("Figure_S3_cross_organism_auprc_v2", "auprc", MODELS)]
    for stem, metric, shown in figs:
        figure(pf, OUT / stem, metric, shown)
        for ext in (".png", ".pdf"):
            paths[f"{stem}{ext}"] = sha256(OUT / f"{stem}{ext}")
    man = dict(step="11_cross_organism_summary", written_utc=datetime.now(timezone.utc).isoformat(timespec="seconds"),
               producer_sha256=sha256(Path(__file__)), partial=bool(missing), n_missing=len(missing),
               inputs={f"input/cross_organism/{d}.csv": sha256(DATA / f"{d}.csv") for d in DATASETS},
               cell_records={str(p.relative_to(OUT)): sha256(p) for p in sorted((OUT / "cells").glob("*/*.json"))},
               outputs=paths, earlier_single_split_results=EARLIER)
    if not missing and "MC_OUT_XORG" not in os.environ:
        (ROOT / "output/manifest_11_cross_organism_summary.json").write_text(json.dumps(man, indent=1) + "\n")
    cols = ["model", "dataset", "split_type", "auroc", "auroc_ci_low", "auroc_ci_high", "auprc"]
    print(po[cols].sort_values(["dataset", "split_type", "model"]).to_string(index=False))
    if missing:
        print(f"PARTIAL: {len(missing)} model cells unfinished")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
