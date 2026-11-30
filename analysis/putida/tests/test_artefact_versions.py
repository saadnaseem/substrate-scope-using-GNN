"""ADR-034: committed artefacts are superseded under new names, never overwritten.

The USER rejected ADR-032 (in-place regeneration of ``out/`` and ``figures/``), so ADR-021's
new-name rule holds there too. Two mechanisms carry it, and both are tested here:

* ``artefact_versions.json`` + ``_common.versioned``: a superseded file is written, and read,
  as ``<stem>.v<N>.<ext>`` while the committed original stays in the tree untouched;
* ``_common.check_not_overwritten``: every shared writer refuses a write that changes the bytes
  of a file committed at HEAD, puts the committed bytes back, and raises -- with a negative
  test proving it fires.
"""

from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import _common  # noqa: E402
from _common import (  # noqa: E402
    FIG_DIR, OUT_DIR, PHASE_P_ROOT, REPO_ROOT, ArtefactOverwriteError, artefact_versions,
    check_not_overwritten, fig_path, out_path, versioned, write_dataframe, write_text)


def _blob_sha(data: bytes) -> str:
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


def test_the_version_goes_before_the_first_suffix(monkeypatch):
    monkeypatch.setattr(_common, "_VERSIONS", {"out/x.csv": 2, "out/y.csv.gz": 3, "figures/f.png": 2})
    assert out_path("x.csv").name == "x.v2.csv"
    assert out_path("y.csv.gz").name == "y.v3.csv.gz"
    assert fig_path("f.png").name == "f.v2.png"
    assert out_path("unregistered.csv").name == "unregistered.csv"
    assert versioned(Path("/elsewhere/x.csv")) == Path("/elsewhere/x.csv")


def test_every_registered_path_supersedes_a_committed_file_and_its_new_version_exists():
    """The registry may only name files ADR-021 protects, and each must have its successor."""
    tracked_at_head = set(subprocess.run(
        ["git", "-C", str(REPO_ROOT), "ls-tree", "-r", "--name-only", "HEAD", "--",
         str(OUT_DIR.relative_to(REPO_ROOT)), str(FIG_DIR.relative_to(REPO_ROOT))],
        capture_output=True, text=True, check=True).stdout.splitlines())
    assert artefact_versions(), "the registry is empty"
    for rel, v in artefact_versions().items():
        assert int(v) >= 2, f"{rel}: version {v} names no successor"
        assert f"analysis/putida/{rel}" in tracked_at_head, f"{rel} is not a committed artefact"
        assert versioned(PHASE_P_ROOT / rel).is_file(), f"{rel}: its v{v} file is missing"


def test_a_registered_original_is_left_as_committed():
    """Superseding must leave the original's bytes exactly as HEAD has them (or deleted under
    its own ADR, as within_class_null.csv is under ADR-030)."""
    for rel in artefact_versions():
        p = PHASE_P_ROOT / rel
        if not p.is_file():
            continue
        head = subprocess.run(["git", "-C", str(REPO_ROOT), "rev-parse", f"HEAD:analysis/putida/{rel}"],
                              capture_output=True, text=True, check=True).stdout.strip()
        assert _blob_sha(p.read_bytes()) == head, f"{rel} was changed in place"


@pytest.fixture
def scratch(monkeypatch):
    """A directory inside out/ (the write guard refuses anything outside the Phase P tree),
    with a fake HEAD that 'commits' one file in it. Removed afterwards."""
    d = Path(tempfile.mkdtemp(dir=OUT_DIR, prefix="_tmp_versions_"))
    committed = b"a,b\n1,2\n"
    target = d / "committed.csv"
    target.write_bytes(committed)
    rel = target.resolve().relative_to(REPO_ROOT).as_posix()
    monkeypatch.setattr(_common, "_HEAD_BLOBS", {rel: _blob_sha(committed)})
    monkeypatch.setattr(_common, "_head_bytes", lambda blob: committed)
    try:
        yield target, committed
    finally:
        shutil.rmtree(d, ignore_errors=True)


def test_a_write_that_changes_a_committed_file_is_refused_and_rolled_back(scratch):
    """The negative test: the guard fires, and the committed bytes survive it."""
    import pandas as pd

    target, committed = scratch
    with pytest.raises(ArtefactOverwriteError, match="artefact_versions.json"):
        write_dataframe(pd.DataFrame({"a": [1], "b": [3]}), target)
    assert target.read_bytes() == committed, "the committed bytes were not restored"
    with pytest.raises(ArtefactOverwriteError):
        write_text(target, "something else\n")
    assert target.read_bytes() == committed


def test_a_byte_identical_rewrite_is_allowed(scratch):
    """A deterministic re-run from a clean checkout must not need a new version."""
    import pandas as pd

    target, committed = scratch
    write_dataframe(pd.DataFrame({"a": [1], "b": [2]}), target)
    assert target.read_bytes() == committed


def test_a_manifest_that_differs_only_in_run_fields_keeps_its_committed_bytes(monkeypatch, scratch):
    target, _ = scratch
    old = {"name": "x", "written_utc": "2026-01-01T00:00:00+00:00", "git_commit": "abc",
           "git_dirty": False, "outputs": {"o": {"sha256": "1"}}}
    committed = (json.dumps(old, indent=2) + "\n").encode()
    m = target.with_name("manifest_x.json")
    m.write_bytes(committed)
    rel = m.resolve().relative_to(REPO_ROOT).as_posix()
    monkeypatch.setattr(_common, "_HEAD_BLOBS", {rel: _blob_sha(committed)})
    monkeypatch.setattr(_common, "_head_bytes", lambda blob: committed)
    write_text(m, json.dumps({**old, "written_utc": "2026-11-22T00:00:00+00:00",
                              "git_commit": "def", "git_dirty": True,
                              "producer_sha256": "0" * 64}, indent=2) + "\n")
    assert m.read_bytes() == committed, "a reproduced manifest must be left as committed"
    with pytest.raises(ArtefactOverwriteError):
        write_text(m, json.dumps({**old, "outputs": {"o": {"sha256": "2"}}}, indent=2) + "\n")
    assert m.read_bytes() == committed


def test_an_untracked_file_is_not_guarded(scratch):
    target, _ = scratch
    fresh = target.with_name("fresh.csv")
    write_text(fresh, "x\n")
    write_text(fresh, "y\n")
    check_not_overwritten(fresh)
    assert fresh.read_text() == "y\n"


# --- No write may bypass the guard (ADR-034) -------------------------------------------------

#: Raw write calls. A function that makes one must also call ``check_not_overwritten`` -- or
#: be listed below with the reason its target can never be a committed artefact.
_RAW_METHODS = {"write_bytes", "write_text", "to_csv", "to_parquet", "savefig"}
#: Module-qualified raw writes: ``np.save*``, ``shutil.copy*``, ``json.dump``/``pickle.dump``.
_RAW_MODULE_CALLS = {"np": {"save", "savez", "savez_compressed"},
                     "numpy": {"save", "savez", "savez_compressed"},
                     "shutil": {"copy", "copy2", "copyfile", "copytree"},
                     "json": {"dump"}, "pickle": {"dump"}}

#: (script, function) -> why its writes cannot land on a file committed under out/ or figures/.
_BYPASS_ALLOWED = {
    ("10_descriptors.py", "_write_xyz"): "xTB scratch file in a system temp dir",
    ("10_descriptors.py", "xtb_optimise"): "xTB stdout/stderr in a system temp dir",
    ("21_dmpnn_harness.py", "*"): "per-cell chemprop caches under runs/dmpnn/ and PHASE_P_SCRATCH",
    ("24_dmpnn_controls.py", "*"): "chemprop inputs in PHASE_P_SCRATCH",
    ("25_dmpnn_interpret.py", "*"): "chemprop inputs in PHASE_P_SCRATCH",
}


def _raw_write_sites():
    import ast

    scripts = Path(__file__).resolve().parents[1] / "scripts"
    for path in sorted(scripts.glob("*.py")):
        if path.name == "_common.py":  # defines the guarded writers themselves
            continue
        tree = ast.parse(path.read_text())
        funcs = [n for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]

        def owner(node):
            best = None
            for f in funcs:
                if f.lineno <= node.lineno <= f.end_lineno and (best is None or f.lineno > best.lineno):
                    best = f
            return best

        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            fn = node.func
            raw = isinstance(fn, ast.Attribute) and (
                fn.attr in _RAW_METHODS
                or (isinstance(fn.value, ast.Name)
                    and fn.attr in _RAW_MODULE_CALLS.get(fn.value.id, ())))
            if isinstance(fn, ast.Name) and fn.id == "open" and len(node.args) > 1 \
                    and isinstance(node.args[1], ast.Constant) and set(str(node.args[1].value)) & set("wax"):
                raw = True
            if not raw:
                continue
            f = owner(node)
            body = ast.unparse(f) if f else ast.unparse(tree)
            yield path.name, (f.name if f else "<module>"), node.lineno, "check_not_overwritten(" in body


def test_every_raw_write_is_guarded_or_explained():
    """Negative space of the guard: ADR-034 covers the shared writers, and this covers the rest.

    A raw `write_bytes`, `to_csv`, `np.savez`, `open(..., "w")` and the like would put bytes on
    a committed artefact without `check_not_overwritten` ever seeing them. Every such call is
    either in a function that also runs the check, or listed in `_BYPASS_ALLOWED` with the
    reason its target cannot be under out/ or figures/.
    """
    bad = [f"{s}:{line} in {fn}()" for s, fn, line, guarded in _raw_write_sites()
           if not guarded and (s, fn) not in _BYPASS_ALLOWED and (s, "*") not in _BYPASS_ALLOWED]
    assert not bad, "raw writes that bypass the ADR-034 guard: " + ", ".join(bad)


def test_the_bypass_scan_finds_an_unguarded_write(tmp_path, monkeypatch):
    """The scan must be able to fail: an unguarded write in a scripts/ file is reported."""
    sites = list(_raw_write_sites())
    assert any(s == "_figlib.py" and fn == "save" and g for s, fn, _, g in sites), \
        "the scan does not see _figlib.save's guarded figure write"
    assert any(s == "10_descriptors.py" and fn == "_write_xyz" and not g for s, fn, _, g in sites), \
        "the scan does not see an unguarded write it should report"
