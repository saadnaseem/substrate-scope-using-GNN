#!/usr/bin/env python3
"""Inventory supplementary files for track B+C papers.

Downloads each paper's supplementary bundle, parses every spreadsheet,
document and delimited file inside it, and scores the tables the same way
track B tables are scored.

Writes out/supp_inventory.csv (one row per parsed table inside a
supplementary file) and out/supp_files.csv (one row per file, including the
ones we cannot parse -- knowing what we are skipping matters as much as
knowing what we got).
"""
import csv
import os
import sys
import traceback

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pmlib import detect, sources, tables                         # noqa: E402
from pmlib.plates import PlateReference, find_plates              # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MANIFEST = os.path.join(ROOT, "out", "corpus_manifest.csv")
PAPERS = os.path.join(ROOT, "out", "paper_inventory.csv")
EXTRACT_DIR = os.path.join(ROOT, "cache", "extracted")
TBL_OUT = os.path.join(ROOT, "out", "supp_inventory.csv")
FILE_OUT = os.path.join(ROOT, "out", "supp_files.csv")

PARSEABLE = (".xlsx", ".xlsm", ".docx", ".csv", ".tsv", ".txt")
# Everything else we deliberately do not handle in tracks B/C. Logged, not silent.
KNOWN_UNPARSED = (".pdf", ".doc", ".xls", ".zip", ".gz", ".jpg", ".jpeg",
                  ".png", ".gif", ".tif", ".tiff", ".eps", ".mov", ".avi")


def main(limit=None):
    ref = PlateReference()
    hints, evid = {}, {}
    if os.path.exists(PAPERS):
        for r in csv.DictReader(open(PAPERS, encoding="utf-8-sig")):
            hints[r["pmcid"]] = [p for p in (r.get("plates_anywhere") or "").split(";") if p]
            # reuse the paper-level plate evidence computed during track B so
            # supplementary tables get the same wrong-plate-family guard
            evid[r["pmcid"]] = {
                "pm1_8": [p for p in (r.get("pm1_8_plates") or "").split(";") if p],
                "pm_other": [],
                "non_pm": [x for x in (r.get("non_pm_families") or "").split(";") if x],
            }

    rows = [r for r in csv.DictReader(open(MANIFEST, encoding="utf-8-sig"))
            if r["track"] == "B+C" and r["pmcid"]]
    if limit:
        rows = rows[:limit]
    print(f"track B+C papers: {len(rows)}")

    tbls, files = [], []
    for i, r in enumerate(rows, 1):
        pmc = r["pmcid"]
        hint = hints.get(pmc, [])
        ev = evid.get(pmc)
        try:
            members = sources.supplementary_members(pmc)
        except Exception:
            traceback.print_exc()
            members = []

        for name, size in members:
            ext = os.path.splitext(name)[1].lower()
            rec = {"pmcid": pmc, "doi": r["doi"], "file": name, "bytes": size,
                   "ext": ext, "status": "", "n_tables": 0, "n_candidates": 0}
            if ext not in PARSEABLE:
                rec["status"] = "skipped_binary" if ext in KNOWN_UNPARSED else "skipped_unknown_ext"
                files.append(rec)
                continue
            try:
                path = sources.extract_supplementary(pmc, name, os.path.join(EXTRACT_DIR, pmc))
                parsed = tables.parse_file(path)
            except Exception as e:
                rec["status"] = f"parse_error:{type(e).__name__}"
                files.append(rec)
                continue

            parsed = [t for t in parsed if not t.get("error")]
            rec["n_tables"] = len(parsed)
            for t in parsed:
                s = detect.score_table(t, ref, hint, ev)
                if s["verdict"] == "candidate":
                    rec["n_candidates"] += 1
                tbls.append({
                    "pmcid": pmc, "doi": r["doi"], "file": name,
                    "locator": t["locator"], "kind": t["kind"],
                    "verdict": s["verdict"], "score": s["score"],
                    "wrong_plate_family": s.get("wrong_plate_family", ""),
                    "data_density": s.get("data_density", ""),
                    "row_compound_hits": s["row_compound_hits"],
                    "col_compound_hits": s["col_compound_hits"],
                    "distinct_wells": s["distinct_wells"],
                    "plates_in_table": ";".join(s["plates_in_table"]),
                    "metrics": ";".join(s["metrics"]),
                    "orientation": s["orientation"],
                    "looks_binary": s["looks_binary"],
                    "looks_like_legend": s["looks_like_legend"],
                    "n_rows": s["n_rows"], "n_cols": s["n_cols"],
                })
            rec["status"] = "parsed"
            files.append(rec)

        if i % 25 == 0:
            print(f"  {i}/{len(rows)}  files={len(files)} tables={len(tbls)}")

    _write(TBL_OUT, tbls)
    _write(FILE_OUT, files)

    import collections
    print(f"\nwrote {TBL_OUT} ({len(tbls)} tables)")
    print(f"wrote {FILE_OUT} ({len(files)} files)")
    print("  file status  :", dict(collections.Counter(f["status"] for f in files)))
    print("  candidates   :", sum(1 for t in tbls if t["verdict"] == "candidate"))
    print("  papers w/cand:", len({t["pmcid"] for t in tbls if t["verdict"] == "candidate"}))
    print("  verdicts     :", dict(collections.Counter(t["verdict"] for t in tbls)))


def _write(path, rows):
    if not rows:
        print("  (nothing to write for", path, ")")
        return
    cols = list(rows[0].keys())
    with open(path, "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.DictWriter(fh, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else None)
