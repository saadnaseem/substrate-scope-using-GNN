"""Which papers this project may read, and why. Spec 003 / ADR-015.

The rule this module encodes replaces the one in
../pm_mining/scripts/01_resolve_corpus.py, which assigned a paper's track from
`inEPMC` alone -- whether Europe PMC HOLDS the text -- and never consulted
`isOpenAccess`. Measured on the 1,078-row manifest, that routed 89 papers into
the full-text tracks while Europe PMC flags them not open access, and 91 of
those rows carry no license at all. Tech-stack § 9 treats open-access-only as a
hard bar, so those 89 are a compliance defect, not a coverage opportunity.

`oa_fulltext` therefore requires BOTH facts. A paper Europe PMC holds but does
not declare open access is `oa_review_needed`: it goes to a human, never to a
fetcher. Some of them are genuinely readable author manuscripts, which mission
§ 8 permits -- but the manifest cannot tell an author manuscript from indexed
subscription text, and a rule that guesses would be guessing about the one bar
we do not guess about.

The function is pure and total: it takes facts, returns a route and its reason,
and raises on a combination it does not recognise rather than defaulting. That
is deliberate -- the defect above survived a whole phase precisely because the
routing rule lived inline in a script where no test could state it.
"""

OA_FULLTEXT = "oa_fulltext"                    # readable: OA and held in EPMC
OA_REVIEW_NEEDED = "oa_review_needed"          # held, but not declared OA
NO_OA_FULLTEXT = "no_oa_fulltext"              # matched, no full text held
UNMATCHED_RESOLVABLE = "unmatched_resolvable"  # has an id, EPMC found nothing
NO_IDENTIFIER = "no_identifier"                # no DOI and no PMID: unaskable

ROUTES = (OA_FULLTEXT, OA_REVIEW_NEEDED, NO_OA_FULLTEXT, UNMATCHED_RESOLVABLE,
          NO_IDENTIFIER)

#: The only route whose text any later feature may fetch (CON-001).
FETCHABLE_ROUTES = (OA_FULLTEXT,)

#: spec 003 FR-016. One mapping, imported by both the coverage builder and the
#: audit, so the two files cannot disagree about what a route means. Two routes
#: share `no_oa_fulltext` because "Europe PMC has no record" and "Europe PMC has
#: a record but no full text" are the same fact downstream: there is no OA text
#: to read. The routing table keeps the distinction for whoever needs it.
ROUTE_TO_REASON = {
    OA_FULLTEXT: "not_yet_processed",
    OA_REVIEW_NEEDED: "oa_review_needed",
    NO_OA_FULLTEXT: "no_oa_fulltext",
    UNMATCHED_RESOLVABLE: "no_oa_fulltext",
    NO_IDENTIFIER: "no_identifier",
}


#: spec 003 FR-019 -- a reason code this project cannot yet emit is RESERVED and
#: names the feature that will emit it. Phase 1 shipped nine codes of which six
#: were unreachable, which made the vocabulary read like coverage the project
#: did not have.
RESERVED_REASON_CODES = {
    "no_pm_data_in_text": "2.4 -- OA text read, reports no PM results",
    "out_of_scope_plate": "2.4 -- plates outside PM1-PM10",
    "plate_family_not_pm": "2.4 -- Gen III / EcoPlate / FF / MT2 / PM-M",
    "figure_only": "deferred figure track",
    "low_data_density": "2.2 -- colour-encoded tables",
    "extraction_failed": "2.4 -- attempted and errored",
}

#: Codes reachable today: `extracted` plus whatever a route maps to.
LIVE_REASON_CODES = frozenset(ROUTE_TO_REASON.values()) | {"extracted"}

#: FR-015 of spec 001 -- the closed vocabulary, live codes then reserved ones.
REASON_CODES = tuple(sorted(LIVE_REASON_CODES) + sorted(RESERVED_REASON_CODES))


class RoutingError(ValueError):
    """An unroutable combination of facts. Fatal: a paper with no route is a
    paper whose entitlement is unknown, and unknown is not permission."""


def _yn(value):
    return str(value or "").strip().upper() == "Y"


def derive_route(matched, in_epmc, is_open_access, has_identifier):
    """-> (route, route_reason). Pure; see ROUTES for the closed vocabulary.

    `matched` -- Europe PMC returned a record for this paper's identifier.
    `in_epmc` / `is_open_access` -- that record's own flags ('Y'/'N'/blank).
    `has_identifier` -- the corpus row carries a DOI or a PubMed id.
    """
    if not matched:
        if has_identifier:
            return (UNMATCHED_RESOLVABLE,
                    "carries an identifier but Europe PMC returned no record")
        return (NO_IDENTIFIER,
                "no DOI and no PubMed id, so Europe PMC cannot be asked")

    held, oa = _yn(in_epmc), _yn(is_open_access)
    if held and oa:
        return (OA_FULLTEXT, "Europe PMC holds the full text and declares it open access")
    if held and not oa:
        return (OA_REVIEW_NEEDED,
                "Europe PMC holds the full text but does not declare it open access "
                "-- a human must judge before any fetch (ADR-015)")
    if not held:
        return (NO_OA_FULLTEXT,
                "matched in Europe PMC, which holds no full text for it")
    raise RoutingError(
        "unroutable: matched=%r in_epmc=%r is_open_access=%r has_identifier=%r"
        % (matched, in_epmc, is_open_access, has_identifier))


def route_of(record, has_identifier):
    """Convenience over `derive_route` for a Europe PMC record dict or None."""
    if record is None:
        return derive_route(False, "", "", has_identifier)
    return derive_route(True, record.get("inEPMC", ""),
                        record.get("isOpenAccess", ""), has_identifier)


def check_reason_vocabulary():
    """FR-018/FR-019. Raises if a code is both live and reserved, or if a live
    code is reachable from no route. Called before coverage is written."""
    both = sorted(LIVE_REASON_CODES & set(RESERVED_REASON_CODES))
    if both:
        raise RoutingError("codes both live and reserved: %s" % both)
    unreachable = sorted(c for c in LIVE_REASON_CODES
                         if c != "extracted" and c not in ROUTE_TO_REASON.values())
    if unreachable:
        raise RoutingError("live codes reachable from no route: %s" % unreachable)
    missing = sorted(c for c, owner in RESERVED_REASON_CODES.items() if not owner.strip())
    if missing:
        raise RoutingError("reserved codes naming no feature: %s" % missing)
    return True


def validate_route(route):
    """FR-005. Called before anything is written."""
    if route not in ROUTES:
        raise RoutingError("route %r not in %s" % (route, list(ROUTES)))
    return route
