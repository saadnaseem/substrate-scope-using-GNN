#!/usr/bin/env python
"""Step 01 -- the well table: one row per well of PM1-PM10 (960 rows).

Source: ``inputs/pm_plate_maps.csv``, extracted from Biolog doc 00A 042 Rev. E (June 2024) and
audited there. This step adds nothing chemical; it only fixes the row order people paste in
(plate order, then A01..H12 row-major, the order of the printed map and of OmniLog exports),
marks which wells are in modelling scope (PM1-PM8 test wells, decision D-01) and applies the one
erratum the project has already adjudicated (PM2A E09, ``inputs/pm_errata_biolog_pubs.csv``).

Output: out/wells.csv
"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _lib import (ALL_PLATES, BIOLOG_PUBS_ERRATA, ENC, MODEL_PLATES, PLATE_MAPS, WELLS,  # noqa: E402
                  safe_path, trace)


def build() -> pd.DataFrame:
    pm = pd.read_csv(PLATE_MAPS, encoding=ENC)
    err = pd.read_csv(BIOLOG_PUBS_ERRATA, encoding=ENC)
    assert len(pm) == 960 and not pm.duplicated(["plate_id", "well"]).any(), "plate map is not 960 unique wells"

    w = pm[["plate_id", "plate_number", "plate_name", "well", "row", "col", "label_pdf", "compound_full",
            "compound", "assay_category", "well_type", "base_condition", "conc_pct", "conc_mM", "ph"]].copy()
    w["plate_id"] = pd.Categorical(w.plate_id, ALL_PLATES, ordered=True)
    w = w.sort_values(["plate_id", "row", "col"]).reset_index(drop=True)
    w["plate_id"] = w.plate_id.astype(str)
    w["well_order"] = w.groupby("plate_id").cumcount() + 1          # 1..96, A01 first
    w["erratum"] = ""
    for e in err.itertuples():
        hit = (w.plate_id == e.plate_id) & (w.well == e.well)
        assert hit.sum() == 1 and w.loc[hit, "compound"].iloc[0] == e.rev_e_label, \
            f"erratum {e.plate_id}:{e.well} no longer matches the plate map"
        w.loc[hit, ["compound", "compound_full"]] = e.corrected_to
        w.loc[hit, "erratum"] = f"Rev. E prints '{e.rev_e_label}'; corrected (biolog_pubs erratum)"
    w["in_model_scope"] = (w.plate_id.isin(MODEL_PLATES) & (w.well_type == "test")).map({True: "yes", False: "no"})
    cols = ["plate_id", "plate_number", "plate_name", "well", "well_order", "row", "col", "well_type",
            "assay_category", "compound", "compound_full", "label_pdf", "base_condition", "conc_pct",
            "conc_mM", "ph", "in_model_scope", "erratum"]
    return w[cols]


def main() -> int:
    w = build()
    w.to_csv(safe_path(WELLS), index=False, encoding=ENC)
    n_scope = int((w.in_model_scope == "yes").sum())
    print(f"wells: {len(w)} rows, {w.plate_id.nunique()} plates, {n_scope} in modelling scope, "
          f"{w[w.in_model_scope == 'yes']['compound'].nunique()} distinct names in scope")
    trace("Well table (step 01)", "one row per PM1-PM10 well, in paste order, with modelling scope",
          [(PLATE_MAPS, "960 wells, Rev. E"), (BIOLOG_PUBS_ERRATA, "PM2A E09")],
          "python template_biolog/scripts/01_wells.py", [(WELLS, f"{len(w)} rows; {n_scope} in scope")],
          "No chemistry added. PM2A E09 carries the already-adjudicated erratum, label_pdf stays verbatim.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
