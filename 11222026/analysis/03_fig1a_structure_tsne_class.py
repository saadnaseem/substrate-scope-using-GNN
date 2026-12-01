"""Standalone Figure 1a: structure t-SNE coloured by chemical class, fill = growth.

Why this exists: the user wants panel (a) of fig1_structure_tsne as its own manuscript figure.
It redraws from the coordinates step 02 already wrote, so the map is identical to Fig 1a
(no t-SNE is re-run and nothing new is computed).

Input:  output/02_chemical_space/embedding_coordinates.csv (columns fp_tsne_1, fp_tsne_2,
        chem_class, activity), written by analysis/02_chemical_space.py (T-004).
Output: output/02_chemical_space/fig1a_structure_tsne_class.{png,pdf} and
        output/manifest_03_fig1a.json.
Run from 11222026/:
    ~/miniconda3/envs/substrate-gnn/bin/python analysis/03_fig1a_structure_tsne_class.py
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

# Same colours and order as step 02 (validated categorical palette, slots 1-8 by class size);
# phosphate (n=4) and sulfur species (n=2) share a grey "other" so no ninth hue is invented.
CLASS_ORDER = ["carboxylic_acid", "amine_amide", "polyol", "sugar", "amino_acid",
               "aromatic", "alcohol_carbonyl", "nucleoside"]
CLASS_COL = dict(zip(CLASS_ORDER, ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4",
                                   "#008300", "#6250d6", "#e34948"]))
OTHER_COL = "#9a9890"
NICE = {"carboxylic_acid": "Carboxylic acid", "amine_amide": "Amine / amide", "polyol": "Polyol",
        "sugar": "Sugar", "amino_acid": "Amino acid", "aromatic": "Aromatic",
        "alcohol_carbonyl": "Alcohol / carbonyl", "nucleoside": "Nucleoside"}
INK, INK2 = "#0b0b0b", "#52514e"

plt.rcParams.update({"font.size": 9, "axes.edgecolor": INK2, "axes.labelcolor": INK,
                     "legend.frameon": False, "savefig.dpi": 600, "figure.facecolor": "white"})


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


df = pd.read_csv(COORDS)
assert len(df) == 226
x, y = df.fp_tsne_1.to_numpy(), df.fp_tsne_2.to_numpy()
grow = df.activity.to_numpy()
cls = df.chem_class.where(df.chem_class.isin(CLASS_ORDER), "other").to_numpy()

fig, ax = plt.subplots(figsize=(7.2, 5.2))
for c in CLASS_ORDER + ["other"]:
    col = CLASS_COL.get(c, OTHER_COL)
    m1 = (cls == c) & (grow == 1)
    m0 = (cls == c) & (grow == 0)
    ax.scatter(x[m0], y[m0], s=34, facecolors="white", edgecolors=col, linewidths=1.4, zorder=2)
    ax.scatter(x[m1], y[m1], s=34, c=col, edgecolors="white", linewidths=0.6, zorder=3)
ax.set_xticks([]); ax.set_yticks([])
for sp in ax.spines.values():
    sp.set_visible(False)
ax.set_xlabel("t-SNE 1", color=INK2)
ax.set_ylabel("t-SNE 2", color=INK2)

handles = []
for c in CLASS_ORDER:
    n, g = int((cls == c).sum()), int(((cls == c) & (grow == 1)).sum())
    handles.append(Line2D([], [], marker="o", ls="", ms=7, mfc=CLASS_COL[c], mec="white",
                          label=f"{NICE[c]}  ({g}/{n} grow)"))
n_o, g_o = int((cls == "other").sum()), int(((cls == "other") & (grow == 1)).sum())
handles.append(Line2D([], [], marker="o", ls="", ms=7, mfc=OTHER_COL, mec="white",
                      label=f"Phosphate, sulfur  ({g_o}/{n_o} grow)"))
handles.append(Line2D([], [], ls="", label=" "))
handles.append(Line2D([], [], marker="o", ls="", ms=7, mfc=INK2, mec="white", label="Filled: grows (1)"))
handles.append(Line2D([], [], marker="o", ls="", ms=7, mfc="white", mec=INK2, mew=1.4,
                      label="Hollow: no growth (0)"))
ax.legend(handles=handles, loc="center left", bbox_to_anchor=(1.01, 0.5), fontsize=8.5,
          handletextpad=0.4, labelspacing=0.55)
ax.set_title(r"$\it{P.\ putida}$" + f" substrates in structure space (n = {len(df)}; "
             f"{int(grow.sum())} grow, {int((1 - grow).sum())} do not)",
             loc="left", fontsize=10, color=INK)

for ext in ("png", "pdf"):
    fig.savefig(OUT / f"fig1a_structure_tsne_class.{ext}", bbox_inches="tight")
plt.close(fig)

manifest = dict(
    step="03_fig1a", run_utc=datetime.now(timezone.utc).isoformat(timespec="seconds"),
    producer=dict(path="analysis/03_fig1a_structure_tsne_class.py", sha256=sha(__file__)),
    inputs={str(COORDS.relative_to(ROOT)): sha(COORDS)},
    outputs={f"output/02_chemical_space/fig1a_structure_tsne_class.{e}":
             sha(OUT / f"fig1a_structure_tsne_class.{e}") for e in ("png", "pdf")},
    note="Redraw of fig1_structure_tsne panel a from step-02 coordinates; no recomputation.")
(ROOT / "output/manifest_03_fig1a.json").write_text(json.dumps(manifest, indent=2))
print("ok")
