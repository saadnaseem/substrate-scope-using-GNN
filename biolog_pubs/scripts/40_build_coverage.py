#!/usr/bin/env python3
"""TG-06 -- out/coverage_qc.csv and out/publications.csv.

coverage_qc is the enforcement mechanism for the honest-coverage principle: it
carries exactly one row per publication in the corpus, always totalling 1,078.
Extraction can therefore only ever move a paper between reason codes -- it can
never quietly drop one, and the coverage number can never be inflated.

Spec 003 rewires the input: the reason for a non-extracted paper now comes from
out/corpus_routing.csv, joined on pub_id, rather than from pm_mining's manifest
joined on the vendor's record id. Three of the old branches returned
`not_yet_processed` for entirely different situations -- a paper Europe PMC had
never matched looked identical to one queued for extraction. Routing separates
those, so `not_yet_processed` now means only "OA text held, not yet read".

Satisfies FR-015, FR-016, FR-017, FR-018 of spec 001, and FR-015..FR-019 of
spec 003.
"""
import collections
import csv
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from pmcurate import paths, plates, routing                         # noqa: E402

#: spec 003 FR-016 -- the route decides the reason for every paper with no
#: observations. Defined in pmcurate/routing.py so audit.py re-derives from the
#: same mapping rather than keeping a second copy of it.
ROUTE_TO_REASON = routing.ROUTE_TO_REASON

#: FR-015 of spec 001, FR-017..FR-019 of spec 003. Declared in the library so
#: the audit and the tests read the same object rather than a second copy.
RESERVED_CODES = routing.RESERVED_REASON_CODES
REASON_CODES = routing.REASON_CODES


def read(path):
    with open(path, encoding=paths.ENC, newline="") as fh:
        return list(csv.DictReader(fh))


t0 = time.time()
pubs = read(paths.PUB_IDS)
slim = {r["biolog_record_id"]: r for r in read(paths.CORPUS_SLIM)}
# FR-015: joined on pub_id, this tree's own key -- never on the vendor's id
route_by_pub = {r["pub_id"]: r for r in read(paths.CORPUS_ROUTING)}
obs = read(paths.OBSERVATIONS)

# FR-018/FR-019 -- no aspirational code may pose as a live one
routing.check_reason_vocabulary()

per_pub = collections.defaultdict(list)
for r in obs:
    per_pub[r["pub_id"]].append(r)

long_rows = read(paths.MATRIX_LONG_STRAIN)
conflicts_per_pub = collections.Counter()
for r in long_rows:
    if r["conflict"]:
        for p in r["papers"].split("; "):
            conflicts_per_pub[p] += 1

coverage, publications = [], []
reason_counts = collections.Counter()

for p in pubs:
    rec = p["biolog_record_id"]
    rt = route_by_pub.get(p["pub_id"])
    if rt is None:
        raise SystemExit("%s has no routing row -- run scripts/05_build_routing.py"
                         % p["pub_id"])
    mine = per_pub.get(p["pub_id"], [])

    # FR-016: extraction wins, otherwise the route decides. No default branch:
    # an unmapped route is a missing decision, not a `not_yet_processed`.
    if mine:
        reason = "extracted"
    else:
        reason = ROUTE_TO_REASON.get(rt["route"])
        if reason is None:
            raise SystemExit("route %r has no reason mapping" % rt["route"])

    if reason not in REASON_CODES:
        raise SystemExit("reason_code %r outside the closed vocabulary" % reason)
    reason_counts[reason] += 1

    coverage.append({
        "pub_id": p["pub_id"],
        "doi": p["doi"],
        "pmcid": rt["pmcid"],
        "year": p["year"],
        "has_oa_text": rt["is_open_access"],
        "has_suppl": rt["has_suppl"],
        "route": rt["route"],
        "outcome": "extracted" if mine else "not_extracted",
        "reason_code": reason,
        "n_observations": len(mine),
        "n_strains": len({(r["organism_name"], r["strain_id"]) for r in mine}),
        "n_conflicts": conflicts_per_pub.get(p["pub_id"], 0),
    })

    s = slim.get(rec, {})
    publications.append({
        "pub_id": p["pub_id"],
        "title": p["title"],
        "first_author": p["first_author"],
        "year": p["year"],
        "journal": s.get("journal", ""),
        "doi": p["doi"],
        "doi_url": s.get("doi_url", ""),
        "pubmed_url": s.get("pubmed_url", ""),
        "pmc_url": s.get("pmc_url", ""),
        "pdf_url": s.get("pdf_url", ""),
        "biolog_record_id": rec,
    })

if len(coverage) != len(pubs):
    raise SystemExit("coverage_qc must have one row per publication")

plates.write_csv(paths.COVERAGE_QC,
                 ["pub_id", "doi", "pmcid", "year", "has_oa_text", "has_suppl", "route",
                  "outcome", "reason_code", "n_observations", "n_strains", "n_conflicts"],
                 coverage)
plates.write_csv(paths.PUBLICATIONS,
                 ["pub_id", "title", "first_author", "year", "journal", "doi",
                  "doi_url", "pubmed_url", "pmc_url", "pdf_url", "biolog_record_id"],
                 publications)

print("coverage_qc")
print("  publications in : %d" % len(pubs))
print("  rows out        : %d  (must equal publications in)" % len(coverage))
print("  reason codes    :")
for code, n in reason_counts.most_common():
    print("      %-20s %4d  (%.1f%%)" % (code, n, 100.0 * n / len(pubs)))
print("  reserved codes  : %d, none emitted (%s)"
      % (len(RESERVED_CODES), ", ".join(sorted(RESERVED_CODES))))
print("  observations    : %d across %d papers"
      % (len(obs), sum(1 for c in coverage if c["outcome"] == "extracted")))
print("  publications out: %d" % len(publications))
print("  elapsed         : %.2fs" % (time.time() - t0))
