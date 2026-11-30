"""spec 003 -- the route rule (ADR-015).

These are the tests that could not exist while routing lived inline in
pm_mining's resolver script. The 89-paper case is the reason this module does.
"""
import pytest

from pmcurate import routing


def test_FR_006_oa_requires_both_held_and_open_access():
    """The defect ADR-015 names: `inEPMC=Y` alone is not permission."""
    assert routing.derive_route(True, "Y", "Y", True)[0] == "oa_fulltext"
    assert routing.derive_route(True, "Y", "N", True)[0] == "oa_review_needed"
    assert routing.derive_route(True, "Y", "", True)[0] == "oa_review_needed"


def test_FR_007_held_but_not_oa_names_its_reason():
    route, reason = routing.derive_route(True, "Y", "N", True)
    assert route == "oa_review_needed"
    assert "human must judge" in reason


def test_FR_006_no_fact_combination_reaches_oa_fulltext_without_oa():
    """Exhaustive over the fact space: 2x3x2x2 combinations."""
    for matched in (True, False):
        for in_epmc in ("Y", "N", ""):
            for oa in ("Y", "N", ""):
                for ident in (True, False):
                    route, _ = routing.derive_route(matched, in_epmc, oa, ident)
                    routing.validate_route(route)
                    if route == "oa_fulltext":
                        assert matched and in_epmc == "Y" and oa == "Y"


def test_FR_004_vocabulary_is_closed_and_total():
    seen = set()
    for matched in (True, False):
        for in_epmc in ("Y", "N", ""):
            for oa in ("Y", "N", ""):
                for ident in (True, False):
                    seen.add(routing.derive_route(matched, in_epmc, oa, ident)[0])
    assert seen <= set(routing.ROUTES)
    assert seen == {"oa_fulltext", "oa_review_needed", "no_oa_fulltext",
                    "unmatched_resolvable", "no_identifier"}


def test_FR_013_no_identifier_is_routed_without_a_query():
    route, reason = routing.derive_route(False, "", "", False)
    assert route == "no_identifier"
    assert "cannot be asked" in reason


def test_FR_013_unmatched_but_resolvable_is_distinct_from_unaskable():
    """101 papers have no identifier at all; 134 have a DOI and simply missed.
    Collapsing the two would hide the recoverable ones for ever."""
    assert routing.derive_route(False, "", "", True)[0] == "unmatched_resolvable"
    assert routing.derive_route(False, "", "", False)[0] == "no_identifier"


def test_FR_005_unknown_route_raises():
    with pytest.raises(routing.RoutingError):
        routing.validate_route("probably_fine")


def test_CON_001_only_oa_fulltext_is_fetchable():
    assert routing.FETCHABLE_ROUTES == ("oa_fulltext",)
    assert "oa_review_needed" not in routing.FETCHABLE_ROUTES


def test_route_of_maps_an_epmc_record():
    assert routing.route_of({"inEPMC": "Y", "isOpenAccess": "Y"}, True)[0] == "oa_fulltext"
    assert routing.route_of({"inEPMC": "N", "isOpenAccess": "N"}, True)[0] == "no_oa_fulltext"
    assert routing.route_of(None, True)[0] == "unmatched_resolvable"
    assert routing.route_of(None, False)[0] == "no_identifier"
