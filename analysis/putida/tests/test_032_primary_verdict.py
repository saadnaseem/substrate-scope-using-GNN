"""Spec 032 FR-019: the pre-registered primary comparison can never come out empty.

On 2026-10-12 the unified table was built at 00:27, six hours before the D-MPNN harness
finished. ``comparison_grid`` drops any pair whose model is absent, so the pre-registered
primary (D-MPNN vs similarity floor) was dropped without a word and ``primary_verdict.json``
was written as ``{}``. It stayed that way for two weeks. These tests make that impossible.
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pandas as pd
import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
OUT = Path(__file__).resolve().parents[1] / "out"
import sys  # noqa: E402
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from _common import out_path  # noqa: E402  (ADR-034 version resolver)


def _load_31():
    spec = importlib.util.spec_from_file_location("pairwise_tests_31", SCRIPTS / "31_pairwise_tests.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _row(role, delta, lo, hi):
    return dict(role=role, n=226, prevalence=0.4956, auroc_a=0.80, auroc_b=0.80 - delta,
                delta_auroc=delta, delta_ci_low_bca=lo, delta_ci_high_bca=hi, bootstrap_p=0.04,
                nb_p=0.05, nb_t=2.0)


def test_FR_019_primary_absent_raises():
    m = _load_31()
    res = pd.DataFrame([_row("secondary", 0.02, -0.01, 0.05)])
    with pytest.raises(m.PrimaryComparisonMissing):
        m.decide_primary(res, best_desc="ag_combined", met=_met())


def test_FR_019_primary_models_missing_from_oof_raises():
    m = _load_31()
    with pytest.raises(m.PrimaryComparisonMissing, match="dmpnn_rdkit"):
        m.require_primary_models({"knn_nested_best", "lr_rdkit2d"})


@pytest.mark.parametrize("delta, lo, hi, word", [
    (0.03, 0.005, 0.06, "upheld"),      # CI excludes 0 in the D-MPNN's favour
    (0.01, -0.02, 0.04, "weakened"),    # CI contains 0, point favours the D-MPNN
    (0.00, -0.03, 0.03, "withdrawn"),   # baseline equals the D-MPNN
    (-0.02, -0.05, 0.01, "withdrawn"),  # baseline exceeds the D-MPNN
])
def test_FR_019_decision_rule_is_the_pre_registered_one(delta, lo, hi, word):
    m = _load_31()
    res = pd.DataFrame([_row("PRIMARY (pre-registered)", delta, lo, hi)])
    assert m.decide_primary(res, best_desc="ag_combined", met=_met())["verdict"] == word


@pytest.mark.skipif(not (out_path("primary_verdict.json")).is_file(), reason="run 31 first")
def test_FR_019_committed_verdict_is_not_empty():
    v = json.loads((out_path("primary_verdict.json")).read_text())
    assert v.get("verdict") in {"upheld", "weakened", "withdrawn"}, (
        "primary_verdict.json carries no verdict -- the pre-registered comparison did not run. "
        "Re-run the 032 step of run_all.sh after 030 and 031 are complete.")


# --------------------------------------------------------------- confound comparator

COLS = ["model", "variant", "split_type", "auroc", "auroc_ci_low", "auroc_ci_high", "confounded"]


def _met(models=("dmpnn_rdkit", "source_prior_3level")):
    """A minimal metrics table for the primary cell; an empty one keeps its columns."""
    rows = [dict(model=m, variant="combined", split_type="random", auroc=0.84, auroc_ci_low=0.79,
                 auroc_ci_high=0.88, confounded=True) for m in models]
    return pd.DataFrame(rows, columns=COLS)


def test_confound_fields_report_the_prior_beside_the_verdict():
    m = _load_31()
    out = m._confound_fields(_met())
    assert out["confounded"] is True
    assert out["source_prior_auroc"] == 0.84
    assert out["source_prior_ci95"] == [0.79, 0.88]
    assert "confounded" in out["confound_note"] or "confound" in out["confound_note"]


@pytest.mark.parametrize("models", [("dmpnn_rdkit",), ("source_prior_3level",), ()])
def test_missing_comparator_aborts_rather_than_dropping_the_field(models):
    """A verdict without its no-molecule comparator must fail loudly, not look complete.

    The empty ``primary_verdict.json`` that reopened this spec was exactly this defect: a
    silent drop that left a plausible-looking artefact behind.
    """
    m = _load_31()
    with pytest.raises(m.ConfoundComparatorMissing, match="absent from metrics_all_models"):
        m._confound_fields(_met(models))


def test_missing_metrics_table_aborts():
    m = _load_31()
    with pytest.raises(m.ConfoundComparatorMissing, match="without the metrics table"):
        m._confound_fields(None)
