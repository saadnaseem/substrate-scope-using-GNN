#!/usr/bin/env python
"""Step 10 -- read pasted Biolog calls from a filled workbook into one label table per organism.

Two ways to paste, both in the workbook made by step 06 (copy ``out/template_biolog_template.xlsx`` to
``input/<name>.xlsx`` first, so regenerating the template never touches your data):

``growth_entry``  one row per well in plate order (A01, A02 ... H12). Add one column per
                  organism to the right of the grey reference columns; the header is the
                  organism id. A whole plate is one 96-cell column paste.
``grid_entry``    8 x 12 blocks, one per plate, laid out like the printed map, for one
                  organism (its id goes in cell B1). For data that is already in plate layout.

Accepted values (case-insensitive): 1 / 0, + / -, growth / no growth, positive / negative,
pos / neg, yes / no, true / false. ``w`` or ``weak`` is kept as *unknown*, not as a negative.
**A blank cell means "not tested", never "no growth".** Any other text stops the run and names
the cell. Numbers other than 0/1 (AUC, max OD, OmniLog units) are accepted only with
``--threshold X``: y = 1 if value > X. The threshold is never guessed.

Outputs: out/organisms/<ID>/labels.csv   (every well, with y in {1, 0, blank})

Usage:
    python template_biolog/scripts/10_ingest.py input/my_data.xlsx
    python template_biolog/scripts/10_ingest.py input/kinetics.xlsx --threshold 5000
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _lib import ALL_PLATES, COMPOUNDS, ENC, OUT, WELL_COMPOUND, WELLS, safe_path, trace  # noqa: E402

POS = {"1", "1.0", "+", "growth", "grow", "positive", "pos", "yes", "y", "true", "active"}
NEG = {"0", "0.0", "-", "no growth", "no_growth", "nogrowth", "negative", "neg", "no", "n", "false",
       "inactive", "no_color_change"}
WEAK = {"w", "weak", "+/-", "±", "unknown", "na", "n/a", "nd"}
REF_COLS = ["plate_id", "well", "well_order", "compound", "assay_category", "well_type", "in_model_scope",
            "has_descriptors", "compound_id"]
ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,40}$")


class EntryError(ValueError):
    """A problem in the pasted data that the user has to fix; the message names the cell."""


def parse_value(v, threshold, where: str):
    """-> (y, raw) with y in {1, 0, None}."""
    if v is None or (isinstance(v, float) and pd.isna(v)):
        return None, ""
    if isinstance(v, bool):
        return int(v), str(v)
    s = str(v).strip()
    if s == "":
        return None, ""
    low = s.lower()
    if low in POS:
        return 1, s
    if low in NEG:
        return 0, s
    if low in WEAK:
        return None, s
    try:
        x = float(s)
    except ValueError:
        raise EntryError(f"{where}: '{s}' is not a recognised call. Use 1/0, +/-, growth/no growth, "
                         f"w (weak) or leave blank for not tested.") from None
    if threshold is None:
        raise EntryError(f"{where}: numeric value {s} is not 0 or 1. Pass --threshold X to call growth "
                         f"as value > X; the threshold is never guessed.")
    return int(x > threshold), s


def read_long(xlsx: Path, threshold) -> dict:
    """growth_entry sheet -> {organism_id: DataFrame(plate_id, well, y, raw_value)}."""
    try:
        df = pd.read_excel(xlsx, sheet_name="growth_entry", dtype=object)
    except ValueError:
        return {}
    missing = [c for c in ("plate_id", "well") if c not in df.columns]
    if missing:
        raise EntryError(f"growth_entry is missing the reference column(s) {missing}; "
                         f"do not delete or rename the grey columns.")
    out = {}
    for col in df.columns:
        if col in REF_COLS or str(col).startswith("Unnamed"):
            continue
        org = str(col).strip()
        if df[col].isna().all():
            continue                       # an empty placeholder column
        if not ID_RE.match(org):
            raise EntryError(f"growth_entry column header '{org}' is not a usable organism id "
                             f"(letters, digits, _ . - only, no spaces).")
        rows = []
        for i, (p, w, v) in enumerate(zip(df.plate_id, df.well, df[col])):
            y, raw = parse_value(v, threshold, f"growth_entry {org} row {i + 2} ({p} {w})")
            rows.append((p, w, y, raw))
        out[org] = pd.DataFrame(rows, columns=["plate_id", "well", "y", "raw_value"])
    return out


def read_grid(xlsx: Path, threshold) -> dict:
    """grid_entry sheet (8 x 12 blocks) -> {organism_id: DataFrame}. Empty if unused."""
    try:
        g = pd.read_excel(xlsx, sheet_name="grid_entry", header=None, dtype=object)
    except ValueError:
        return {}
    org = g.iat[0, 1] if g.shape[1] > 1 else None
    rows, any_value = [], False
    for r in range(len(g)):
        tag = g.iat[r, 0]
        if isinstance(tag, str) and tag.strip() in ALL_PLATES:
            plate = tag.strip()
            for i, letter in enumerate("ABCDEFGH"):
                rr = r + 1 + i
                if rr >= len(g) or str(g.iat[rr, 0]).strip() != letter:
                    raise EntryError(f"grid_entry block {plate}: expected row letter {letter} at sheet row {rr + 1}; "
                                     f"do not insert or delete rows in the grid.")
                for col in range(1, 13):
                    v = g.iat[rr, col] if col < g.shape[1] else None
                    y, raw = parse_value(v, threshold, f"grid_entry {plate} {letter}{col:02d}")
                    any_value = any_value or raw != ""
                    rows.append((plate, f"{letter}{col:02d}", y, raw))
    if not any_value:
        return {}
    if org is None or (isinstance(org, float) and pd.isna(org)) or not ID_RE.match(str(org).strip()):
        raise EntryError("grid_entry has values but no usable organism id in cell B1.")
    return {str(org).strip(): pd.DataFrame(rows, columns=["plate_id", "well", "y", "raw_value"])}


def ingest(xlsx: Path, threshold=None) -> dict:
    wells = pd.read_csv(WELLS, encoding=ENC)
    link = pd.read_csv(WELL_COMPOUND, encoding=ENC)[["plate_id", "well", "compound_id", "inchikey"]]
    comp = pd.read_csv(COMPOUNDS, encoding=ENC)[["compound_id", "structure_class", "descriptor_eligible"]]
    ref = wells.merge(link, on=["plate_id", "well"], how="left").merge(comp, on="compound_id", how="left")

    long, grid = read_long(xlsx, threshold), read_grid(xlsx, threshold)
    both = set(long) & set(grid)
    for org in both:                                   # same organism pasted both ways must agree
        m = long[org].merge(grid[org], on=["plate_id", "well"], suffixes=("_long", "_grid"))
        filled = m.raw_value_long.ne("") & m.raw_value_grid.ne("")
        bad = m[filled & (m.y_long.astype("Int64").astype(str) != m.y_grid.astype("Int64").astype(str))]
        if len(bad):
            w = ", ".join(f"{r.plate_id} {r.well}" for r in bad.head(8).itertuples())
            raise EntryError(f"{org} is filled in both growth_entry and grid_entry and they disagree at: {w}")
        merged = m.assign(y=m.y_long.where(m.raw_value_long.ne(""), m.y_grid),
                          raw_value=m.raw_value_long.where(m.raw_value_long.ne(""), m.raw_value_grid))
        long[org] = merged[["plate_id", "well", "y", "raw_value"]]
    tables = {**grid, **long}
    if not tables:
        raise EntryError("No organism data found: add a column to growth_entry (header = organism id) "
                         "or fill grid_entry and put the organism id in cell B1.")
    result = {}
    for org, t in tables.items():
        keys = set(zip(ref.plate_id, ref.well))
        stray = [(p, w) for p, w in zip(t.plate_id, t.well) if (p, w) not in keys]
        if stray:
            raise EntryError(f"{org}: wells not on the PM1-PM10 map: {stray[:5]}")
        lab = ref.merge(t, on=["plate_id", "well"], how="left")
        lab["y"] = lab.y.astype("Int64")
        on_control = lab[(lab.well_type != "test") & lab.y.notna()]
        lab.insert(0, "organism_id", org)
        out_dir = OUT / "organisms" / org
        path = safe_path(out_dir / "labels.csv")
        cols = ["organism_id", "plate_id", "well", "well_order", "well_type", "assay_category", "compound",
                "compound_id", "inchikey", "structure_class", "descriptor_eligible", "in_model_scope",
                "raw_value", "y"]
        lab[cols].to_csv(path, index=False, encoding=ENC)
        test = lab[lab.well_type == "test"]
        summary = dict(organism=org, wells_with_call=int(test.y.notna().sum()), grow=int((test.y == 1).sum()),
                       no_grow=int((test.y == 0).sum()),
                       weak_or_unknown=int((test.raw_value.fillna("").ne("") & test.y.isna()).sum()),
                       calls_on_control_wells=int(len(on_control)),
                       per_plate=test[test.y.notna()].groupby("plate_id").size().to_dict(), path=path)
        result[org] = summary
        print(f"{org}: {summary['wells_with_call']} test wells called "
              f"({summary['grow']} grow / {summary['no_grow']} no-grow, {summary['weak_or_unknown']} weak/unknown); "
              f"plates {summary['per_plate']}")
        neg = lab[(lab.well_type == "negative_control") & (lab.y == 1)]
        if len(neg):
            print(f"  WARNING: {org} is called positive on negative-control well(s) "
                  f"{[f'{r.plate_id} {r.well}' for r in neg.itertuples()]} -- on those plates growth does not "
                  f"depend on the added compound; check the background before modelling them.")
    return result


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("workbook", type=Path, help="a filled copy of out/template_biolog_template.xlsx")
    ap.add_argument("--threshold", type=float, default=None,
                    help="call growth as value > THRESHOLD when cells hold raw numbers instead of 0/1")
    args = ap.parse_args()
    try:
        res = ingest(args.workbook, args.threshold)
    except EntryError as e:
        print(f"ENTRY ERROR: {e}", file=sys.stderr)
        return 2
    trace("Ingest pasted calls (step 10)", "turn a filled workbook into one label table per organism",
          [(args.workbook, "filled workbook"), WELLS, WELL_COMPOUND],
          f"python template_biolog/scripts/10_ingest.py {args.workbook.name}"
          + (f" --threshold {args.threshold}" if args.threshold is not None else ""),
          [(s["path"], f"{s['organism']}: {s['grow']} grow / {s['no_grow']} no-grow") for s in res.values()],
          "Blank = not tested; weak kept as unknown."
          + (f" Numeric values called at > {args.threshold}." if args.threshold is not None else ""))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
