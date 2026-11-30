"""`run_all.sh` must be able to finish.

It runs under `set -euo pipefail`, and `13_automl_ladder.py` exits 1 when any cell fails. So
a single dropped-but-still-requested rung aborts the script before steps 14, 15, 2x and
30-34 — that is, before every number this phase reports. That happened: ADR-028 dropped
`ag_morfeus3d_minconf` after all 50 of its cells raised `KeyError`, but the rung stayed in
the command, so the documented one-command reproduction could not complete from a clean
checkout while every committed artefact still looked fine.
"""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RUN_ALL = ROOT / "run_all.sh"

#: Rungs an ADR has dropped. A dropped rung must not be requested by the pipeline.
DROPPED_RUNGS = {"ag_morfeus3d_minconf": "ADR-028"}


def _requested_rungs() -> set[str]:
    """Rung names passed to `--rungs` anywhere in run_all.sh, ignoring comments."""
    requested = set()
    for line in RUN_ALL.read_text().splitlines():
        code = line.split("#", 1)[0]
        m = re.search(r"--rungs\s+([^\n]*?)(?:--|$)", code)
        if m:
            requested.update(tok for tok in m.group(1).split() if not tok.startswith("-"))
    return requested


def test_run_all_requests_no_dropped_rung():
    bad = {r: why for r, why in DROPPED_RUNGS.items() if r in _requested_rungs()}
    assert not bad, (
        "run_all.sh requests rungs that were dropped, which aborts the whole pipeline under "
        f"set -e: {bad}")


def test_run_all_still_requests_the_reported_rungs():
    """The guard must not be satisfiable by removing the rungs the reports depend on."""
    requested = _requested_rungs()
    for rung in ("ag_rdkit2d", "ag_morfeus3d", "ag_combined", "ag_morfeus3d_neutral",
                 "lr_rdkit2d", "gbm_ecfp4"):
        assert rung in requested, f"run_all.sh no longer runs {rung}, which the reports quote"


def test_the_pipeline_runs_every_step_the_reports_need():
    """A step missing from run_all.sh is a report that cannot be regenerated."""
    text = RUN_ALL.read_text()
    for script in ("30_unify_metrics.py", "31_pairwise_tests.py", "32_stratified_analysis.py",
                   "33_figures.py", "34_write_reports.py", "36_pm_panel_scope.py",
                   "09_figures.py"):
        assert script in text, f"{script} is not invoked by run_all.sh"


def test_the_dropped_rung_is_explained_where_it_was_removed():
    """A silent deletion looks like an oversight; the reason must sit at the edit."""
    text = RUN_ALL.read_text()
    assert "ag_morfeus3d_minconf" in text, "the removal is unexplained in run_all.sh"
    assert "ADR-028" in text, "run_all.sh does not cite the ADR that dropped the rung"
