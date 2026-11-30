#!/usr/bin/env python
"""Step 08 -- one flat CSV: every Biolog PM1-PM10 well with SMILES, pH 7 MORFEUS and RDKit-2D descriptors.

The kit keeps wells, structures and descriptors in separate tables joined by keys (plate/well ->
compound_id -> InChIKey). This step joins them into one row per well, for anyone who wants a
single file to open, filter or paste next to growth calls.

Columns, left to right:
  plate / well / label     plate_id, plate_name, well, well_type, assay_category, compound
  structure                compound_id, structure_class, smiles (neutral parent, the modelled
                           structure), inchikey, pubchem_cid, formula, mol_weight, confidence
  pH 7 species             ph7_species_smiles (the Dimorphite-DL dominant microstate the
                           descriptors were computed on), protonation_state, net_charge,
                           n_charged_atoms, is_zwitterion
  MORFEUS v2 (pH 7)        the 18 Boltzmann-averaged descriptors, each followed by its ensemble SD
  provenance               n_xtb_conformers, reused_from_manuscript, no_descriptor_reason
  RDKit-2D                 the 200 descriptastorus ``RDKit2DNormalized`` columns, prefixed
                           ``rdkit2d_``. These are CDF-normalised values in [0, 1] (descriptastorus
                           maps each raw RDKit descriptor through a fitted distribution), computed
                           on the neutral parent SMILES, not on the pH 7 species -- the same
                           feature set the manuscript uses. Raw RDKit values are not included.

Every well is present (960). A well has no descriptors when it is a control, sits on PM9/PM10
(listed for data entry only), or holds a polymer, mixture, metal complex, inorganic salt or the
disputed PM4A F03 label; ``no_descriptor_reason`` says which.

Output: out/biolog_pm_wells_smiles_morfeus_ph7.csv (filename kept from the first version)
Usage:  python template_biolog/scripts/08_flat_table.py
"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _lib import COMPOUNDS, ENC, MODEL_PLATES, MORFEUS, OUT, RDKIT2D, VENDOR, WELL_COMPOUND, WELLS, load_script, safe_path, trace  # noqa: E402

FLAT = OUT / "biolog_pm_wells_smiles_morfeus_ph7.csv"


def build() -> pd.DataFrame:
    F = load_script(VENDOR / "_features.py", "putida_features_flat")
    wells = pd.read_csv(WELLS, encoding=ENC)
    link = pd.read_csv(WELL_COMPOUND, encoding=ENC)[["plate_id", "well", "compound_id"]]
    comp = pd.read_csv(COMPOUNDS, encoding=ENC)
    mor = pd.read_csv(MORFEUS, encoding=ENC)

    desc_cols = [c for p in F.PHYSICAL for c in (p, f"{p}_sd")]
    mor = mor[["inchikey", "species_smiles", "protonation_state", "net_charge", "n_charged_atoms",
               "is_zwitterion", *desc_cols, "n_xtb_conformers", "reused_from_form"]].rename(
        columns={"species_smiles": "ph7_species_smiles",
                 "reused_from_form": "reused_from_manuscript"})
    mor["reused_from_manuscript"] = mor.reused_from_manuscript.notna().map({True: "yes", False: "no"})

    comp = comp[["compound_id", "structure_class", "descriptor_eligible", "exclusion_reason",
                 "model_smiles", "inchikey", "pubchem_cid", "formula", "mol_weight", "confidence"]].rename(
        columns={"model_smiles": "smiles"})

    rd = pd.read_csv(RDKIT2D, encoding=ENC).drop(columns="descriptastorus_ok")
    rd = rd.rename(columns={c: "rdkit2d_" + c.removeprefix("rd_") for c in rd.columns if c != "inchikey"})

    t = (wells[["plate_id", "plate_name", "well", "well_type", "assay_category", "compound"]]
         .merge(link, on=["plate_id", "well"], how="left")
         .merge(comp, on="compound_id", how="left")
         .merge(mor, on="inchikey", how="left"))
    eligible = t.sasa_area.notna()
    t = pd.concat([t, t[["inchikey"]].where(eligible).merge(rd, on="inchikey", how="left")
                   .drop(columns="inchikey").set_index(t.index)], axis=1)

    def reason(r):
        if pd.notna(r.sasa_area):
            return ""
        if r.well_type != "test":
            return f"{r.well_type.replace('_', ' ')} well"
        if r.plate_id not in MODEL_PLATES:
            return "PM9/PM10: listed for data entry only (no structures computed)"
        return f"{r.structure_class}: {r.exclusion_reason}"

    t["no_descriptor_reason"] = t.apply(reason, axis=1)
    t["pubchem_cid"] = t.pubchem_cid.astype("Int64")
    t = t.drop(columns=["descriptor_eligible", "exclusion_reason"])
    assert len(t) == 960 and not t.duplicated(["plate_id", "well"]).any()
    return t


def main() -> int:
    t = build()
    t.to_csv(safe_path(FLAT), index=False, encoding=ENC)
    n_desc = int(t.sasa_area.notna().sum())
    print(f"{len(t)} wells; {n_desc} with pH 7 MORFEUS descriptors; "
          f"{t.inchikey.nunique()} distinct structures; {t.shape[1]} columns -> {FLAT.name}")
    trace("Flat well table (step 08)", "one CSV: every well with SMILES, pH 7 MORFEUS and RDKit-2D descriptors",
          [WELLS, WELL_COMPOUND, COMPOUNDS, MORFEUS, RDKIT2D], "python template_biolog/scripts/08_flat_table.py",
          [(FLAT, f"{len(t)} wells, {n_desc} with descriptors")])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
