"""spec 002 -- the review registry and its guards.

The point of these tests is the negative cases. A guard that has never been
seen to fire is a comment (tech-stack § 7), and every guard here exists to stop
a *half*-recorded review from being treated as a review.
"""
import csv

import pytest

from pmcurate import paths, strains


def _write(path, rows, fields=None):
    with open(path, "w", encoding=paths.ENC, newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(fields or strains.REVIEW_FIELDS),
                           lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    return str(path)


def _row(**over):
    row = {"organism_name": "Listeria monocytogenes", "strain_verbatim": "EGDe",
           "strain_id": "EGDe", "strain_role": "wild_type",
           "reviewed_by": "curator", "reviewed_on": "2026-09-08",
           "reason": "hand-verified against the source paper"}
    row.update(over)
    return row


# --- FR-007 / FR-009: the real, shipped registry ---------------------------

def test_FR_007_FR_009_the_shipped_registry_loads():
    reg = strains.load_review_registry(paths.STRAIN_REVIEW)
    assert len(reg) == 24, len(reg)
    assert ("Listeria monocytogenes", "EGDe") in reg
    assert all(v["strain_role"] in strains.STRAIN_ROLES for v in reg.values())
    assert all(v["reason"] and v["reviewed_by"] and v["reviewed_on"]
               for v in reg.values())


def test_FR_007_key_squashes_whitespace_but_not_case():
    assert strains.review_key("L. monocytogenes ", " EGDe") == (
        "L. monocytogenes", "EGDe")
    assert strains.review_key("L. monocytogenes", "egde") != (
        "L. monocytogenes", "EGDe")


# --- FR-010..FR-013: every guard, one test each -----------------------------

def test_FR_013_guard_absent_registry_aborts(tmp_path):
    with pytest.raises(strains.RegistryError) as e:
        strains.load_review_registry(str(tmp_path / "nope.csv"))
    assert "absent" in str(e.value)


@pytest.mark.parametrize("field", ["reviewed_by", "reviewed_on", "reason"])
def test_FR_010_guard_incomplete_review_aborts(tmp_path, field):
    path = _write(tmp_path / "r.csv", [_row(**{field: ""})])
    with pytest.raises(strains.RegistryError) as e:
        strains.load_review_registry(path)
    assert field in str(e.value)


def test_FR_011_guard_out_of_vocabulary_role_aborts(tmp_path):
    path = _write(tmp_path / "r.csv", [_row(strain_role="knockout")])
    with pytest.raises(strains.RegistryError) as e:
        strains.load_review_registry(path)
    assert "knockout" in str(e.value)


def test_FR_012_guard_duplicate_key_aborts(tmp_path):
    path = _write(tmp_path / "r.csv", [_row(), _row(strain_role="mutant")])
    with pytest.raises(strains.RegistryError) as e:
        strains.load_review_registry(path)
    assert "duplicate" in str(e.value)


def test_guard_blank_key_aborts(tmp_path):
    path = _write(tmp_path / "r.csv", [_row(strain_verbatim="")])
    with pytest.raises(strains.RegistryError) as e:
        strains.load_review_registry(path)
    assert "key" in str(e.value)


# --- FR-008: the human outranks the rule -----------------------------------

def test_FR_008_registry_outranks_a_rule_outcome(tmp_path):
    """'WO-1 white' is variant_state by rule. A curator who has read the paper
    and says otherwise must win, or a misfiring rule is uncorrectable outside
    the code."""
    reg = strains.load_review_registry(_write(tmp_path / "r.csv", [
        _row(organism_name="Candida albicans", strain_verbatim="WO-1 white",
             strain_id="WO-1 white", strain_role="mutant",
             reason="hypothetical override, for the test")]))
    assert strains.classify_role("WO-1 white", "Candida albicans") == "variant_state"
    assert strains.classify_role("WO-1 white", "Candida albicans", reg) == "mutant"


def test_FR_008_a_review_rescues_a_designation_from_unreviewed(tmp_path):
    reg = strains.load_review_registry(_write(tmp_path / "r.csv", [_row()]))
    assert strains.resolve("EGDe", "Listeria monocytogenes") == ("EGDe", "unreviewed")
    assert strains.resolve("EGDe", "Listeria monocytogenes", reg) == ("EGDe", "wild_type")


def test_FR_008_registry_only_applies_to_its_own_organism(tmp_path):
    """The key is (organism, designation): '168' means different things in
    different species, so a review must not leak across organisms."""
    reg = strains.load_review_registry(_write(tmp_path / "r.csv", [_row()]))
    assert strains.classify_role("EGDe", "Bacillus subtilis", reg) == "unreviewed"


def test_registry_strain_id_wins_when_given(tmp_path):
    reg = strains.load_review_registry(_write(tmp_path / "r.csv", [
        _row(strain_verbatim="EGD-e", strain_id="EGDe")]))
    assert strains.resolve("EGD-e", "Listeria monocytogenes", reg)[0] == "EGDe"
