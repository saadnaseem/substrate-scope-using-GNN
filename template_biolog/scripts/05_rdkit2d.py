#!/usr/bin/env python
"""Step 05 -- the 200-column RDKit-2D block, identical in definition to the manuscript's.

Same generator as ``analysis/putida/scripts/12_feature_sets.py``: descriptastorus
``RDKit2DNormalized`` run in the ``chemprop`` conda environment, on the same canonical SMILES
the MORFEUS step uses. Columns are prefixed ``rd_``. No scaling, imputation or selection is
done here; those are fitted inside each training fold by the model step.

Also writes the descriptor dictionary (what every feature column means, and its tool).

Outputs: out/features_rdkit2d.csv, out/descriptor_dictionary.csv
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _lib import COMPOUNDS, DICTIONARY, ENC, RDKIT2D, safe_path, trace  # noqa: E402

#: Python of the environment holding descriptastorus (envs/descriptastorus.yml). Override with
#: DESCRIPTASTORUS_PY=/path/to/python; the default is a conda env named "chemprop".
CHEMPROP_PY = Path(os.environ.get("DESCRIPTASTORUS_PY", Path.home() / "miniconda3" / "envs" / "chemprop" / "bin" / "python"))

_SNIPPET = r"""
import sys, json
from descriptastorus.descriptors import rdNormalizedDescriptors as R
import descriptastorus
g = R.RDKit2DNormalized()
smiles = json.load(sys.stdin)
rows = []
for s in smiles:
    r = g.process(s)
    rows.append([None if r is None else bool(r[0])] + ([None] * 200 if r is None else [float(x) for x in r[1:]]))
json.dump({"columns": [c for c, _ in g.columns], "rows": rows,
           "version": getattr(descriptastorus, "__version__", "unknown")}, sys.stdout)
"""

MORFEUS_DICT = [
    ("sasa_area", "Solvent-accessible surface area", "A^2", "morfeus SASA (probe 1.4 A)"),
    ("sasa_volume", "Volume enclosed by the solvent-accessible surface", "A^3", "morfeus SASA"),
    ("disp_area", "Area of the dispersion (electron-density-like) surface", "A^2", "morfeus Dispersion"),
    ("disp_volume", "Volume inside the dispersion surface", "A^3", "morfeus Dispersion"),
    ("disp_p_int", "Dispersion descriptor P_int, surface average", "kcal^0.5 mol^-0.5", "morfeus Dispersion (D3)"),
    ("disp_p_max", "Largest surface value of the dispersion potential", "kcal^0.5 mol^-0.5", "morfeus Dispersion"),
    ("disp_p_min", "Smallest surface value of the dispersion potential", "kcal^0.5 mol^-0.5", "morfeus Dispersion"),
    ("buried_volume_frac", "Fraction of a 3.5 A sphere around the most central heavy atom that is occupied",
     "fraction", "morfeus BuriedVolume"),
    ("xtb_homo_ev", "HOMO energy", "eV", "GFN2-xTB, ALPB water"),
    ("xtb_lumo_ev", "LUMO energy", "eV", "GFN2-xTB, ALPB water"),
    ("xtb_gap_ev", "HOMO-LUMO gap", "eV", "GFN2-xTB, ALPB water"),
    ("xtb_ip_ev", "Vertical ionisation potential (corrected)", "eV", "xtb --vipea via morfeus XTB"),
    ("xtb_ea_ev", "Vertical electron affinity (corrected)", "eV", "xtb --vipea via morfeus XTB"),
    ("xtb_electrophilicity", "Global electrophilicity index", "eV", "morfeus XTB global descriptor"),
    ("xtb_nucleophilicity", "Global nucleophilicity index", "eV", "morfeus XTB global descriptor"),
    ("xtb_electrofugality", "Global electrofugality", "eV", "morfeus XTB global descriptor"),
    ("xtb_nucleofugality", "Global nucleofugality", "eV", "morfeus XTB global descriptor"),
    ("xtb_dipole_debye", "Dipole moment magnitude", "Debye", "GFN2-xTB, ALPB water"),
]
SPECIES_DICT = [
    ("net_charge", "Formal charge of the pH 7.0 species the descriptors were computed on", "e", "Dimorphite-DL"),
    ("n_charged_atoms", "Number of atoms carrying a formal charge in that species", "count", "RDKit"),
    ("is_zwitterion", "1 if the species has separated positive and negative charges", "0/1", "RDKit"),
]


def rdkit2d(smiles: list, inchikeys: list) -> tuple:
    """-> (table keyed on inchikey, descriptastorus version). Runs in the chemprop environment."""
    out = subprocess.run([str(CHEMPROP_PY), "-c", _SNIPPET], input=json.dumps(list(smiles)),
                         capture_output=True, text=True, check=True)
    res = json.loads(out.stdout)
    cols = [f"rd_{x}" for x in res["columns"]]
    M = pd.DataFrame([r[1:] for r in res["rows"]], columns=cols, dtype=float)
    M.insert(0, "descriptastorus_ok", [r[0] for r in res["rows"]])
    M.insert(0, "inchikey", list(inchikeys))
    return M, res["version"]


def main() -> int:
    c = pd.read_csv(COMPOUNDS, encoding=ENC)
    c = c[c.descriptor_eligible == "yes"].drop_duplicates("inchikey").sort_values("inchikey")
    M, version = rdkit2d(c.model_smiles.tolist(), c.inchikey.tolist())
    cols = [x for x in M.columns if x.startswith("rd_")]
    res = {"version": version}
    M.to_csv(safe_path(RDKIT2D), index=False, encoding=ENC)

    rows = []
    for name, meaning, unit, tool in SPECIES_DICT:
        rows.append(dict(feature=f"m3d_{name}", block="morfeus_v2", meaning=meaning, unit=unit, source=tool))
    for name, meaning, unit, tool in MORFEUS_DICT:
        rows.append(dict(feature=f"m3d_{name}", block="morfeus_v2",
                         meaning=meaning + " (Boltzmann-weighted mean over the conformer ensemble)",
                         unit=unit, source=tool))
        rows.append(dict(feature=f"m3d_{name}_sd", block="morfeus_v2",
                         meaning=f"Boltzmann-weighted SD of {name} across conformers (0 if one conformer)",
                         unit=unit, source=tool))
    for col in cols:
        rows.append(dict(feature=col, block="rdkit2d",
                         meaning=f"RDKit 2D descriptor {col[3:]}, CDF-normalised to 0-1 by descriptastorus",
                         unit="0-1", source=f"descriptastorus RDKit2DNormalized {res['version']}"))
    pd.DataFrame(rows).to_csv(safe_path(DICTIONARY), index=False, encoding=ENC)

    n_bad = int((M.descriptastorus_ok != True).sum())  # noqa: E712
    print(f"rdkit2d: {len(M)} compounds x {len(cols)} features; {n_bad} rows flagged not ok; "
          f"descriptastorus {res['version']}")
    trace("RDKit-2D features (step 05)", "the manuscript ladder's 200-column 2D block for the same compounds",
          [(COMPOUNDS, f"{len(c)} eligible structures")], "python template_biolog/scripts/05_rdkit2d.py",
          [(RDKIT2D, f"{len(M)} x {len(cols)}"), (DICTIONARY, f"{len(rows)} feature definitions")],
          f"descriptastorus {res['version']} in the chemprop env; {n_bad} rows flagged not ok.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
