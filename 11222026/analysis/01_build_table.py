"""Build the analysis table: compound name + MORFEUS v2 descriptors + growth label.

Why this exists: no upstream file holds all three. The labels (name, activity,
evidence source) live in dataset_combined.csv and the MORFEUS v2 descriptors in
descriptors_morfeus_v2.csv; both are keyed on InChIKey. This script joins them
once, checks the join, and writes one table every later step reads.

Decisions this follows (sdd/product/decisions.md):
  ADR-002  combined label set only (226 compounds).
  ADR-003  MORFEUS v2 multi-conformer descriptors, not recomputed.
evidence_group is kept for description (Fig 2b) and must never be a model feature.

Inputs are pinned copies in input/upstream/, so later upstream edits cannot
change this table silently. Run from the 11222026/ folder:
    ~/miniconda3/envs/substrate-gnn/bin/python analysis/01_build_table.py
"""
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
LABELS = ROOT / "input/upstream/dataset_combined.csv"
DESC = ROOT / "input/upstream/descriptors_morfeus_v2.csv"
OUT = ROOT / "input/analysis_table.csv"
MANIFEST = ROOT / "output/manifest_01_build_table.json"

# The 18 Boltzmann-weighted MORFEUS/xTB descriptors. Each also has a "<name>_sd"
# column: its spread across the conformer ensemble (used for the SI conformer
# sensitivity figure, F9).
DESCRIPTORS = [
    "sasa_area", "sasa_volume", "disp_area", "disp_volume",
    "disp_p_int", "disp_p_max", "disp_p_min", "buried_volume_frac",
    "xtb_homo_ev", "xtb_lumo_ev", "xtb_gap_ev", "xtb_ip_ev", "xtb_ea_ev",
    "xtb_electrophilicity", "xtb_nucleophilicity",
    "xtb_electrofugality", "xtb_nucleofugality", "xtb_dipole_debye",
]
# Charge state of the species modelled at assay pH (7), not of the neutral form.
CHARGE = ["net_charge", "is_zwitterion", "n_charged_atoms"]
ID_COLS = ["inchikey", "compound_name", "smiles_canonical", "activity", "evidence_group"]


def sha256(path: Path) -> str:
    """Full SHA-256 of a file, recorded in the manifest and the trace."""
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    labels = pd.read_csv(LABELS)
    desc = pd.read_csv(DESC)

    sd_cols = [f"{d}_sd" for d in DESCRIPTORS]
    missing = [c for c in DESCRIPTORS + sd_cols + CHARGE if c not in desc.columns]
    assert not missing, f"descriptor columns missing upstream: {missing}"
    assert labels["inchikey"].is_unique, "duplicate InChIKey in the label table"
    assert desc["inchikey"].is_unique, "duplicate InChIKey in the descriptor table"

    keep = desc[["inchikey", "smiles_canonical"] + CHARGE + DESCRIPTORS + sd_cols]
    table = labels[ID_COLS].merge(
        keep, on="inchikey", how="left", suffixes=("", "_desc"), validate="one_to_one"
    )

    # Every labelled compound must have descriptors, and both tables must agree
    # on the structure behind each InChIKey.
    unmatched = table[table["sasa_area"].isna()]["inchikey"].tolist()
    assert not unmatched, f"labelled compounds with no descriptors: {unmatched}"
    smiles_mismatch = table[table["smiles_canonical"] != table["smiles_canonical_desc"]]
    assert smiles_mismatch.empty, f"SMILES disagree for {len(smiles_mismatch)} compounds"
    table = table.drop(columns="smiles_canonical_desc")

    assert set(table["activity"].unique()) <= {0, 1}, "activity must be 0/1"
    assert table[DESCRIPTORS + CHARGE].notna().all().all(), "NaN in descriptor values"

    table = table.sort_values("inchikey").reset_index(drop=True)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    table.to_csv(OUT, index=False, float_format="%.6g")

    counts = table["activity"].value_counts().to_dict()
    manifest = {
        "step": "01_build_table",
        "written_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "producer_sha256": sha256(Path(__file__)),
        "inputs": {str(p.relative_to(ROOT)): sha256(p) for p in (LABELS, DESC)},
        "outputs": {str(OUT.relative_to(ROOT)): sha256(OUT)},
        "rows": len(table),
        "columns": len(table.columns),
        "grow": int(counts.get(1, 0)),
        "no_grow": int(counts.get(0, 0)),
        "evidence_group": table["evidence_group"].value_counts().to_dict(),
        "descriptor_columns": DESCRIPTORS,
        "sd_columns": sd_cols,
        "charge_columns": CHARGE,
        "unused_descriptor_rows": int(len(desc) - len(table)),
    }
    MANIFEST.parent.mkdir(parents=True, exist_ok=True)
    MANIFEST.write_text(json.dumps(manifest, indent=2) + "\n")
    print(json.dumps({k: manifest[k] for k in
                      ("rows", "columns", "grow", "no_grow", "evidence_group",
                       "unused_descriptor_rows", "outputs")}, indent=2))


if __name__ == "__main__":
    main()
