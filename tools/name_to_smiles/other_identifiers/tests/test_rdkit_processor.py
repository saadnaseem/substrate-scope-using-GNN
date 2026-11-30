import pytest

from pipeline import rdkit_processor as rp


def test_parse_smiles_valid():
    mol = rp.parse_smiles("CCO")
    assert mol is not None


def test_parse_smiles_invalid():
    with pytest.raises(ValueError):
        rp.parse_smiles("not_a_smiles")


def test_strip_to_parent_keeps_largest_heavy_fragment():
    mol = rp.parse_smiles("CC.[Na+]")
    parent, salt = rp.strip_to_parent(mol)
    assert salt is True
    assert parent.GetNumHeavyAtoms() == 2  # keeps ethane, drops sodium


def test_compute_identifiers_contains_all():
    mol = rp.parse_smiles("CCO")
    result = rp.compute_identifiers(mol)
    assert "parent_smiles" in result
    assert "molecular_formula" in result
    assert result["inchi"].startswith("InChI=")
    assert len(result["inchikey"]) == 27

