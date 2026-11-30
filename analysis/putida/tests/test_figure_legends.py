"""Spec 032 FR-027: a figure legend that does not state n and prevalence must fail the run.

`figure_legends.md` opens by asserting that every legend states split, folds, seed, n and
prevalence. That sentence was false for 13 of 19 legends before this guard existed. These
tests pin the guard, including the abort path in `09_figures.py --check`, so the header
cannot quietly become false again.
"""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS, FIGS = ROOT / "scripts", ROOT / "figures"
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from _common import fig_path  # noqa: E402  (ADR-034 version resolver)
MANIFEST = fig_path("figure_manifest.json")


@pytest.fixture(scope="module")
def F():
    sys.path.insert(0, str(SCRIPTS))
    spec = importlib.util.spec_from_file_location("figlib", SCRIPTS / "_figlib.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


GOOD = ("Random split, 5x5 CV, 5 outer folds, seeds 20261011-20261015. "
        "Cohorts: combined n=226, prevalence 0.496.")


@pytest.mark.parametrize("legend", [
    "Random split, 5x5 CV. Seeds 20261011-20261015, 5 folds.",  # no n, no prevalence
    "Random split, combined n=226, seeds 20261011, 5 folds.",   # n but no prevalence
    "Random split, prevalence 0.496, seeds 20261011, 5 folds.", # prevalence but no n
    "n=226, prevalence 0.496, 5 folds.",                        # no seed
    "n=226, prevalence 0.496, seed 20261011.",                  # no fold count
    "",                                                         # empty
])
def test_check_legends_reports_a_legend_that_omits_n_or_prevalence(F, legend):
    """A guard without a test asserting that it refuses is not a guard."""
    reported = F.check_legends({"fig_x": {"legend": legend}})
    assert len(reported) == 1 and reported[0].startswith("fig_x (missing:")


def test_check_legends_passes_a_self_contained_legend(F):
    assert F.check_legends({"fig_x": {"legend": GOOD}}) == []


def test_check_legends_names_only_the_offending_figure(F):
    bad = F.check_legends({"fig_ok": {"legend": GOOD}, "fig_bad": {"legend": "nothing here"}})
    assert len(bad) == 1 and bad[0].startswith("fig_bad (missing:")


def test_with_cohort_leaves_a_legend_that_already_states_both(F):
    assert F.with_cohort(GOOD) == GOOD


def test_with_cohort_appends_n_and_prevalence_to_a_thin_legend(F):
    """`with_cohort` supplies the cohort only; split, folds and seed stay the author's job."""
    out = F.with_cohort("Random split, 5x5 CV, 5 folds, seeds 20261011-20261015.")
    assert F.legend_gaps(out) == []
    assert "n=" in out and "prevalence" in out
    # A legend missing the author-supplied elements is still reported after the append.
    assert set(F.legend_gaps(F.with_cohort("Random split."))) == {"seed", "fold count"}


def test_with_cohort_aborts_when_the_cohort_cannot_be_built(F, monkeypatch):
    """Appending nothing is how the header's claim became false; it must raise instead."""
    monkeypatch.setattr(F, "cohort_line", lambda: "")
    with pytest.raises(F.LegendNotSelfContained, match="cannot be built"):
        F.with_cohort("Random split, 5x5 CV.")


def test_cohort_line_reports_both_modelling_tables(F):
    line = F.cohort_line()
    assert "combined n=" in line and "biolog-only n=" in line and "prevalence" in line


@pytest.mark.skipif(not (fig_path("figure_manifest.json")).is_file(), reason="figures not drawn")
def test_check_exits_nonzero_when_a_legend_is_thin(tmp_path):
    """`09_figures.py --check` must fail the run, not just print a list.

    The broken legend goes into a **copy** in tmp_path, never the committed manifest. An
    earlier version of this test wrote the placeholder into `figures/figure_manifest.json`
    and restored it in a `finally:`; on this Drive-synced tree the restore did not land, the
    corrupted manifest stayed, and three later tests failed on it. A test must not be able to
    damage the artefact it checks, whatever happens to its cleanup.
    """
    import json
    import os

    committed = fig_path("figure_manifest.json")
    before = committed.read_bytes()

    broken = json.loads(before)
    name = next(iter(broken))
    broken[name]["legend"] = "a legend with no cohort information"
    copy = tmp_path / "figure_manifest.json"
    copy.write_text(json.dumps(broken, indent=2, ensure_ascii=False) + "\n")

    env = {**os.environ, "PHASE_P_FIGURE_MANIFEST": str(copy)}
    r = subprocess.run([sys.executable, str(SCRIPTS / "09_figures.py"), "--check"],
                       capture_output=True, text=True, env=env)
    assert r.returncode == 1, r.stdout
    assert name in r.stdout

    # The committed manifest must be untouched regardless of what the subprocess did.
    assert committed.read_bytes() == before, "the check wrote to the committed manifest"


@pytest.mark.skipif(not (fig_path("figure_manifest.json")).is_file(), reason="figures not drawn")
def test_check_passes_on_the_committed_manifest():
    """The positive half: the real manifest must satisfy its own guard."""
    r = subprocess.run([sys.executable, str(SCRIPTS / "09_figures.py"), "--check"],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stdout


@pytest.mark.skipif(not (fig_path("figure_manifest.json")).is_file(), reason="figures not drawn")
def test_every_committed_legend_is_self_contained(F):
    assert F.check_legends() == []


def test_legend_gaps_names_each_missing_element(F):
    """The check must say *what* is missing, not just that something is."""
    gaps = F.legend_gaps("a legend with nothing in it")
    assert set(gaps) == {"n", "prevalence", "seed", "fold count"}
    assert F.legend_gaps(GOOD) == []


def test_a_figure_with_no_split_may_say_so_instead(F):
    """An embedding has no folds or seed; declaring that is stating it, not omitting it."""
    legend = ("PCA of the whole table, n=226, prevalence 0.496. No split, fold or seed is "
              "involved (PCA is deterministic).")
    assert F.legend_gaps(legend) == []


@pytest.mark.parametrize("element", ["seed", "fold"])
def test_committed_legends_state_seed_and_folds_or_declare_them_absent(element):
    """FR-027 covers split, folds and seed, not only n and prevalence."""
    import json

    manifest = fig_path("figure_manifest.json")
    if not manifest.is_file():
        pytest.skip("figures not drawn")
    bad = [name for name, e in json.loads(manifest.read_text()).items()
           if element not in e.get("legend", "").lower()
           and "no split" not in e.get("legend", "").lower()
           and "deterministic" not in e.get("legend", "").lower()
           and "not involved" not in e.get("legend", "").lower()
           and "is involved" not in e.get("legend", "").lower()]
    assert not bad, f"legends that neither state {element!r} nor declare it absent: {bad}"


# --- A figure that plots subsets must not borrow the table's n (rubric row 15) -----------

SUBSET_FIGURES = {
    "fig_similarity_stratified": "similarity bins",
    "fig_subgroup_deltas": "subgroups",
}


@pytest.mark.parametrize("name, what", sorted(SUBSET_FIGURES.items()))
def test_subset_figures_state_their_own_n_not_the_tables(name, what):
    """Per-bin panels need per-bin counts.

    The cohort line is appended from the label tables, so for most panels — which summarise a
    model fitted on a whole table — it is the right cohort. For a figure whose every point is
    a subset it is the wrong one: it invites a reader to judge a bin of 6 compounds against
    the table's 172. These two figures pass their own counts through ``save(cohort=...)``,
    and this test fails if either silently falls back to the table-level line.
    """
    man = json.loads(MANIFEST.read_text())
    if name not in man:
        pytest.skip(f"{name} not drawn")
    legend = man[name]["legend"]
    assert f"Plotted {what}:" in legend, f"{name} does not state its plotted subsets' n"
    assert "Cohorts (whole modelling tables" not in legend, (
        f"{name} fell back to the table-level cohort line")


def test_whole_table_figures_say_which_cohort_they_mean():
    """The appended line has to name its own scope, or it reads as the figure's subset."""
    man = json.loads(MANIFEST.read_text())
    appended = [k for k, v in man.items() if "Cohorts" in v["legend"]]
    assert appended, "no figure uses the appended cohort line"
    for k in appended:
        assert "Cohorts (whole modelling tables" in man[k]["legend"], (
            f"{k} appends a cohort line that does not say what cohort it describes")


# --- subset_cohort itself ---------------------------------------------------------------

def test_subset_cohort_states_each_group_from_the_frame(F):
    import pandas as pd

    df = pd.DataFrame({"group": ["[0,0.3)", "[0.3,0.5)", "[0,0.3)"],
                       "n_compounds": [6, 64, 6], "prevalence": [0.7, 0.299, 0.7]})
    line = F.subset_cohort(df, what="similarity bins")
    assert line == ("Plotted similarity bins: [0,0.3) n=6, prevalence 0.700; "
                    "[0.3,0.5) n=64, prevalence 0.299.")


def test_subset_cohort_raises_rather_than_falling_back_to_the_table(F):
    """An empty frame used to return "", which silently restored the table-level line.

    That is the substitution the subset figures exist to avoid: a bin of 6 compounds labelled
    with the table's 172. Failing loudly is the only safe behaviour, because the caller has
    already decided this figure plots subsets.
    """
    import pandas as pd

    empty = pd.DataFrame({"group": [], "n_compounds": [], "prevalence": []})
    with pytest.raises(F.LegendNotSelfContained, match="no rows"):
        F.subset_cohort(empty, what="similarity bins")
