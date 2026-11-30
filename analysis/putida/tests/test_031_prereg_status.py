"""Spec 032: the pre-registration status recorded beside every comparison.

`plan.md` §1 fixes one primary comparison and names its secondaries. Everything else was run
after the results were seen. The distinction is the whole point of pre-registering, so the
machine-readable table has to carry it — and carry it correctly.

An earlier version keyed the lookup on the question text. One key was reworded, the lookup
missed, and the comparison inherited a default of "pre-registered secondary": the artefact
asserted a pre-registration that never happened, and contradicted `VERDICT.md` while doing it.
These tests exist because no test caught that.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS, OUT = ROOT / "scripts", ROOT / "out"
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from _common import out_path  # noqa: E402  (ADR-034 version resolver)
BEST_DESC = "ag_nested_best"  # the nested AutoML arm (ADR-036)


@pytest.fixture(scope="module")
def m():
    sys.path.insert(0, str(SCRIPTS))
    spec = importlib.util.spec_from_file_location("pairwise_31", SCRIPTS / "31_pairwise_tests.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# Comparisons plan.md §1 does NOT name: each must come back "post hoc".
@pytest.mark.parametrize("a, b", [
    ("ag_morfeus3d", "ag_morfeus3d_neutral"),   # protonation — the one that slipped through
    ("ag_combined", "ag_rdkit2d"),              # what 3D adds
    ("dmpnn_rdkit", "dmpnn_graph"),             # RDKit vs graph-only
    ("dmpnn_rdkit", "lr_rdkit2d"),              # feature-matched logistic rung
    ("gbm_ecfp4", "knn_nested_best"),           # LightGBM-ECFP4 is not "AutoML"
])
def test_comparisons_absent_from_the_plan_are_post_hoc(m, a, b):
    assert m.prereg_status(a, b, BEST_DESC, False) == "post hoc"


@pytest.mark.parametrize("a, b", [
    ("dmpnn_rdkit", "knn_nested_best"),
    ("dmpnn_rdkit", BEST_DESC),                 # "D-MPNN vs AutoML"
    (BEST_DESC, "knn_nested_best"),             # "AutoML vs Tanimoto"
    ("dmpnn_rdkit", "source_prior_3level"),     # "every model vs the prior"
    (BEST_DESC, "source_prior_3level"),
])
def test_comparisons_named_in_the_plan_are_pre_registered(m, a, b):
    assert m.prereg_status(a, b, BEST_DESC, False) == "pre-registered secondary"


def test_the_primary_is_labelled_primary(m):
    assert m.prereg_status("dmpnn_rdkit", "knn_nested_best", BEST_DESC, True) \
        == "PRIMARY (pre-registered)"


def test_an_unclassified_comparison_raises_rather_than_defaulting(m):
    """A guard without a test asserting it refuses is not a guard.

    Defaulting is what produced the defect: an unlisted pair must stop the run, not inherit
    the more favourable label.
    """
    with pytest.raises(m.UnclassifiedComparison, match="no pre-registration status"):
        m.prereg_status("some_new_model", "another_new_model", BEST_DESC, False)


def test_the_best_descriptor_rung_is_matched_by_role_not_by_name(m):
    """`best_desc` is chosen at run time, so the mapping must follow the role."""
    for rung in ("ag_rdkit2d", "ag_combined", "ag_morfeus3d"):
        assert m.prereg_status("dmpnn_rdkit", rung, rung, False) == "pre-registered secondary"


def test_no_post_hoc_key_is_dead(m):
    """A key matching no emitted pair is a silent bug: it protects nothing."""
    models = {"dmpnn_rdkit", "dmpnn_graph", "knn_nested_best", "lr_rdkit2d", "gbm_ecfp4",
              "ag_rdkit2d", "ag_morfeus3d", "ag_combined", "ag_morfeus3d_neutral",
              "ag_morfeus3d_minconf", "ag_nested_best", "source_prior_3level"}
    assert m.unused_post_hoc_keys(models, BEST_DESC) == []


@pytest.mark.skipif(not (out_path("pairwise_tests.csv")).is_file(), reason="pairwise not built")
def test_the_committed_table_agrees_with_the_classifier(m):
    """Every committed row must carry the status the rule gives it."""
    import pandas as pd

    df = pd.read_csv(out_path("pairwise_tests.csv"))
    assert "prereg_status" in df.columns
    best = m  # the rule is pair-based; best_desc only renames the descriptor role
    for r in df.itertuples():
        expected = best.prereg_status(r.model_a, r.model_b, BEST_DESC,
                                      r.role.startswith("PRIMARY"))
        assert r.prereg_status == expected, (
            f"{r.model_a} vs {r.model_b} ({r.variant}/{r.split_type}) is recorded as "
            f"{r.prereg_status!r} but the rule gives {expected!r}")


@pytest.mark.skipif(not (out_path("pairwise_tests.csv")).is_file(), reason="pairwise not built")
def test_the_protonation_comparison_is_post_hoc_in_the_committed_table():
    """The specific row that was mislabelled."""
    import pandas as pd

    df = pd.read_csv(out_path("pairwise_tests.csv"))
    rows = df[(df.model_a == "ag_morfeus3d") & (df.model_b == "ag_morfeus3d_neutral")]
    assert not rows.empty, "fixture expects the protonation comparison to be present"
    assert set(rows.prereg_status) == {"post hoc"}
