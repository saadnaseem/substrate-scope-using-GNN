"""Constraint checks -- the tech-stack bars, enforced rather than asserted."""
import ast
import os

import pytest

from pmcurate import paths

SOURCE_DIRS = ["pmcurate", "scripts", "tests"]
ROOT_FILES = ["audit.py", "assign_pub_ids.py"]

ALLOWED_THIRD_PARTY = {"pandas", "openpyxl", "pytest"}
STDLIB_OK = {
    "ast", "collections", "csv", "datetime", "glob", "hashlib", "io", "json",
    "os", "re", "shutil", "subprocess", "sys", "time", "traceback",
    "unicodedata", "zipfile", "argparse", "pathlib",
    # stdlib, and not a fetcher: sources.py uses urllib.parse to quote a query
    # string. Reaching the network is barred separately, by FETCH_ALLOWLIST.
    "urllib",
}
NETWORK_MODULES = {"requests", "urllib", "urllib3", "http", "httpx",
                   "socket", "ftplib", "aiohttp", "telnetlib"}

#: spec 003 / ADR-015. Phase 1 forbade fetching anywhere. Phase 2 needs exactly
#: one egress point, so the bar is narrowed rather than dropped: this single
#: file may fetch, and every other file is still asserted clean. Adding a second
#: entry here is a constitution change, not a convenience.
FETCH_ALLOWLIST = {"sources.py"}


def pipeline_files():
    """pmcurate/ + scripts/ + root scripts -- the code that ships.

    Excludes tests/ for the content scans below, because a test that greps for
    a forbidden token would otherwise match its own source.
    """
    return [p for p in source_files()
            if os.sep + "tests" + os.sep not in p]


def source_files():
    out = []
    for d in SOURCE_DIRS:
        base = os.path.join(paths.ROOT, d)
        if not os.path.isdir(base):
            continue
        for name in sorted(os.listdir(base)):
            if name.endswith(".py"):
                out.append(os.path.join(base, name))
    for name in ROOT_FILES:
        p = os.path.join(paths.ROOT, name)
        if os.path.exists(p):
            out.append(p)
    return out


def top_level_imports(path):
    tree = ast.parse(open(path, encoding="utf-8").read(), filename=path)
    mods = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for a in node.names:
                mods.add(a.name.split(".")[0])
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            mods.add(node.module.split(".")[0])
    return mods


def test_source_files_found():
    files = source_files()
    assert len(files) >= 12, files


def test_NFR_003_no_network_imports_outside_the_allowlist():
    """Only pmcurate/sources.py may reach the network (spec 003 CON-002)."""
    for path in source_files():
        if os.path.basename(path) in FETCH_ALLOWLIST:
            continue
        bad = top_level_imports(path) & NETWORK_MODULES
        assert not bad, "%s imports %s" % (os.path.basename(path), bad)


def test_the_fetch_allowlist_is_one_file():
    """A guard on the guard: widening egress must be a deliberate edit here."""
    assert FETCH_ALLOWLIST == {"sources.py"}


@pytest.mark.parametrize("token", ["curl", "wget", "urlopen", "://"])
def test_NFR_003_no_shelling_out_to_a_fetcher(token):
    """No import is not enough -- fetching by shelling out to curl is the shape
    pm_mining uses, so it is excluded by token too, everywhere but the one
    allowlisted module."""
    for path in pipeline_files():
        if os.path.basename(path) in FETCH_ALLOWLIST:
            continue
        src = open(path, encoding="utf-8").read()
        assert token not in src, "%s mentions %r" % (os.path.basename(path), token)


def test_CON_005_only_the_routing_builder_reads_the_vendor_manifest():
    """The vendor's record id is translated to pub_id exactly once. If a second
    file learns to read the manifest, downstream joins start depending on an id
    this project does not own."""
    readers = []
    for path in pipeline_files():
        src = open(path, encoding="utf-8").read()
        if "paths.CORPUS_MANIFEST" in src:
            readers.append(os.path.basename(path))
    assert sorted(readers) == ["05_build_routing.py"], readers


def test_CON_001_dependency_allowlist():
    """No new dependency without an ADR (tech-stack.md §6)."""
    local = {"pmcurate", "audit", "conftest"}
    for path in source_files():
        for mod in top_level_imports(path):
            assert (mod in STDLIB_OK or mod in ALLOWED_THIRD_PARTY
                    or mod in local), "%s imports %r" % (os.path.basename(path), mod)


def test_CON_001_forbidden_dependencies_absent():
    for path in source_files():
        bad = top_level_imports(path) & {"xlsxwriter", "pdfplumber", "camelot",
                                         "tabula", "rdkit", "fitz", "bs4", "lxml"}
        assert not bad, "%s imports %s -- needs an ADR" % (os.path.basename(path), bad)


def test_CON_002_every_text_open_declares_an_encoding():
    """64 plate-map fields contain non-ASCII; a defaulted encoding is a silent
    mangling waiting to happen on another machine."""
    offenders = []
    for path in source_files():
        tree = ast.parse(open(path, encoding="utf-8").read(), filename=path)
        for node in ast.walk(tree):
            if not (isinstance(node, ast.Call)
                    and isinstance(node.func, ast.Name)
                    and node.func.id == "open"):
                continue
            kwargs = {k.arg for k in node.keywords}
            mode = ""
            if len(node.args) > 1 and isinstance(node.args[1], ast.Constant):
                mode = str(node.args[1].value)
            if "b" in mode:
                continue
            if "encoding" not in kwargs:
                offenders.append("%s:%d" % (os.path.basename(path), node.lineno))
    assert not offenders, offenders


def test_CON_002_csv_paths_use_utf8_sig():
    """Every generated CSV must be readable by Excel without mangling."""
    for attr in ("PLATE_SETUP", "OBSERVATIONS", "COVERAGE_QC", "PUBLICATIONS",
                 "MATRIX_STRAIN", "MATRIX_LONG_STRAIN", "MATRIX_SPECIES_LOSSY",
                 "CORPUS_ROUTING", "OA_REVIEW_QUEUE"):
        path = getattr(paths, attr)
        with open(path, "rb") as fh:
            assert fh.read(3) == b"\xef\xbb\xbf", "%s has no BOM" % attr


def test_inputs_are_never_mutated():
    """Rollback is `rm -rf out/`, which only works if inputs are read-only."""
    import hashlib
    for attr in ("PLATE_MAPS", "PM1_PM8_REF", "PILOT_OBS", "CORPUS_MANIFEST"):
        path = getattr(paths, attr)
        assert os.path.exists(path), attr
        digest = hashlib.sha256(open(path, "rb").read()).hexdigest()
        assert digest  # recorded; the real guarantee is that no writer targets these
        assert path.startswith(paths.GNN)
    # and no shipping file may name an input path as a write target
    writers = []
    for path in pipeline_files():
        src = open(path, encoding="utf-8").read()
        for attr in ("PLATE_MAPS", "PM1_PM8_REF", "PILOT_OBS", "CORPUS_MANIFEST",
                     "CORPUS_SLIM", "PUB_IDS"):
            for shape in ("write_csv(paths.%s" % attr,
                          "open(paths.%s, \"w\"" % attr):
                if shape in src:
                    writers.append((os.path.basename(path), attr))
    assert not writers, writers


@pytest.mark.parametrize("token", ["breakpoint", "set_trace", "TO" + "DO", "FIX" + "ME"])
def test_no_debug_leftovers(token):
    for path in pipeline_files():
        src = open(path, encoding="utf-8").read()
        assert token not in src, "%s contains %r" % (os.path.basename(path), token)
