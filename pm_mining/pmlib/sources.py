"""Fetching and caching source documents.

Everything is cached to disk on first fetch. Re-running the pipeline must
never re-hit an external API for content it already has -- both to be a
good citizen and because reproducibility depends on the corpus being
frozen while we tune extraction.
"""

import json
import os
import subprocess
import time
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE = os.path.join(ROOT, "cache")
EPMC = "https://www.ebi.ac.uk/europepmc/webservices/rest"

# Be polite: Europe PMC asks for a contact string in the UA for bulk use.
UA = "pm-mining/0.1 (LBNL; <EMAIL>)"
_LAST = [0.0]
MIN_INTERVAL = 0.34            # ~3 req/s


def _throttle():
    dt = time.time() - _LAST[0]
    if dt < MIN_INTERVAL:
        time.sleep(MIN_INTERVAL - dt)
    _LAST[0] = time.time()


def _curl(url, out_path=None, timeout=90):
    """Fetch via curl.

    urllib fails in this environment because the TLS chain is intercepted;
    curl uses the system trust store and works.
    """
    _throttle()
    cmd = ["curl", "-sL", "--max-time", str(timeout), "-A", UA]
    if out_path:
        cmd += ["-o", out_path, "-w", "%{http_code}"]
        r = subprocess.run(cmd + [url], capture_output=True, text=True)
        return r.stdout.strip()
    r = subprocess.run(cmd + [url], capture_output=True)
    return r.stdout


# A gateway error or an empty body is the server having a bad minute, not a
# statement that the article has no full text. Caching those as permanent
# misses silently shrinks the corpus and the loss is invisible on later runs.
TRANSIENT_MARKERS = (b"504 Gateway", b"502 Bad Gateway", b"503 Service",
                     b"500 Internal", b"Too Many Requests", b"<html")


def _is_transient(data):
    if not data:
        return True
    head = data[:400]
    return any(m in head for m in TRANSIENT_MARKERS)


def full_text_xml(pmcid, refresh=False):
    """JATS XML for a PMC article, or None if not open-access in EPMC."""
    pmcid = pmcid if str(pmcid).upper().startswith("PMC") else "PMC" + str(pmcid)
    path = os.path.join(CACHE, "xml", f"{pmcid}.xml")
    if os.path.exists(path) and not refresh:
        txt = open(path, encoding="utf-8", errors="replace").read()
        # An empty cached file is a recorded miss. Note the lstrip(): JATS
        # documents often begin with a newline before the DOCTYPE, and a
        # bare startswith("<") here would report a cached hit as a miss on
        # every re-run -- making results depend on whether the cache was
        # warm, which is exactly the kind of irreproducibility we cannot have.
        return txt if txt.lstrip().startswith("<") else None
    os.makedirs(os.path.dirname(path), exist_ok=True)
    data = _curl(f"{EPMC}/{pmcid}/fullTextXML")
    txt = data.decode("utf-8", "replace")
    if txt.lstrip().startswith("<") and "<article" in txt[:4000]:
        open(path, "w", encoding="utf-8").write(txt)
        return txt
    if _is_transient(data):
        # do NOT cache -- retry on the next run
        return None
    # a real "no open-access full text" answer; cache the miss
    open(path, "w", encoding="utf-8").write("")
    return None


def supplementary_zip(pmcid, refresh=False):
    """Path to the cached supplementary-files zip, or None if there is none."""
    pmcid = pmcid if str(pmcid).upper().startswith("PMC") else "PMC" + str(pmcid)
    path = os.path.join(CACHE, "supp", f"{pmcid}.zip")
    marker = path + ".none"
    if os.path.exists(marker) and not refresh:
        return None
    if os.path.exists(path) and not refresh:
        return path
    os.makedirs(os.path.dirname(path), exist_ok=True)
    _curl(f"{EPMC}/{pmcid}/supplementaryFiles", out_path=path)
    if not os.path.exists(path) or os.path.getsize(path) < 100:
        if os.path.exists(path):
            os.remove(path)
        open(marker, "w").close()
        return None
    with open(path, "rb") as fh:
        if fh.read(2) != b"PK":
            os.remove(path)
            open(marker, "w").close()
            return None
    return path


def supplementary_members(pmcid):
    """List (name, size) inside the supplementary zip."""
    z = supplementary_zip(pmcid)
    if not z:
        return []
    try:
        with zipfile.ZipFile(z) as zf:
            return [(i.filename, i.file_size) for i in zf.infolist() if not i.is_dir()]
    except zipfile.BadZipFile:
        return []


def extract_supplementary(pmcid, name, dest_dir):
    """Extract one member of the supplementary zip; returns the written path."""
    z = supplementary_zip(pmcid)
    if not z:
        return None
    os.makedirs(dest_dir, exist_ok=True)
    with zipfile.ZipFile(z) as zf:
        target = os.path.join(dest_dir, os.path.basename(name))
        with zf.open(name) as src, open(target, "wb") as out:
            out.write(src.read())
    return target


def search(query, page_size=100, cursor="*", result_type="core"):
    """Europe PMC search API."""
    import urllib.parse as up
    url = (f"{EPMC}/search?query={up.quote(query)}&format=json"
           f"&pageSize={page_size}&cursorMark={up.quote(cursor)}&resultType={result_type}")
    return json.loads(_curl(url).decode("utf-8", "replace"))
