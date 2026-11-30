#!/usr/bin/env python3
"""Structural audit of the generated tables. Run after every change.

    python3 audit.py            exits 0 on pass, 1 on any FAIL

Follows the pattern proven in ../PM data/audit.py: assertions over the emitted
files, not over the code that emitted them, so a refactor cannot make a check
vacuously pass. FAILs are impossibilities; WARNs are known gaps.

The five fault classes FR-019 names are checks 5.1-5.5, and each is
fault-injection tested in tests/test_audit.py -- an audit nobody has seen fail
is not evidence of anything.

Section 7 comes from spec 003: it re-derives every routing decision from
pmcurate/routing.py, so a paper can never be marked readable unless Europe PMC
declares it open access -- the bar ADR-015 exists to enforce.

Check 2.5 and warnings W5-W7 come from spec 002: they re-derive every
`wild_type` row's backing from the rules and the review registry rather than
trusting the migration that wrote it, so a resolver that regresses is caught
here even if it ran without complaint.
"""
import collections
import csv
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from pmcurate import calls, paths, plates, routing, strains         # noqa: E402

FAILS, WARNS, CHECKS = [], [], []


def check(ok, label, detail=""):
    CHECKS.append(label)
    if not ok:
        FAILS.append("%s%s" % (label, (" -- " + detail) if detail else ""))


def warn(ok, label, detail=""):
    CHECKS.append(label)
    if not ok:
        WARNS.append("%s%s" % (label, (" -- " + detail) if detail else ""))


def read(path):
    if not os.path.exists(path):
        FAILS.append("missing file: %s" % path)
        return []
    with open(path, encoding=paths.ENC, newline="") as fh:
        return list(csv.DictReader(fh))


def main():
    plate_setup = read(paths.PLATE_SETUP)
    obs = read(paths.OBSERVATIONS)
    pubs = read(paths.PUBLICATIONS)
    coverage = read(paths.COVERAGE_QC)
    long_rows = read(paths.MATRIX_LONG_STRAIN)
    corpus = read(paths.PUB_IDS)
    route_rows = read(paths.CORPUS_ROUTING)
    oa_queue = read(paths.OA_REVIEW_QUEUE) if os.path.exists(
        paths.OA_REVIEW_QUEUE) else None

    # --- 1. plate reference ------------------------------------------------
    check(len(plate_setup) == 960, "1.1 plate_setup has 960 wells",
          "got %d" % len(plate_setup))
    keys = [(r["plate_id"], r["well"]) for r in plate_setup]
    check(len(set(keys)) == len(keys), "1.2 (plate_id, well) is unique")
    check(sorted({r["plate_id"] for r in plate_setup}) == sorted(plates.PLATE_ORDER),
          "1.3 exactly the ten plates in scope")
    for plate_id in plates.PLATE_ORDER:
        n = sum(1 for r in plate_setup if r["plate_id"] == plate_id)
        check(n == 96, "1.4 %s has 96 wells" % plate_id, "got %d" % n)
    check(all(r["well"] == plates.canon_well(r["well"]) for r in plate_setup),
          "1.5 every well is zero-padded")
    ctrl_bad = [r for r in plate_setup
                if r["control_well"] and (r["plate_id"], r["control_well"]) not in set(keys)]
    check(not ctrl_bad, "1.6 every control_well exists on its own plate",
          "%d bad" % len(ctrl_bad))
    check(all(r["control_well"] != r["well"] for r in plate_setup),
          "1.7 no control_well points at itself")

    well_index = plates.well_index(plate_setup)

    # --- 2. observations grain --------------------------------------------
    check(bool(obs), "2.1 observations is non-empty")
    ids = [r["obs_id"] for r in obs]
    check(len(set(ids)) == len(ids), "2.2 obs_id is unique",
          "%d dupes" % (len(ids) - len(set(ids))))
    check(all(r["readout_class"] in calls.READOUT_CLASSES for r in obs),
          "2.3 readout_class in vocabulary")
    check(all(r["strain_role"] in strains.STRAIN_ROLES for r in obs),
          "2.4 strain_role in vocabulary")

    # --- 2.5 wild_type is earned, not defaulted (spec 002 FR-017) ---------
    # Re-derived, never re-encoded: the same functions the migration used.
    try:
        registry = strains.load_review_registry(paths.STRAIN_REVIEW)
    except strains.RegistryError as exc:
        registry = {}
        FAILS.append("2.5 strain review registry unusable -- %s" % exc)

    queue = read(paths.STRAIN_REVIEW_QUEUE) if os.path.exists(
        paths.STRAIN_REVIEW_QUEUE) else None

    def backing(row):
        """-> 'registry', 'marker', or None. None means the role was guessed."""
        key = strains.review_key(row["organism_name"], row["strain_verbatim"])
        hit = registry.get(key)
        if hit and hit["strain_role"] == strains.WILD_TYPE:
            return "registry"
        if strains.has_wild_type_marker(row["strain_verbatim"]):
            return "marker"
        return None

    wt = [r for r in obs if r["strain_role"] == strains.WILD_TYPE]
    unbacked = [r for r in wt if backing(r) is None]
    check(not unbacked, "2.5 every wild_type row is backed by a marker or a review",
          "%d unbacked, e.g. %s" % (len(unbacked),
                                    unbacked[:1] and unbacked[0]["strain_verbatim"]))

    # --- 3. matrix is a faithful view -------------------------------------
    called = [r for r in obs if r["call"]]
    grain = {(r["organism_name"], r["strain_id"], r["plate_id"], r["well"])
             for r in called}
    view = {(r["organism_name"], r["strain_id"], r["plate_id"], r["well"])
            for r in long_rows}
    check(grain == view, "3.1 matrix covers exactly the called observations",
          "grain %d vs view %d" % (len(grain), len(view)))
    check(all(r["call"] or r["conflict"] for r in long_rows),
          "3.2 a matrix row has a call or is flagged conflicted")
    diff_in_view = [r for r in obs
                    if r["readout_class"] == "differential" and r["call"]]
    check(not diff_in_view, "3.3 differential rows carry no call",
          "%d leaked" % len(diff_in_view))

    # --- 4. coverage totals the corpus ------------------------------------
    check(len(coverage) == len(corpus),
          "4.1 coverage_qc has one row per publication",
          "%d vs %d" % (len(coverage), len(corpus)))
    cov_ids = [r["pub_id"] for r in coverage]
    check(len(set(cov_ids)) == len(cov_ids), "4.2 coverage pub_id is unique")
    check({r["pub_id"] for r in corpus} == set(cov_ids),
          "4.3 coverage covers exactly the corpus")
    extracted = {r["pub_id"] for r in coverage if r["reason_code"] == "extracted"}
    check(extracted == {r["pub_id"] for r in obs},
          "4.4 'extracted' agrees with which papers have observations")

    # --- 5. the five fault classes FR-019 names ---------------------------
    bad_well = [r for r in obs if (r["plate_id"], r["well"]) not in well_index]
    check(not bad_well, "5.1 every observation lands on a real well",
          "%d bad, e.g. %s" % (len(bad_well),
                               bad_well[:1] and (bad_well[0]["plate_id"], bad_well[0]["well"])))

    known_pubs = {r["pub_id"] for r in pubs}
    orphan = [r for r in obs if r["pub_id"] not in known_pubs]
    check(not orphan, "5.2 every observation cites a known pub_id",
          "%d orphans" % len(orphan))

    bad_call = [r for r in obs if r["call"] not in calls.CALL_VOCABULARY]
    check(not bad_call, "5.3 call is inside the closed vocabulary",
          "%d bad: %s" % (len(bad_call), {r["call"] for r in bad_call}))

    blank_strain = [r for r in obs if not r["strain_id"].strip()]
    check(not blank_strain, "5.4 no blank strain_id",
          "%d blank" % len(blank_strain))

    unevidenced = [r for r in obs
                   if r["call"] in (calls.NO_GROWTH, calls.NO_COLOR_CHANGE)
                   and not r["evidence_quote"].strip()]
    check(not unevidenced, "5.5 no negative call without an evidence quote",
          "%d unevidenced" % len(unevidenced))

    # --- 6. cross-file integrity ------------------------------------------
    check(all(r["compound"] == well_index.get((r["plate_id"], r["well"]), "")
              for r in obs),
          "6.1 observation compound matches the plate reference")
    check(len(pubs) == len(corpus), "6.2 publications covers the corpus")

    # --- 7. routing and the open-access bar (spec 003) --------------------
    check(len(route_rows) == len(corpus),
          "7.1 corpus_routing has one row per publication",
          "%d vs %d" % (len(route_rows), len(corpus)))
    route_ids = [r["pub_id"] for r in route_rows]
    check(len(set(route_ids)) == len(route_ids), "7.2 routing pub_id is unique")
    check({r["pub_id"] for r in corpus} == set(route_ids),
          "7.3 routing covers exactly the corpus")

    bad_route = sorted({r["route"] for r in route_rows} - set(routing.ROUTES))
    check(not bad_route, "7.4 every route is in the closed vocabulary",
          "unknown: %s" % bad_route)

    # 7.5 is the whole point of spec 003. `oa_fulltext` is a claim that this
    # project may read the paper, and Europe PMC's own OA flag is the evidence.
    unentitled = [r for r in route_rows
                  if r["route"] in routing.FETCHABLE_ROUTES
                  and not (r["is_open_access"].strip().upper() == "Y"
                           and r["in_epmc"].strip().upper() == "Y")]
    check(not unentitled,
          "7.5 no fetchable route without an open-access declaration",
          "%d row(s), e.g. %s" % (len(unentitled),
                                  unentitled[:1] and unentitled[0]["pub_id"]))

    # 7.6 the two files must tell the same story about every paper
    route_of_pub = {r["pub_id"]: r["route"] for r in route_rows}
    mismatched = [c for c in coverage
                  if c["reason_code"] != "extracted"
                  and c["reason_code"] != routing.ROUTE_TO_REASON.get(
                      route_of_pub.get(c["pub_id"]))]
    check(not mismatched, "7.6 every reason_code follows from its route",
          "%d row(s), e.g. %s" % (len(mismatched),
                                  mismatched[:1] and mismatched[0]["pub_id"]))

    queued = {r["pub_id"] for r in (oa_queue or [])}
    needed = {r["pub_id"] for r in route_rows
              if r["route"] == routing.OA_REVIEW_NEEDED}
    check(oa_queue is not None and queued == needed,
          "7.7 the OA review queue holds exactly the papers awaiting review",
          "queue %d vs routed %d" % (len(queued), len(needed)))

    # --- warnings: the known, accepted gaps -------------------------------
    warn(sum(1 for r in coverage if r["reason_code"] == "extracted") > 100,
         "W1 more than 100 papers extracted",
         "%d of %d -- Phase 1 ships the pilot only (ADR-004)"
         % (len(extracted), len(corpus)))
    warn(len({r["organism_name"] for r in obs}) >= 50,
         "W2 at least 50 organisms",
         "%d -- Phase 2 target" % len({r["organism_name"] for r in obs}))
    warn(all(r["ncbi_taxid"] for r in obs), "W3 every row has an NCBI taxid",
         "%d of %d missing" % (sum(1 for r in obs if not r["ncbi_taxid"]), len(obs)))
    # --- W5-W7: the strain review surface (spec 002 FR-018..FR-020) ------
    warn(queue is not None, "W5 strain review queue exists",
         "out/strain_review_queue.csv is missing -- re-run 20_migrate_observations.py")
    warn(not queue, "W5 strain review queue is empty",
         "%d designation(s) awaiting review: %s"
         % (len(queue or []),
            ", ".join(sorted(r["strain_verbatim"] for r in (queue or []))[:5])))

    seen_keys = {strains.review_key(r["organism_name"], r["strain_verbatim"])
                 for r in obs if r["strain_verbatim"].strip()}
    stale = sorted(k for k in registry if k not in seen_keys)
    warn(not stale, "W6 no stale registry entry",
         "%d entry(ies) match no designation in the corpus: %s"
         % (len(stale), ", ".join("%s / %s" % k for k in stale[:5])))

    folded = {(o.lower(), s.lower()): (o, s) for o, s in registry}
    near = sorted({(k, folded[(k[0].lower(), k[1].lower())])
                   for k in seen_keys - set(registry)
                   if (k[0].lower(), k[1].lower()) in folded})
    warn(not near, "W7 no case-only registry near-miss",
         "%d designation(s) differ from a registry key only by case: %s"
         % (len(near), "; ".join("%r vs %r" % (a[1], b[1]) for a, b in near[:3])))

    warn(not needed, "W8 no paper awaiting open-access review",
         "%d held by Europe PMC but not declared open access -- unfetchable "
         "until a human judges each one (ADR-015)" % len(needed))

    unmatched = [r for r in route_rows
                 if r["route"] == routing.UNMATCHED_RESOLVABLE]
    warn(not unmatched, "W9 no unmatched-but-resolvable paper",
         "%d carry an identifier that Europe PMC returns no record for" % len(unmatched))

    fetchable = sum(1 for r in route_rows if r["route"] in routing.FETCHABLE_ROUTES)
    print("routing: %d fetchable (oa_fulltext), %d awaiting OA review, "
          "%d unmatched" % (fetchable, len(needed), len(unmatched)))

    overrides = [k for k, v in registry.items()
                 if v["strain_role"] != strains.classify_role(k[1], k[0])]
    print("registry: %d reviewed designations, %d overriding a rule outcome"
          % (len(registry), len(overrides)))

    warn(any(r["call"] == calls.NO_GROWTH for r in obs),
         "W4 some call is no_growth",
         "0 rows -- every table in scope so far is respiration-based, so every "
         "negative is no_color_change. Expected, not a defect.")

    print("audit: %d checks, %d FAIL, %d WARN" % (len(CHECKS), len(FAILS), len(WARNS)))
    for f in FAILS:
        print("  FAIL  %s" % f)
    for w in WARNS:
        print("  WARN  %s" % w)
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
