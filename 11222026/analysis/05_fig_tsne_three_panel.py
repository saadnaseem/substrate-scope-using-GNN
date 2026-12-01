"""Three-panel t-SNE figure for the manuscript.

(a) structure t-SNE coloured by chemical class, fill = growth
(b) the same structure map coloured by growth label
(c) MORFEUS-descriptor t-SNE coloured by chemical class, fill = growth

Why this exists: the user asked for only the three t-SNE maps, at a font size that reads in print.
It redraws from the coordinates step 02 wrote (fp_tsne_* and mf_tsne_* in
embedding_coordinates.csv), so every map is identical to the earlier figures; nothing is re-run.

Sized for a double-column figure (180 mm wide); text is 7-9 pt at that size.
Input:  output/02_chemical_space/embedding_coordinates.csv (T-004)
Output: output/02_chemical_space/fig_tsne_three_panel.{png,pdf}, output/manifest_05_fig_tsne.json
Run from 11222026/:
    ~/miniconda3/envs/substrate-gnn/bin/python analysis/05_fig_tsne_three_panel.py
"""
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.lines import Line2D

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "output/02_chemical_space"
COORDS = OUT / "embedding_coordinates.csv"

# Colours identical to steps 02-03.
CLASS_ORDER = ["carboxylic_acid", "amine_amide", "polyol", "sugar", "amino_acid",
               "aromatic", "alcohol_carbonyl", "nucleoside"]
CLASS_COL = dict(zip(CLASS_ORDER, ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4",
                                   "#008300", "#6250d6", "#e34948"]))
OTHER_COL = "#9a9890"
NICE = {"carboxylic_acid": "Carboxylic acid", "amine_amide": "Amine / amide", "polyol": "Polyol",
        "sugar": "Sugar", "amino_acid": "Amino acid", "aromatic": "Aromatic",
        "alcohol_carbonyl": "Alcohol / carbonyl", "nucleoside": "Nucleoside"}
# Panel b uses colours outside the class palette so it is not read as classes: grows = deep pink,
# no growth = hollow slate grey (hue, lightness and fill all differ, so it survives colour-blindness and greyscale).
GROW_COL = {1: "#c2185b", 0: "#8f96a3"}
INK, INK2 = "#0b0b0b", "#52514e"
MM = 1 / 25.4

plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 8, "axes.titlesize": 9, "axes.labelsize": 8,
    "legend.fontsize": 7.5, "axes.edgecolor": INK2, "axes.labelcolor": INK2,
    "legend.frameon": False, "savefig.dpi": 600, "figure.facecolor": "white",
    "pdf.fonttype": 42,  # editable text in Illustrator / journal systems
})


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


df = pd.read_csv(COORDS)
assert len(df) == 226
grow = df.activity.to_numpy()
cls = df.chem_class.where(df.chem_class.isin(CLASS_ORDER), "other").to_numpy()
S = 16  # marker area (pt^2) for a ~58 mm panel


def by_class(ax, x, y):
    for c in CLASS_ORDER + ["other"]:
        col = CLASS_COL.get(c, OTHER_COL)
        m0 = (cls == c) & (grow == 0)
        m1 = (cls == c) & (grow == 1)
        ax.scatter(x[m0], y[m0], s=S, facecolors="white", edgecolors=col, linewidths=0.9, zorder=2)
        ax.scatter(x[m1], y[m1], s=S, c=col, edgecolors="white", linewidths=0.35, zorder=3)


def by_growth(ax, x, y):
    m0, m1 = grow == 0, grow == 1
    ax.scatter(x[m0], y[m0], s=S, facecolors="white", edgecolors=GROW_COL[0], linewidths=1.0, zorder=2)
    ax.scatter(x[m1], y[m1], s=S, c=GROW_COL[1], edgecolors="white", linewidths=0.35, zorder=3)


def tidy(ax, letter, title):
    ax.set_xticks([]); ax.set_yticks([])
    for sp in ax.spines.values():
        sp.set_visible(False)
    ax.set_xlabel("t-SNE 1"); ax.set_ylabel("t-SNE 2")
    ax.set_title(f"{letter}", loc="left", fontweight="bold", fontsize=10, color=INK, pad=4)
    ax.text(0.07, 1.035, title, transform=ax.transAxes, fontsize=8.5, color=INK, va="bottom")


fig = plt.figure(figsize=(180 * MM, 96 * MM))
gs = fig.add_gridspec(2, 3, height_ratios=[1, 0.36], hspace=0.10, wspace=0.10,
                      left=0.03, right=0.995, top=0.92, bottom=0.01)
axa, axb, axc = (fig.add_subplot(gs[0, i]) for i in range(3))
fx, fy = df.fp_tsne_1.to_numpy(), df.fp_tsne_2.to_numpy()
mx, my = df.mf_tsne_1.to_numpy(), df.mf_tsne_2.to_numpy()
by_class(axa, fx, fy); tidy(axa, "a", "Structure: chemical class")
by_growth(axb, fx, fy); tidy(axb, "b", "Structure: growth")
by_class(axc, mx, my); tidy(axc, "c", "MORFEUS descriptors: class")

# Shared key underneath: classes (with grow counts), then the two encodings.
lg = fig.add_subplot(gs[1, :]); lg.axis("off")
hc = []
for c in CLASS_ORDER:
    n, k = int((cls == c).sum()), int(((cls == c) & (grow == 1)).sum())
    hc.append(Line2D([], [], marker="o", ls="", ms=5.5, mfc=CLASS_COL[c], mec="white",
                     label=f"{NICE[c]} ({k}/{n})"))
n_o, k_o = int((cls == "other").sum()), int(((cls == "other") & (grow == 1)).sum())
hc.append(Line2D([], [], marker="o", ls="", ms=5.5, mfc=OTHER_COL, mec="white",
                 label=f"Phosphate, sulfur ({k_o}/{n_o})"))
leg1 = lg.legend(handles=hc, loc="upper left", bbox_to_anchor=(0.0, 1.0), ncol=3,
                 columnspacing=1.0, handletextpad=0.3, labelspacing=0.45,
                 title="Chemical class, panels a and c (grows / n)", title_fontsize=7.5,
                 alignment="left")
lg.add_artist(leg1)
he = [Line2D([], [], marker="o", ls="", ms=5.5, mfc=INK2, mec="white", label="Filled: grows (a, c)"),
      Line2D([], [], marker="o", ls="", ms=5.5, mfc="white", mec=INK2, mew=0.9,
             label="Hollow: no growth (a, c)"),
      Line2D([], [], marker="o", ls="", ms=5.5, mfc=GROW_COL[1], mec="white", label="Grows (b)"),
      Line2D([], [], marker="o", ls="", ms=5.5, mfc="white", mec=GROW_COL[0], mew=1.0, label="No growth (b)")]
lg.legend(handles=he, loc="upper left", bbox_to_anchor=(0.70, 1.0), ncol=1, columnspacing=1.0,
          handletextpad=0.3, labelspacing=0.45, title="Growth label", title_fontsize=7.5,
          alignment="left")

for ext in ("png", "pdf"):
    fig.savefig(OUT / f"fig_tsne_three_panel.{ext}")
plt.close(fig)

(ROOT / "output/manifest_05_fig_tsne.json").write_text(json.dumps(dict(
    step="05_fig_tsne", run_utc=datetime.now(timezone.utc).isoformat(timespec="seconds"),
    producer=dict(path="analysis/05_fig_tsne_three_panel.py", sha256=sha(__file__)),
    inputs={str(COORDS.relative_to(ROOT)): sha(COORDS)},
    outputs={f"output/02_chemical_space/fig_tsne_three_panel.{e}": sha(OUT / f"fig_tsne_three_panel.{e}")
             for e in ("png", "pdf")},
    note="Redraw from step-02 coordinates; 180 mm wide, 7-10 pt text."), indent=2))
print("ok")
