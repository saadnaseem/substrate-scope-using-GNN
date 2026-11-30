"""
Milestone 6 — Evaluation & Reporting
Input:  results/metrics/knn_predictions.pkl
Output: All figures + results/metrics/knn_all_results.csv
        results/metrics/manuscript_table.csv
"""

import sys
import pickle
import warnings
warnings.filterwarnings("ignore")
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import seaborn as sns
from sklearn.metrics import (
    roc_auc_score, average_precision_score, accuracy_score,
    f1_score, precision_score, recall_score, matthews_corrcoef,
    confusion_matrix, roc_curve, precision_recall_curve,
)

sys.path.insert(0, str(Path(__file__).parent))
from utils import (DATA_DIR, RESULTS_DIR, FIGURES_DIR, METRICS_DIR,
                   SPLITS_DIR, ensure_dirs, LABEL_COLORS, LABEL_NAMES)


# ── Metric computation ────────────────────────────────────────────────────────

def compute_metrics(record: dict) -> dict:
    y_true  = record["y_true"]
    y_pred  = record["y_pred"]
    y_prob  = record["y_prob"]
    max_tani = record["max_tanimoto"]

    tn, fp, fn, tp = confusion_matrix(y_true, y_pred, labels=[0, 1]).ravel()
    specificity = tn / (tn + fp) if (tn + fp) > 0 else float("nan")

    # Random baseline AUROC
    n_pos = y_true.sum(); n_neg = len(y_true) - n_pos
    random_auprc = n_pos / len(y_true)

    return {
        "config_label":       record["config_label"],
        "split":              record["split"],
        "k":                  record["k"],
        "fp_type":            record["fp_type"],
        "N_train":            record["train_size"],
        "N_test":             record["test_size"],
        "AUROC":              round(roc_auc_score(y_true, y_prob), 4),
        "AUPRC":              round(average_precision_score(y_true, y_prob), 4),
        "Accuracy":           round(accuracy_score(y_true, y_pred), 4),
        "F1":                 round(f1_score(y_true, y_pred, zero_division=0), 4),
        "Precision":          round(precision_score(y_true, y_pred, zero_division=0), 4),
        "Recall_TPR":         round(recall_score(y_true, y_pred, zero_division=0), 4),
        "Specificity":        round(specificity, 4),
        "MCC":                round(matthews_corrcoef(y_true, y_pred), 4),
        "N_OOD":              int((max_tani < 0.2).sum()),
        "Mean_maxTanimoto":   round(max_tani.mean(), 4),
        "Median_maxTanimoto": round(np.median(max_tani), 4),
        "TP": int(tp), "TN": int(tn), "FP": int(fp), "FN": int(fn),
    }


# ── Figure A: Metrics heatmap ─────────────────────────────────────────────────

def fig_metrics_heatmap(metrics_df: pd.DataFrame):
    cols = ["AUROC", "AUPRC", "Accuracy", "F1", "MCC", "Precision",
            "Recall_TPR", "Specificity"]
    row_labels = [f"{r['config_label']} | {r['split']}" for _, r in metrics_df.iterrows()]

    data = metrics_df[cols].values
    fig, ax = plt.subplots(figsize=(11, max(5, len(metrics_df) * 0.55)))
    im = ax.imshow(data, cmap="RdYlGn", vmin=0.3, vmax=1.0, aspect="auto")
    ax.set_xticks(range(len(cols))); ax.set_xticklabels(cols, rotation=30, ha="right")
    ax.set_yticks(range(len(row_labels))); ax.set_yticklabels(row_labels, fontsize=8)
    for i in range(len(row_labels)):
        for j in range(len(cols)):
            ax.text(j, i, f"{data[i, j]:.3f}", ha="center", va="center",
                    fontsize=7.5, color="black")
    plt.colorbar(im, ax=ax, fraction=0.03, pad=0.04)
    ax.set_title("Tanimoto k-NN Baseline — Performance Metrics Heatmap",
                 fontsize=12, fontweight="bold")
    plt.tight_layout()
    out = FIGURES_DIR / "fig_metrics_heatmap.png"
    plt.savefig(out); plt.close()
    print(f"  Saved: {out}")


# ── Figure B: ROC curves ──────────────────────────────────────────────────────

def fig_roc_curves(all_results):
    fig, axes = plt.subplots(1, 2, figsize=(13, 5), sharey=True)
    for ax, split in zip(axes, ["random", "scaffold"]):
        for rec in all_results:
            if rec["split"] != split:
                continue
            fpr, tpr, _ = roc_curve(rec["y_true"], rec["y_prob"])
            auc = roc_auc_score(rec["y_true"], rec["y_prob"])
            ax.plot(fpr, tpr, lw=1.5, alpha=0.85,
                    label=f"{rec['config_label']} (AUC={auc:.3f})")
        ax.plot([0, 1], [0, 1], "k--", lw=1, alpha=0.5, label="Random (AUC=0.50)")
        ax.set_xlabel("False Positive Rate"); ax.set_ylabel("True Positive Rate")
        ax.set_title(f"ROC Curves — {split.capitalize()} Split", fontweight="bold")
        ax.legend(fontsize=7.5, frameon=False, loc="lower right")
    plt.suptitle("Tanimoto k-NN ROC Curves", fontsize=13, fontweight="bold")
    plt.tight_layout()
    out = FIGURES_DIR / "fig_roc_curves.png"
    plt.savefig(out); plt.close()
    print(f"  Saved: {out}")


# ── Figure B2: Precision-Recall curves ───────────────────────────────────────

def fig_pr_curves(all_results):
    fig, axes = plt.subplots(1, 2, figsize=(13, 5), sharey=True)
    for ax, split in zip(axes, ["random", "scaffold"]):
        for rec in all_results:
            if rec["split"] != split:
                continue
            prec, recall, _ = precision_recall_curve(rec["y_true"], rec["y_prob"])
            auprc = average_precision_score(rec["y_true"], rec["y_prob"])
            ax.plot(recall, prec, lw=1.5, alpha=0.85,
                    label=f"{rec['config_label']} (AP={auprc:.3f})")
        # Baseline = class prevalence
        y_true_eg = [r for r in all_results if r["split"] == split][0]["y_true"]
        baseline = y_true_eg.mean()
        ax.axhline(baseline, color="k", ls="--", lw=1, alpha=0.5,
                   label=f"Random (AP={baseline:.2f})")
        ax.set_xlabel("Recall"); ax.set_ylabel("Precision")
        ax.set_title(f"PR Curves — {split.capitalize()} Split", fontweight="bold")
        ax.legend(fontsize=7.5, frameon=False, loc="upper right")
    plt.suptitle("Tanimoto k-NN Precision-Recall Curves", fontsize=13, fontweight="bold")
    plt.tight_layout()
    out = FIGURES_DIR / "fig_pr_curves.png"
    plt.savefig(out); plt.close()
    print(f"  Saved: {out}")


# ── Figure C: Max Tanimoto distribution (correct vs incorrect) ────────────────

def fig_tanimoto_distribution(all_results):
    # Use best model (random, k=3, ecfp4)
    best_random = next(r for r in all_results
                       if r["split"] == "random" and r["k"] == 3 and r["fp_type"] == "ecfp4")
    best_scaffold = next(r for r in all_results
                         if r["split"] == "scaffold" and r["k"] == 3 and r["fp_type"] == "ecfp4")

    fig, axes = plt.subplots(1, 2, figsize=(12, 4))
    for ax, rec, title in [
        (axes[0], best_random, "Random Split"),
        (axes[1], best_scaffold, "Scaffold Split"),
    ]:
        correct   = rec["max_tanimoto"][rec["y_true"] == rec["y_pred"]]
        incorrect = rec["max_tanimoto"][rec["y_true"] != rec["y_pred"]]
        bins = np.linspace(0, 1, 25)
        ax.hist(correct,   bins=bins, alpha=0.65, color="#2ecc71", label=f"Correct (n={len(correct)})")
        ax.hist(incorrect, bins=bins, alpha=0.65, color="#e74c3c", label=f"Incorrect (n={len(incorrect)})")
        ax.axvline(0.2, color="grey", ls=":", lw=1.5, label="OOD threshold (0.2)")
        ax.axvline(0.4, color="black", ls="--", lw=1.5, label="Domain threshold (0.4)")
        ax.set_xlabel("Max Tanimoto to Training Set")
        ax.set_ylabel("Count")
        ax.set_title(f"Max Tanimoto Distribution\n{title} — k=3 ECFP4", fontweight="bold")
        ax.legend(frameon=False, fontsize=9)
    plt.tight_layout()
    out = FIGURES_DIR / "fig_tanimoto_distribution.png"
    plt.savefig(out); plt.close()
    print(f"  Saved: {out}")


# ── Figure D: Confusion matrices ──────────────────────────────────────────────

def fig_confusion_matrices(all_results, metrics_df):
    # Select best model per split by AUROC
    fig, axes = plt.subplots(1, 2, figsize=(10, 4))
    for ax, split in zip(axes, ["random", "scaffold"]):
        sub = metrics_df[metrics_df["split"] == split]
        best_row = sub.loc[sub["AUROC"].idxmax()]
        best_rec = next(r for r in all_results
                        if r["config_label"] == best_row["config_label"]
                        and r["split"] == split)
        cm = confusion_matrix(best_rec["y_true"], best_rec["y_pred"], labels=[0, 1])
        sns.heatmap(cm, annot=True, fmt="d", cmap="Blues", ax=ax,
                    xticklabels=["Predicted: No Growth", "Predicted: Growth"],
                    yticklabels=["True: No Growth", "True: Growth"],
                    cbar=False, linewidths=0.5)
        ax.set_title(f"Confusion Matrix\nBest model ({split} split): "
                     f"{best_row['config_label']}\nAUROC={best_row['AUROC']:.3f}",
                     fontsize=9, fontweight="bold")
    plt.tight_layout()
    out = FIGURES_DIR / "fig_confusion_matrix.png"
    plt.savefig(out); plt.close()
    print(f"  Saved: {out}")


# ── Figure E: Applicability domain scatter ───────────────────────────────────

def fig_applicability_domain(all_results):
    fig, axes = plt.subplots(1, 2, figsize=(12, 5))
    for ax, split in zip(axes, ["random", "scaffold"]):
        rec = next(r for r in all_results
                   if r["split"] == split and r["k"] == 3 and r["fp_type"] == "ecfp4")

        y_true  = rec["y_true"]
        y_prob  = rec["y_prob"]
        max_t   = rec["max_tanimoto"]
        correct = y_true == rec["y_pred"]

        colors = np.where(correct, "#2ecc71", "#e74c3c")
        markers = np.where(correct, "o", "X")

        for c_val, m_val, label in [("#2ecc71", "o", "Correct"),
                                    ("#e74c3c", "X", "Incorrect")]:
            mask = colors == c_val
            ax.scatter(max_t[mask], y_prob[mask],
                       c=c_val, marker=m_val, alpha=0.75, s=55,
                       edgecolors="white", linewidths=0.4, label=label)

        ax.axvline(0.4, color="grey", ls="--", lw=1.5,
                   label="Domain boundary (T=0.4)")
        ax.axhline(0.5, color="navy", ls=":", lw=1, alpha=0.5,
                   label="Decision threshold (0.5)")
        ax.set_xlabel("Max Tanimoto to Training Set")
        ax.set_ylabel("Predicted P(growth)")
        ax.set_title(f"Applicability Domain — {split.capitalize()} Split\n"
                     f"k=3 ECFP4  (AUROC={roc_auc_score(y_true, y_prob):.3f})",
                     fontweight="bold")
        ax.legend(frameon=False, fontsize=9)

    plt.tight_layout()
    out = FIGURES_DIR / "fig_applicability_domain.png"
    plt.savefig(out); plt.close()
    print(f"  Saved: {out}")


# ── Figure F: UMAP colored by prediction correctness ─────────────────────────

def fig_umap_errors(all_results):
    umap_coords  = np.load(RESULTS_DIR / "umap_coords.npy")
    df_full      = pd.read_csv(DATA_DIR / "compounds_clean.csv")
    all_smiles   = df_full["smiles_canonical"].tolist()

    for split in ["random", "scaffold"]:
        rec = next(r for r in all_results
                   if r["split"] == split and r["k"] == 3 and r["fp_type"] == "ecfp4")

        train_df = pd.read_csv(SPLITS_DIR / f"{split}_train.csv")
        test_df  = pd.read_csv(SPLITS_DIR / f"{split}_test.csv")

        train_smis = set(train_df["smiles_canonical"])
        test_smis  = list(test_df["smiles_canonical"])

        # Map test results to indices in df_full
        smi_to_idx = {s: i for i, s in enumerate(all_smiles)}
        test_indices = [smi_to_idx[s] for s in test_smis if s in smi_to_idx]

        y_true  = rec["y_true"]
        y_pred  = rec["y_pred"]
        correct = y_true == y_pred

        # Color coding
        error_color = []
        for i, (tc, tp) in enumerate(zip(y_true, y_pred)):
            if tc == tp:
                error_color.append("#2ecc71")  # correct
            elif tc == 1 and tp == 0:
                error_color.append("#e74c3c")  # FN
            else:
                error_color.append("#f39c12")  # FP

        fig, ax = plt.subplots(figsize=(8, 6))

        # Train compounds (grey circles)
        train_indices = [smi_to_idx[s] for s in train_df["smiles_canonical"] if s in smi_to_idx]
        ax.scatter(umap_coords[train_indices, 0], umap_coords[train_indices, 1],
                   c="#bdc3c7", s=30, alpha=0.5, marker="o",
                   edgecolors="white", linewidths=0.3, label="Train", zorder=1)

        # Test compounds (stars)
        for i, (idx, col) in enumerate(zip(test_indices, error_color)):
            lbl = None
            if col == "#2ecc71" and "Correct" not in [p.get_label() for p in ax.patches]:
                lbl = "Test: Correct"
            elif col == "#e74c3c" and "Test: FN" not in [p.get_label() for p in ax.patches]:
                lbl = "Test: FN (miss growth)"
            elif col == "#f39c12" and "Test: FP" not in [p.get_label() for p in ax.patches]:
                lbl = "Test: FP (false growth)"

        # Draw by category for legend
        for color, label_str, marker in [
            ("#2ecc71", "Test: Correct", "*"),
            ("#e74c3c", "Test: FN (miss growth)", "v"),
            ("#f39c12", "Test: FP (false growth)", "^"),
        ]:
            idxs = [test_indices[i] for i, c in enumerate(error_color) if c == color
                    and i < len(test_indices)]
            if idxs:
                ax.scatter(umap_coords[idxs, 0], umap_coords[idxs, 1],
                           c=color, s=90, alpha=0.95, marker=marker,
                           edgecolors="black", linewidths=0.5,
                           label=label_str, zorder=2)

        ax.set_title(f"UMAP — Prediction Errors ({split.capitalize()} Split, k=3 ECFP4)",
                     fontsize=11, fontweight="bold")
        ax.set_xlabel("UMAP-1"); ax.set_ylabel("UMAP-2")
        ax.legend(frameon=False, fontsize=9, bbox_to_anchor=(1.01, 1), loc="upper left")
        plt.tight_layout()
        out = FIGURES_DIR / f"fig_umap_errors_{split}.png"
        plt.savefig(out); plt.close()
        print(f"  Saved: {out}")


# ── Figure G: Most uncertain predictions ─────────────────────────────────────

def fig_uncertain_predictions(all_results):
    rec = next(r for r in all_results
               if r["split"] == "random" and r["k"] == 3 and r["fp_type"] == "ecfp4")

    y_prob    = rec["y_prob"]
    y_true    = rec["y_true"]
    compounds = rec["test_compounds"]
    max_tani  = rec["max_tanimoto"]

    uncertainty = np.abs(y_prob - 0.5)
    top20_idx   = np.argsort(uncertainty)[:20]

    names    = [compounds[i] for i in top20_idx]
    probs    = y_prob[top20_idx]
    truths   = y_true[top20_idx]
    tani     = max_tani[top20_idx]
    correct  = probs.round().astype(int) == truths

    colors = ["#2ecc71" if c else "#e74c3c" for c in correct]

    fig, ax = plt.subplots(figsize=(10, 7))
    y_pos = np.arange(len(names))
    bars = ax.barh(y_pos, probs, color=colors, edgecolor="white", height=0.7)
    ax.axvline(0.5, color="navy", ls="--", lw=1.5, label="Decision threshold")

    for i, (bar, t, tval) in enumerate(zip(bars, truths, tani)):
        label_txt = f"T={tval:.2f} | true={int(t)}"
        ax.text(bar.get_width() + 0.01, bar.get_y() + bar.get_height() / 2,
                label_txt, va="center", fontsize=7.5)

    ax.set_yticks(y_pos); ax.set_yticklabels(names, fontsize=8)
    ax.set_xlabel("Predicted P(growth)")
    ax.set_title("Top-20 Most Uncertain Predictions (|prob − 0.5| smallest)\n"
                 "Random split, k=3 ECFP4  |  green=correct, red=incorrect",
                 fontweight="bold")
    ax.set_xlim(0, 1.3)
    ax.legend(frameon=False)
    plt.tight_layout()
    out = FIGURES_DIR / "fig_uncertain_predictions.png"
    plt.savefig(out); plt.close()
    print(f"  Saved: {out}")


# ── Figure H: k sensitivity ───────────────────────────────────────────────────

def fig_k_sensitivity(metrics_df):
    fig, axes = plt.subplots(1, 2, figsize=(12, 4))
    for ax, split in zip(axes, ["random", "scaffold"]):
        sub = metrics_df[
            (metrics_df["split"] == split) &
            (metrics_df["fp_type"] == "ecfp4")
        ].sort_values("k")
        ax.plot(sub["k"], sub["AUROC"], "o-", color="#3498db", lw=2, ms=8, label="AUROC")
        ax.plot(sub["k"], sub["AUPRC"], "s-", color="#e67e22", lw=2, ms=8, label="AUPRC")
        ax.plot(sub["k"], sub["F1"],    "^-", color="#2ecc71", lw=2, ms=8, label="F1")
        ax.plot(sub["k"], sub["MCC"],   "v-", color="#9b59b6", lw=2, ms=8, label="MCC")
        ax.set_xlabel("k (number of neighbors)")
        ax.set_ylabel("Score")
        ax.set_title(f"k Sensitivity — {split.capitalize()} Split (ECFP4)",
                     fontweight="bold")
        ax.legend(frameon=False, fontsize=9)
        ax.set_ylim(0, 1)
        ax.set_xticks([1, 3, 5])
    plt.tight_layout()
    out = FIGURES_DIR / "fig_k_sensitivity.png"
    plt.savefig(out); plt.close()
    print(f"  Saved: {out}")


# ── Figure I: FP type comparison ─────────────────────────────────────────────

def fig_fp_comparison(metrics_df):
    k1 = metrics_df[(metrics_df["k"] == 1) & (metrics_df["split"] == "random")]
    fp_order = ["ecfp2", "ecfp4", "ecfp6", "maccs"]
    x = np.arange(len(fp_order))

    fig, ax = plt.subplots(figsize=(9, 4))
    w = 0.2
    metric_cols = ["AUROC", "AUPRC", "F1", "MCC"]
    colors      = ["#3498db", "#e67e22", "#2ecc71", "#9b59b6"]

    for i, (mc, col) in enumerate(zip(metric_cols, colors)):
        vals = [k1[k1["fp_type"] == fp][mc].values[0]
                if len(k1[k1["fp_type"] == fp]) > 0 else 0
                for fp in fp_order]
        ax.bar(x + i * w, vals, w, label=mc, color=col, edgecolor="white")

    ax.set_xticks(x + w * 1.5); ax.set_xticklabels([f.upper() for f in fp_order])
    ax.set_ylabel("Score"); ax.set_ylim(0, 1)
    ax.set_title("Fingerprint Type Comparison — k=1, Random Split", fontweight="bold")
    ax.legend(frameon=False, fontsize=9)
    plt.tight_layout()
    out = FIGURES_DIR / "fig_fp_comparison.png"
    plt.savefig(out); plt.close()
    print(f"  Saved: {out}")


# ── Manuscript table ──────────────────────────────────────────────────────────

def make_manuscript_table(metrics_df):
    cols = ["config_label", "split", "k", "fp_type",
            "AUROC", "AUPRC", "Accuracy", "F1", "MCC",
            "N_OOD", "Mean_maxTanimoto", "N_train", "N_test"]
    tbl = metrics_df[cols].copy()
    tbl = tbl.sort_values(["split", "AUROC"], ascending=[True, False])

    # Add random baseline rows
    for split in ["random", "scaffold"]:
        sub = metrics_df[metrics_df["split"] == split].iloc[0]
        y_true = None
        prev = float(sub["N_test"] / (sub["N_train"] + sub["N_test"]))  # rough
        tbl.loc[len(tbl)] = {
            "config_label": "Random baseline", "split": split,
            "k": "-", "fp_type": "-",
            "AUROC": 0.5, "AUPRC": round(prev, 3), "Accuracy": round(prev, 3),
            "F1": "-", "MCC": 0.0,
            "N_OOD": "-", "Mean_maxTanimoto": "-",
            "N_train": sub["N_train"], "N_test": sub["N_test"],
        }

    out = METRICS_DIR / "manuscript_table.csv"
    tbl.to_csv(out, index=False)
    print(f"\n  Saved: {out}")
    print("\n  ── Manuscript Table ──")
    print(tbl.to_string(index=False))
    return tbl


# ── Misclassification analysis ────────────────────────────────────────────────

def analyze_misclassifications(all_results):
    rec = next(r for r in all_results
               if r["split"] == "random" and r["k"] == 3 and r["fp_type"] == "ecfp4")

    y_true     = rec["y_true"]
    y_pred     = rec["y_pred"]
    compounds  = rec["test_compounds"]
    neighbors  = rec["neighbors"]
    y_prob     = rec["y_prob"]
    max_tani   = rec["max_tanimoto"]

    wrong_idx = np.where(y_true != y_pred)[0]

    rows = []
    for i in wrong_idx:
        error_type = "FN" if y_true[i] == 1 else "FP"
        top_neigh  = neighbors[i]
        rows.append({
            "compound":      compounds[i],
            "true_label":    int(y_true[i]),
            "pred_label":    int(y_pred[i]),
            "error_type":    error_type,
            "pred_prob":     round(float(y_prob[i]), 4),
            "max_tanimoto":  round(float(max_tani[i]), 4),
            "top1_sim":      round(top_neigh["top_k_sims"][0], 4),
            "top1_label":    top_neigh["top_k_labels"][0],
            "top1_smiles":   top_neigh["top_k_smiles"][0],
        })

    df_miss = pd.DataFrame(rows).sort_values("max_tanimoto", ascending=False)
    out = METRICS_DIR / "misclassified_compounds.csv"
    df_miss.to_csv(out, index=False)

    print(f"\n  Misclassified compounds (random, k=3, ECFP4): {len(wrong_idx)}")
    fn = (df_miss["error_type"] == "FN").sum()
    fp = (df_miss["error_type"] == "FP").sum()
    print(f"    FN (missed growth):  {fn}")
    print(f"    FP (false growth):   {fp}")
    high_tani_wrong = (df_miss["max_tanimoto"] > 0.5).sum()
    print(f"    High-confidence misclassifications (maxT>0.5): {high_tani_wrong}")
    print(f"  Saved: {out}")
    return df_miss


# ── Main ──────────────────────────────────────────────────────────────────────

def main():
    ensure_dirs()
    pkl_path = METRICS_DIR / "knn_predictions.pkl"

    with open(pkl_path, "rb") as f:
        all_results = pickle.load(f)

    print(f"Loaded {len(all_results)} model × split predictions\n")

    # Compute metrics
    rows = [compute_metrics(r) for r in all_results]
    metrics_df = pd.DataFrame(rows)
    metrics_df.to_csv(METRICS_DIR / "knn_all_results.csv", index=False)
    print("  Saved: results/metrics/knn_all_results.csv")

    # Print summary table
    print("\n  ── Metrics Summary ──")
    print(metrics_df[["config_label", "split", "AUROC", "AUPRC",
                       "Accuracy", "F1", "MCC", "N_OOD"]].to_string(index=False))

    print("\nGenerating figures...")
    fig_metrics_heatmap(metrics_df)
    fig_roc_curves(all_results)
    fig_pr_curves(all_results)
    fig_tanimoto_distribution(all_results)
    fig_confusion_matrices(all_results, metrics_df)
    fig_applicability_domain(all_results)
    fig_umap_errors(all_results)
    fig_uncertain_predictions(all_results)
    fig_k_sensitivity(metrics_df)
    fig_fp_comparison(metrics_df)

    make_manuscript_table(metrics_df)
    analyze_misclassifications(all_results)

    print("\n✓ Evaluation complete.")


if __name__ == "__main__":
    main()
