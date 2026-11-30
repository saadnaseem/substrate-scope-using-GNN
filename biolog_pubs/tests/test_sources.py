"""spec 003 -- cache semantics of the one networked module.

No test here touches the network: `_fetch` is monkeypatched. What is under test
is the rule that decides whether an answer is worth remembering, because that
rule is what keeps a warm re-run silent and a bad minute at Europe PMC from
permanently shrinking the corpus.
"""
import json
import os

from pmcurate import paths, sources


def _isolate(monkeypatch, tmp_path, body):
    """Point the cache at tmp_path and the network at a canned body.

    The stand-in `_fetch` increments the counter, because in the real module the
    counter lives inside `_fetch` -- it counts egress, and a fake that did not
    increment would make every request-count assertion here vacuous.
    """
    monkeypatch.setattr(paths, "EPMC_SEARCH_CACHE", str(tmp_path / "epmc_search"))
    monkeypatch.setattr(sources, "REQUESTS", [0])
    monkeypatch.setattr(sources, "_throttle", lambda: None)

    def fake_fetch(url, timeout=90):
        sources.REQUESTS[0] += 1
        return body
    monkeypatch.setattr(sources, "_fetch", fake_fetch)


HIT = json.dumps({"resultList": {"result": [
    {"doi": "10.1/x", "pmid": "1", "inEPMC": "Y", "isOpenAccess": "Y"}]}}).encode()


def test_FR_010_FR_011_a_cached_query_makes_no_request(monkeypatch, tmp_path):
    _isolate(monkeypatch, tmp_path, HIT)
    first = sources.search_cached('DOI:"10.1/x"')
    assert first["result"] and sources.REQUESTS[0] == 1
    second = sources.search_cached('DOI:"10.1/x"')
    assert second == first
    assert sources.REQUESTS[0] == 1, "a cached answer must not be re-fetched"


def test_FR_010_a_genuine_no_match_is_cached_as_a_recorded_miss(monkeypatch, tmp_path):
    """Otherwise every warm re-run re-asks about every paper EPMC does not have
    -- which is 235 papers here, and it would never converge to 0 requests."""
    _isolate(monkeypatch, tmp_path, json.dumps({"resultList": {"result": []}}).encode())
    assert sources.search_cached('DOI:"10.1/none"') == {"result": []}
    assert sources.REQUESTS[0] == 1
    assert sources.search_cached('DOI:"10.1/none"') == {"result": []}
    assert sources.REQUESTS[0] == 1


def test_FR_012_transient_bodies_are_not_cached(monkeypatch, tmp_path):
    for body in (b"", b"<html><body>503 Service Unavailable</body></html>",
                 b"504 Gateway Time-out", b"Too Many Requests"):
        _isolate(monkeypatch, tmp_path, body)
        assert sources.search_cached('DOI:"10.1/transient"') is None
        path = sources.cache_path('DOI:"10.1/transient"')
        assert not os.path.exists(path), "a bad minute must not become a permanent miss"


def test_FR_012_unparseable_body_is_not_cached(monkeypatch, tmp_path):
    _isolate(monkeypatch, tmp_path, b'{"resultList": {"result": [')
    assert sources.search_cached('DOI:"10.1/truncated"') is None
    assert not os.path.exists(sources.cache_path('DOI:"10.1/truncated"'))


def test_multi_record_response_keeps_only_the_queried_identifier(monkeypatch, tmp_path):
    """A search can return near-title matches; only a record carrying the id we
    asked about is evidence about this paper."""
    body = json.dumps({"resultList": {"result": [
        {"doi": "10.1/other", "inEPMC": "Y", "isOpenAccess": "Y"},
        {"doi": "10.1/wanted", "inEPMC": "Y", "isOpenAccess": "N"}]}}).encode()
    _isolate(monkeypatch, tmp_path, body)
    hit = sources.find_record(doi="10.1/wanted")
    assert hit and hit["doi"] == "10.1/wanted"
    assert hit["isOpenAccess"] == "N"


def test_no_matching_identifier_returns_nothing(monkeypatch, tmp_path):
    body = json.dumps({"resultList": {"result": [
        {"doi": "10.1/other", "inEPMC": "Y", "isOpenAccess": "Y"}]}}).encode()
    _isolate(monkeypatch, tmp_path, body)
    assert sources.find_record(doi="10.1/wanted") is None


def test_FR_013_no_identifier_makes_no_request(monkeypatch, tmp_path):
    _isolate(monkeypatch, tmp_path, HIT)
    assert sources.find_record(doi="", pubmed_id="") is None
    assert sources.REQUESTS[0] == 0


def test_CON_003_cache_location_is_the_shared_pm_mining_cache():
    assert sources.cache_path("q").startswith(paths.EPMC_SEARCH_CACHE)
    assert os.path.join("pm_mining", "cache", "epmc_search") in paths.EPMC_SEARCH_CACHE
