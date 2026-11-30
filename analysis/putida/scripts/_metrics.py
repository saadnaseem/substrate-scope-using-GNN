"""One metric implementation for every Phase P model family (specs 029-032).

Why a shared module: the published comparison computed each family's numbers in a different
notebook with a different split. ADR-018 requires one protocol; that includes one definition
of each metric, one bootstrap and one threshold rule, so a difference between two rows of
the results table cannot come from the arithmetic.

Conventions
-----------
* **Out-of-fold (OOF) schema.** Every family writes ``OOF_COLUMNS``: one row per compound per
  repeat per split type per model, scored by a model that never saw that compound.
* **Threshold.** Threshold-dependent metrics (MCC, F1, precision, recall, balanced accuracy)
  use the pre-specified rule ``score >= 0.5``. It is fixed before any result, identical for
  every family, and never tuned on held-out data (``tech-stack.md`` §7.11). AUROC is the
  pre-registered primary metric and is threshold-free.
* **Repeat-averaged estimate.** For 5x5 CV each repeat yields one pooled OOF prediction per
  compound. The point estimate is the mean over repeats of the pooled-OOF metric.
* **Bootstrap CI.** Compounds are resampled with replacement, stratified by class, B >= 2,000,
  seed recorded; each resample re-evaluates the repeat-averaged metric on the same compound
  indices across repeats, so the CI reflects compound sampling at the reported estimand.
  Percentile intervals here; spec 032 uses BCa for the paired differences.

Only numpy is required, so the chemprop (Python 3.11) environment can import this too.
"""

from __future__ import annotations

import numpy as np

OOF_COLUMNS = [
    "model", "family", "feature_set", "variant", "split_type", "repeat", "fold",
    "inchikey", "y_true", "y_score",
]
METRICS = ("auroc", "auprc", "mcc", "f1", "precision", "recall", "balanced_accuracy")
THRESHOLD = 0.5
N_BOOT = 2000
BOOT_SEED = 20261011


# ---------------------------------------------------------------- point metrics


def auroc(y: np.ndarray, s: np.ndarray) -> float:
    """Mann-Whitney AUROC with average ranks for ties; nan if one class is absent."""
    y = np.asarray(y, dtype=bool)
    n1 = int(y.sum())
    n0 = len(y) - n1
    if n1 == 0 or n0 == 0:
        return float("nan")
    ranks = _rankdata(np.asarray(s, dtype=float))
    return float((ranks[y].sum() - n1 * (n1 + 1) / 2) / (n1 * n0))


def _rankdata(a: np.ndarray) -> np.ndarray:
    order = np.argsort(a, kind="mergesort")
    sa = a[order]
    ranks = np.empty(len(a))
    # average ranks over ties
    _, start, counts = np.unique(sa, return_index=True, return_counts=True)
    avg = start + (counts + 1) / 2.0
    ranks[order] = np.repeat(avg, counts)
    return ranks


def auprc(y: np.ndarray, s: np.ndarray) -> float:
    """Average precision (step-wise, as sklearn's ``average_precision_score``)."""
    y = np.asarray(y, dtype=float)
    if y.sum() == 0:
        return float("nan")
    s = np.asarray(s, dtype=float)
    order = np.argsort(-s, kind="mergesort")
    ys, ss = y[order], s[order]
    # collapse ties: evaluate precision/recall only at distinct score thresholds
    distinct = np.r_[np.where(np.diff(ss))[0], len(ss) - 1]
    tp = np.cumsum(ys)[distinct]
    fp = (distinct + 1) - tp
    precision = tp / (tp + fp)
    recall = tp / y.sum()
    recall_prev = np.r_[0.0, recall[:-1]]
    return float(np.sum((recall - recall_prev) * precision))


def threshold_metrics(y: np.ndarray, s: np.ndarray, thr: float = THRESHOLD) -> dict[str, float]:
    y = np.asarray(y, dtype=bool)
    p = np.asarray(s, dtype=float) >= thr
    tp = float(np.sum(p & y))
    tn = float(np.sum(~p & ~y))
    fp = float(np.sum(p & ~y))
    fn = float(np.sum(~p & y))
    prec = tp / (tp + fp) if tp + fp else 0.0
    rec = tp / (tp + fn) if tp + fn else 0.0
    spec = tn / (tn + fp) if tn + fp else 0.0
    f1 = 2 * prec * rec / (prec + rec) if prec + rec else 0.0
    den = np.sqrt((tp + fp) * (tp + fn) * (tn + fp) * (tn + fn))
    mcc = (tp * tn - fp * fn) / den if den else 0.0
    return dict(mcc=mcc, f1=f1, precision=prec, recall=rec, balanced_accuracy=(rec + spec) / 2)


def all_metrics(y: np.ndarray, s: np.ndarray) -> dict[str, float]:
    return dict(auroc=auroc(y, s), auprc=auprc(y, s), **threshold_metrics(y, s))


# ---------------------------------------------------------------- repeated-CV estimate


def score_matrix(oof, id_col: str = "inchikey"):
    """Pivot one model's OOF rows to (compound ids, y, scores[n_compounds, n_repeats]).

    Raises if any compound lacks a prediction in any repeat -- an incomplete OOF file would
    otherwise silently change the evaluation set between repeats.
    """
    piv = oof.pivot_table(index=id_col, columns="repeat", values="y_score", aggfunc="first")
    if piv.isna().any().any():
        raise ValueError("OOF predictions incomplete: some compound lacks a score in some repeat")
    y = oof.groupby(id_col).y_true.first().reindex(piv.index).to_numpy().astype(int)
    return piv.index.to_numpy(), y, piv.to_numpy(dtype=float)


def repeat_averaged(y: np.ndarray, S: np.ndarray, metric: str) -> float:
    vals = []
    for r in range(S.shape[1]):
        m = all_metrics(y, S[:, r])[metric] if metric not in ("auroc", "auprc") else (
            auroc(y, S[:, r]) if metric == "auroc" else auprc(y, S[:, r]))
        vals.append(m)
    return float(np.nanmean(vals))


def per_repeat(y: np.ndarray, S: np.ndarray) -> dict[str, list[float]]:
    out = {m: [] for m in METRICS}
    for r in range(S.shape[1]):
        for k, v in all_metrics(y, S[:, r]).items():
            out[k].append(v)
    return out


def stratified_bootstrap_indices(y: np.ndarray, n_boot: int = N_BOOT, seed: int = BOOT_SEED):
    """Yield index arrays resampling each class with replacement (class sizes preserved)."""
    rng = np.random.default_rng(seed)
    pos = np.where(y == 1)[0]
    neg = np.where(y == 0)[0]
    for _ in range(n_boot):
        yield np.concatenate([rng.choice(pos, len(pos)), rng.choice(neg, len(neg))])


def summarise(y: np.ndarray, S: np.ndarray, n_boot: int = N_BOOT, seed: int = BOOT_SEED) -> dict:
    """Point estimate (repeat mean), repeat SD and stratified-bootstrap 95% CI per metric."""
    reps = per_repeat(y, S)
    out: dict[str, float] = {
        "n": int(len(y)), "n_pos": int(y.sum()), "prevalence": round(float(y.mean()), 4),
        "n_repeats": int(S.shape[1]), "n_boot": int(n_boot), "boot_seed": int(seed),
        "threshold": THRESHOLD,
    }
    boots = {m: [] for m in METRICS}
    for idx in stratified_bootstrap_indices(y, n_boot, seed):
        yb = y[idx]
        acc = {m: [] for m in METRICS}
        for r in range(S.shape[1]):
            sb = S[idx, r]
            acc["auroc"].append(auroc(yb, sb))
            acc["auprc"].append(auprc(yb, sb))
            for k, v in threshold_metrics(yb, sb).items():
                acc[k].append(v)
        for m in METRICS:
            boots[m].append(np.nanmean(acc[m]))
    for m in METRICS:
        b = np.asarray(boots[m])
        out[m] = round(float(np.nanmean(reps[m])), 4)
        out[f"{m}_repeat_sd"] = round(float(np.nanstd(reps[m], ddof=1)) if S.shape[1] > 1 else 0.0, 4)
        out[f"{m}_ci_low"] = round(float(np.nanpercentile(b, 2.5)), 4)
        out[f"{m}_ci_high"] = round(float(np.nanpercentile(b, 97.5)), 4)
    return out


def ece(y: np.ndarray, p: np.ndarray, n_bins: int = 10) -> float:
    """Expected calibration error, equal-width bins."""
    y = np.asarray(y, dtype=float)
    p = np.clip(np.asarray(p, dtype=float), 0, 1)
    bins = np.minimum((p * n_bins).astype(int), n_bins - 1)
    total = 0.0
    for b in range(n_bins):
        m = bins == b
        if m.any():
            total += m.mean() * abs(y[m].mean() - p[m].mean())
    return float(total)


def reliability_table(y: np.ndarray, p: np.ndarray, n_bins: int = 10) -> list[dict]:
    y = np.asarray(y, dtype=float)
    p = np.clip(np.asarray(p, dtype=float), 0, 1)
    bins = np.minimum((p * n_bins).astype(int), n_bins - 1)
    rows = []
    for b in range(n_bins):
        m = bins == b
        rows.append(dict(bin=b, bin_low=b / n_bins, bin_high=(b + 1) / n_bins, n=int(m.sum()),
                         mean_predicted=float(p[m].mean()) if m.any() else np.nan,
                         observed_rate=float(y[m].mean()) if m.any() else np.nan))
    return rows


def brier(y: np.ndarray, p: np.ndarray) -> float:
    return float(np.mean((np.clip(p, 0, 1) - np.asarray(y, dtype=float)) ** 2))
