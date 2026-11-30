"""Negative tests for the write guard (ADR-021, spec 029 CK-38).

The user's requirement is that new analysis never overwrites prior work. A
convention would not be enough: until 2026-10-11 the project had no version
control, so an accidental overwrite of the raw data or the published figures was
unrecoverable. These tests verify the guard actually refuses, and that it refuses
*before* writing any bytes.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from _common import out_path  # noqa: E402  (ADR-034 version resolver)

from _common import (  # noqa: E402
    CANONICAL_LABELS,
    OUT_DIR,
    PHASE_P_ROOT,
    REPO_ROOT,
    WriteIsolationError,
    file_hash,
    safe_write_path,
    write_text,
)

#: Paths Phase P must never write to. Each is real prior work.
FORBIDDEN = [
    CANONICAL_LABELS,
    REPO_ROOT / "compound_features_morfeus.csv",
    REPO_ROOT / "pipeline" / "putida" / "tanimoto" / "compound.csv",
    REPO_ROOT / "GNN_manuscript " / "Figures" / "figures.pptx",
    REPO_ROOT / "analysis" / "sacc" / "out" / "metrics_all_models.csv",
    REPO_ROOT / "sdd" / "product" / "mission.md",
]


@pytest.mark.parametrize("path", FORBIDDEN, ids=lambda p: Path(p).name)
def test_guard_refuses_paths_outside_phase_p(path):
    with pytest.raises(WriteIsolationError):
        safe_write_path(path)


def test_guard_refuses_traversal_out_of_the_tree():
    """`..` must not be a way around the guard: the path is resolved first."""
    with pytest.raises(WriteIsolationError):
        safe_write_path(out_path("..") / ".." / ".." / "Data" / "escaped.csv")


def test_guard_refuses_absolute_paths_elsewhere_on_disk():
    with pytest.raises(WriteIsolationError):
        safe_write_path("/tmp/phase_p_should_not_write_here.csv")


def test_guard_refuses_the_repo_root_itself():
    with pytest.raises(WriteIsolationError):
        safe_write_path(REPO_ROOT / "README.md")


def test_no_bytes_are_written_when_the_guard_refuses(tmp_path):
    """The guard must fire before truncating the target.

    A guard that raised after opening the file for writing would still destroy
    it, which is the exact failure it exists to prevent.
    """
    victim = tmp_path / "prior_work.csv"
    victim.write_text("original,content\n1,2\n")
    before = file_hash(victim)

    with pytest.raises(WriteIsolationError):
        write_text(victim, "clobbered")

    assert victim.read_text() == "original,content\n1,2\n"
    assert file_hash(victim) == before


def test_guard_allows_writes_inside_phase_p(tmp_path_factory):
    target = out_path("_guard_selftest.txt")
    try:
        written = write_text(target, "ok\n")
        assert written.read_text() == "ok\n"
        assert PHASE_P_ROOT.resolve() in written.parents
    finally:
        target.unlink(missing_ok=True)


def test_raw_inputs_are_present_and_readable():
    """The read-only inputs the specs name must actually exist at those paths."""
    for path in (CANONICAL_LABELS, REPO_ROOT / "PM data" / "pm_plate_maps.csv"):
        assert Path(path).is_file(), f"missing input: {path}"
