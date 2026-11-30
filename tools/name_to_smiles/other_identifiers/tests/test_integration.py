import pandas as pd

import smiles_converter as sc


def test_process_row_end_to_end(monkeypatch):
    # Stub PubChem enrichment
    def fake_resolve(smiles: str, inchikey: str):
        return {
            "pubchem_cid": 1,
            "iupac_name": "ethanol",
            "pubchem_formula": "C2H6O",
        }

    monkeypatch.setattr(sc, "resolve_and_enrich", fake_resolve)

    row = pd.Series({"compound": "Ethanol", "SMILES": "CCO"})
    result = sc.process_row(row)

    assert result.compound == "Ethanol"
    assert result.parent_smiles  # canonical from RDKit
    assert result.inchikey
    assert result.pubchem_cid == 1
    assert result.iupac_name == "ethanol"
    assert result.pubchem_formula == "C2H6O"
    assert "formula_mismatch" not in result.warnings

