#!/usr/bin/env python3
"""Resolve the Biolog corpus against Europe PMC.

Input : data/biolog_phenotype_microarray_publications.csv
Output: out/corpus_manifest.csv -- one row per publication with its Europe PMC
        status (PMCID, open access, has supplementary, has full text).

This is the routing table for the whole project: it decides which extraction
track each paper goes down.
"""
import csv
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pmlib import sources                                        # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CORPUS = os.path.join(ROOT, "data", "biolog_phenotype_microarray_publications.csv")
OUT = os.path.join(ROOT, "out", "corpus_manifest.csv")
BATCH = 40


def main():
    rows = list(csv.DictReader(open(CORPUS, encoding="utf-8-sig")))
    print(f"corpus: {len(rows)} publications")

    ids = []
    for r in rows:
        if r["doi"]:
            ids.append(("DOI", r["doi"], r))
        elif r["pubmed_id"]:
            ids.append(("EXT_ID", r["pubmed_id"], r))
    print(f"resolvable by DOI/PMID: {len(ids)}")

    found = {}
    for i in range(0, len(ids), BATCH):
        chunk = ids[i:i + BATCH]
        q = " OR ".join(f'{k}:"{v}"' for k, v, _ in chunk)
        try:
            d = sources.search(q, page_size=100)
            for res in d.get("resultList", {}).get("result", []):
                if res.get("doi"):
                    found["doi:" + res["doi"].lower()] = res
                if res.get("pmid"):
                    found["pmid:" + res["pmid"]] = res
        except Exception as e:
            print(f"  batch {i}: {type(e).__name__}: {e}")
        if (i // BATCH) % 5 == 0:
            print(f"  ...{i + len(chunk)}/{len(ids)}")

    cols = ["record_id", "doi", "pubmed_id", "pmcid", "title", "journal", "year",
            "in_epmc", "is_open_access", "has_suppl", "has_pdf", "license",
            "biolog_products", "application_tags", "track"]
    out = []
    for r in rows:
        hit = (found.get("doi:" + r["doi"].lower()) if r["doi"] else None) \
            or (found.get("pmid:" + r["pubmed_id"]) if r["pubmed_id"] else None)
        h = hit or {}
        in_epmc = h.get("inEPMC") == "Y"
        has_suppl = h.get("hasSuppl") == "Y"
        # Track assignment. C is not a sibling of B -- Europe PMC only serves
        # supplementary files for articles it also holds full text for, so a
        # paper is "B", "B+C" (full text AND supplementary), or "D" (the tail
        # with neither, which needs the PDF/vision route).
        if in_epmc:
            track = "B+C" if has_suppl else "B"
        else:
            track = "D"
        out.append({
            "record_id": r["biolog_record_id"],
            "doi": r["doi"],
            "pubmed_id": r["pubmed_id"],
            "pmcid": h.get("pmcid", "") or (("PMC" + r["pmc_id"]) if r["pmc_id"] else ""),
            "title": r["title"],
            "journal": r["journal"],
            "year": r["year"],
            "in_epmc": "Y" if in_epmc else "N",
            "is_open_access": h.get("isOpenAccess", ""),
            "has_suppl": h.get("hasSuppl", ""),
            "has_pdf": h.get("hasPDF", ""),
            "license": h.get("license", ""),
            "biolog_products": r["biolog_products"],
            "application_tags": r["application_tags"],
            "track": track,
        })

    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.DictWriter(fh, fieldnames=cols)
        w.writeheader()
        w.writerows(out)

    import collections
    print("\nwrote", OUT)
    print("  matched in EPMC :", sum(1 for o in out if o["in_epmc"] == "Y"))
    print("  with a PMCID    :", sum(1 for o in out if o["pmcid"]))
    print("  track counts    :", dict(collections.Counter(o["track"] for o in out)))


if __name__ == "__main__":
    main()
