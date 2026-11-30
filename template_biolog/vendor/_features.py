"""Which columns of a regenerated Morfeus descriptor file are model features (spec 030 FR-008).

The descriptor files also carry the bookkeeping of the conformer search -- conformers
requested, embedded, sent to xTB, merged, the energy window, the effective ensemble size. Those
describe *how the computation ran*, not the molecule, and some track molecular size, so a model
fed them could score by recognising the protocol. They are excluded by an explicit whitelist
rather than a blacklist, so a new bookkeeping column can never leak in silently.
"""

from __future__ import annotations

import pandas as pd

#: Boltzmann-weighted physical descriptors; each is used together with its ``_sd`` column.
PHYSICAL = [
    "sasa_area", "sasa_volume", "disp_area", "disp_volume", "disp_p_int", "disp_p_max", "disp_p_min",
    "buried_volume_frac", "xtb_homo_ev", "xtb_lumo_ev", "xtb_gap_ev", "xtb_ip_ev", "xtb_ea_ev",
    "xtb_electrophilicity", "xtb_nucleophilicity", "xtb_electrofugality", "xtb_nucleofugality",
    "xtb_dipole_debye",
]
#: Protonation-state descriptors of the modelled species (FR-002).
SPECIES = ["net_charge", "n_charged_atoms", "is_zwitterion"]


def morfeus_features(df: pd.DataFrame, prefix: str = "m3d_") -> pd.DataFrame:
    cols = SPECIES + [c for p in PHYSICAL for c in (p, f"{p}_sd")]
    missing = [c for c in cols if c not in df.columns]
    if missing:
        raise KeyError(f"descriptor file lacks expected columns: {missing}")
    out = df.set_index("inchikey")[cols].copy()
    out["is_zwitterion"] = out["is_zwitterion"].astype(str).str.lower().map({"true": 1, "false": 0}).astype(float)
    out = out.astype(float)
    out.columns = [f"{prefix}{c}" for c in out.columns]
    return out
