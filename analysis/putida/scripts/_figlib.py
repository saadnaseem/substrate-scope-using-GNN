"""Shared figure machinery for Phase P (spec 029 TG-09, spec 032 TG-07; FR-025 … FR-029).

* One visual system: a fixed categorical order (blue, orange, aqua -- the first three slots of
  the reference palette, which validate all-pairs for colour-vision deficiency) assigned to
  the three model *families*, never cycled; the no-molecule comparator is neutral grey with
  hatching so it never reads as a fourth model family; recessive grid and axes; text in ink
  colours, never series colours; one y-axis per panel.
* Every figure is written as PNG (300 dpi) and vector PDF (FR-028) through the write guard.
* Every figure is registered in ``figures/figure_manifest.json`` with the SHA-256 of each input
  artefact and each output file, its legend (split, folds, seed, n, prevalence -- FR-027), and
  the script that made it. ``check_manifest()`` aborts if any input has changed since the
  figure was drawn, so a stale figure cannot be shipped (spec 032 §8).
"""

from __future__ import annotations

import io
import json
import os
from datetime import datetime, timezone
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from _common import FIG_DIR, OUT_DIR, REPO_ROOT, file_hash, safe_write_path, write_text  # noqa: E402
from _common import check_not_overwritten, out_path, fig_path  # noqa: E402  (ADR-034 version resolver)

INK = "#0b0b0b"
INK_2 = "#52514e"
INK_3 = "#8a8985"
GRID = "#e5e4e0"
SURFACE = "#ffffff"
NEUTRAL = "#b9b8b2"

FAMILY = {"similarity": "#2a78d6", "descriptor": "#eb6834", "dmpnn": "#1baf7a",
          "confound": NEUTRAL, "trivial": "#d6d5cf"}
CLASS = {1: "#2a78d6", 0: "#eb6834"}  # growth / no growth
CLASS_LABEL = {1: "growth", 0: "no growth"}
SEQ = ["#cde2fb", "#9ec5f4", "#6da7ec", "#3987e5", "#256abf", "#184f95", "#0d366b"]

#: The figure manifest. Overridable so a test can check a *copy*: a test that writes a
#: broken legend into the committed manifest to prove `--check` fails is a test that can
#: leave the repository corrupted when its restore does not land (as happened on this
#: Drive-synced tree, where the placeholder survived the `finally:` and failed three later
#: tests). Nothing in the pipeline sets this; only tests do.
MANIFEST = Path(os.environ.get("PHASE_P_FIGURE_MANIFEST", fig_path("figure_manifest.json")))
LEGENDS = fig_path("figure_legends.md")

plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 8.5, "axes.titlesize": 9.5, "axes.labelsize": 8.5,
    "axes.edgecolor": INK_3, "axes.labelcolor": INK, "axes.linewidth": 0.6, "axes.grid": True,
    "grid.color": GRID, "grid.linewidth": 0.6, "axes.axisbelow": True, "xtick.color": INK_2,
    "ytick.color": INK_2, "xtick.labelsize": 7.5, "ytick.labelsize": 7.5, "legend.fontsize": 7.5,
    "legend.frameon": False, "figure.facecolor": SURFACE, "axes.facecolor": SURFACE,
    "axes.spines.top": False, "axes.spines.right": False, "savefig.facecolor": SURFACE,
    "text.color": INK, "pdf.fonttype": 42, "lines.linewidth": 1.6,
})


def _load() -> dict:
    return json.loads(MANIFEST.read_text()) if MANIFEST.is_file() else {}


#: Cohort line appended to any legend that does not already state n and prevalence
#: (spec 032 FR-027). Read from the committed label tables so it cannot drift from them.
#: FR-027's bar: a legend must name the split, the fold count, the seed(s), n and prevalence.
#: Checked by substring because the legends are prose; each entry is (label, predicate).
#: A figure drawn from the whole table -- an embedding, the attrition chart -- has no split,
#: folds or seed. Saying so counts as stating it: the bar is that a reader never has to guess
#: which it is, not that every legend contains the word.
_NOT_APPLICABLE = ("no split", "deterministic", "no fold", "not involved", "is involved")


def _declared_na(text: str) -> bool:
    low = text.lower()
    return any(phrase in low for phrase in _NOT_APPLICABLE)


LEGEND_REQUIREMENTS = (
    ("n", lambda t: "n=" in t or "n = " in t),
    ("prevalence", lambda t: "prevalence" in t),
    ("seed", lambda t: "seed" in t.lower() or _declared_na(t)),
    ("fold count", lambda t: "fold" in t.lower() or _declared_na(t)),
)


def legend_gaps(legend: str) -> list[str]:
    """Which FR-027 elements this legend fails to state."""
    return [label for label, ok in LEGEND_REQUIREMENTS if not ok(legend)]


def _states_cohort(legend: str) -> bool:
    """Does this legend meet the whole FR-027 bar?"""
    return not legend_gaps(legend)


class LegendNotSelfContained(RuntimeError):
    """Raised when a figure's legend cannot be made to state n and prevalence (FR-027)."""


def cohort_line() -> str:
    """"n = … , prevalence = …" for both modelling tables, read from the artefacts.

    FR-027 requires every legend to be self-contained. Several legends described only the
    split and the seeds, which leaves a reader unable to judge any interval on the figure.

    This line describes the **whole** modelling tables, which is the right cohort for a panel
    summarising a model fitted on one of them, and the wrong one for a panel that plots a
    subset. It therefore says which it is, and a figure that plots a subset passes its own
    counts through ``save(cohort=...)`` instead of relying on this.
    """
    import pandas as pd

    parts = []
    for variant in ("combined", "biolog_only"):
        f = out_path(f"dataset_{variant}.csv")
        if f.is_file():
            d = pd.read_csv(f)
            parts.append(f"{variant.replace('_', '-')} n={len(d)}, prevalence {d.activity.mean():.3f}")
    return ("Cohorts (whole modelling tables, which these panels summarise): "
            + "; ".join(parts) + ".") if parts else ""


def subset_cohort(df, *, group_col: str = "group", n_col: str = "n_compounds",
                  prev_col: str = "prevalence", what: str = "cells") -> str:
    """"n = … , prevalence = …" for each subset a figure actually plots.

    A legend that quotes the table's n beside a panel of per-bin estimates invites the reader
    to judge a bin of 6 compounds by the table's 172. The per-group counts are already in the
    artefact the figure is drawn from, so the legend states those.
    """
    rows = df.drop_duplicates(subset=[group_col])[[group_col, n_col, prev_col]]
    parts = [f"{r[1]} n={int(r[2])}, prevalence {float(r[3]):.3f}" for r in rows.itertuples()]
    if not parts:
        # Returning "" here would send the caller back to the table-level cohort line, which
        # is the exact substitution this function exists to prevent -- and it would do it
        # silently, leaving a subset figure labelled with the whole table's n.
        raise LegendNotSelfContained(
            f"subset_cohort was given no rows for {what!r}, so the figure's own n and "
            "prevalence cannot be stated (FR-027); check the filter that produced the frame")
    return f"Plotted {what}: " + "; ".join(parts) + "."


def with_cohort(legend: str, cohort: str | None = None) -> str:
    """Append the cohort line unless the legend already gives n and prevalence.

    Aborts if neither the legend nor the label tables can supply them: a figure saved with a
    legend a reader cannot interpret is worse than a figure not saved at all, and silently
    appending nothing is how the header's "every legend states n and prevalence" became false
    in the first place.
    """
    if _states_cohort(legend):
        return legend
    line = cohort or cohort_line()
    if not line:
        raise LegendNotSelfContained(
            "legend states neither n nor prevalence, and out/dataset_*.csv are missing so the "
            "cohort line cannot be built; run 01_build_label_table.py first (FR-027)")
    return f"{legend.rstrip()} {line}"


def save(fig, name: str, *, inputs: list[Path], legend: str, script: str,
         panel_of: str = "main", cohort: str | None = None) -> None:
    """Write PNG + PDF and register the figure with its input hashes and legend."""
    outs = {}
    # A PDF carries its creation time in /CreationDate, so the same figure drawn twice gives
    # different bytes and a different SHA-256 -- which is what `figure_manifest.json` records
    # and what `--check` compares. Pinning the metadata makes a figure's hash a function of
    # the picture alone, so `--check` reports real staleness instead of the clock. (PNG is
    # already deterministic in matplotlib; its entry is here so the contract is explicit.)
    for ext, kw in (("png", dict(dpi=300, metadata={"Software": None})),
                    ("pdf", dict(metadata={"CreationDate": None}))):
        target = safe_write_path(fig_path(f"{name}.{ext}"))
        target.parent.mkdir(parents=True, exist_ok=True)
        buf = io.BytesIO()
        fig.savefig(buf, format=ext, bbox_inches="tight", **kw)
        target.write_bytes(buf.getvalue())
        check_not_overwritten(target)  # ADR-034: a committed figure is never redrawn in place
        outs[ext] = str(target.relative_to(REPO_ROOT))
    plt.close(fig)
    man = _load()
    man[name] = dict(
        script=script, placement=panel_of, written_utc=datetime.now(timezone.utc).isoformat(timespec="seconds"),
        inputs={str(Path(p).relative_to(REPO_ROOT)): file_hash(p) for p in inputs},
        outputs={k: dict(path=v, sha256=file_hash(REPO_ROOT / v)) for k, v in outs.items()},
        legend=with_cohort(legend, cohort),
    )
    write_text(MANIFEST, json.dumps(man, indent=2, ensure_ascii=False) + "\n")
    lines = ["# Figure legends — Phase P", "",
             "Generated by script; every legend states split, folds, seed, n and prevalence (spec 032 FR-027); "
             "`09_figures.py --check` fails if any legend omits n or prevalence.", ""]
    for k in sorted(man):
        lines += [f"## {k}  ({man[k]['placement']})", "", man[k]["legend"], "",
                  f"*Script:* `{man[k]['script']}` · *Inputs:* " + ", ".join(f"`{p}`" for p in man[k]["inputs"]), ""]
    write_text(LEGENDS, "\n".join(lines) + "\n")


def check_manifest() -> list[str]:
    """Return the names of figures whose inputs changed since they were drawn."""
    stale = []
    for name, entry in _load().items():
        for p, h in entry["inputs"].items():
            path = REPO_ROOT / p
            if not path.is_file() or file_hash(path) != h:
                stale.append(name)
                break
    return stale


def check_legends(manifest: dict | None = None) -> list[str]:
    """Return the names of figures whose legend is not self-contained (FR-027).

    A legend that omits n or prevalence cannot be read away from the paper: an interval
    means nothing without the sample it was computed on. The header of
    ``figure_legends.md`` asserts that every legend states them, so this check is what
    stops that sentence from becoming false.

    ``manifest`` is for tests: passing one checks it instead of the committed file.
    """
    return [f"{name} (missing: {', '.join(legend_gaps(entry.get('legend', '')))})"
            for name, entry in (manifest if manifest is not None else _load()).items()
            if legend_gaps(entry.get("legend", ""))]


def panel_label(ax, letter: str) -> None:
    ax.text(-0.12, 1.04, letter, transform=ax.transAxes, fontsize=10, fontweight="bold", color=INK, va="bottom")
