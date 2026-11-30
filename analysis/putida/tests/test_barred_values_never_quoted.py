"""No value from a barred deliverable reaches a manuscript-bound document — or a figure legend.

Rubric §5 bars a deliverable scoring below 4 from the manuscript, and §3.3 forbids
re-presenting one behind a caveat. Three things were below the bar and still quoted when the
previous guard was green, because that guard looked only at AUROC and AUPRC strings:

* AutoGluon AUROCs on the main-text figure `fig_model_comparison`, while every report said the
  same numbers were withheld;
* a pairwise delta from a barred arm in `VERDICT.md`, three lines under a grid that printed
  "[not quoted]" for that very comparison;
* the whole activity-cliff table in `RESULTS.md`, caveat on top and numbers underneath.

So the guard scans every number a barred deliverable produces -- model metrics, pairwise deltas
and their intervals, and activity-cliff accuracies -- across the four reports *and* the figure
legends, which are manuscript-bound too. ``scan`` is a plain function so it can be shown to
fail: ``test_the_guard_fails_on_a_planted_value`` feeds it a document that quotes one.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from _barred import UNSCORED_MODELS  # noqa: E402
from _common import out_path  # noqa: E402

REPORTS = ("RESULTS.md", "VERDICT.md", "LIMITATIONS.md", "MANUSCRIPT_CHANGES.md")
LEGENDS = "figures/figure_legends.md"


def _fmt(v, nd=3) -> str:
    return f"{v:.{nd}f}"


def _pq_strings() -> set[str]:
    """Three-decimal renderings of every p and q in the comparison grid."""
    f = out_path("pairwise_tests.csv")
    if not f.is_file():
        return set()
    pw = pd.read_csv(f)
    cols = [c for c in pw.columns if c.startswith(("bootstrap_p", "nb_p")) and pw[c].dtype.kind == "f"]
    return {_fmt(v) for c in cols for v in pw[c] if pd.notna(v)}


def barred_values() -> dict[str, set[str]]:
    """``{why: {rendered strings}}`` a barred deliverable would put in a document.

    Rendered strings, not bare numbers. A three-decimal number collides constantly with values
    a report prints for entirely different reasons -- a first draft of this guard flagged
    ``0.400`` (a subgroup prevalence), ``-0.047`` (a subgroup CI bound) and ``0.543`` (another
    prevalence) as leaks. What a report actually prints for a metric is the point-and-interval
    form, and that cannot collide by accident, so the guard looks for those, plus the bare point
    estimate for model metrics where no scorable row prints the same number.
    """
    out: dict[str, set[str]] = {}

    def interval(row, stem, lo=None, hi=None) -> str | None:
        lo, hi = lo or f"{stem}_ci_low", hi or f"{stem}_ci_high"
        if any(c not in row or pd.isna(row[c]) for c in (stem, lo, hi)):
            return None
        return f"{row[stem]:.3f} [{row[lo]:.3f}, {row[hi]:.3f}]"

    met_f = out_path("metrics_all_models.csv")
    if met_f.is_file():
        met = pd.read_csv(met_f)
        barred, scorable = met[met.model.isin(UNSCORED_MODELS)], met[~met.model.isin(UNSCORED_MODELS)]
        allowed = {_fmt(v) for c in ("auroc", "auprc", "mcc") if c in met
                   for v in pd.concat([scorable[c], scorable.get(c + "_ci_low", pd.Series(dtype=float)),
                                       scorable.get(c + "_ci_high", pd.Series(dtype=float))])
                   if pd.notna(v)}
        vals = set()
        for _, r in barred.iterrows():
            for stem in ("auroc", "auprc", "mcc"):
                if (s_ := interval(r, stem)):
                    vals.add(s_)
                # Bare point estimates only for AUROC/AUPRC, which headline tables print bare,
                # and only when no scorable row and no p- or q-value prints the same string.
                # MCC 0.100 is also a Benjamini-Hochberg q in the verdict grid.
                if stem in ("auroc", "auprc") and pd.notna(r.get(stem)) \
                        and _fmt(r[stem]) not in allowed | _pq_strings():
                    vals.add(_fmt(r[stem]))
        out["AutoGluon ladder metrics"] = vals

    pw_f = out_path("pairwise_tests.csv")
    if pw_f.is_file():
        pw = pd.read_csv(pw_f)
        hit = pw.model_a.isin(UNSCORED_MODELS) | pw.model_b.isin(UNSCORED_MODELS)
        out["pairwise deltas involving a barred arm"] = {
            f"{r.delta_auroc:+.3f} [{r.delta_ci_low_bca:+.3f}, {r.delta_ci_high_bca:+.3f}]"
            for _, r in pw[hit].iterrows() if pd.notna(r.delta_auroc)} | {
            f"{r.delta_auroc:+.3f}" for _, r in pw[hit].iterrows()
            if pd.notna(r.delta_auroc) and abs(r.delta_auroc) > 0.05}

    cl_f = out_path("activity_cliff_performance.csv")
    if cl_f.is_file():
        cl = pd.read_csv(cl_f)
        out["activity-cliff accuracies"] = {
            s_ for _, r in cl.iterrows()
            if (s_ := interval(r, "pair_ranking_accuracy",
                               "pair_accuracy_ci_low", "pair_accuracy_ci_high"))}

    return {why: vals for why, vals in out.items() if vals}


def scan(text: str, where: str) -> list[str]:
    """Every barred value the document quotes, as readable complaints."""
    return [f"{where} quotes {v} ({why})"
            for why, vals in barred_values().items() for v in sorted(vals) if v in text]


@pytest.mark.parametrize("name", REPORTS)
def test_no_report_quotes_a_barred_value(name):
    f = ROOT / name
    if not f.is_file():
        pytest.skip(f"{name} not built")
    bad = scan(f.read_text(), name)
    assert not bad, "\n".join(bad[:12])


def test_no_figure_legend_quotes_a_barred_value():
    """A legend is manuscript-bound: a number withheld from the table cannot return in a caption."""
    f = ROOT / LEGENDS
    g = out_path("../figures/figure_legends.md") if not f.is_file() else f
    if not Path(g).is_file():
        pytest.skip("legends not built")
    bad = scan(Path(g).read_text(), "figure_legends")
    assert not bad, "\n".join(bad[:12])


def test_the_guard_fails_on_a_planted_value():
    """The guard must be able to say no, or the green suite above means nothing."""
    vals = {v for vals in barred_values().values() for v in vals}
    if not vals:
        pytest.skip("no barred deliverable in this build")
    planted = sorted(vals)[0]
    assert scan(f"the arm reaches {planted} on the combined table", "planted"), \
        "the guard did not notice a barred value planted in a document"


def test_the_guard_covers_more_than_one_artefact():
    """Regression on the previous guard, which looked only at model metrics."""
    why = {k for k, v in barred_values().items() if v}
    assert len(why) >= 2, f"the guard is watching only {why}"


# --- counts derived from barred rows are claims too ------------------------------------------

def _load_34():
    import importlib.util
    spec = importlib.util.spec_from_file_location("reports_34", ROOT / "scripts" / "34_write_reports.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_comparator_rows_drops_barred_arms_and_the_outer_selected_panel():
    """The denominator of a manuscript sentence must not contain a barred or selected row.

    Filtering literal values out of the reports left the counts built on them untouched: the
    Biolog-only prior sentence read "26 of 27" and was computed partly from the five AutoGluon
    rows and from the 16 fixed kNN panel rows that RESULTS itself calls "not a comparator".
    """
    mod = _load_34()
    met = pd.read_csv(out_path("metrics_all_models.csv"))
    rows = met[(met.variant == "biolog_only") & (met.split_type == mod.PRIMARY_SPLIT)
               & met.family.isin(mod.STRUCTURAL)]
    kept = mod.comparator_rows(rows)
    assert not kept.model.isin(UNSCORED_MODELS).any(), "a barred arm is still counted"
    panel = kept.model.str.startswith("knn_") & (kept.model != "knn_nested_best")
    assert not panel.any(), "an outer-selected kNN panel row is still counted"
    assert "knn_nested_best" in set(kept.model), "the nested kNN comparator must be kept"
    assert len(kept) < len(rows), "nothing was excluded, so the filter is not doing its job"


def test_perturbing_a_barred_row_cannot_move_the_count():
    """Feed the filter a doctored AutoGluon row; the comparator set must be unchanged.

    This is the negative half: the filter is only load-bearing if an impossible value on a
    barred row leaves the published count exactly where it was.
    """
    mod = _load_34()
    met = pd.read_csv(out_path("metrics_all_models.csv"))
    rows = met[(met.variant == "biolog_only") & (met.split_type == mod.PRIMARY_SPLIT)
               & met.family.isin(mod.STRUCTURAL)]
    before = mod.comparator_rows(rows)
    n_before = int((before.auroc_ci_low > 0.484).sum())

    doctored = rows.copy()
    ag = doctored.model.isin(UNSCORED_MODELS)
    assert ag.any(), "no barred row in this slice, so the test proves nothing"
    doctored.loc[ag, "auroc_ci_low"] = 0.99          # would clear any bar
    after = mod.comparator_rows(doctored)
    assert int((after.auroc_ci_low > 0.484).sum()) == n_before, \
        "a doctored barred row changed the published count"
    assert len(after) == len(before)
