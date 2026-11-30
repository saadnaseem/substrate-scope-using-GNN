"""The only module in this tree that makes a network request.

Spec 003 / ADR-015. Europe PMC search metadata only -- no full text, no
supplementary files, no PDFs. Those belong to roadmap 2.2 and may only ever be
fetched for a paper this tree has routed `oa_fulltext`.

Three semantics are inherited deliberately from ../pm_mining/pmlib/sources.py,
because they were learned the hard way there:

  * **Throttle.** Europe PMC asks for a contact string and a modest rate for
    bulk use; ~3 req/s with a real User-Agent.
  * **curl, not urllib.** The TLS chain is intercepted in this environment, so
    urllib fails where curl -- using the system trust store -- works.
  * **A transient error is not an answer.** A 5xx, an HTML error page or an
    empty body is the server having a bad minute. Caching those as permanent
    misses silently shrinks the corpus and the loss is invisible on every later
    run. A genuine "no match" IS cached, as `{}`, so a warm re-run makes no
    request at all (FR-011, NFR-001).

The code is mirrored rather than imported: tech-stack § 8 keeps the two trees
separate and lets data cross as files. The cache is shared (ADR-008); the code
is not.
"""
import hashlib
import json
import os
import subprocess
import time
import urllib.parse

from . import paths

EPMC = "https://www.ebi.ac.uk/europepmc/webservices/rest"
UA = "pm-curate/0.1 (LBNL; <EMAIL>)"

MIN_INTERVAL = 0.34                  # ~3 requests/second
_LAST = [0.0]

#: Every request this process made. NFR-001 asserts this is 0 on a warm run,
#: and every script that fetches must print it.
REQUESTS = [0]

TRANSIENT_MARKERS = (b"504 Gateway", b"502 Bad Gateway", b"503 Service",
                     b"500 Internal", b"Too Many Requests", b"<html")


def _throttle():
    dt = time.time() - _LAST[0]
    if dt < MIN_INTERVAL:
        time.sleep(MIN_INTERVAL - dt)
    _LAST[0] = time.time()


def _is_transient(data):
    """True when the body is the server failing rather than answering."""
    if not data:
        return True
    return any(m in data[:400] for m in TRANSIENT_MARKERS)


def _fetch(url, timeout=90):
    """The single egress point of this tree. Returns raw bytes."""
    _throttle()
    REQUESTS[0] += 1
    cmd = ["curl", "-sL", "--max-time", str(timeout), "-A", UA, url]
    return subprocess.run(cmd, capture_output=True).stdout


def cache_path(query):
    """One file per query, named by digest so any query string is safe on disk."""
    digest = hashlib.sha1(query.encode("utf-8")).hexdigest()
    return os.path.join(paths.EPMC_SEARCH_CACHE, digest + ".json")


def search_cached(query, page_size=25, refresh=False):
    """Europe PMC search, cached. -> dict of results, or None if unavailable.

    `{}` on disk means "asked, genuinely nothing matched" -- a recorded miss.
    `None` means "could not ask right now", and nothing is written, so the next
    run retries exactly these (FR-012).
    """
    path = cache_path(query)
    if os.path.exists(path) and not refresh:
        with open(path, encoding="utf-8") as fh:
            try:
                return json.load(fh)
            except ValueError:
                # a truncated cache file is not an answer either; re-ask
                pass

    url = ("%s/search?query=%s&format=json&pageSize=%d&resultType=core"
           % (EPMC, urllib.parse.quote(query), page_size))
    data = _fetch(url)
    if _is_transient(data):
        return None
    try:
        parsed = json.loads(data.decode("utf-8", "replace"))
    except ValueError:
        return None                      # unparseable: also not an answer

    results = parsed.get("resultList", {}).get("result", [])
    payload = {"result": results}
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, sort_keys=True)
    return payload


def find_record(doi="", pubmed_id="", refresh=False):
    """-> the Europe PMC record matching this identifier, or None.

    A search can return several records; only one that carries the identifier
    we asked about is evidence about this paper (requirements § 9). Anything
    else is a near-title match and is discarded.
    """
    doi = (doi or "").strip()
    pubmed_id = (pubmed_id or "").strip()
    if doi:
        query, field, wanted = 'DOI:"%s"' % doi, "doi", doi.lower()
    elif pubmed_id:
        query, field, wanted = 'EXT_ID:"%s"' % pubmed_id, "pmid", pubmed_id
    else:
        return None                      # FR-013: no identifier, no request

    payload = search_cached(query, refresh=refresh)
    if payload is None:
        return None
    for rec in payload.get("result", []):
        if str(rec.get(field, "")).strip().lower() == wanted:
            return rec
    return None
