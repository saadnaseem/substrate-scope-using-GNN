from __future__ import annotations

import json
import time
from typing import Dict, Optional

import requests

PUBCHEM_BASE = "https://pubchem.ncbi.nlm.nih.gov/rest/pug/compound"
REQUEST_MIN_INTERVAL = 0.2  # 5 req/sec
MAX_RETRIES = 3
BACKOFF_FACTOR = 2.0

_last_request_time = 0.0
_cid_cache: Dict[str, Optional[int]] = {}
_properties_cache: Dict[int, Dict[str, str]] = {}


class PubChemError(RuntimeError):
    """Raised when PubChem request fails."""


def _throttle():
    global _last_request_time
    elapsed = time.time() - _last_request_time
    if elapsed < REQUEST_MIN_INTERVAL:
        time.sleep(REQUEST_MIN_INTERVAL - elapsed)
    _last_request_time = time.time()


def _get_json(url: str) -> Dict:
    last_exc = None
    for attempt in range(1, MAX_RETRIES + 1):
        _throttle()
        try:
            resp = requests.get(url, timeout=15)
            if resp.status_code == 404:
                return {}
            resp.raise_for_status()
            return resp.json()
        except Exception as exc:  # pragma: no cover - defensive
            last_exc = exc
            time.sleep((BACKOFF_FACTOR ** (attempt - 1)) * 0.5)
    raise PubChemError(f"Failed to fetch {url}") from last_exc


def resolve_cid_by_inchikey(inchikey: str) -> Optional[int]:
    if inchikey in _cid_cache:
        return _cid_cache[inchikey]
    url = f"{PUBCHEM_BASE}/inchikey/{inchikey}/cids/JSON"
    data = _get_json(url)
    cid = None
    try:
        cid = data["IdentifierList"]["CID"][0]
    except Exception:
        cid = None
    _cid_cache[inchikey] = cid
    return cid


def resolve_cid_by_smiles(smiles: str) -> Optional[int]:
    key = f"smiles:{smiles}"
    if key in _cid_cache:
        return _cid_cache[key]
    url = f"{PUBCHEM_BASE}/smiles/{requests.utils.quote(smiles, safe='')}/cids/JSON"
    data = _get_json(url)
    cid = None
    try:
        cid = data["IdentifierList"]["CID"][0]
    except Exception:
        cid = None
    _cid_cache[key] = cid
    return cid


def fetch_compound_properties(cid: int) -> Dict[str, str]:
    if cid in _properties_cache:
        return _properties_cache[cid]
    props = "IUPACName,MolecularFormula,CanonicalSMILES,InChI,InChIKey"
    url = f"{PUBCHEM_BASE}/cid/{cid}/property/{props}/JSON"
    data = _get_json(url)
    result: Dict[str, str] = {}
    try:
        record = data["PropertyTable"]["Properties"][0]
        result = {
            "iupac_name": record.get("IUPACName", ""),
            "pubchem_formula": record.get("MolecularFormula", ""),
            "pubchem_canonical_smiles": record.get("CanonicalSMILES", ""),
            "pubchem_inchi": record.get("InChI", ""),
            "pubchem_inchikey": record.get("InChIKey", ""),
        }
    except Exception:
        result = {}
    _properties_cache[cid] = result
    return result


def resolve_and_enrich(smiles: str, inchikey: str) -> Dict[str, Optional[str]]:
    """
    Resolve PubChem CID and fetch properties.
    Priority: InChIKey -> SMILES.
    """
    cid = resolve_cid_by_inchikey(inchikey)
    if cid is None:
        cid = resolve_cid_by_smiles(smiles)
    if cid is None:
        return {"pubchem_cid": None}
    props = fetch_compound_properties(cid)
    props["pubchem_cid"] = cid
    return props

