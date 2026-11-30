#!/usr/bin/env python3
"""
01_build_label_table.py — build the provenance-carrying Saccharomyces label table.

Serves: sdd/specs/021-sacc-label-provenance
Reads : Data/Sacromyces/41467_2019_11581_MOESM4_ESM (1).xlsx   (raw Biolog PM readout,
        Supplementary Data 1 of Nat Commun 10:3586, S. cerevisiae S288c)
        Data/Data with SMILES/activity_sacc.csv                (name -> SMILES resolution)
Writes: analysis/sacc/out/labels_sacc.csv        one row per (plate, well)
        analysis/sacc/out/attrition_sacc.csv     the names-in -> modelled flow
        analysis/sacc/out/manifest_01.json       run manifest

Why this script exists
----------------------
`pipeline/biolog_data_V9_saccromyces_09242025 copy/sacc_activity.csv` is a flat
`SMILES,Activity` table with no provenance. The raw supplementary file it derives from
holds FOUR different Biolog plates whose targets are not the same phenotype:

    PM1  MicroPlate  Carbon Sources
    PM2A MicroPlate  Carbon Sources
    PM3B MicroPlate  Nitrogen Sources
    PM4A MicroPlate  Phosphorus and Sulfur Sources

Merging them into one `Activity` column makes the target ill-defined (L-glutamine is a
poor carbon source and a good nitrogen source, so it carries both labels) and injects a
plate-prevalence confound that a structure-only model can read off directly. This script
recovers the (plate, well, category) key so downstream work can honour the
carbon-only scope declared in sdd/product/mission.md §9.

The (plate, well) grain and the "never join on compound name" rule follow
`PM data/README.md`. Names are used ONLY to attach the SMILES resolution, and the
name match is asserted, not assumed.
"""
from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
import unicodedata
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
RAW_XLSX = ROOT / "Data/Sacromyces/41467_2019_11581_MOESM4_ESM (1).xlsx"
RESOLVED = ROOT / "Data/Data with SMILES/activity_sacc.csv"
OUT = Path(__file__).resolve().parents[1] / "out"

# Section header row index in Sheet1 -> (plate, nutrient category).
# The 4th block is labelled "PM3B MicroPlate Phosphorus and Sulfur Sources" in the
# source file; Biolog catalogues P/S sources as PM4A, so the plate is recorded as PM4A
# and the discrepancy is logged. See sdd/specs/021-sacc-label-provenance/validation.md V6.
# (header row, plate recorded, nutrient category, exact header text expected in the file)
SECTIONS = [
    (1, "PM1", "Carbon", "PM1 MicroPlate Carbon Sources"),
    (10, "PM2A", "Carbon", "PM2A MicroPlate Carbon Sources"),
    (19, "PM3B", "Nitrogen", "PM3B MicroPlate Nitrogen Sources"),
    (28, "PM4A", "Phosphorus_Sulfur", "PM3B MicroPlate Phosphorus and Sulfur Sources"),
]
PLATE_ROWS = 8   # A-H
PLATE_COLS = 12  # 1-12


def norm_name(x: str) -> str:
    """Fold a Biolog compound name to a comparison key.

    The two sources disagree on whitespace, hyphenation and how Greek letters survived
    an Excel round-trip, so those are normalised away. Nothing chemical is normalised.
    """
    x = unicodedata.normalize("NFKD", str(x)).replace("’", "'")
    for greek, latin in [("α", "a"), ("β", "b"), ("γ", "g"),
                         ("\U0001d6c2", "a"), ("\U0001d6c4", "g"), ("\U0001d6c3", "b")]:
        x = x.replace(greek, latin)
    x = re.sub(r"[\s\-–—,'\"().]", "", x)
    return x.lower()


def read_plate_layout() -> pd.DataFrame:
    """Parse Sheet1 into one row per (plate, well), in file reading order."""
    sheet = pd.ExcelFile(RAW_XLSX).parse("Sheet1", header=None)
    for hdr, _plate, _cat, expected in SECTIONS:
        got = str(sheet.iloc[hdr, 0]).strip()
        if got != expected:
            raise AssertionError(
                f"row {hdr}: expected header {expected!r}, found {got!r}. "
                "The raw workbook layout changed; re-derive SECTIONS before trusting output."
            )
    rows = []
    for hdr, plate, category, _expected in SECTIONS:
        for r in range(hdr + 1, hdr + 1 + PLATE_ROWS):
            for c in range(PLATE_COLS):
                cell = sheet.iloc[r, c]
                if pd.isna(cell):
                    continue
                well, _, name = str(cell).partition("\n")
                rows.append(
                    {
                        "plate": plate,
                        "category": category,
                        # "D-1" in the source is well D1; the hyphen is a typo.
                        "well": well.strip().replace("-", ""),
                        "well_name": name.strip(),
                    }
                )
    layout = pd.DataFrame(rows)
    n_expected = len(SECTIONS) * PLATE_ROWS * PLATE_COLS
    if len(layout) != n_expected:
        raise AssertionError(f"parsed {len(layout)} wells, expected {n_expected}")
    return layout


def align(layout: pd.DataFrame, resolved: pd.DataFrame) -> pd.DataFrame:
    """Attach plate/well provenance to the resolved-SMILES table.

    `activity_sacc.csv` is the plate layout read left-to-right, top-to-bottom, with
    PM1 well A1 (a Negative Control) dropped. That is asserted by name agreement rather
    than assumed: alignment must exceed 99% or the script refuses to emit a table.
    """
    offset = layout.iloc[1:].reset_index(drop=True)
    if len(offset) != len(resolved):
        raise AssertionError(
            f"layout minus the leading well is {len(offset)} rows but the resolved table "
            f"is {len(resolved)}; positional alignment is not valid."
        )
    lhs = offset.well_name.map(norm_name)
    rhs = resolved.Compound.map(norm_name)
    agree = (lhs == rhs)
    rate = agree.mean()
    if rate < 0.99:
        raise AssertionError(f"name agreement only {rate:.1%}; refusing to emit a label table")

    out = resolved.copy()
    out["plate"] = offset.plate.values
    out["category"] = offset.category.values
    out["well"] = offset.well.values
    out["well_name"] = offset.well_name.values
    out["name_agrees"] = agree.values
    return out, rate


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    layout = read_plate_layout()
    resolved = pd.read_csv(RESOLVED)
    labelled, rate = align(layout, resolved)

    # Provenance columns required by sdd/product/tech-stack.md §3.
    labelled["organism"] = "Saccharomyces cerevisiae S288c"
    labelled["assay"] = "Biolog Phenotype MicroArray, tetrazolium reduction"
    labelled["source_doi"] = "10.1038/s41467-019-11581-3"
    labelled["source_file"] = RAW_XLSX.name
    labelled["label_rule"] = (
        "as published: green cell in Supplementary Data 1 => 1 (substrate usable), else 0. "
        "No OD threshold is recoverable from the supplementary file; the authors' binarisation "
        "is inherited, not re-derived."
    )
    labelled["smiles_resolver"] = labelled.get("Perplexity_Model", "unknown")
    labelled = labelled.rename(columns={"Resolved_SMILES": "smiles", "Activity": "activity",
                                        "Compound": "compound"})

    keep = [
        "organism", "plate", "category", "well", "compound", "well_name", "activity",
        "smiles", "Resolved_InChIKey", "Resolve_Status", "Confidence", "smiles_resolver",
        "Resolved_Source_Name", "Resolved_Source_URL", "assay", "label_rule",
        "source_doi", "source_file", "name_agrees",
    ]
    labelled = labelled[[c for c in keep if c in labelled.columns]]
    labelled.to_csv(OUT / "labels_sacc.csv", index=False)

    # ---- attrition flow (mission M5 / roadmap F2.6 analogue) ----
    carbon = labelled[labelled.category == "Carbon"]
    steps = [
        ("wells on the four plates", len(layout)),
        ("rows in the resolved-name table", len(resolved)),
        ("name-aligned to a (plate, well)", int(labelled.name_agrees.sum())),
        ("SMILES resolved (Resolve_Status == ok)", int((labelled.Resolve_Status == "ok").sum())),
        ("non-null SMILES", int(labelled.smiles.notna().sum())),
        ("carbon-source wells (mission scope)", len(carbon)),
        ("carbon wells with a SMILES", int(carbon.smiles.notna().sum())),
        ("unique carbon structures", int(carbon.smiles.dropna().nunique())),
        ("unique carbon structures, positive", int(
            carbon.dropna(subset=["smiles"]).groupby("smiles").activity.max().sum())),
    ]
    attrition = pd.DataFrame(steps, columns=["step", "n"])
    attrition.to_csv(OUT / "attrition_sacc.csv", index=False)

    def sha(p: Path) -> str:
        return hashlib.sha256(p.read_bytes()).hexdigest()[:16]

    manifest = {
        "script": Path(__file__).name,
        "utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "python": sys.version.split()[0],
        "pandas": pd.__version__,
        "inputs": {str(RAW_XLSX.relative_to(ROOT)): sha(RAW_XLSX),
                   str(RESOLVED.relative_to(ROOT)): sha(RESOLVED)},
        "outputs": {"labels_sacc.csv": sha(OUT / "labels_sacc.csv"),
                    "attrition_sacc.csv": sha(OUT / "attrition_sacc.csv")},
        "name_agreement_rate": round(float(rate), 4),
        "prevalence_by_plate": labelled.groupby(["plate", "category"]).activity.agg(
            ["size", "sum", "mean"]).round(4).reset_index().to_dict("records"),
    }
    (OUT / "manifest_01.json").write_text(json.dumps(manifest, indent=2))

    print(f"name agreement: {rate:.1%}")
    print(f"wrote {OUT/'labels_sacc.csv'}  ({len(labelled)} rows)")
    print("\nprevalence by plate -- the confound, in one table:")
    print(labelled.groupby(["plate", "category"]).activity.agg(
        n="size", positives="sum", prevalence="mean").round(3).to_string())
    print("\nattrition:")
    print(attrition.to_string(index=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
