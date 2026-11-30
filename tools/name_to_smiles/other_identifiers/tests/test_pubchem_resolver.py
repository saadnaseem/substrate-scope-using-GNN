import types

import pytest

import pipeline.pubchem_resolver as pr


class DummyResponse:
    def __init__(self, status_code=200, json_data=None):
        self.status_code = status_code
        self._json = json_data or {}

    def raise_for_status(self):
        if self.status_code >= 400:
            raise Exception("http error")

    def json(self):
        return self._json


def test_resolve_cid_by_inchikey(monkeypatch):
    def fake_get(url, timeout=15):
        assert "inchikey" in url
        return DummyResponse(
            200,
            {"IdentifierList": {"CID": [12345]}},
        )

    monkeypatch.setattr(pr.requests, "get", fake_get)
    cid = pr.resolve_cid_by_inchikey("ABC")
    assert cid == 12345


def test_resolve_cid_by_smiles(monkeypatch):
    def fake_get(url, timeout=15):
        assert "smiles" in url
        return DummyResponse(200, {"IdentifierList": {"CID": [678]}})

    monkeypatch.setattr(pr.requests, "get", fake_get)
    cid = pr.resolve_cid_by_smiles("CCO")
    assert cid == 678


def test_fetch_compound_properties(monkeypatch):
    def fake_get(url, timeout=15):
        data = {
            "PropertyTable": {
                "Properties": [
                    {
                        "IUPACName": "ethanol",
                        "MolecularFormula": "C2H6O",
                        "CanonicalSMILES": "CCO",
                        "InChI": "InChI=1S/C2H6O/c1-2-3/h3H,2H2,1H3",
                        "InChIKey": "LFQSCWFLJHTTHZ-UHFFFAOYSA-N",
                    }
                ]
            }
        }
        return DummyResponse(200, data)

    monkeypatch.setattr(pr.requests, "get", fake_get)
    props = pr.fetch_compound_properties(999)
    assert props["iupac_name"] == "ethanol"
    assert props["pubchem_formula"] == "C2H6O"


def test_resolve_and_enrich_prefers_inchikey(monkeypatch):
    calls = []

    def fake_get(url, timeout=15):
        calls.append(url)
        if "inchikey" in url:
            return DummyResponse(200, {"IdentifierList": {"CID": [42]}})
        if "property" in url:
            return DummyResponse(
                200,
                {
                    "PropertyTable": {
                        "Properties": [
                            {"IUPACName": "ethanol", "MolecularFormula": "C2H6O", "CanonicalSMILES": "CCO"}
                        ]
                    }
                },
            )
        return DummyResponse(404, {})

    monkeypatch.setattr(pr.requests, "get", fake_get)
    enriched = pr.resolve_and_enrich(smiles="CCO", inchikey="KEY")
    assert enriched["pubchem_cid"] == 42
    assert enriched["iupac_name"] == "ethanol"
    assert "inchikey" in calls[0]

