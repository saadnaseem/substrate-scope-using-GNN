#!/usr/bin/env python3
"""TG-03/TG-04 -- out/corpus_routing.csv and out/oa_review_queue.csv.

    python3 scripts/05_build_routing.py              # refresh the unmatched
    python3 scripts/05_build_routing.py --no-refresh # manifest only, offline

Routing is the table that decides which papers this project may read, and
spec 003 moves it into this tree keyed on pub_id. Two things it deliberately
does not do: it never fetches a paper's text (that is roadmap 2.2), and it
never routes a paper `oa_fulltext` on the strength of Europe PMC merely holding
it -- see pmcurate/routing.py and ADR-015 for why 89 papers changed sides.

The refresh re-asks Europe PMC about the papers its first pass never matched.
Those queries are cached, so a warm re-run makes zero requests (NFR-001) and
the output is byte-identical (NFR-002).

Satisfies FR-001..FR-003, FR-008, FR-009, FR-013, FR-014.
"""
import collections
import csv
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from pmcurate import paths, plates, routing, sources                # noqa: E402

FIELDS = ["pub_id", "biolog_record_id", "doi", "pmcid", "in_epmc",
          "is_open_access", "license", "has_suppl", "route", "route_reason",
          "route_source"]
QUEUE_FIELDS = ["pub_id", "doi", "pmcid", "journal", "year", "license", "note"]

REFRESH = "--no-refresh" not in sys.argv


def read(path):
    with open(path, encoding=paths.ENC, newline="") as fh:
        return list(csv.DictReader(fh))


t0 = time.time()
pubs = read(paths.PUB_IDS)
manifest = {r["record_id"]: r for r in read(paths.CORPUS_MANIFEST)}

rows, queue = [], []
counts = collections.Counter()
refreshed = collections.Counter()
queried = 0

for p in pubs:
    rec = p["biolog_record_id"]
    man = manifest.get(rec, {})
    has_identifier = bool((p["doi"] or "").strip() or (p["pubmed_id"] or "").strip())

    # The manifest's own answer. A row it never matched carries no OA flag and
    # in_epmc = N; that is "not asked successfully", not "no full text".
    matched = bool(man) and (man.get("in_epmc") == "Y" or man.get("is_open_access"))
    in_epmc = man.get("in_epmc", "")
    is_oa = man.get("is_open_access", "")
    license_ = man.get("license", "")
    has_suppl = man.get("has_suppl", "")
    pmcid = man.get("pmcid", "") or (("PMC" + p["pmc_id"]) if p["pmc_id"] else "")
    source = "manifest"

    route, reason = routing.route_of(
        {"inEPMC": in_epmc, "isOpenAccess": is_oa} if matched else None,
        has_identifier)

    # FR-009/FR-014 -- re-ask only about what was never matched, and only when
    # there is something to ask with (FR-013 handles the rest without a query).
    if REFRESH and route == routing.UNMATCHED_RESOLVABLE:
        queried += 1
        hit = sources.find_record(doi=p["doi"], pubmed_id=p["pubmed_id"])
        if hit:
            in_epmc = hit.get("inEPMC", "")
            is_oa = hit.get("isOpenAccess", "")
            license_ = hit.get("license", "") or license_
            has_suppl = hit.get("hasSuppl", "") or has_suppl
            pmcid = hit.get("pmcid", "") or pmcid
            route, reason = routing.route_of(hit, has_identifier)
            source = "epmc_refresh"
            refreshed[route] += 1

    routing.validate_route(route)                                   # FR-005
    counts[route] += 1

    rows.append({
        "pub_id": p["pub_id"], "biolog_record_id": rec, "doi": p["doi"],
        "pmcid": pmcid, "in_epmc": in_epmc, "is_open_access": is_oa,
        "license": license_, "has_suppl": has_suppl,
        "route": route, "route_reason": reason, "route_source": source,
    })

    if route == routing.OA_REVIEW_NEEDED:                           # FR-007
        queue.append({
            "pub_id": p["pub_id"], "doi": p["doi"], "pmcid": pmcid,
            "journal": man.get("journal", ""), "year": p["year"],
            "license": license_,
            "note": "Europe PMC holds the full text but does not declare it open "
                    "access. Promote only if it is an author-deposited manuscript "
                    "(mission § 8); otherwise it stays unfetchable.",
        })

# FR-002 -- one row per publication, or nothing is written at all
if len(rows) != len(pubs):
    raise SystemExit("corpus_routing must have one row per publication: %d vs %d"
                     % (len(rows), len(pubs)))

rows.sort(key=lambda r: r["pub_id"])
queue.sort(key=lambda r: r["pub_id"])
plates.write_csv(paths.CORPUS_ROUTING, FIELDS, rows)
plates.write_csv(paths.OA_REVIEW_QUEUE, QUEUE_FIELDS, queue)

fetchable = sum(counts[r] for r in routing.FETCHABLE_ROUTES)
print("corpus routing")
print("  publications in : %d" % len(pubs))
print("  rows out        : %d  (must equal publications in)" % len(rows))
print("  routes          :")
for route in routing.ROUTES:
    print("      %-22s %4d  (%.1f%%)"
          % (route, counts[route], 100.0 * counts[route] / len(pubs)))
print("  FETCHABLE (%s): %d  <- the Phase 2 denominator (ADR-015)"
      % (", ".join(routing.FETCHABLE_ROUTES), fetchable))
print("  awaiting OA review: %d  -> out/oa_review_queue.csv" % len(queue))
print("  refresh         : %s" % ("on" if REFRESH else "off (--no-refresh)"))
print("  papers queried  : %d" % queried)
print("  re-routed by refresh: %s" % (dict(refreshed) or "{}"))
print("  requests made   : %d" % sources.REQUESTS[0])
print("  elapsed         : %.2fs" % (time.time() - t0))
