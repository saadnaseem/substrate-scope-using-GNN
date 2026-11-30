"""The nested AutoML arm (13_automl_ladder.NESTED_ARM) is chosen on inner scores only.

An earlier version picked one descriptor rung for the whole comparison grid by its outer-fold
AUROC, which is selection on the test folds. The arm is now nested like `knn_nested_best`: in
each outer fold it takes the pH 7 AutoGluon rung with the highest inner validation score
(`score_val_best`). These tests hold it to that.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pandas as pd
import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))


@pytest.fixture(scope="module")
def m():
    spec = importlib.util.spec_from_file_location("ladder_13", SCRIPTS / "13_automl_ladder.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _meta(scores: dict, outer: dict) -> pd.DataFrame:
    rows = []
    for (rung, fold), sv in scores.items():
        rows.append(dict(rung=rung, variant="combined", split_type="random", repeat=0, fold=fold,
                         score_val_best=sv, outer_auroc=outer[(rung, fold)]))
    return pd.DataFrame(rows)


def test_selection_follows_the_inner_score(m):
    scores = {("ag_rdkit2d", 0): 0.80, ("ag_morfeus3d", 0): 0.90, ("ag_combined", 0): 0.85,
              ("ag_rdkit2d", 1): 0.95, ("ag_morfeus3d", 1): 0.70, ("ag_combined", 1): 0.75}
    outer = {k: 0.5 for k in scores}
    ch = m.select_nested(_meta(scores, outer)).set_index("fold").rung.to_dict()
    assert ch == {0: "ag_morfeus3d", 1: "ag_rdkit2d"}


def test_selection_never_reads_the_outer_auroc(m):
    """Negative test: make the outer AUROC favour a different rung; the choice must not move."""
    scores = {("ag_rdkit2d", 0): 0.80, ("ag_morfeus3d", 0): 0.90, ("ag_combined", 0): 0.85}
    flat = {k: 0.5 for k in scores}
    rigged = {("ag_rdkit2d", 0): 0.99, ("ag_morfeus3d", 0): 0.10, ("ag_combined", 0): 0.20}
    a = m.select_nested(_meta(scores, flat))
    b = m.select_nested(_meta(scores, rigged))
    assert a.rung.tolist() == b.rung.tolist() == ["ag_morfeus3d"]


def test_ablation_and_failed_rungs_are_never_candidates(m):
    scores = {("ag_rdkit2d", 0): 0.1, ("ag_morfeus3d", 0): 0.1, ("ag_combined", 0): 0.1,
              ("ag_morfeus3d_neutral", 0): 0.99, ("ag_morfeus3d_minconf", 0): 0.99}
    ch = m.select_nested(_meta(scores, {k: 0.5 for k in scores}))
    assert ch.rung.tolist() == ["ag_rdkit2d"]  # tie among candidates -> earliest in order


def test_a_fold_missing_a_candidate_is_not_selected(m):
    scores = {("ag_rdkit2d", 0): 0.9, ("ag_morfeus3d", 0): 0.8}
    assert m.select_nested(_meta(scores, {k: 0.5 for k in scores})).empty


def test_the_grid_uses_the_nested_arm_not_an_outer_pick():
    """31 and 33 name the arm; neither may rank descriptor models by outer AUROC to choose it."""
    for script in ("31_pairwise_tests.py", "33_figures.py", "15_descriptor_controls.py"):
        src = (SCRIPTS / script).read_text()
        assert "ag_nested_best" in src or "NESTED_ARM" in src, f"{script} does not use the nested arm"
        assert 'sort_values("auroc", ascending=False).model.iloc[0]' not in src, \
            f"{script} still picks a descriptor rung by outer AUROC"
