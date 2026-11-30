#!/usr/bin/env python
"""Step 00 (one-off) -- extract the PM1-PM10 identifier table from the R package ``opm``.

``opm`` (Vaas et al. 2013, Bioinformatics; GPL >= 2) ships a hand-curated map from every Biolog
well to CAS, ChEBI, KEGG, MetaCyc and SEED identifiers. It is curated independently of the
DuctApe/PMkbase lineage behind ``inputs/pm_plate_reference_PM1-PM8.csv``, and its ChEBI
column is the only curated identifier that covers the peptide plates PM6-PM8. This script reads
the two ``dput`` text files from an unpacked opm source tree (no R needed) and writes the
identifiers for PM1-PM10 only. Nothing is executed from the package.

Get the source (775 KB):  https://r-forge.r-project.org/src/contrib/opm_1.3.77.tar.gz

Usage:  python template_biolog/scripts/00_opm_identifiers.py /path/to/unpacked/opm
Output: data/opm_identifiers.csv
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _lib import DATA, ENC, safe_path, trace  # noqa: E402

PLATES = ["AN2", "ECO", "FF", "Gen III", "PM-M TOX01", "PM-M01", "PM-M02", "PM-M03", "PM-M04", "PM-M05",
          "PM-M06", "PM-M07", "PM-M08", "PM-M11", "PM-M12", "PM-M13", "PM-M14", "PM01", "PM02", "PM03",
          "PM04", "PM05", "PM06", "PM07", "PM08", "PM09", "PM10", "PM11", "PM12", "PM13", "PM14", "PM15",
          "PM16", "PM17", "PM18", "PM19", "PM20", "PM21", "PM22", "PM23", "PM24", "PM25", "SF-N2", "SF-P2", "YT"]
COLS = ["CAS", "CHEBI", "KEGG", "DRUG", "METACYC", "SEED", "MESH"]
OURS = {"PM01": "PM1", "PM02": "PM2A", "PM03": "PM3B", "PM04": "PM4A", "PM05": "PM5", "PM06": "PM6",
        "PM07": "PM7", "PM08": "PM8", "PM09": "PM9", "PM10": "PM10"}


def parse(path: Path):
    """Values and dimensions of an R ``structure(.Data = c(...), .Dim = c(...))`` dump."""
    t = path.read_text(encoding="utf-8", errors="replace")
    i = t.index(".Data = c(") + len(".Data = c(")
    j = t.index(".Dim = c(")
    toks = re.findall(r'"((?:[^"\\]|\\.)*)"|\b(NA)\b', t[i:j])
    vals = [None if na else s for s, na in toks]
    dim = [int(x) for x in re.findall(r"(\d+)L", t[j:j + 60])]
    return vals, dim


def main() -> int:
    src = Path(sys.argv[1])
    wm, wd = parse(src / "R" / "well-map.R")
    si, sd = parse(src / "R" / "substrate-info.R")
    assert wd == [96, len(PLATES), 2] and sd[1] == len(COLS), f"unexpected opm layout {wd} {sd}"
    n_sub = sd[0]
    wells = [f"{r}{c:02d}" for r in "ABCDEFGH" for c in range(1, 13)]
    rows = []
    for opm_plate, ours in OURS.items():
        pi = PLATES.index(opm_plate)
        for wi, well in enumerate(wells):
            sid = int(wm[wi + 96 * pi])
            name = wm[wi + 96 * (pi + len(PLATES))]
            ids = {c.lower(): si[(sid - 1) + n_sub * ci] for ci, c in enumerate(COLS)}
            rows.append(dict(plate_id=ours, well=well, opm_name=name, opm_cas=ids["cas"],
                             opm_chebi=ids["chebi"], opm_kegg=ids["kegg"], opm_metacyc=ids["metacyc"],
                             opm_seed=ids["seed"]))
    df = pd.DataFrame(rows)
    out = safe_path(DATA / "opm_identifiers.csv")
    df.to_csv(out, index=False, encoding=ENC)
    print(df.groupby("plate_id")[["opm_cas", "opm_chebi", "opm_kegg", "opm_metacyc", "opm_seed"]].count())
    version = re.search(r"^Version:\s*(\S+)", (src / "DESCRIPTION").read_text(), flags=re.M).group(1)
    trace("opm identifier extract (step 00)", "an independently curated CAS/ChEBI/KEGG map for PM1-PM10",
          [], f"python template_biolog/scripts/00_opm_identifiers.py <opm {version} source>",
          [(out, f"{len(df)} wells")],
          f"Source: R package opm {version} (GPL >= 2), R/well-map.R and R/substrate-info.R, read as text. "
          f"The MESH column is not carried over (unreliable).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
