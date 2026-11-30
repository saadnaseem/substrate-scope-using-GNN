"""ADR-026: the PM1/PM2A coverage ceiling is measured, not asserted.

ADR-026 keeps `pm_mining` scale-up deferred because the panel is fixed. That argument is
only as good as its counts, so the counts come from an artefact and these tests pin the
matching behaviour that produces them.
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS, OUT = ROOT / "scripts", ROOT / "out"
import sys  # noqa: E402
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from _common import out_path  # noqa: E402  (ADR-034 version resolver)


def _load_36():
    spec = importlib.util.spec_from_file_location("pm_panel_scope_36", SCRIPTS / "36_pm_panel_scope.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def m():
    return _load_36()


@pytest.mark.parametrize("a, b", [
    ("D-Glucose", "d glucose"),                              # case and spacing only
    ("ß-Hydroxy Butyric Acid", "β-Hydroxy Butyric Acid"),    # German sharp s typed for Greek beta
    ("alpha-Hydroxybutyric acid", "α-Hydroxy Butyric Acid"), # same prefix, ASCII vs Greek
    ("N-Acetyl-D-Glucosamine", "N Acetyl D Glucosamine"),    # punctuation only
    ("D,L-Malic Acid", "DL-Malic acid"),                     # one prefix written two ways
])
def test_name_folding_joins_only_spellings_of_the_same_well(m, a, b):
    assert m.norm_name(a) == m.norm_name(b)


@pytest.mark.parametrize("a, b", [
    ("D-Serine", "L-Serine"),                     # PM1 B01 and PM1 G03: two different wells
    ("D-Malic Acid", "L-Malic Acid"),             # PM1 G11 and PM1 G12
    ("D-Malic Acid", "D,L-Malic Acid"),           # PM1 G11 and PM1 C03
    ("L-Arabinose", "D-Arabinose"),               # PM1 A02 and PM2A B05
    ("L-Fucose", "D-Fucose"),                     # PM1 B04 and PM2A B11
    ("m-Hydroxyphenyl Acetic Acid", "p-Hydroxyphenyl Acetic Acid"),
    ("α-Hydroxy Butyric Acid", "β-Hydroxy Butyric Acid"),   # PM1 E07 and PM2A E08
    ("cis-Aconitic Acid", "trans-Aconitic Acid"),
    ("D-Glucose", "D-Galactose"),
    ("Citric Acid", "Citraconic Acid"),
])
def test_different_wells_never_share_a_key(m, a, b):
    """If two wells collapse onto one key, one marks the other covered.

    That would over-count coverage, and the residual would stop being an upper bound on
    what a literature mine could add -- which is the whole claim ADR-026 rests on.
    """
    assert m.norm_name(a) != m.norm_name(b)


def test_norm_name_tolerates_missing_values(m):
    assert m.norm_name(None) == "" and m.norm_name(float("nan")) == ""


@pytest.mark.skipif(not (out_path("pm_panel_scope.json")).is_file(), reason="scope not built")
def test_the_summary_adds_up_and_is_labelled_as_an_upper_bound():
    s = json.loads((out_path("pm_panel_scope.json")).read_text())
    assert s["n_panel_wells_covered"] + s["n_panel_wells_uncovered"] == s["n_test_wells"]
    assert len(s["uncovered_compounds"]) == s["n_panel_wells_uncovered"]
    assert "upper bound" in s["uncovered_upper_bound_note"]


@pytest.mark.skipif(not (out_path("pm_panel_scope.csv")).is_file(), reason="scope not built")
def test_every_panel_well_is_accounted_for_in_the_csv():
    df = pd.read_csv(out_path("pm_panel_scope.csv"))
    s = json.loads((out_path("pm_panel_scope.json")).read_text())
    assert len(df) == s["n_test_wells"]
    assert int(df.covered.sum()) == s["n_panel_wells_covered"]
    assert set(df.plate_id) == set(s["panel_plates"])


@pytest.mark.skipif(not (out_path("pm_panel_scope.csv")).is_file(), reason="scope not built")
def test_no_two_panel_wells_collapse_onto_one_key_except_a_real_repeat():
    """Across the real panel, a shared key must be the same compound on two plates."""
    df = pd.read_csv(out_path("pm_panel_scope.csv"))
    shared = df.groupby("name_key").filter(lambda g: len(g) > 1)
    for key, g in shared.groupby("name_key"):
        assert g.compound.str.lower().str.strip().nunique() == 1, (
            f"key {key!r} covers different compounds: {sorted(set(g.compound))}")
