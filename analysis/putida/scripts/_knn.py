"""Similarity-weighted kNN with nested selection -- the similarity floor's engine.

Shared by ``05_baselines.py`` (the baseline itself) and ``08_null_controls.py`` (which must
re-run the *whole* pipeline inside every shuffle, spec 029 FR-041), so both execute the
identical code path.

Selection happens only inside the training fold (FR-027, ``tech-stack.md`` §7.11): an inner
StratifiedGroupKFold over the outer training compounds, grouped by ``structure_key_flat`` so
stereoisomers never straddle an inner split either, scores every candidate (fingerprint,
chirality, k); the candidate with the best pooled inner AUROC is refit on the full outer
training fold and scores the outer test fold. Ties go to the earliest candidate in the
pre-registered panel order, so selection is deterministic.
"""

from __future__ import annotations

import numpy as np
from sklearn.model_selection import StratifiedGroupKFold

from _metrics import auroc

K_GRID = (1, 3, 5, 7)
N_INNER = 5


def knn_scores(S_te_tr: np.ndarray, y_tr: np.ndarray, ks=K_GRID, prior: float | None = None):
    """Similarity-weighted fraction of positive neighbours for each k (FR-028).

    Returns {k: scores}. Neighbour order is a stable sort on descending similarity, so ties
    resolve by training index and the result is reproducible. If all k neighbours have zero
    similarity the score falls back to the training prevalence.
    """
    prior = float(y_tr.mean()) if prior is None else prior
    order = np.argsort(-S_te_tr, axis=1, kind="stable")
    out = {}
    for k in ks:
        kk = min(k, S_te_tr.shape[1])
        idx = order[:, :kk]
        w = np.take_along_axis(S_te_tr, idx, axis=1)
        lab = y_tr[idx]
        den = w.sum(axis=1)
        with np.errstate(invalid="ignore", divide="ignore"):
            s = np.where(den > 0, (w * lab).sum(axis=1) / den, prior)
        out[k] = s
    return out


def one_nn_label_copy(S_te_tr: np.ndarray, y_tr: np.ndarray) -> np.ndarray:
    """Copy the label of the most similar training compound; ties average the tied labels."""
    mx = S_te_tr.max(axis=1, keepdims=True)
    tied = np.isclose(S_te_tr, mx)
    return (tied * y_tr).sum(axis=1) / tied.sum(axis=1)


def inner_select(sims: dict[str, np.ndarray], tr: np.ndarray, y: np.ndarray,
                 groups: np.ndarray, seed: int, candidates: list[str]):
    """Return {config: (best_k, inner_auroc)} for every candidate, using inner folds on ``tr``."""
    y_tr = y[tr]
    inner = StratifiedGroupKFold(n_splits=N_INNER, shuffle=True, random_state=seed)
    splits = list(inner.split(tr, y_tr, groups[tr]))
    result = {}
    for c in candidates:
        S = sims[c]
        pooled = {k: np.empty(len(tr)) for k in K_GRID}
        for itr, ite in splits:
            sc = knn_scores(S[np.ix_(tr[ite], tr[itr])], y_tr[itr])
            for k in K_GRID:
                pooled[k][ite] = sc[k]
        aucs = {k: auroc(y_tr, pooled[k]) for k in K_GRID}
        best_k = max(K_GRID, key=lambda k: (aucs[k], -K_GRID.index(k)))
        result[c] = (best_k, aucs[best_k])
    return result


def nested_knn_fold(sims, tr, te, y, groups, seed, candidates):
    """One outer fold: per-candidate scores with inner-tuned k, plus the nested-best model.

    Returns (per_candidate {config: (scores, k)}, best_config, best_k, inner table).
    """
    sel = inner_select(sims, tr, y, groups, seed, candidates)
    per = {}
    for c in candidates:
        k = sel[c][0]
        per[c] = (knn_scores(sims[c][np.ix_(te, tr)], y[tr], ks=(k,))[k], k)
    best = max(candidates, key=lambda c: (sel[c][1], -candidates.index(c)))
    return per, best, sel[best][0], sel


def nested_best_oof(sims, y, folds: np.ndarray, groups, seed, candidates) -> np.ndarray:
    """Full outer CV for the nested-best kNN only (used inside permutation nulls)."""
    scores = np.empty(len(y))
    for k in np.unique(folds):
        te = np.where(folds == k)[0]
        tr = np.where(folds != k)[0]
        sel = inner_select(sims, tr, y, groups, seed + int(k), candidates)
        best = max(candidates, key=lambda c: (sel[c][1], -candidates.index(c)))
        kk = sel[best][0]
        scores[te] = knn_scores(sims[best][np.ix_(te, tr)], y[tr], ks=(kk,))[kk]
    return scores


def inner_select_rebuilt(make_sims, tr, y, groups, seed, candidates):
    """``inner_select`` with the similarity matrices rebuilt for every inner split.

    The outer fold is not the only place a control can leak. If the matrices are built once
    per outer fold from a permutation over all of ``tr``, then each inner-validation row was
    itself permuted using its own label, and the inner AUROC that picks fingerprint, chirality
    and k is measured on rows that carry their class in their features. That biases the
    *selection* -- not the outer scores, but the selection is part of the pipeline the control
    is meant to be testing.

    ``make_sims(fit_idx, tag)`` is therefore called once per inner split with only the rows
    that may be fitted on, so an inner-validation row is as untouched as an outer test row.
    """
    y_tr = y[tr]
    inner = StratifiedGroupKFold(n_splits=N_INNER, shuffle=True, random_state=seed)
    splits = list(inner.split(tr, y_tr, groups[tr]))
    pooled = {c: {k: np.empty(len(tr)) for k in K_GRID} for c in candidates}
    for j, (itr, ite) in enumerate(splits):
        sims = make_sims(tr[itr], ("inner", seed, j))
        for c in candidates:
            sc = knn_scores(sims[c][np.ix_(tr[ite], tr[itr])], y_tr[itr])
            for k in K_GRID:
                pooled[c][k][ite] = sc[k]
    result = {}
    for c in candidates:
        aucs = {k: auroc(y_tr, pooled[c][k]) for k in K_GRID}
        best_k = max(K_GRID, key=lambda k: (aucs[k], -K_GRID.index(k)))
        result[c] = (best_k, aucs[best_k])
    return result


def nested_best_oof_per_fold(make_sims, y, folds: np.ndarray, groups, seed,
                             candidates) -> np.ndarray:
    """``nested_best_oof`` with the similarity matrices rebuilt for each outer fold.

    A control that may only use training-fold information has to rebuild its similarity
    matrix per fold, because what it is allowed to see changes with the fold. Sharing one
    matrix across every fold is exactly what made the within-class null leak (ADR-030): a
    permutation computed over all rows wrote each held-out row's class into its own features.

    The inner seed is ``seed + k`` for outer fold ``k``, which is exactly what
    ``nested_best_oof`` uses, so the null and the observed AUROC it is compared against are
    selected under the **same inner splits**. If the two differed, part of any gap between
    them would be inner-split variance rather than the permutation.

    ``make_sims(fit_idx, tag)`` returns the {candidate: matrix} dict built from the rows in
    ``fit_idx`` -- the only rows that may be used at that point. It is called once per inner
    split and once per outer fold, so neither an inner-validation row nor an outer test row is
    ever touched by a permutation that saw its label. ``tag`` identifies the call so the
    caller can seed it reproducibly. Everything else is the same nested selection and scoring
    as ``nested_best_oof``.
    """
    scores = np.empty(len(y))
    for k in np.unique(folds):
        te = np.where(folds == k)[0]
        tr = np.where(folds != k)[0]
        sel = inner_select_rebuilt(make_sims, tr, y, groups, seed + int(k), candidates)
        best = max(candidates, key=lambda c: (sel[c][1], -candidates.index(c)))
        kk = sel[best][0]
        sims = make_sims(tr, ("outer", int(k)))
        scores[te] = knn_scores(sims[best][np.ix_(te, tr)], y[tr], ks=(kk,))[kk]
    return scores
