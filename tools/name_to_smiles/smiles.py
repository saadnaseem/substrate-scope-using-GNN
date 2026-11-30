"""
Utility to fetch SMILES strings for compound names in raw_putida.csv.

Resolution order: OPSIN (IUPAC-like), then PubChem, then NCI CACTUS.
Outputs a new CSV with columns: compound, smiles, source.
"""

from __future__ import annotations

import csv
import sys
import time
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Tuple
from urllib.parse import quote

import requests


OPSIN_URL = "https://opsin.ch.cam.ac.uk/opsin/{name}.json"
PUBCHEM_URL = (
    "https://pubchem.ncbi.nlm.nih.gov/rest/pug/compound/name/"
    "{name}/property/CanonicalSMILES,IsomericSMILES,SMILES,ConnectivitySMILES/JSON"
)
CACTUS_URL = "https://cactus.nci.nih.gov/chemical/structure/{name}/smiles"


def read_compounds(csv_path: Path) -> List[str]:
    """Read compounds from CSV, trim whitespace, dedupe while preserving order."""
    compounds: List[str] = []
    seen: set[str] = set()

    with csv_path.open(newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        if not reader.fieldnames:
            raise ValueError("CSV must contain a 'compound' column")

        # Handle BOM or stray whitespace in header names
        compound_key = None
        for field in reader.fieldnames:
            if field and field.lstrip("\ufeff").strip().lower() == "compound":
                compound_key = field
                break

        if not compound_key:
            raise ValueError("CSV must contain a 'compound' column")

        for row in reader:
            raw = row.get(compound_key, "")
            name = raw.strip()
            if not name:
                continue
            lowered = name.lower()
            if lowered in seen:
                continue
            seen.add(lowered)
            compounds.append(name)

    return compounds


def try_opsin(name: str, session: requests.Session) -> Optional[str]:
    """Ask OPSIN for a SMILES string; return None if lookup fails."""
    url = OPSIN_URL.format(name=quote(name))
    resp = session.get(url, timeout=10)
    if resp.status_code != 200:
        return None
    data = resp.json()
    if data.get("status") != "SUCCESS":
        return None
    return data.get("smiles")


def try_pubchem(name: str, session: requests.Session) -> Optional[str]:
    """Query PubChem for SMILES variants and return the best available."""
    url = PUBCHEM_URL.format(name=quote(name))
    resp = session.get(url, timeout=15)
    if resp.status_code != 200:
        return None
    payload = resp.json()
    props = (
        payload.get("PropertyTable", {})
        .get("Properties", [{}])
        or [{}]
    )[0]
    # Prefer canonical, then isomeric, then connectivity.
    for key in ("CanonicalSMILES", "IsomericSMILES", "SMILES", "ConnectivitySMILES"):
        if props.get(key):
            return props[key]
    return None


def try_cactus(name: str, session: requests.Session) -> Optional[str]:
    """Fallback to NCI CACTUS SMILES service; None on failure."""
    url = CACTUS_URL.format(name=quote(name))
    resp = session.get(url, timeout=10)
    if resp.status_code != 200:
        return None
    text = resp.text.strip()
    return text or None


def is_iupac_like(name: str) -> bool:
    """Heuristic: guess whether a name looks like an IUPAC string."""
    lowered = name.lower()
    signals = ("acid", "-", ",", "oxo", "hydroxy", "methyl", "ethyl")
    return any(sig in lowered for sig in signals) or any(ch.isdigit() for ch in lowered)


def fetch_smiles(
    name: str, session: requests.Session
) -> Tuple[Optional[str], Optional[str], Optional[str]]:
    """
    Try OPSIN → PubChem → CACTUS until a SMILES is found.

    Args:
        name: Compound name to resolve.
        session: Shared requests session for connection reuse.

    Returns:
        Tuple of (smiles, source, error):
        - smiles: the resolved SMILES string or None if all lookups fail.
        - source: "OPSIN", "PubChem", "CACTUS", or None when nothing works.
        - error: diagnostic string only when no SMILES was returned.
    """
    # Try OPSIN first if the name looks IUPAC-like; otherwise still try PubChem.
    if is_iupac_like(name):
        try:
            smi = try_opsin(name, session)
            if smi:
                return smi, "OPSIN", None
        except Exception as exc:  # noqa: BLE001
            return None, None, f"OPSIN error: {exc}"

    try:
        smi = try_pubchem(name, session)
        if smi:
            return smi, "PubChem", None
    except Exception as exc:  # noqa: BLE001
        return None, None, f"PubChem error: {exc}"

    try:
        smi = try_cactus(name, session)
        if smi:
            return smi, "CACTUS", None
    except Exception as exc:  # noqa: BLE001
        return None, None, f"CACTUS error: {exc}"

    return None, None, "No SMILES found"


def _find_header(reader: csv.DictReader, target: str) -> Optional[str]:
    """Locate a column header (case-insensitive, trims whitespace/BOM)."""
    if not reader.fieldnames:
        return None
    for field in reader.fieldnames:
        if field and field.lstrip("\ufeff").strip().lower() == target:
            return field
    return None


def read_activity(csv_path: Path) -> Dict[str, str]:
    """
    Read compound→activity mapping from CSV.

    Accepts header 'activity' or misspelled 'acitvity'. Keys are lowercased.
    """
    activity: Dict[str, str] = {}
    with csv_path.open(newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        compound_key = _find_header(reader, "compound")
        activity_key = _find_header(reader, "activity") or _find_header(reader, "acitvity")
        if not compound_key or not activity_key:
            raise ValueError("CSV must contain 'compound' and 'activity'/'acitvity' columns")

        for row in reader:
            name = (row.get(compound_key) or "").strip()
            act = (row.get(activity_key) or "").strip()
            if not name:
                continue
            lowered = name.lower()
            if lowered in activity:
                continue
            activity[lowered] = act
    return activity


def combine_with_activity(
    smiles_csv: Path,
    activity_csv: Path,
    out_csv: Path = Path("raw_putida_smiles_with_activity.csv"),
) -> None:
    """
    Merge SMILES results with the activity column and write a combined CSV.

    Output columns: compound, activity, smiles, source, error.
    """
    activity_map = read_activity(activity_csv)

    with smiles_csv.open(newline="", encoding="utf-8") as f_in, out_csv.open(
        "w", newline="", encoding="utf-8"
    ) as f_out:
        reader = csv.DictReader(f_in)
        compound_key = _find_header(reader, "compound")
        smiles_key = _find_header(reader, "smiles") or "smiles"
        source_key = _find_header(reader, "source") or "source"
        error_key = _find_header(reader, "error") or "error"

        if not compound_key:
            raise ValueError("SMILES CSV must contain a 'compound' column")

        writer = csv.DictWriter(
            f_out, fieldnames=["compound", "activity", "smiles", "source", "error"]
        )
        writer.writeheader()

        for row in reader:
            compound = (row.get(compound_key) or "").strip()
            lowered = compound.lower()
            writer.writerow(
                {
                    "compound": compound,
                    "activity": activity_map.get(lowered, ""),
                    "smiles": (row.get(smiles_key) or "").strip(),
                    "source": (row.get(source_key) or "").strip(),
                    "error": (row.get(error_key) or "").strip(),
                }
            )


def write_output(rows: Iterable[Dict[str, Optional[str]]], out_path: Path) -> None:
    """Write compound/SMILES/source/error rows to CSV with a header."""
    with out_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["compound", "smiles", "source", "error"])
        writer.writeheader()
        for row in rows:
            writer.writerow(row)


def main(
    in_csv: Path = Path("raw_putida.csv"),
    out_csv: Path = Path("raw_putida_smiles.csv"),
    combined_csv: Optional[Path] = Path("raw_putida_smiles_with_activity.csv"),
    sleep_sec: float = 0.1,
) -> None:
    """
    Read compounds, resolve SMILES via web services, and write a results CSV.

    Args:
        in_csv: Input CSV containing a 'compound' column.
        out_csv: Destination CSV for SMILES results.
        sleep_sec: Delay between web requests to be polite to APIs.

    Side effects:
        Creates/overwrites `out_csv` and prints a summary line.
    """
    compounds = read_compounds(in_csv)
    session = requests.Session()

    results = []
    for name in compounds:
        smiles, source, error = fetch_smiles(name, session)
        results.append(
            {
                "compound": name,
                "smiles": smiles or "",
                "source": source or "",
                "error": error if smiles is None else "",
            }
        )
        time.sleep(sleep_sec)

    write_output(results, out_csv)
    print(f"Wrote {len(results)} rows to {out_csv}")

    if combined_csv is not None:
        combine_with_activity(out_csv, in_csv, combined_csv)
        print(f"Wrote combined SMILES+activity to {combined_csv}")


if __name__ == "__main__":
    input_arg = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("raw_putida.csv")
    output_arg = Path(sys.argv[2]) if len(sys.argv) > 2 else Path("raw_putida_smiles.csv")
    combined_arg = Path(sys.argv[3]) if len(sys.argv) > 3 else Path(
        "raw_putida_smiles_with_activity.csv"
    )
    main(input_arg, output_arg, combined_arg)

