"""Spec 032: the stereo-pair classifier that the stereochemistry argument rests on.

`RESULTS.md` argues that the Morfeus-3D rungs' above-chance pair accuracy is *not* evidence of
configuration sensitivity, because the effect does not vanish on enantiomer pairs where scalar
3D descriptors are identical in expectation. That argument is only as good as the split, so
the classifier needs tests — including the case that first got it wrong: a racemate with an
unassigned centre is neither an enantiomer nor a diastereomer of a resolved enantiomer.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
pytest.importorskip("rdkit")


@pytest.fixture(scope="module")
def m():
    sys.path.insert(0, str(SCRIPTS))
    spec = importlib.util.spec_from_file_location("stratified_32", SCRIPTS / "32_stratified_analysis.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


L_SER, D_SER = "N[C@@H](CO)C(=O)O", "N[C@H](CO)C(=O)O"
D_MALIC, DL_MALIC = "O=C(O)C[C@H](O)C(=O)O", "O=C(O)CC(O)C(=O)O"
# Threonine isomers: two centres, both assigned in every form, so the pair isolates the
# enantiomer/diastereomer distinction without an unassigned anomeric centre confusing it.
L_THR = "N[C@@H]([C@@H](C)O)C(=O)O"
L_ALLO_THR = "N[C@@H]([C@H](C)O)C(=O)O"     # differs at one of the two centres
D_THR = "N[C@H]([C@H](C)O)C(=O)O"           # differs at both: the mirror image
#: An open-chain sugar SMILES whose anomeric centre is left unassigned.
GLUCOSE_UNRESOLVED_ANOMER = "OC[C@H]1OC(O)[C@H](O)[C@@H](O)[C@@H]1O"


def test_mirror_images_are_enantiomers(m):
    assert m.stereo_relation(L_SER, D_SER) == "enantiomer"
    assert m.stereo_relation(D_SER, L_SER) == "enantiomer"


def test_same_centres_different_configuration_are_diastereomers(m):
    assert m.stereo_relation(L_THR, L_ALLO_THR) == "diastereomer"
    assert m.stereo_relation(L_THR, D_THR) == "enantiomer"   # both centres inverted


def test_a_racemate_against_a_resolved_enantiomer_is_not_a_diastereomer(m):
    """The defect this guards against.

    "D,L-Malic Acid" carries no assigned configuration, so pairing it with D-malic acid
    cannot test configuration — the embedder picks one. Classing it as a diastereomer put a
    pair that proves nothing into the group used to argue configuration is being tested.
    """
    got = m.stereo_relation(DL_MALIC, D_MALIC)
    assert got != "diastereomer", f"racemate pair classed as {got!r}"
    assert got == "unspecified"
    assert m.stereo_relation(D_MALIC, DL_MALIC) == "unspecified"


def test_an_achiral_pair_is_not_a_diastereomer(m):
    """Two molecules with no stereocentres have no stereo relationship to report."""
    assert m.stereo_relation("CCO", "CCC") == "unspecified"
    assert m.stereo_relation("c1ccccc1", "CCO") == "unspecified"


def test_pairs_with_different_numbers_of_centres_are_unspecified(m):
    """A one-centre molecule and a multi-centre one are not stereoisomers of each other."""
    assert m.stereo_relation(L_SER, L_THR) == "unspecified"


def test_an_unassigned_anomeric_centre_makes_the_pair_unspecified(m):
    """A sugar drawn without its anomeric configuration cannot test configuration either."""
    assert m.stereo_relation(GLUCOSE_UNRESOLVED_ANOMER, GLUCOSE_UNRESOLVED_ANOMER) == "unspecified"


def test_unparseable_smiles_are_reported_not_guessed(m):
    assert m.stereo_relation("not a molecule", L_SER) == "unparsed"
    assert m.stereo_relation(L_SER, "also not a molecule") == "unparsed"


@pytest.mark.skipif(not (Path(__file__).resolve().parents[1] / "out"
                         / "activity_cliffs_classified.csv").is_file(),
                    reason="stratified analysis not run")
def test_the_committed_classification_has_no_racemate_in_the_diastereomer_group():
    import pandas as pd

    out = Path(__file__).resolve().parents[1] / "out"
    df = pd.read_csv(out / "activity_cliffs_classified.csv")
    assert set(df.pair_class) <= {"enantiomer", "diastereomer", "unspecified", "unparsed"}
    racemates = df[df.name_positive.str.contains("D,L-", na=False)
                   | df.name_negative.str.contains("D,L-", na=False)]
    assert not racemates.empty, "fixture expects the D,L-malic pair to be present"
    assert set(racemates.pair_class) == {"unspecified"}, (
        f"a racemate pair is classed as {sorted(set(racemates.pair_class))}")
