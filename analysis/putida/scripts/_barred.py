"""The one place that knows which deliverables rubric §5 bars from the manuscript.

The rule was enforced in `34_write_reports.py` alone, so the figure scripts drew the barred
AutoGluon rows and printed their AUROCs while every report said those numbers were withheld —
`fig_model_comparison` even showed the highest structural AUROC on the combined table as an
AutoGluon row. A rule that lives in one consumer is not a rule; it is that consumer's habit.

Everything that can put a number in front of a reader imports from here: the report writer, both
figure scripts, and the test that checks no barred value survives into a manuscript-bound
document. Removing a name is a rubric decision, recorded in `RUBRIC_SCORES.md` and an ADR, not an
editing decision.
"""

from __future__ import annotations

#: Arms of the AutoGluon descriptor ladder. Rubric loop 1 scored the ladder **3** on
#: reproducibility on 2026-11-29 (ADR-040): `13_automl_ladder.fit_ag` never used the seed it was
#: passed, so the 200 cells cannot be reproduced from the seed they record. Remove these names
#: only once a seeded re-run has been scored at 4.
UNSCORED_MODELS = frozenset({"ag_rdkit2d", "ag_combined", "ag_morfeus3d", "ag_morfeus3d_neutral",
                             "ag_nested_best"})

#: Whole deliverables below the bar, beyond the model rows above. The activity-cliff analysis
#: scored 3 (every row rests on the same 14 stereo pairs; ADR-040/041), so its table and its
#: prose are withheld, not captioned.
BARRED_DELIVERABLES = frozenset({"activity_cliff"})

MARK = "below the rubric bar — not for the manuscript"

WITHHELD = ("[not quoted: the AutoGluon descriptor ladder scores 3 on reproducibility "
            "(RUBRIC_SCORES.md, \"The adversarial re-score\"; the AutoGluon fit ignored its "
            "seed), and rubric §5 bars a deliverable below 4 from the manuscript]")


def drop_barred(df, column: str = "model"):
    """Rows of ``df`` whose ``column`` is not a barred model."""
    return df[~df[column].isin(UNSCORED_MODELS)]


def barred_note(what: str, artefact: str) -> str:
    """One sentence for a figure legend or a report, naming what is missing and why."""
    return (f"**{what} are not drawn here**: they come from the AutoGluon descriptor ladder, "
            f"which scores 3 on reproducibility (`RUBRIC_SCORES.md`; its fits ignored their "
            f"seed), and rubric §5 bars a deliverable below 4 from the manuscript. Their values "
            f"remain in `{artefact}`.")
