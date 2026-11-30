from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import List

import pandas as pd

from pipeline.models import CompoundInput, CompoundResult
from pipeline.rdkit_processor import RDKitUnavailableError, process_smiles
from pipeline.pubchem_resolver import PubChemError, resolve_and_enrich

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
logger = logging.getLogger(__name__)

# Configuration - edit these to change behavior
INPUT_FILE = Path("smiles_iupac.csv")
OUTPUT_FILE = Path("output/enriched_compounds.csv")
SMILES_COLUMN = "SMILES"
NAME_COLUMN = "compound"
EXPLODE_MIXTURES = False  # if True, write one row per fragment; else collapse to parent


def process_row(row) -> CompoundResult:
    compound = str(row.get(NAME_COLUMN, "")).strip()
    smiles = str(row.get(SMILES_COLUMN, "")).strip()
    result = CompoundResult(compound=compound, input_smiles=smiles)

    try:
        rdkit_data = process_smiles(smiles)
        result.parent_smiles = rdkit_data["parent_smiles"]
        result.molecular_formula = rdkit_data["molecular_formula"]
        result.inchi = rdkit_data["inchi"]
        result.inchikey = rdkit_data["inchikey"]
        result.salt_stripped = rdkit_data["salt_stripped"]
        result.warnings.extend(rdkit_data["warnings"])
        result.provenance.update(
            {
                "parent_smiles": "rdkit",
                "molecular_formula": "rdkit",
                "inchi": "rdkit",
                "inchikey": "rdkit",
            }
        )
    except Exception as exc:
        msg = f"rdkit_error: {exc}"
        result.error = msg
        result.warnings.append(msg)
        return result

    try:
        pubchem_data = resolve_and_enrich(smiles=result.parent_smiles, inchikey=result.inchikey)
        cid = pubchem_data.get("pubchem_cid")
        result.pubchem_cid = cid
        result.iupac_name = pubchem_data.get("iupac_name") or ""
        result.pubchem_formula = pubchem_data.get("pubchem_formula") or ""
        result.provenance.update({"pubchem": "pubchem_pug_rest"})
        if cid is None:
            result.warnings.append("pubchem_not_found")
    except PubChemError as exc:
        msg = f"pubchem_error: {exc}"
        result.warnings.append(msg)

    # Formula mismatch warning
    if result.pubchem_formula and result.molecular_formula and result.pubchem_formula != result.molecular_formula:
        result.warnings.append("formula_mismatch")

    return result


def run():
    if not INPUT_FILE.exists():
        raise FileNotFoundError(f"Input file not found: {INPUT_FILE}")

    df = pd.read_csv(INPUT_FILE)
    if SMILES_COLUMN not in df.columns or NAME_COLUMN not in df.columns:
        raise ValueError(f"CSV must contain columns '{NAME_COLUMN}' and '{SMILES_COLUMN}'")

    results: List[CompoundResult] = []
    for _, row in df.iterrows():
        result = process_row(row)
        results.append(result)

    output_rows = [r.to_row() for r in results]
    out_df = pd.DataFrame(output_rows)

    if EXPLODE_MIXTURES:
        # In this version, mixtures are already collapsed; placeholder for future expansion.
        logger.info("Mixture explosion is disabled; using parent-only rows.")

    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    # Convert provenance dict to JSON string for CSV
    out_df["provenance"] = out_df["provenance"].apply(lambda p: json.dumps(p))
    out_df.to_csv(OUTPUT_FILE, index=False)
    logger.info("Wrote %d rows to %s", len(out_df), OUTPUT_FILE)


if __name__ == "__main__":
    run()

