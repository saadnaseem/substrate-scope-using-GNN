"""
Milestone 3 — Chemical Space Visualization
Input:  data/compounds_clean.csv, results/fingerprints.npz
Output: results/figures/fig_chemical_space_pca_umap.png
        results/figures/fig_pairwise_tanimoto_hist.png
        results/figures/fig_chemical_space_by_class.png
        results/metrics/pairwise_tanimoto.npy
"""

import sys
import warnings
warnings.filterwarnings("ignore")
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import seaborn as sns
from sklearn.decomposition import PCA
from rdkit import DataStructs

sys.path.insert(0, str(Path(__file__).parent))
from utils import (DATA_DIR, RESULTS_DIR, FIGURES_DIR, METRICS_DIR,
                   ensure_dirs, LABEL_COLORS, LABEL_NAMES)


def compute_pca(X, n_components=2):
    pca = PCA(n_components=n_components, random_state=42)
    return pca.fit_transform(X.astype(float)), pca


def compute_umap(X, n_neighbors=15, min_dist=0.1):
    import umap
    reducer = umap.UMAP(n_neighbors=n_neighbors, min_dist=min_dist,
                        random_state=42, metric="jaccard")
    return reducer.fit_transform(X.astype(float))


def compute_pairwise_tanimoto(rdkit_fps_ecfp4):
    """Compute upper-triangle pairwise Tanimoto. Returns full NxN matrix."""
    n = len(rdkit_fps_ecfp4)
    mat = np.zeros((n, n), dtype=np.float32)
    for i in range(n):
        sims = DataStructs.BulkTanimotoSimilarity(rdkit_fps_ecfp4[i],
                                                  rdkit_fps_ecfp4)
        mat[i] = sims
    return mat


# ── Figure helpers ────────────────────────────────────────────────────────────

def _scatter_labeled(ax, coords, labels, title, compound_names=None):
    for lbl in [0, 1]:
        mask = labels == lbl
        ax.scatter(coords[mask, 0], coords[mask, 1],
                   c=LABEL_COLORS[lbl], label=LABEL_NAMES[lbl],
                   alpha=0.75, s=45, edgecolors="white", linewidths=0.4)
    ax.set_title(title, fontsize=12, fontweight="bold")
    ax.set_xlabel("Component 1"); ax.set_ylabel("Component 2")
    ax.legend(frameon=False, fontsize=9)


def plot_pca_umap(pca_coords, umap_coords, labels, figures_dir):
    fig, axes = plt.subplots(1, 2, figsize=(12, 5))
    _scatter_labeled(axes[0], pca_coords, labels, "PCA — Chemical Space")
    _scatter_labeled(axes[1], umap_coords, labels, "UMAP — Chemical Space\n(Jaccard metric, ECFP4)")
    plt.suptitle("P. putida KT2440 Substrate Chemical Space", fontsize=13, y=1.01)
    plt.tight_layout()
    out = figures_dir / "fig_chemical_space_pca_umap.png"
    plt.savefig(out); plt.close()
    print(f"  Saved: {out}")


def plot_pairwise_tanimoto(mat, figures_dir):
    # Upper-triangle values (excluding diagonal)
    idx = np.triu_indices_from(mat, k=1)
    values = mat[idx]

    fig, axes = plt.subplots(1, 2, figsize=(12, 4))

    # Histogram
    ax = axes[0]
    ax.hist(values, bins=60, color="#3498db", edgecolor="white", linewidth=0.3)
    ax.axvline(np.median(values), color="red",    ls="--", label=f"Median={np.median(values):.3f}")
    ax.axvline(np.mean(values),   color="orange", ls="--", label=f"Mean={np.mean(values):.3f}")
    ax.axvline(0.4, color="grey", ls=":", alpha=0.8, label="Tanimoto=0.4 (domain)")
    ax.set_xlabel("Pairwise Tanimoto Similarity (ECFP4)")
    ax.set_ylabel("Count")
    ax.set_title("Dataset Chemical Diversity\n(all pairwise Tanimoto similarities)", fontweight="bold")
    ax.legend(frameon=False, fontsize=9)

    # Heatmap (sorted by label)
    ax = axes[1]
    sort_idx = np.argsort(mat.mean(axis=1))
    im = ax.imshow(mat[np.ix_(sort_idx, sort_idx)], cmap="YlOrRd",
                   vmin=0, vmax=1, aspect="auto")
    ax.set_title("Pairwise Tanimoto Matrix\n(sorted by mean similarity)", fontweight="bold")
    ax.set_xlabel("Compound index"); ax.set_ylabel("Compound index")
    plt.colorbar(im, ax=ax, fraction=0.046, pad=0.04)

    plt.tight_layout()
    out = figures_dir / "fig_pairwise_tanimoto_hist.png"
    plt.savefig(out); plt.close()
    print(f"  Saved: {out}")

    # Stats
    print(f"\n  Pairwise Tanimoto statistics (ECFP4, N={len(values):,} pairs):")
    print(f"    Mean:   {np.mean(values):.4f}")
    print(f"    Median: {np.median(values):.4f}")
    print(f"    Std:    {np.std(values):.4f}")
    print(f"    >0.4:   {(values > 0.4).sum()} ({(values > 0.4).mean():.1%})")
    print(f"    >0.7:   {(values > 0.7).sum()} ({(values > 0.7).mean():.1%})")


def plot_by_class(umap_coords, chem_classes, figures_dir):
    unique_classes = sorted(set(chem_classes))
    palette = sns.color_palette("tab10", n_colors=len(unique_classes))
    cmap = {cls: palette[i] for i, cls in enumerate(unique_classes)}

    fig, ax = plt.subplots(figsize=(8, 6))
    for cls in unique_classes:
        mask = np.array([c == cls for c in chem_classes])
        ax.scatter(umap_coords[mask, 0], umap_coords[mask, 1],
                   c=[cmap[cls]], label=cls, alpha=0.8, s=50,
                   edgecolors="white", linewidths=0.4)
    ax.set_title("UMAP Chemical Space by Compound Class", fontsize=12, fontweight="bold")
    ax.set_xlabel("UMAP-1"); ax.set_ylabel("UMAP-2")
    ax.legend(frameon=False, fontsize=8, bbox_to_anchor=(1.01, 1), loc="upper left")
    plt.tight_layout()
    out = figures_dir / "fig_chemical_space_by_class.png"
    plt.savefig(out); plt.close()
    print(f"  Saved: {out}")


def plot_mw_distribution(df, figures_dir):
    fig, axes = plt.subplots(1, 2, figsize=(12, 4))

    ax = axes[0]
    for lbl in [0, 1]:
        sub = df[df["activity"] == lbl]["MW"]
        ax.hist(sub, bins=25, alpha=0.65, color=LABEL_COLORS[lbl],
                label=LABEL_NAMES[lbl], edgecolor="white", linewidth=0.3)
    ax.set_xlabel("Molecular Weight (Da)"); ax.set_ylabel("Count")
    ax.set_title("MW Distribution by Growth Label", fontweight="bold")
    ax.legend(frameon=False)

    ax = axes[1]
    for lbl in [0, 1]:
        sub = df[df["activity"] == lbl]["logp"]
        ax.hist(sub, bins=25, alpha=0.65, color=LABEL_COLORS[lbl],
                label=LABEL_NAMES[lbl], edgecolor="white", linewidth=0.3)
    ax.set_xlabel("LogP"); ax.set_ylabel("Count")
    ax.set_title("LogP Distribution by Growth Label", fontweight="bold")
    ax.legend(frameon=False)

    plt.tight_layout()
    out = figures_dir / "fig_physicochemical_distribution.png"
    plt.savefig(out); plt.close()
    print(f"  Saved: {out}")


def main():
    import pickle
    ensure_dirs()

    df    = pd.read_csv(DATA_DIR / "compounds_clean.csv")
    npz   = np.load(RESULTS_DIR / "fingerprints.npz", allow_pickle=True)
    X     = npz["ecfp4"].astype(float)
    labels = npz["labels"].astype(int)

    with open(RESULTS_DIR / "rdkit_fps.pkl", "rb") as f:
        rdkit_fps = pickle.load(f)

    print(f"Compounds: {len(df)}, fingerprint matrix: {X.shape}")

    # PCA
    print("\nRunning PCA...")
    pca_coords, pca_obj = compute_pca(X)
    print(f"  Explained variance (PC1+PC2): {pca_obj.explained_variance_ratio_[:2].sum():.1%}")

    # UMAP
    print("Running UMAP...")
    umap_coords = compute_umap(X)

    # Pairwise Tanimoto
    print("Computing pairwise Tanimoto matrix...")
    tani_mat = compute_pairwise_tanimoto(rdkit_fps["ecfp4"])
    np.save(METRICS_DIR / "pairwise_tanimoto.npy", tani_mat)

    # Figures
    print("\nGenerating figures...")
    plot_pca_umap(pca_coords, umap_coords, labels, FIGURES_DIR)
    plot_pairwise_tanimoto(tani_mat, FIGURES_DIR)
    plot_by_class(umap_coords, df["chem_class"].tolist(), FIGURES_DIR)
    plot_mw_distribution(df, FIGURES_DIR)

    # Save coords for later figures
    np.save(RESULTS_DIR / "pca_coords.npy",  pca_coords)
    np.save(RESULTS_DIR / "umap_coords.npy", umap_coords)
    print("\nDone — chemical space visualization complete.")


if __name__ == "__main__":
    main()
