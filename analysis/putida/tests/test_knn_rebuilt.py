"""Spec 029 FR-042: the per-fit-point kNN helpers the within-class null runs on.

``inner_select_rebuilt`` and ``nested_best_oof_per_fold`` (``_knn.py``) exist so that a
control which may only use training information can rebuild its similarity matrices at every
point where rows are fitted. Two properties make that true, and both are tested here with a
stub ``make_sims`` that records every call it receives:

* **no leak** -- the rows handed to ``make_sims`` never include an inner-validation row or an
  outer test row, so nothing a permutation sees can carry a held-out row's label;
* **no drift** -- given the same matrix at every call, the per-fold path returns exactly what
  ``nested_best_oof`` returns, using inner seed ``seed + k`` for outer fold ``k``. The null and
  the observed AUROC it is compared against are therefore selected under the same inner splits,
  and any gap between them is the permutation, not the plumbing.
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from _knn import N_INNER, inner_select_rebuilt, nested_best_oof, nested_best_oof_per_fold  # noqa: E402
from sklearn.model_selection import StratifiedGroupKFold  # noqa: E402

SEED = 7001
CANDIDATES = ["a__achiral", "a__chiral", "b__achiral"]


@pytest.fixture(scope="module")
def data():
    """60 compounds, two classes, some stereo pairs sharing a group, five outer folds."""
    rng = np.random.default_rng(42)
    n = 60
    y = np.array([0, 1] * (n // 2))
    groups = np.arange(n)
    groups[1::7] = groups[0::7][: len(groups[1::7])]  # a few stereo pairs share a group
    folds = np.tile(np.arange(5), n // 5)
    sims = {}
    for c in CANDIDATES:
        A = rng.random((n, n))
        S = (A + A.T) / 2
        np.fill_diagonal(S, 1.0)
        sims[c] = S
    return y, groups, folds, sims


class Recorder:
    """A ``make_sims`` that returns a fixed matrix and remembers what it was asked for."""

    def __init__(self, sims):
        self.sims, self.calls = sims, []

    def __call__(self, fit_idx, tag):
        self.calls.append((np.array(fit_idx, copy=True), tag))
        return self.sims


def _inner_splits(tr, y, groups, seed):
    inner = StratifiedGroupKFold(n_splits=N_INNER, shuffle=True, random_state=seed)
    return list(inner.split(tr, y[tr], groups[tr]))


def test_inner_select_rebuilt_never_fits_on_an_inner_validation_row(data):
    y, groups, folds, sims = data
    tr = np.where(folds != 0)[0]
    rec = Recorder(sims)
    inner_select_rebuilt(rec, tr, y, groups, SEED, CANDIDATES)
    splits = _inner_splits(tr, y, groups, SEED)
    assert len(rec.calls) == N_INNER, "one rebuild per inner split"
    for (fit, tag), (itr, ite) in zip(rec.calls, splits):
        assert tag[0] == "inner" and tag[1] == SEED
        assert not set(fit) & set(tr[ite]), f"{tag}: fit rows include inner-validation rows"
        assert not set(fit) & set(np.where(folds == 0)[0]), f"{tag}: fit rows include outer test rows"
        assert np.array_equal(np.sort(fit), np.sort(tr[itr])), f"{tag}: fit rows are not the inner-training rows"


def test_nested_best_oof_per_fold_never_fits_on_a_held_out_row(data):
    y, groups, folds, sims = data
    rec = Recorder(sims)
    nested_best_oof_per_fold(rec, y, folds, groups, SEED, CANDIDATES)
    ks = np.unique(folds)
    assert len(rec.calls) == len(ks) * (N_INNER + 1), "N_INNER inner rebuilds + 1 outer rebuild per fold"
    for fit, tag in rec.calls:
        if tag[0] == "outer":
            k = tag[1]
            te, tr = np.where(folds == k)[0], np.where(folds != k)[0]
            assert not set(fit) & set(te), f"{tag}: outer fit rows include outer test rows"
            assert np.array_equal(np.sort(fit), tr)
        else:
            assert tag[0] == "inner"
            k = tag[1] - SEED  # the inner seed is seed + k, so the tag names its outer fold
            assert k in ks, f"{tag}: inner seed is not seed + k for any outer fold"
            te, tr = np.where(folds == k)[0], np.where(folds != k)[0]
            itr, ite = _inner_splits(tr, y, groups, tag[1])[tag[2]]
            assert not set(fit) & set(te), f"{tag}: inner fit rows include outer test rows"
            assert not set(fit) & set(tr[ite]), f"{tag}: inner fit rows include inner-validation rows"


def test_inner_seeds_are_seed_plus_k(data):
    y, groups, folds, sims = data
    rec = Recorder(sims)
    nested_best_oof_per_fold(rec, y, folds, groups, SEED, CANDIDATES)
    inner_seeds = sorted({tag[1] for _, tag in rec.calls if tag[0] == "inner"})
    assert inner_seeds == [SEED + int(k) for k in np.unique(folds)]


def test_with_a_fixed_matrix_the_per_fold_path_equals_nested_best_oof(data):
    """The discriminating check: same matrix in, same scores out, bit for bit."""
    y, groups, folds, sims = data
    got = nested_best_oof_per_fold(Recorder(sims), y, folds, groups, SEED, CANDIDATES)
    want = nested_best_oof(sims, y, folds, groups, SEED, CANDIDATES)
    assert np.array_equal(got, want)


def test_the_equality_check_can_fail(data):
    """Without this, the equality test would also pass for a function that ignored make_sims."""
    y, groups, folds, sims = data
    other = {c: np.flip(S) for c, S in sims.items()}
    got = nested_best_oof_per_fold(Recorder(other), y, folds, groups, SEED, CANDIDATES)
    want = nested_best_oof(sims, y, folds, groups, SEED, CANDIDATES)
    assert not np.array_equal(got, want)
