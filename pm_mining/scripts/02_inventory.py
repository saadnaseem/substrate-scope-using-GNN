#!/usr/bin/env python3
"""Harvest track-B full text and inventory every table in it.

Fetches JATS XML for each paper Europe PMC holds, extracts the plate
inventory from Methods, scores every table, and writes:

  out/paper_inventory.csv  -- one row per paper
  out/table_inventory.csv  -- one row per table, with its candidate score

Nothing is extracted here. This step exists to tell us where the data is
and how much of it there is, so the pilot can be sampled from real strata
rather than guessed at.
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
PAPER_OUT = os.path.join(ROOT, "out", "paper_inventory.csv")
TABLE_OUT = os.path.join(ROOT, "out", "table_inventory.csv")

PM1_8 = {f"PM{i}" for i in range(1, 9)}


def main(limit=None):
    ref = PlateReference()
    rows = [r for r in csv.DictReader(open(MANIFEST, encoding="utf-8-sig"))
            if r["in_epmc"] == "Y" and r["pmcid"]]
    if limit:
        rows = rows[:limit]
    print(f"track B papers: {len(rows)}")

    papers, tbls = [], []
    for i, r in enumerate(rows, 1):
        pmc = r["pmcid"]
        try:
            xml = sources.full_text_xml(pmc)
        except Exception:
            traceback.print_exc()
            xml = None
        if not xml:
            papers.append({**_blank(r), "status": "no_fulltext"})
            continue

        methods = tables.jats_sections(xml)
        body = tables.jats_body_text(xml)
        # Prefer plates named in Methods; fall back to anywhere in the body.
        plates_methods = find_plates(methods)
        plates_body = find_plates(body)
        plate_hint = plates_methods or plates_body
        pm18 = sorted(PM1_8 & set(plate_hint), key=lambda p: int(p[2:]))

        evidence = detect.plate_evidence(body)
        parsed = tables.jats_tables(xml)
        n_cand = 0
        for t in parsed:
            s = detect.score_table(t, ref, plate_hint, evidence)
            if s["verdict"] == "candidate":
                n_cand += 1
            tbls.append({
                "pmcid": pmc, "doi": r["doi"], "year": r["year"],
                "locator": t["locator"], "label": t["label"],
                "caption": t["caption"][:300],
                "verdict": s["verdict"], "score": s["score"],
                "wrong_plate_family": s.get("wrong_plate_family", ""),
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

        orgs = detect.guess_organisms(body, limit=5)
        supp = tables.jats_supplementary_refs(xml)
        papers.append({
            "pmcid": pmc, "doi": r["doi"], "year": r["year"],
            "journal": r["journal"], "title": r["title"][:200],
            "status": "ok",
            "plates_in_methods": ";".join(plates_methods),
            "plates_anywhere": ";".join(plates_body),
            "pm1_8_plates": ";".join(pm18),
            "n_pm1_8": len(pm18),
            "n_tables": len(parsed),
            "n_candidate_tables": n_cand,
            "non_pm_families": ";".join(evidence["non_pm"]),
            "n_suppl_declared": len(supp),
            "suppl_files": ";".join(s["file"] for s in supp[:8]),
            "top_organisms": ";".join(f"{n}({c})" for n, c in orgs),
            "track": r["track"],
        })
        if i % 25 == 0:
            print(f"  {i}/{len(rows)}  cached_xml={sum(1 for p in papers if p['status']=='ok')}")

    _write(PAPER_OUT, papers)
    _write(TABLE_OUT, tbls)

    ok = [p for p in papers if p["status"] == "ok"]
    print(f"\nwrote {PAPER_OUT}  ({len(papers)} rows)")
    print(f"wrote {TABLE_OUT}  ({len(tbls)} rows)")
    print(f"  full text retrieved : {len(ok)}")
    print(f"  naming a PM1-8 plate: {sum(1 for p in ok if p['n_pm1_8'])}")
    print(f"  with >=1 candidate  : {sum(1 for p in ok if p['n_candidate_tables'])}")
    print(f"  candidate tables    : {sum(1 for t in tbls if t['verdict']=='candidate')}")
    import collections as _c
    print(f"  table verdicts      : {dict(_c.Counter(t['verdict'] for t in tbls))}")


def _blank(r):
    return {"pmcid": r["pmcid"], "doi": r["doi"], "year": r["year"],
            "journal": r["journal"], "title": r["title"][:200],
            "plates_in_methods": "", "plates_anywhere": "", "pm1_8_plates": "",
            "n_pm1_8": 0, "n_tables": 0, "n_candidate_tables": 0,
            "n_suppl_declared": 0, "suppl_files": "", "top_organisms": "",
            "track": r["track"]}


def _write(path, rows):
    if not rows:
        return
    cols = list(rows[0].keys())
    for r in rows:
        for k in r:
            if k not in cols:
                cols.append(k)
    with open(path, "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.DictWriter(fh, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else None)
