"""Tests for the shared Phase P machinery used by specs 029-032.

Each guards a defect class that would silently change a reported number: a metric that
disagrees with the reference implementation, a bookkeeping column leaking into the descriptor
features, a stale figure shipping, or kNN selection touching the test fold.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))

import _metrics as M  # noqa: E402
from _features import PHYSICAL, SPECIES, morfeus_features  # noqa: E402
from _knn import knn_scores, nested_knn_fold  # noqa: E402


def test_metrics_match_sklearn():
    from sklearn.metrics import average_precision_score, f1_score, matthews_corrcoef, roc_auc_score
    rng = np.random.default_rng(0)
    for _ in range(100):
        y = rng.integers(0, 2, 60)
        if y.min() == y.max():
            continue
        s = np.round(rng.random(60), 1)  # ties on purpose
        assert M.auroc(y, s) == pytest.approx(roc_auc_score(y, s), abs=1e-12)
        assert M.auprc(y, s) == pytest.approx(average_precision_score(y, s), abs=1e-12)
        t = M.threshold_metrics(y, s)
        assert t["mcc"] == pytest.approx(matthews_corrcoef(y, s >= 0.5), abs=1e-12)
        assert t["f1"] == pytest.approx(f1_score(y, s >= 0.5), abs=1e-12)


def test_bootstrap_ci_brackets_point_and_records_settings():
    rng = np.random.default_rng(1)
    y = rng.integers(0, 2, 80)
    S = np.column_stack([y * 0.6 + rng.random(80) for _ in range(5)])
    res = M.summarise(y, S, n_boot=300)
    assert res["auroc_ci_low"] <= res["auroc"] <= res["auroc_ci_high"]
    assert res["n_boot"] == 300 and res["boot_seed"] == M.BOOT_SEED


def test_bootstrap_preserves_class_sizes():
    y = np.array([1] * 30 + [0] * 70)
    for idx in M.stratified_bootstrap_indices(y, n_boot=20):
        assert y[idx].sum() == 30


def test_morfeus_whitelist_excludes_conformer_bookkeeping():
    row = {c: 1.0 for c in SPECIES + PHYSICAL + [f"{p}_sd" for p in PHYSICAL]}
    row.update(inchikey="X", is_zwitterion="True", n_conformers_requested=200, xtb_window_kcal=10.0, n_eff=2.0)
    F = morfeus_features(pd.DataFrame([row]))
    assert not any(c in F.columns for c in ("m3d_n_conformers_requested", "m3d_xtb_window_kcal", "m3d_n_eff"))
    assert F.shape[1] == len(SPECIES) + 2 * len(PHYSICAL)
    assert F["m3d_is_zwitterion"].iloc[0] == 1.0


def test_knn_score_is_similarity_weighted_fraction():
    S = np.array([[0.9, 0.5, 0.1]])
    y = np.array([1, 0, 1])
    assert knn_scores(S, y, ks=(2,))[2][0] == pytest.approx(0.9 / 1.4)


def test_nested_knn_selection_never_reads_test_labels():
    """Flipping every test label must not change the selected configuration or k."""
    rng = np.random.default_rng(2)
    n = 60
    y = rng.integers(0, 2, n)
    sims = {c: rng.random((n, n)) for c in ("a", "b")}
    for S in sims.values():
        np.fill_diagonal(S, 1.0)
    groups = np.arange(n)
    te, tr = np.arange(0, 12), np.arange(12, n)
    _, best1, k1, _ = nested_knn_fold(sims, tr, te, y, groups, 0, ["a", "b"])
    y2 = y.copy()
    y2[te] = 1 - y2[te]
    _, best2, k2, _ = nested_knn_fold(sims, tr, te, y2, groups, 0, ["a", "b"])
    assert (best1, k1) == (best2, k2)


def test_stale_figure_is_detected(tmp_path, monkeypatch):
    import _common
    import _figlib as F
    monkeypatch.setattr(_common, "PHASE_P_ROOT", tmp_path)
    src = tmp_path / "input.csv"
    src.write_text("a\n1\n")
    monkeypatch.setattr(F, "REPO_ROOT", tmp_path)
    man = tmp_path / "figure_manifest.json"
    monkeypatch.setattr(F, "MANIFEST", man)
    man.write_text(json.dumps({"fig": {"inputs": {"input.csv": _common.file_hash(src)}}}))
    assert F.check_manifest() == []
    src.write_text("a\n2\n")
    assert F.check_manifest() == ["fig"]


# ---- spec 031 FR-025: chemprop 1.7.1 prints SMILES as a list repr ---------------------------
# 25_dmpnn_interpret.py fed "['O=C(O)CO']" to RDKit, crashed after ~5 h of interpretation, and
# would otherwise have mapped every compound to a NaN InChIKey and merged no labels at all.

@pytest.mark.parametrize("raw, expected", [
    ("['O=C(O)CO']", "O=C(O)CO"),
    ("[\"OCCCCCO\"]", "OCCCCCO"),
    ("['CC[C@H](C)[C@H](N)C(=O)O']", "CC[C@H](C)[C@H](N)C(=O)O"),
    ("O=C(O)CO", "O=C(O)CO"),          # already plain: unchanged
    ("  O=C(O)CO ", "O=C(O)CO"),
])
def test_FR_025_unlist_smiles(raw, expected):
    from _common import unlist_smiles
    assert unlist_smiles(raw) == expected


def test_FR_025_unlist_smiles_rejects_multi_molecule_lists():
    from _common import unlist_smiles
    with pytest.raises(ValueError, match="one molecule"):
        unlist_smiles("['CCO', 'CCN']")
