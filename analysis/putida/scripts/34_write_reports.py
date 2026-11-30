#!/usr/bin/env python
"""Write the Phase P verdict memo, results, limitations and manuscript change list.

Serves: sdd/specs/032-putida-model-comparison TG-08 (FR-019 … FR-024, FR-034) and TG-09
(FR-031, FR-032).

**Provenance of the numbers.** Every Phase P number is read from a committed artefact in
``out/`` and formatted here. The one class of literal text that remains is the manuscript's
own wording, quoted verbatim in the "current text" column of ``MANUSCRIPT_CHANGES.md`` so it
can be corrected, and the pre-registered search ranges quoted from ``plan.md`` in row 10.
Those are quotations of fixed documents, not measurements. Each sentence that draws a
conclusion from a number is built from that number, so a changed artefact changes the
sentence rather than silently contradicting it (``describe_*`` helpers below).

Two classes of number are *not* Phase P artefacts and are therefore quoted with their source
named inline, because no file in ``out/`` can produce them:

* results of earlier specs on other organisms (spec 027: *S. cerevisiae*, *E. coli*), and
* the manuscript's own published claims, quoted in order to be corrected.

``CROSS_SPEC`` collects the first class in one place so it is reviewable; ``verify_fixed()``
re-checks, on every run, the few quoted values that *do* have a Phase P artefact behind them
and aborts on a mismatch.

The verdict word is the one ``31_pairwise_tests.py`` computed by the pre-registered rule --
this script reports it, it does not choose it.

Writes: analysis/putida/VERDICT.md, RESULTS.md, LIMITATIONS.md, MANUSCRIPT_CHANGES.md,
out/manifest_34_write_reports.json
"""

from __future__ import annotations

import json
import math
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import (  # noqa: E402
    OUT_DIR, PHASE_P_ROOT, PRIMARY_SPLIT, SPLIT_TYPES as SPLIT_TYPES_ALL, write_manifest,
    write_text,
)
from _common import artefact_versions, out_path, versioned  # noqa: E402  (ADR-034 version resolver)

NICE = {"dmpnn_rdkit": "D-MPNN + RDKit 2D", "dmpnn_graph": "D-MPNN graph only", "knn_nested_best": "kNN similarity (nested)",
        "lr_rdkit2d": "L2 logistic, RDKit 2D", "gbm_ecfp4": "LightGBM, ECFP4", "ag_rdkit2d": "AutoGluon, RDKit 2D", "ag_nested_best": "AutoGluon, nested rung",
        "ag_morfeus3d": "AutoGluon, Morfeus 3D", "ag_combined": "AutoGluon, 2D + 3D",
        "ag_morfeus3d_neutral": "AutoGluon, 3D neutral species", "ag_morfeus3d_minconf": "AutoGluon, 3D lowest conformer",
        "source_prior_3level": "evidence-source prior (no molecule)", "source_prior_anybiolog": "evidence-source prior, 2-level",
        "majority_class": "majority class", "one_nn_label_copy": "1-NN label copy"}


#: Results of earlier specs, on organisms this spec does not model. No artefact in ``out/``
#: produces them, so they are quoted with their source named at the point of use. Anything
#: that *does* have a Phase P artefact belongs in ``verify_fixed()`` instead.
CROSS_SPEC = {
    "scerevisiae_plate_prior_auroc": 0.767,
    "scerevisiae_plate_prior_ci": (0.703, 0.823),
    "scerevisiae_published_auroc": 0.753,
    "ecoli_name_prior_auroc": 0.537,
    "putida_prior_firstoccurrence": 0.70,
    "putida_prior_rowwise": 0.86,
    "source": "spec 027 (ADR-012) and ADR-023",
}


#: Every rung `plan.md` §1 pre-registers: the primary pair, the AutoML ladder ("D-MPNN vs
#: AutoML") and the feature-matched logistic/LightGBM rungs. Defined once, because a narrower
#: local list silently decides which rows a reader is shown -- an earlier draft of this script
#: filtered the stereo table to four models and so hid the three rungs that beat chance there.
PRE_REGISTERED = ("dmpnn_rdkit", "dmpnn_graph", "knn_nested_best", "lr_rdkit2d", "gbm_ecfp4",
                  "ag_rdkit2d", "ag_morfeus3d", "ag_combined", "ag_morfeus3d_neutral",
                  "ag_nested_best")
#: Comparators that see no molecule; shown beside the models, never mixed in with them.
NO_MOLECULE = ("source_prior_3level", "majority_class")


def current_names(text: str) -> str:
    """Point every ``out/<file>`` and ``figures/<file>`` a report names at its current version.

    Under ADR-034 a superseded artefact keeps its committed name and the new result is written
    as ``<stem>.v<N>.<ext>``. Prose that named the plain file would send a reader to the old
    numbers, so each report is passed through this before it is written.
    """
    for rel in sorted(artefact_versions(), key=len, reverse=True):
        cur = versioned(PHASE_P_ROOT / rel).relative_to(PHASE_P_ROOT).as_posix()
        text = re.sub(rf"(?<![\w.-]){re.escape(rel)}(?!\w|\.\w)", cur, text)
    return text


def j(name):
    return json.loads((out_path(name)).read_text())


def pct(x, d=0):
    return f"{100 * x:.{d}f}%"


def pfmt(p, b: int = 2000) -> str:
    """Format a p-value without claiming more resolution than the bootstrap has.

    A paired bootstrap with B = 2,000 cannot distinguish 0 from 1/(B+1); printing "0.000"
    asserts a precision the procedure does not have.
    """
    if p is None or (isinstance(p, float) and p != p):
        return "n/a"
    floor = 1.0 / (b + 1)
    return f"< {floor:.4f}" if p < floor else (f"{p:.4f}" if p < 0.001 else f"{p:.3f}")


def describe(value, cases, default):
    """Pick the clause that matches ``value``.

    ``cases`` is a sequence of ``(predicate, clause)``. Conclusions in these documents are
    built this way rather than written as fixed text, so that a regenerated run cannot print
    a verdict the regenerated numbers no longer support.
    """
    for ok, clause in cases:
        if ok(value):
            return clause
    return default


def withheld_rows_note(held) -> str:
    """Name the rows kept out of a manuscript-bound table, and where their numbers live.

    Withholding has to be visible or it is just deletion: the reader is told how many rows are
    missing, which arms they are, why, and which artefact still carries every value with its
    interval. The numbers themselves stay out -- that is the point of rubric §5.
    """
    names = ", ".join(sorted({NICE.get(m, m) for m in held.model}))
    return (f"> **{len(held)} AutoGluon row(s) withheld from this table** ({names}). The ladder "
            f"scores 3 on reproducibility (`RUBRIC_SCORES.md`, \"The adversarial re-score\"): "
            f"`13_automl_ladder.fit_ag` never used the seed it was passed, so these fits cannot "
            f"be reproduced from the recorded seed. Rubric §5 bars a deliverable below 4 from the "
            f"manuscript and §3.3 forbids re-presenting one with a caveat, so the values are not "
            f"quoted here. They remain in `out/metrics_all_models.v2.csv` with their intervals, "
            f"and return once the seeded re-run of the 200 cells (ADR-040) has been re-scored.")


#: Families that count as a structural model when a sentence counts them. Module level
#: so the guard test can use the same definition the reports use.
STRUCTURAL = ("dmpnn", "descriptor", "similarity")


def comparator_rows(df):
    """Structural rows a manuscript sentence may count: no barred arm, no outer-selected panel row.

    A count is a claim. Filtering only the literal values out of the reports leaves the counts
    built on them untouched, which is how "every structural model's CI lies above the prior ...
    26 of 27" came to be computed partly from the barred AutoGluon rows and from the 16
    fixed-configuration kNN panel rows that RESULTS itself calls "not a comparator". The nested
    kNN (`knn_nested_best`) is the comparator and is kept; the panel it selects from is not.
    """
    panel = df.model.str.startswith("knn_") & (df.model != "knn_nested_best")
    return df[~df.model.isin(UNSCORED_MODELS) & ~panel]


def unscored_arm_clause(met, model: str, unscored, split: str) -> str:
    """The parenthetical that names an unscored arm's own value, or "" when there is none.

    Rubric §5 bars a deliverable below 4 from being *counted*, which is why the sentence
    around this clause says "best **scored** pre-registered arm" -- the AutoGluon ladder scores
    3 on reproducibility (ADR-040), so it is not a comparator here. But leaving the higher
    unscored value out entirely would read as if AutoML had been compared and lost, so the
    value is disclosed and labelled rather than hidden (criterion D, unfavourable results).

    Two rules from criterion C apply to disclosing it, and both are enforced here rather than
    in prose: the number carries its 95% CI, and the combined-table value is never printed
    without the Biolog-only one beside it -- the combined table is confounded (ADR-023), so a
    lone combined figure invites exactly the reading that table cannot support. If either row
    is missing, or the arm is not in fact unscored, the clause is empty: the caller then says
    nothing about it rather than saying half of it.
    """
    if model not in set(unscored):
        return ""
    rows = {v: met[(met.variant == v) & (met.split_type == split) & (met.model == model)]
            for v in ("combined", "biolog_only")}
    if any(len(r) == 0 for r in rows.values()):
        return ""
    return ("; the nested AutoGluon arm is not counted and its value is not quoted — it scores 3 "
            "on reproducibility (ADR-040), and rubric §5 keeps a sub-4 deliverable's numbers out "
            "of manuscript-bound text")


def ci(r, m="auroc"):
    return f"{r[m]:.3f} [{r[m + '_ci_low']:.3f}, {r[m + '_ci_high']:.3f}]"


def table(df, cols, names):
    lines = ["| " + " | ".join(names) + " |", "|" + "---|" * len(names)]
    for _, r in df.iterrows():
        lines.append("| " + " | ".join(str(r[c]) for c in cols) + " |")
    return "\n".join(lines)


def homo_corr_neutral_vs_ph7() -> float | None:
    """Pearson r of xTB HOMO between the neutral and pH-7 species, over charged compounds.

    Quantifies limitation 10: for compounds that carry a charge at pH 7 the two protonation
    references do not agree, so "which species was computed" is a real modelling choice and
    not a detail. Returns ``None`` when the ablation has not been run.
    """
    a_path, b_path = out_path("descriptors_morfeus_v2.csv"), out_path("descriptors_neutral_ablation.csv")
    if not (a_path.is_file() and b_path.is_file()):
        return None
    a = pd.read_csv(a_path, usecols=["inchikey", "net_charge", "xtb_homo_ev"])
    b = pd.read_csv(b_path, usecols=["inchikey", "xtb_homo_ev"])
    m = a.merge(b, on="inchikey", suffixes=("_ph7", "_neutral"))
    charged = m[m.net_charge != 0]
    if len(charged) < 3:
        return None
    return float(charged.xtb_homo_ev_ph7.corr(charged.xtb_homo_ev_neutral))


def verify_fixed(forensics: dict) -> None:
    """Abort if a value quoted verbatim in the prose disagrees with its artefact.

    The manuscript's own claims are quoted in order to be corrected, so they are written
    out literally. Where an artefact can check one, it does -- otherwise a regenerated
    forensics file could silently contradict the text that quotes it.
    """
    claim = forensics["published_claim"]
    checks = [("published AUROC", claim["auroc"], 0.86), ("published AUPRC", claim["auprc"], 0.87)]
    bad = [f"{n}: artefact {a}, prose {q}" for n, a, q in checks if abs(float(a) - q) > 0.01]
    if bad:
        raise ValueError("quoted published claims no longer match out/published_run_forensics.json: "
                         + "; ".join(bad))


def excluded_knn_note(met, variant: str) -> str:
    """Say which rows the headline table leaves out, and why.

    The per-fingerprint kNN panel contains the single highest structural AUROC in the primary
    cell. Omitting it without a word would read as hiding a stronger comparator; including it
    as a headline row would publish a maximum chosen on the outer test folds. So it is named
    here, with its value, and with the reason it is not a comparator.
    """
    import pandas as pd

    panel = met[(met.variant == variant) & (met.split_type == PRIMARY_SPLIT)
                & met.model.str.startswith("knn_") & (met.model != "knn_nested_best")]
    if panel.empty:
        return ""
    best = panel.sort_values("auroc", ascending=False).iloc[0]
    nested = met[(met.variant == variant) & (met.split_type == PRIMARY_SPLIT)
                 & (met.model == "knn_nested_best")]
    nested_auroc = f"{float(nested.auroc.iloc[0]):.4f}" if len(nested) else "n/a"
    return (f"> **Not in this table: {len(panel)} fixed-configuration kNN rows** (one per fingerprint x "
            f"chirality setting), the best of which, `{best.model}`, reaches "
            f"{best.auroc:.4f} [{best.auroc_ci_low:.3f}, {best.auroc_ci_high:.3f}] — the highest "
            f"structural AUROC in this cell. It is **not** a comparator: it is the maximum of a "
            f"panel scored on the outer test folds, so quoting it would be selection on test. The "
            f"comparator is `knn_nested_best` ({nested_auroc}), whose fingerprint, chirality and k "
            f"are chosen on inner folds only. Every panel row is in `out/metrics_all_models.csv` and "
            f"in `fig_similarity_floor`; their `tuning_budget` column describes the panel the nested "
            f"model selects from, not the single fixed configuration each row runs.")


def absent_arms_note(met) -> str:
    """Say which arms are missing from the secondary splits, and why.

    A table with rows silently absent reads as a result ("the D-MPNN did badly") rather than
    as a scope decision. Both absences are recorded decisions, so they are named here.
    """
    present = met.groupby("model").split_type.unique().to_dict()
    missing = {m: sorted(set(SPLIT_TYPES_ALL) - set(v)) for m, v in present.items()}
    ag = [m for m in missing if m.startswith("ag_") and missing[m]]
    dm = [m for m in missing if m.startswith("dmpnn") and missing[m]]
    parts = []
    if ag:
        parts.append(f"the {len(ag)} AutoGluon arms ran on the primary split only (ADR-025: the "
                     f"full portfolio on every split was infeasible on this hardware)")
    if dm:
        parts.append("; ".join(f"`{m}` was not run on {', '.join(missing[m])}" for m in sorted(dm))
                     + " (ADR-024)")
    note = ("> **Absent rows are scope decisions, not failures:** " + "; ".join(parts) + "."
            ) if parts else ""
    # One absence is a failure, and saying "not failures" without this would be false.
    return note + (
        "\n>\n> **One rung is absent because it failed, not because it was descoped:** "
        "`ag_morfeus3d_minconf` (Boltzmann ensemble vs lowest conformer) was attempted and "
        "every one of its cells raised `KeyError` on the single-conformer table's missing "
        "ensemble-SD columns (`runs/logs/13_ag_ablations.log`). It produced no metrics, is "
        "dropped rather than repaired (ADR-028), and is listed in `VERDICT.md`'s comparison "
        "grid with that cause.")



def stereo_note(cl, prior_combined: str, n_pairs: int, n_panel: int) -> str:
    """Summarise the stereo table from the table itself.

    Every clause here is counted from the rows being displayed. An earlier draft wrote this
    paragraph as fixed prose and it drifted from the table directly above it within one
    regeneration -- claiming "every Morfeus-3D row" clears 0.5 when one does not, and that no
    fingerprint rung does when the nested kNN marginally does.
    """
    import pandas as pd

    pre = cl[cl.role.str.startswith("pre-registered")]
    above = pre[pre.pair_accuracy_ci_low > 0.5]
    m3d = pre[pre.model.str.startswith("ag_morfeus3d") | (pre.model == "ag_combined")]
    m3d_above = m3d[m3d.pair_accuracy_ci_low > 0.5]
    other = pre[~pre.index.isin(m3d.index)]
    other_above = other[other.pair_accuracy_ci_low > 0.5]

    parts = [f"> **{len(m3d_above)} of the {len(m3d)} Morfeus-3D rows** clear 0.5 with an interval "
             f"excluding it"]
    missed = m3d[~m3d.index.isin(m3d_above.index)]
    if len(missed):
        parts.append(" (the exception is "
                     + "; ".join(f"{r.model_name} on {r.variant}, {r.pair_ranking_accuracy:.3f} "
                                 f"[{r.pair_accuracy_ci_low:.3f}, {r.pair_accuracy_ci_high:.3f}], "
                                 f"whose interval contains 0.5" for r in missed.itertuples()) + ")")
    if len(other_above):
        parts.append(". Among the remaining pre-registered rungs, "
                     + "; ".join(f"{r.model_name} on {r.variant} also clears it"
                                 + (f", but marginally (point estimate below {MATERIAL_ABOVE_CHANCE:.2f}) "
                                    if r.pair_ranking_accuracy < MATERIAL_ABOVE_CHANCE else " ")
                                 + f"({r.pair_ranking_accuracy:.3f} "
                                 f"[{r.pair_accuracy_ci_low:.3f}, {r.pair_accuracy_ci_high:.3f}])"
                                 for r in other_above.itertuples())
                     + f"; the other {len(other) - len(other_above)} do not.")
    else:
        parts.append(f". None of the other {len(other)} pre-registered rows clears it.")

    # The decisive check: scalar 3D descriptors computed on an isolated molecule are identical
    # for enantiomers up to conformer sampling, so a real configuration effect should appear on
    # the diastereomer pairs and NOT on the enantiomer pairs. Report whether it does.
    if {"pair_accuracy_enantiomer", "pair_accuracy_diastereomer"} <= set(cl.columns) and len(m3d_above):
        en = m3d_above.pair_accuracy_enantiomer.dropna()
        di = m3d_above.pair_accuracy_diastereomer.dropna()
        n_en = int(m3d_above.n_pairs_enantiomer.iloc[0])
        n_di = int(m3d_above.n_pairs_diastereomer.iloc[0])
        n_un = int(m3d_above.n_pairs_unspecified.iloc[0]) if "n_pairs_unspecified" in m3d_above else 0
        un_txt = (f", and {n_un} is neither — a racemate (`D,L-Malic Acid`) paired with one "
                  f"enantiomer, where the conformer embedder has to invent a configuration, so "
                  f"the pair cannot test configuration at all" if n_un else "")
        vanishes = float(en.max()) <= 0.55 < float(di.min())
        verdict_clause = (
            "**This does look like configuration sensitivity.** The effect is present on the "
            "diastereomer pairs and absent on the enantiomer pairs, which is where scalar 3D "
            "descriptors cannot separate by construction"
            if vanishes else
            "**This is not evidence that the 3D descriptors encode configuration.**")
        parts.append(
            f"\n>\n> {verdict_clause} Of the "
            f"{n_pairs} pairs, {n_en} are true enantiomers, {n_di} are diastereomers{un_txt} "
            f"(`out/activity_cliffs_classified.csv`). Scalar descriptors computed on an isolated "
            f"molecule -- SASA, dispersion, buried volume, xTB energies -- are identical for "
            f"enantiomers up to conformer-sampling noise, so a genuine configuration effect "
            f"should show on the diastereomer pairs and vanish on the enantiomer pairs. "
            + ("It does. " if vanishes else "It does not: ")
            + f"across the above-chance Morfeus-3D rows, enantiomer-pair accuracy is "
            f"{en.min():.2f}-{en.max():.2f} against diastereomer-pair accuracy "
            f"{di.min():.2f}-{di.max():.2f}. Ranking enantiomers at that rate on {n_en} pairs is "
            f"consistent with conformer-sampling noise, not chemistry, and it means the whole "
            f"above-chance signal should be treated as unexplained rather than as a descriptor "
            f"advantage.")

    parts.append(f"\n>\n> On the combined table the **no-molecule prior** itself scores "
                 f"{prior_combined} on these same {n_pairs} pairs, so only the Biolog-only rows "
                 f"bear on stereochemistry at all. The final row is the maximum over the "
                 f"{n_panel} fixed kNN panel configurations, selected on the outer folds, and is "
                 f"an upper envelope rather than an estimate.")
    return "".join(parts)



def tuning_asymmetry_note(met, variant: str) -> str:
    """State which arm got the least tuning, instead of leaving it in a table column.

    The budgets are matched on *features* but not on search: the D-MPNN scores 20 TPE trials
    on a single grouped 80/20 inner split, while the kNN selects 64 candidates under 5-fold
    inner CV. A reader comparing the two headline numbers should not have to reconstruct that
    from a column (tech-stack §7.6, ADR-024).
    """
    sel = met[(met.variant == variant) & (met.split_type == PRIMARY_SPLIT)].set_index("model")
    if "dmpnn_rdkit" not in sel.index:
        return ""
    bits = [f"`{m}`: {sel.loc[m, 'tuning_budget']}" for m in ("dmpnn_rdkit", "knn_nested_best")
            if m in sel.index]
    return ("> **The tuning budgets are not matched across arms, and the D-MPNN's is the most "
            "constrained.** " + "; ".join(bits) + ". The D-MPNN's selection is therefore the "
            "noisiest of the arms compared here, and limitation 8 records that most of its "
            "outer folds chose a configuration at the edge of the pre-registered search space. "
            "Feature budgets *are* matched for the RDKit-2D arms (ADR-024).")



def scrambled_control_line() -> str:
    """The structure-independent control, beside the label-permutation null.

    A label null asks whether the labels carry signal; a scrambled-structure control asks
    whether the *molecule* does. Reporting only the first leaves the second to a figure
    legend, where a reader checking the negative controls will not find it.
    """
    import pandas as pd

    f = out_path("scrambled_control.csv")
    if not f.is_file():
        return ""
    d = pd.read_csv(f)
    cols = {c.lower(): c for c in d.columns}
    auc = cols.get("auroc")
    lo, hi = cols.get("auroc_ci_low"), cols.get("auroc_ci_high")
    if not auc:
        return ""
    bits = []
    for r in d.itertuples():
        val = getattr(r, auc)
        ci_txt = (f" [{getattr(r, lo):.3f}, {getattr(r, hi):.3f}]"
                  if lo and hi and pd.notna(getattr(r, lo)) else "")
        label = getattr(r, "variant", getattr(r, "model", ""))
        bits.append(f"{label} {val:.3f}{ci_txt}")
    return ("- Random-fingerprint (scrambled-structure) control — structure-independent count "
            "vectors through the same nested pipeline, so it asks whether the *molecule* "
            "carries signal rather than whether the labels do: " + "; ".join(bits)
            + ". Every interval contains 0.5 (`out/scrambled_control.csv`).")



def has_selection_note(value) -> bool:
    """Does this row carry a real `selection_note`?

    A missing note is NaN in a pandas column, and ``str(NaN or "")`` evaluates to the string
    ``"nan"`` -- truthy. Testing truthiness therefore marked every comparison as involving
    the outer-fold-selected descriptor rung, which put a selection caveat on rows that have
    no descriptor rung in them and suppressed the "CI excludes 0" label on genuine results.
    """
    import pandas as pd

    return bool(value is not None and pd.notna(value) and str(value).strip())


def comparison_grid_table(pw, nice, primary_split: str, failed_rows=()) -> str:
    """Every comparison that was run, built from `pairwise_tests.csv`.

    Hand-listing these rows dropped two of them: "AutoML vs Tanimoto" and the prior
    comparisons for every model except the D-MPNN. Those are the rows that cut *against* the
    manuscript's thesis -- the descriptor rung separates from the similarity floor where the
    D-MPNN does not -- so omitting them is the exact failure criterion D exists to prevent.
    The table is therefore generated from the artefact, and the count in the closing sentence
    is counted, not written. ``failed_rows`` carries comparisons that were attempted and
    produced no rows at all: a rung that crashed leaves no trace in `pairwise_tests.csv`, so
    generating purely from the artefact would silently drop it -- the opposite failure.
    """
    import pandas as pd

    def label(a, b):
        mark = f" ({UNSCORED_MARK})" if {a, b} & UNSCORED_MODELS else ""
        return f"{nice.get(a, a)} vs {nice.get(b, b)}{mark}"

    def cell(a, b, variant):
        # A comparison is only as good as its weaker side. Where one side is the AutoGluon
        # ladder (rubric 3 on reproducibility, ADR-040), the delta inherits that score, so the
        # numbers are withheld rather than marked: marking them kept sub-4 values standing in a
        # manuscript-bound grid, which is the re-presentation rubric 3.3 forbids.
        if {a, b} & UNSCORED_MODELS:
            return UNSCORED_WITHHELD
        r = pw[(pw.model_a == a) & (pw.model_b == b) & (pw.variant == variant)
               & (pw.split_type == primary_split)]
        if r.empty:
            return "—"
        r = r.iloc[0]
        excludes = r.delta_ci_low_bca > 0 or r.delta_ci_high_bca < 0
        # A comparison involving the outer-fold-selected descriptor rung is optimistic for
        # that arm: the rung was picked by its AUROC on the very cell being tested. Bolding
        # "CI excludes 0" there would advertise a selection artefact as a finding.
        # pd.notna, not truthiness: a missing note is NaN, and `str(NaN or "")` is the string
        # "nan", which is truthy. That bug put the selection caveat on every row whose CI
        # excluded 0 -- including comparisons with no descriptor rung in them at all.
        selected = has_selection_note(getattr(r, "selection_note", None))
        # An uncorrected interval excluding 0 is the weakest of the three statements this
        # row carries, and the most quotable. Where the BH q or the per-fold test does not
        # agree with it, the cell says so beside the bold rather than leaving the reader to
        # cross-reference the prose above -- which is where the Biolog-only primary row
        # (CI excludes 0, q 0.092, NB p 0.289) was being read without its correction.
        q, nb = float(r.bootstrap_p_bh), float(getattr(r, "nb_p", float("nan")))
        fails = [n for n, v in (("BH", q), ("Nadeau–Bengio", nb))
                 if v == v and v >= 0.05]
        after = ("" if not fails else
                 " — not significant after "
                 + " or ".join(f"{n} ({'q' if n == 'BH' else 'p'} "
                               f"{(q if n == 'BH' else nb):.3f})" for n in fails))
        flag = ("; *CI excludes 0, but the descriptor rung was chosen on these outer folds — "
                "optimistic for that arm*" + after if excludes and selected
                else "; **CI excludes 0**" + after if excludes else "")
        # The BCa interval and the uncorrected bootstrap p are computed differently and can
        # disagree near the boundary; print both, and say so where they do.
        p_raw = float(getattr(r, "bootstrap_p", float("nan")))
        p_txt = "" if p_raw != p_raw else (
            f"; bootstrap p {p_raw:.3f}"
            + (" (the BCa interval excludes 0 but the bootstrap p does not reach 0.05)"
               if excludes and p_raw >= 0.05 else ""))
        return (f"ΔAUROC {r.delta_auroc:+.3f} [{r.delta_ci_low_bca:+.3f}, "
                f"{r.delta_ci_high_bca:+.3f}]{p_txt}; q {r.bootstrap_p_bh:.3f}" + flag)

    prim = pw[pw.split_type == primary_split]
    order = {"PRIMARY (pre-registered)": 0, "pre-registered secondary": 1, "post hoc": 2}
    # One row per model pair. The primary pair also appears as a secondary on the other
    # variant, so keep the strongest status and say so in the cell rather than listing it twice.
    pairs = (prim[["model_a", "model_b", "prereg_status"]]
             .assign(_o=lambda d: d.prereg_status.map(order))
             .sort_values("_o")
             .drop_duplicates(subset=["model_a", "model_b"], keep="first")
             .sort_values(["_o", "model_a", "model_b"]))

    lines = ["| Comparison | Status | Combined | Biolog-only |", "|---|---|---|---|"]
    for r in pairs.itertuples():
        notes = prim[(prim.model_a == r.model_a) & (prim.model_b == r.model_b)].get(
            "selection_note", pd.Series(dtype=object))
        sel = any(has_selection_note(n) for n in notes)
        status = ("**PRIMARY (pre-registered)** on combined/random; pre-registered secondary "
                  "on Biolog-only"
                  if r.prereg_status.startswith("PRIMARY") else
                  "**post hoc**" if r.prereg_status == "post hoc" else
                  "pre-registered secondary")
        if sel:
            status += (" — the descriptor rung is **selected on the outer folds** "
                       "(`selection_note`), which is optimistic for that arm"
                       + ("" if r.prereg_status == "post hoc"
                          else "; this row is therefore not a clean pre-registered test"))
        lines.append(f"| {label(r.model_a, r.model_b)} | {status} | "
                     f"{cell(r.model_a, r.model_b, 'combined')} | "
                     f"{cell(r.model_a, r.model_b, 'biolog_only')} |")

    if failed_rows:
        lines.extend(failed_rows)
    # Only comparisons that produced a result are in the BH family; a failed rung is a row of
    # the grid but contributes no test, so it is counted separately rather than folded in.
    n_rows = len(pairs)
    n_post = int((pairs.prereg_status == "post hoc").sum())
    # A delta is only as reportable as its weaker side. Counting and ranking rows that involve
    # a barred arm put a withheld number back in the verdict ("+0.181") three lines under a grid
    # that said "[not quoted]" for the same comparison.
    prim = prim[~(prim.model_a.isin(UNSCORED_MODELS) | prim.model_b.isin(UNSCORED_MODELS))]
    excl = prim[(prim.delta_ci_low_bca > 0) | (prim.delta_ci_high_bca < 0)]
    nf = len(failed_rows)
    failed_txt = (f" The {nf} failed row{'s' if nf != 1 else ''} produced no comparison and "
                  f"{'are' if nf != 1 else 'is'} not in that family." if nf else "")
    note = (f"\n\nAll {n_rows} comparisons with a result ({n_rows - n_post} pre-registered, "
            f"{n_post} post hoc) sit inside the same {len(pw)}-comparison Benjamini-Hochberg "
            f"family, so every q above already carries the multiplicity of the whole grid."
            f"{failed_txt} {len(excl)} of the "
            f"{len(prim)} primary-split rows that do not involve a barred arm have a BCa "
            f"interval excluding 0")
    if not excl.empty:
        top = excl.reindex(excl.delta_auroc.abs().sort_values(ascending=False).index).head(3)
        note += ("; the largest are "
                 + "; ".join(f"{label(r.model_a, r.model_b)} ({r.variant}) "
                             f"{r.delta_auroc:+.3f}" for r in top.itertuples()))
    return "\n".join(lines) + note + ".\n"



# A pair ranking accuracy that clears 0.5 (interval excluding it) is called "marginal" when its
# point estimate is below this value, and "material" otherwise. Both stereo passages use it.
MATERIAL_ABOVE_CHANCE = 0.60

# The barred-deliverable rule lives in `_barred.py` so the figure scripts obey the same one;
# it used to live here, and the figures drew the rows this file withheld.
from _barred import (BARRED_DELIVERABLES, UNSCORED_MODELS, barred_note,  # noqa: E402
                     drop_barred)

import _barred  # noqa: E402
UNSCORED_MARK = _barred.MARK
UNSCORED_WITHHELD = _barred.WITHHELD


#: The keys a measured within-class control carries (``08_null_controls.py``). The reporter
#: quotes every one of them, so it accepts the block only when all are present.
WITHIN_CLASS_MEASURED_KEYS = frozenset({
    "construction", "n_shuffles", "mean", "sd", "p_observed_exceeds", "p_floor",
    "requirement_status", "reading"})


def within_class_state(knn_nulls: dict) -> str:
    """``"measured"``, ``"withdrawn"`` or ``""`` (no block at all) for the within-class null.

    Every variant must be in the same state: all carrying ``WITHIN_CLASS_MEASURED_KEYS`` (and
    an observed AUROC), or all marked ``NOT RUN``. Anything else -- a partial run, a hand edit,
    a schema change -- raises ``ValueError``, because no sentence describes a mixed state.
    """
    blocks = {v: (x.get("within_class_null") or {}) for v, x in knn_nulls.items()}
    if not any(blocks.values()):
        return ""
    withdrawn = {v for v, b in blocks.items() if str(b.get("status", "")).startswith("NOT RUN")}
    measured = {v for v, b in blocks.items()
                if WITHIN_CLASS_MEASURED_KEYS <= b.keys() and "observed_auroc_r0" in knn_nulls[v]}
    if measured == set(blocks):
        return "measured"
    if withdrawn == set(blocks):
        return "withdrawn"
    missing = {v: sorted((WITHIN_CLASS_MEASURED_KEYS - b.keys())
                         | ({"observed_auroc_r0"} - knn_nulls[v].keys()))
               for v, b in blocks.items() if v not in measured}
    raise ValueError(
        "null_controls_summary.json: the within_class_null block is neither withdrawn "
        "('status' starting 'NOT RUN') nor a measured control in every variant. Variants "
        f"withdrawn: {sorted(withdrawn)}; measured: {sorted(measured)}; missing keys by "
        f"variant: {missing}. Re-run 08_null_controls.py.")


def within_class_null_line(knn_nulls: dict) -> str:
    """Report the within-class feature-permutation control (spec 029 FR-042).

    This control was withdrawn through most of Phase P: the first implementation permuted
    each feature column within class using the **full** label vector, so held-out rows
    carried their own class's identity into the test fold and its null sat above the real
    model (ADR-030). It was withdrawn rather than published with a caveat, and FR-042 was
    recorded as unmet.

    Whether that still holds is read from the artefact, never assumed: if every variant
    carries the withdrawal status this line reports the withdrawal, and if every variant
    carries all of ``WITHIN_CLASS_MEASURED_KEYS`` it reports the measurement -- the run's own
    record of what was run and its reading, whichever way that falls. Anything else raises
    ``ValueError``: a mixed or partial block is not a state either sentence describes.
    """
    state = within_class_state(knn_nulls)
    if not state:
        return ""
    blocks = {v: x["within_class_null"] for v, x in knn_nulls.items()}
    if state == "withdrawn":
        return ("- Within-class feature-permutation null (FR-042) — **withdrawn, not reported**. "
                "As implemented it permutes each feature column within class using the *full* "
                "label vector, so a held-out compound's features are shuffled among its own "
                "class and carry that class's identity into the test fold; its scores are not "
                "out-of-sample. No number from it is quoted here, because publishing a leaked "
                "control with the leak explained is re-presentation (rubric §3.3, the rule this "
                "phase applies to the D-MPNN rationales). **Spec 029 FR-042 is therefore not "
                "satisfied**, and no claim in this report rests on a within-class null. The fix "
                "— permute within class using training-fold labels only — is specified in "
                "ADR-030 and has not been run.")
    status = next(iter(blocks.values()))
    parts = "; ".join(
        f"{v.replace('_', '-')}: observed {x['observed_auroc_r0']:.4f}, null mean "
        f"{x['within_class_null']['mean']:.4f} (SD {x['within_class_null']['sd']:.4f}, "
        f"{x['within_class_null']['n_shuffles']} shuffles), p "
        f"{pfmt(x['within_class_null']['p_observed_exceeds'], x['within_class_null']['n_shuffles'])}"
        for v, x in knn_nulls.items())
    floor = status.get("p_floor")
    return ("- Within-class feature-permutation null (FR-042; a modified, fit-point-only version "
            "of Ojala & Garriga 2010's test 2) — "
            f"**reported**. {parts}. The permutation is rebuilt at every point where rows are "
            "fitted — each inner split and each outer fold — and touches only the rows being "
            "fitted on, using only their labels; outer test rows and inner-validation rows keep "
            "their own features. Rebuilding per inner split matters because the inner AUROC "
            "chooses fingerprint, chirality and k, so a permutation shared across the outer "
            "training fold would leak into that choice. That construction is ADR-030's "
            "specified fix, run after the first implementation was withdrawn for permuting over "
            "the whole dataset. It is **not** test 2 itself, which permutes every row before CV: "
            "here held-out rows keep their real features, and that train/test mismatch can lower "
            "the null on its own, so a rejection leans towards 'observed exceeds null' and is "
            "read with that caveat (ADR-035); a non-rejection is not weakened by it. "
            + (f"p is discrete with a floor of {floor:.4f}. " if floor else "")
            + str(status["requirement_status"]) + " Reading, per variant: "
            + "; ".join(f"{v.replace('_', '-')}: {b['reading']}" for v, b in blocks.items())
            + ". This control tests the kNN similarity floor only; it says nothing about the "
              "descriptor or D-MPNN models, which have their own label-permutation nulls.")


def sign_flip_notes(pw, n_sig: int) -> tuple[str, str]:
    """The two sentences about comparisons whose pooled and per-fold signs disagree.

    A row whose pooled difference and mean per-fold difference point opposite ways is the
    pooling distortion of limitation 9 acting inside one comparison: the pooled number is
    then not a summary of what happened in any fold. Two separate things have to be said, and
    an earlier version conflated them. Every such row belongs in the warning, whatever its q;
    but only the ones that also survive Benjamini-Hochberg should be subtracted from the
    survivor count, or a reader takes the wrong number off it.

    Returns ``(sig_discount, sign_note)``: the clause appended to the survivor count, and the
    "Read with care" paragraph. Both are empty when no row flips.
    """
    cand = pw[(pw.delta_ci_low_bca > 0) | (pw.delta_ci_high_bca < 0)]
    flip = cand[(cand.delta_auroc * cand.nb_mean_fold_diff) < 0]
    bh = pw[pw.bootstrap_p_bh < 0.05]
    sig_flip = bh[(bh.delta_auroc * bh.nb_mean_fold_diff) < 0]
    if flip.empty:
        return "", ""

    def name(r):
        return (f"{NICE.get(r.model_a, r.model_a)} vs {NICE.get(r.model_b, r.model_b)} "
                f"({r.variant}, {r.split_type})")

    sig_discount = (f" — but {len(sig_flip)} of those {n_sig} "
                    f"{'disagrees' if len(sig_flip) == 1 else 'disagree'} in sign with its own "
                    f"mean per-fold difference, so **{n_sig - len(sig_flip)} survive once the "
                    f"sign-discordant {'row is' if len(sig_flip) == 1 else 'rows are'} set "
                    f"aside**") if len(sig_flip) else ""
    if not len(sig_flip):
        which = f"None of them is among the {n_sig} that survive Benjamini-Hochberg."
    elif len(sig_flip) == len(flip):
        which = f"All {len(flip)} are among the {n_sig} that survive Benjamini-Hochberg."
    else:
        which = ("Of these, " + "; ".join(name(r) for r in sig_flip.itertuples())
                 + f" {'is' if len(sig_flip) == 1 else 'are'} among the {n_sig} that survive "
                   "Benjamini-Hochberg; the "
                 + ("other" if len(flip) - len(sig_flip) == 1 else "others")
                 + " did not survive it and so "
                 + ("is" if len(flip) - len(sig_flip) == 1 else "are")
                 + " not part of that count.")
    sign_note = ("\n> **Read with care.** " + "; ".join(
        f"{name(r)} has a pooled difference whose interval excludes 0 "
        f"({r.delta_auroc:+.3f}, BCa CI [{r.delta_ci_low_bca:+.3f}, "
        f"{r.delta_ci_high_bca:+.3f}], q {r.bootstrap_p_bh:.4f}), but its **mean per-fold "
        f"difference has the opposite sign** ({r.nb_mean_fold_diff:+.3f}, Nadeau-Bengio "
        f"p {r.nb_p:.3f})" for r in flip.itertuples())
        + ". Pooling out-of-fold scores across folds calibrated differently can manufacture a "
          "difference that no individual fold shows (limitation 9), so "
        + ("this comparison" if len(flip) == 1 else f"these {len(flip)} comparisons")
        + " should be read from the per-fold column rather than the pooled one. "
        + which + "\n")
    return sig_discount, sign_note


def dmpnn_null_status_clause(dmp: dict) -> str:
    """Whether the headline model's own null is in the VERDICT count, and why.

    Both branches are written from one signal -- the replication artefact -- so the count
    and the sentence describing it cannot disagree. They did once: the count included the
    D-MPNN's p while the same sentence told the reader it had no null.
    """
    return describe(
        len(dmp),
        [(lambda n: n > 0,
          "The D-MPNN's own label-shuffle null is **included** in that count after rubric "
          "loop 2 (ADR-031): each outer fold shuffles under its own inner-selected "
          "configuration rather than one configuration pooled across folds, the manifest is "
          "written during the run, and a second run under the same seeds reproduces the "
          "reported quantities within the tolerance declared in "
          "`out/dmpnn_null_replication.json`. One reduction stands: the hyperparameter search "
          "is not repeated inside each shuffle (ADR-024), which makes p mildly "
          "anti-conservative." + dmpnn_null_resolution(dmp))],
        "**The D-MPNN's own label-shuffle null is excluded from this count** (ADR-031): "
        "chemprop sets no deterministic algorithms, so the step cannot reproduce its own "
        "output hashes, and the replication that would stand in for that -- a second run "
        "under identical seeds, within the tolerance declared by "
        "`24_dmpnn_controls.py --replicate` -- has not been completed. The deliverable "
        "therefore scores 3 on reproducibility, and rubric §5 bars a sub-4 deliverable from "
        "the manuscript while §3.3 forbids publishing one with a caveat instead. So the "
        "headline model has no reportable null of its own until that replication is run.")


def dmpnn_null_resolution(dmp: dict) -> str:
    """How finely this null can resolve a p-value, and whether it is pinned to that floor.

    The null runs on repeat-0 folds only with a fixed shuffle count, so p is bounded below by
    1/(shuffles+1) and moves in steps of that size. The combined variant sits exactly on that
    floor, which means its p is "the smallest this design can report", not a measurement of
    how small the true value is. Printed beside the p-values wherever they appear, so the
    reader is not left to infer resolution from a number that looks continuous.
    """
    if not dmp:
        return ""
    ns = {int(v["n_shuffles"]) for v in dmp.values()}
    reps = {str(v.get("folds", "fold_r0")) for v in dmp.values()}
    floor = max(1.0 / (n + 1) for n in ns)
    at_floor = [k.replace("_", "-") for k, v in dmp.items()
                if abs(float(v["p"]) - 1.0 / (int(v["n_shuffles"]) + 1)) < 1e-9]
    out = (f" These p-values come from a single repeat ({'/'.join(sorted(reps))}, not the full "
           f"5x5) with {'/'.join(str(n) for n in sorted(ns))} shuffles, so p is discrete with a "
           f"floor of 1/{min(ns) + 1} = {floor:.4f} and moves only in steps of that size.")
    if at_floor:
        out += (f" **{', '.join(at_floor)} sits exactly on that floor**, so its p means \"the "
                f"smallest this design can report\", not a measured value; a smaller p would "
                f"need more shuffles.")
    return out


def dmpnn_null_exclusion_clause(dmp: dict) -> str:
    """" (the D-MPNN's own is withheld ...)", or "" once it is reported.

    "Every family tested" quietly counts the withheld null and reads as a stronger claim than
    "every family reported" -- the indirect re-presentation ADR-031 forbids. Wherever the
    phrase appears, the exclusion is named beside it, from the same signal the reports use.
    """
    return ("" if dmp else
            " (the D-MPNN's own null is **excluded**: it was run and rejects, but it is "
            "withheld until a second run shows it reproduces within tolerance -- ADR-031)")


def reportable_dmpnn_null() -> dict:
    """The D-MPNN label-shuffle null, but only once it has been shown to replicate.

    chemprop sets no deterministic algorithms, so this step cannot reproduce its own output
    hashes and `test_artefact_determinism.py` cannot cover it. Criterion B's reproducibility
    requirement is therefore restated for it as a second run under identical seeds landing
    within a declared tolerance (`24_dmpnn_controls.py --replicate`). Until that artefact
    exists and reports `within_tolerance`, the deliverable scores 3 on D3 and rubric §5 bars
    it from the manuscript -- so this function returns None and every report is written as if
    the null did not exist, rather than quoting a p-value with a footnote.

    An earlier version keyed on the *summary file* existing, which is the weaker condition:
    the null had been run, so the p-values appeared everywhere, while its own rubric row still
    said the reproducibility requirement was undemonstrated. The eligibility rule and the
    reports now read the same signal.
    """
    summary = out_path("permutation_null_dmpnn_summary.json")
    repl = out_path("dmpnn_null_replication.json")
    if not summary.is_file() or not repl.is_file():
        return {}
    r = json.loads(repl.read_text())
    if r.get("within_tolerance") is not True:
        return {}
    # The replication must be of *this* run. Raising the shuffle count or re-running the null
    # leaves the old comparison on disk describing numbers that no longer exist; without this
    # check the reports would quote a fresh p backed by a stale replication, which is the
    # claim-outruns-evidence failure this gate was built to stop.
    #
    # Anything the comparison cannot read is a failure to match, not a pass: a variant or
    # field missing from the replication, a value that will not parse, or a non-finite one.
    # An earlier version defaulted a missing value to NaN, and `abs(nan - x) > 1e-12` is
    # False, so a replication that lacked a variant entirely vouched for it.
    cur = j("permutation_null_dmpnn_summary.json")
    variants = r.get("variants")
    if not cur or not isinstance(variants, dict):
        return {}
    try:
        n_repl = int(r["n_shuffles"])
        for variant, rec in cur.items():
            got = variants.get(variant)
            if not isinstance(got, dict) or n_repl != int(rec["n_shuffles"]):
                return {}
            for field in ("observed_reduced_pipeline", "p"):
                a, b = float(got[field]["run_1"]), float(rec[field])
                if not (math.isfinite(a) and math.isfinite(b)) or abs(a - b) > 1e-12:
                    return {}
    except (KeyError, TypeError, ValueError):
        return {}
    return cur


def main() -> int:
    met = pd.read_csv(out_path("metrics_all_models.csv"))
    pw = pd.read_csv(out_path("pairwise_tests.csv"))
    v = j("primary_verdict.json")
    deltas = pd.read_csv(out_path("subgroup_deltas.csv"))
    ceil = j("stereo_blind_ceiling.json")
    att = pd.read_csv(out_path("attrition_putida.csv"))
    nulls = {"knn": j("null_controls_summary.json"), "desc": j("permutation_null_descriptors_summary.json"),
             "dmpnn": reportable_dmpnn_null()}
    sep = j("separation_test.json")
    seedv = pd.read_csv(out_path("dmpnn_seed_variance.csv"))
    gap = pd.read_csv(out_path("automl_optimism_gap.csv"))
    cal_d = pd.read_csv(out_path("calibration_dmpnn_summary.csv"))
    hp = pd.read_csv(out_path("dmpnn_hyperparams_per_fold.csv"))
    cliffs = pd.read_csv(out_path("activity_cliff_performance.csv"))
    imp = pd.read_csv(out_path("importance_agreement.csv"))
    # The rationales are NOT read. They score 3/5 on validity (no null-rationale comparator)
    # and rubric §3 requires a sub-4 deliverable to be re-run under a changed method, not
    # re-presented. Quoting their statistics here -- even hedged -- is that re-presentation,
    # so they are held out of this change entirely until loop 2 runs (ADR-029).
    cites = pd.read_csv(out_path("citation_check.csv"))
    comb = pd.read_csv(out_path("dataset_combined.csv"))
    labels = pd.read_csv(out_path("labels_putida.csv"))
    ann = pd.read_csv(out_path("annotations_putida.csv"))
    emb = pd.read_csv(out_path("embedding_quality.csv"))
    forensics = j("published_run_forensics.json")
    scope = j("pm_panel_scope.json") if (out_path("pm_panel_scope.json")).is_file() else None


    P = met[met.split_type == PRIMARY_SPLIT].set_index(["variant", "model"])

    def row(var, m):
        return P.loc[(var, m)]

    def pwrow(a, b, var, st=PRIMARY_SPLIT):
        x = pw[(pw.model_a == a) & (pw.model_b == b) & (pw.variant == var) & (pw.split_type == st)]
        return x.iloc[0] if len(x) else None

    bd = v["best_descriptor_rung"]
    word = v["verdict"]
    lo, hi = v["ci95_bca"]
    prior_c, prior_b = row("combined", "source_prior_3level"), row("biolog_only", "source_prior_3level")
    dm_c, dm_b = row("combined", "dmpnn_rdkit"), row("biolog_only", "dmpnn_rdkit")
    kn_c, kn_b = row("combined", "knn_nested_best"), row("biolog_only", "knn_nested_best")
    bd_c, bd_b = row("combined", bd), row("biolog_only", bd)
    p_b = pwrow("dmpnn_rdkit", "knn_nested_best", "biolog_only")
    p_desc_c = pwrow("dmpnn_rdkit", bd, "combined")
    p_desc_b = pwrow("dmpnn_rdkit", bd, "biolog_only")
    p_prior_c = pwrow("dmpnn_rdkit", "source_prior_3level", "combined")
    p_prior_b = pwrow("dmpnn_rdkit", "source_prior_3level", "biolog_only")
    p_lr_b = pwrow("dmpnn_rdkit", "lr_rdkit2d", "biolog_only")
    p_graph_b = pwrow("dmpnn_rdkit", "dmpnn_graph", "biolog_only")
    p_3d = pwrow("ag_combined", "ag_rdkit2d", "combined")
    p_3d_b = pwrow("ag_combined", "ag_rdkit2d", "biolog_only")
    p_neut = pwrow("ag_morfeus3d", "ag_morfeus3d_neutral", "combined")
    p_neut_b = pwrow("ag_morfeus3d", "ag_morfeus3d_neutral", "biolog_only")
    p_minc = pwrow("ag_morfeus3d", "ag_morfeus3d_minconf", "combined")
    n_sig = int(((pw.bootstrap_p_bh < 0.05)).sum())
    n_sig_nb = int(((pw.nb_p_bh < 0.05)).sum())
    sig_discount, sign_note = sign_flip_notes(pw, n_sig)

    def fmt_pw(r, label=None):
        if r is None:
            return "not run"
        return (f"ΔAUROC {r.delta_auroc:+.3f} (95% BCa CI {r.delta_ci_low_bca:+.3f} to {r.delta_ci_high_bca:+.3f}; "
                f"bootstrap p {pfmt(r.bootstrap_p)}, BH q {pfmt(r.bootstrap_p_bh)}; "
                f"Nadeau–Bengio p {pfmt(r.nb_p)})")

    conf_c = bool(dm_c.confounded)
    # ------------------------------------------------------------------ derived
    # Every figure below comes from an artefact. Nothing in the prose is a literal.
    ev = comb.evidence_group.value_counts()
    n_fb_struct = int(ev.get("fitness_browser", 0) + ev.get("both", 0))
    n_comb = int(len(comb))
    n_fb_rows = int((labels.evidence_source == "fitness_browser").sum())
    n_label_rows = int(len(labels))
    pub_n_test = int(forensics["published_claim"]["n_test"])
    pub_n_stereo_dup = int(forensics["v9"]["leakage_80_vs_20"]["stereo_stripped"]["n_test_with_structure_in_train"])
    ring = ann[ann.variant == "combined"].ring_containing
    frac_acyclic = float((~ring.astype(bool)).mean())
    r2_lo = min(sep[v]["permanova"]["R2"] for v in ("combined", "biolog_only"))
    r2_hi = max(sep[v]["permanova"]["R2"] for v in ("combined", "biolog_only"))
    halfw = ((met[met.split_type == PRIMARY_SPLIT].auroc_ci_high
              - met[met.split_type == PRIMARY_SPLIT].auroc_ci_low) / 2)
    ci_lo, ci_hi = float(halfw.quantile(0.10)), float(halfw.quantile(0.90))
    nb_infl = float(pw.nb_se_inflation.dropna().median())
    maj = met[(met.model == "majority_class") & (met.split_type == PRIMARY_SPLIT)].auroc
    maj_lo, maj_hi = float(maj.min()), float(maj.max())
    # The pooling bias is not uniform: on Biolog-only the prior is nearly constant within a
    # fold, so pooling drives it far below the 0.50 a constant score should earn.
    pri_b = met[(met.model == "source_prior_3level") & (met.variant == "biolog_only")]
    pri_nr = pri_b[pri_b.split_type != PRIMARY_SPLIT]
    worst = pri_nr.sort_values("auroc").iloc[0]
    pool_min, pool_min_split = float(worst.auroc), worst.split_type
    pool_min_lo, pool_min_hi = float(worst.auroc_ci_low), float(worst.auroc_ci_high)
    pool_lo, pool_hi = float(pri_nr.auroc.min()), float(pri_nr.auroc.max())
    pool_bias = 0.5 - pool_min
    pool_fold_mean = float(worst.auroc_fold_mean) if "auroc_fold_mean" in worst else float("nan")
    n_fold_cells = int(worst.n_scored_folds) if "n_scored_folds" in worst else 0
    lc = emb[emb.variant == "combined"].set_index("embedding").lcmc_k10_mean
    lcmc_umap_cells = lc[[i for i in lc.index if i.startswith("umap")]]
    lcmc_umap = float(lcmc_umap_cells.max())
    # The figure uses the pre-specified main-text cell; quote that, and name the sweep maximum
    # as a maximum rather than letting the best of 15 cells stand in for it.
    _main = emb[(emb.variant == "combined") & (emb.main_text_cell.astype(str) == "True")]
    lcmc_umap_main = float(_main.lcmc_k10_mean.iloc[0])
    lcmc_umap_main_cell = str(_main.embedding.iloc[0]).removeprefix("umap_")
    n_umap_cells = len(lcmc_umap_cells)
    lcmc_pca = float(lc.get("pca", float("nan")))
    n_cliff = int(cliffs[cliffs.split_type == PRIMARY_SPLIT].n_cliff_pairs.max())
    prev_b = float(row("biolog_only", "dmpnn_rdkit").prevalence)
    # Platt is fitted on the inner-validation split of each outer training fold.
    k_folds = int(met.n_folds.iloc[0])
    n_inner_val = int(round(n_comb * (1 - 1 / k_folds) * 0.2))
    ceil_c = float(ceil["combined"]["ceiling_auroc"])
    # Families in metrics_all_models.csv are: dmpnn, descriptor, similarity (structural)
    # and confound, trivial (comparators). Filtering on names that do not exist silently
    # drops or admits whole model families, so they are named once here.
    struct_c = met[(met.variant == "combined") & (met.split_type == PRIMARY_SPLIT)
                   & met.family.isin(STRUCTURAL)]
    best_c = struct_c.sort_values("auroc", ascending=False).iloc[0]
    best_auroc_c, best_model_c = float(best_c.auroc), NICE.get(best_c.model, best_c.model)
    # The ceiling is compared with the best *scored* pre-registered arm: an unscored arm's
    # number may not enter manuscript-bound text (rubric §5, UNSCORED_MODELS).
    best_nested_c = struct_c[struct_c.model.isin(["dmpnn_rdkit", "knn_nested_best", bd])
                             & ~struct_c.model.isin(UNSCORED_MODELS)]
    best_nested_c = best_nested_c.sort_values("auroc", ascending=False).iloc[0]
    homo_r = homo_corr_neutral_vs_ph7()
    mcc_c = struct_c.sort_values("mcc", ascending=False).iloc[0]
    best_mcc_c, best_mcc_model_c = float(mcc_c.mcc), NICE.get(mcc_c.model, mcc_c.model)
    sim_bins = deltas[(deltas.variant == "combined") & (deltas.model_b == "knn_nested_best")
                      & (deltas.grouping == "similarity_bin")]
    sim_sum_c = int(sim_bins.n_compounds.sum()) if len(sim_bins) else 0
    n_subgroup_cells = int(len(deltas[deltas.model_b == "knn_nested_best"]))
    facts = j("dataset_facts.json")
    n_contradictory = int(facts["n_conflicting_exact_structures"])
    prev_c = float(row("combined", "dmpnn_rdkit").prevalence)
    # How many of the dropped structures are the Biolog-negative / Fitness-positive pattern
    # ADR-023 predicts, read from the audit rather than asserted.
    conflicts = pd.read_csv(out_path("audit_label_conflicts.csv"))
    dropped = conflicts[conflicts.conflict_type == "exact_structure_dropped_from_combined"]
    n_conflict_fb = int(dropped.evidence_sources.fillna("").str.contains("fitness_browser").sum())
    n_cliff_models = int(cliffs[cliffs.split_type == PRIMARY_SPLIT].model.nunique())
    _pc = cliffs[(cliffs.split_type == PRIMARY_SPLIT) & (cliffs.model == "source_prior_3level")]
    _pcc = _pc[_pc.variant == "combined"]
    prior_cliff_combined = (
        f"{_pcc.pair_ranking_accuracy.iloc[0]:.3f} [{_pcc.pair_accuracy_ci_low.iloc[0]:.3f}, "
        f"{_pcc.pair_accuracy_ci_high.iloc[0]:.3f}]") if len(_pcc) else "not computed"
    prior_cliff = prior_cliff_combined
    n_cliff_panel = int(cliffs[(cliffs.split_type == PRIMARY_SPLIT)
                               & (cliffs.variant == "biolog_only")
                               & cliffs.model.str.startswith("knn_")
                               & (cliffs.model != "knn_nested_best")].model.nunique())
    # The minconf rung is absent from the metrics because every one of its cells raised a
    # KeyError on the missing *_sd columns. "not run" would read as a choice; it was a failure.
    minconf_status = describe(
        p_minc,
        [(lambda r: r is not None, fmt_pw(p_minc) if p_minc is not None else "")],
        "**attempted and failed** — every `ag_morfeus3d_minconf` cell raised `KeyError` on the "
        "missing ensemble-SD columns (`runs/logs/13_ag_ablations.log`); the rung produced no "
        "metrics and is not reported as a result. Dropped rather than repaired (ADR-028); it was a "
        "pre-specified must in spec 030 (FR-007), not in spec 032 plan §1, and is unmet "
        "(LIMITATIONS item 15)")
    verify_fixed(forensics)

    # Conditional conclusions: each clause is chosen by the value it describes.
    cal_p = cal_d[cal_d.split_type == PRIMARY_SPLIT]
    platt_worse = int((cal_p.ece_platt > cal_p.ece_raw).sum())
    # No interval was computed for ECE, so the point estimates cannot carry a direction. The
    # clause says how often Platt's point estimate sits above raw, and that this is not a
    # measured difference -- never "worse" or "better".
    platt_clause = (
        f"shows no demonstrated benefit: its ECE point estimate is above the raw one in "
        f"{platt_worse} of {len(cal_p)} primary-split cells, but no bootstrap interval was "
        "computed for ECE, so this is no detectable difference rather than a measured effect "
        "in either direction")
    null_ps = [x["label_null"]["p"] for x in nulls["knn"].values()]
    null_ps += [x["p"] for v in ("combined", "biolog_only") for x in nulls["desc"][v].values()]
    # Reportable again after rubric loop 2 (ADR-031): step 24 was re-run with the manifest
    # written during the run, and with each outer fold's own selected configuration instead
    # of one modal configuration pooled across folds. Both changes were the recorded reasons
    # it scored 3; the deliverable is back in the reports on its own merits, not by caveat.
    if nulls["dmpnn"]:
        null_ps += [x["p"] for x in nulls["dmpnn"].values()]
    dmpnn_null_status = dmpnn_null_status_clause(nulls["dmpnn"])
    nulls_clause = describe(
        max(null_ps),
        [(lambda m: m < 0.05, f"the label-permutation nulls reject at 0.05 for every family "
                              f"**reported** (largest p {max(null_ps):.3f}, {len(null_ps)} nulls) — "
                              f"with one reduction recorded: AutoGluon has no null of its own "
                              f"and is stood in for by a fixed-configuration LightGBM on the same "
                              f"features (ADR-025). {dmpnn_null_status}")],
        f"{sum(pp >= 0.05 for pp in null_ps)} of {len(null_ps)} label-permutation nulls do not "
        f"reject at 0.05 (largest p {max(null_ps):.3f})")
    prior_b_auroc = float(prior_b.auroc)
    # Two exclusions, both of which this sentence used to ignore while its sibling above
    # applied the first. (1) Barred arms: counting their CIs turns a withheld deliverable into
    # a manuscript claim through a derived count -- "26 of 27" was partly the AutoGluon rows.
    # (2) The 16 fixed kNN panel rows: RESULTS calls the panel maximum "not a comparator ...
    # selection on test", so the panel cannot be counted as 27 independent structural models
    # in the same breath. `knn_nested_best` is the comparator and stays.
    struct_b = comparator_rows(met[(met.variant == "biolog_only")
                                   & (met.split_type == PRIMARY_SPLIT)
                                   & met.family.isin(STRUCTURAL)])
    n_clear_prior = int((struct_b.auroc_ci_low > prior_b_auroc).sum())
    # Against the prior's point estimate is a weaker bar than against its whole interval;
    # the clause below says which bar it is rather than leaving the reader to assume.
    n_clear_prior_ci = int((struct_b.auroc_ci_low > float(prior_b.auroc_ci_high)).sum())
    prior_b_fold = float(prior_b.auroc_fold_mean) if "auroc_fold_mean" in prior_b else 0.5
    # The same claim on the secondary splits, so the sentence cannot be read as global.
    _o = comparator_rows(met[(met.variant == "biolog_only")
                             & (met.split_type != PRIMARY_SPLIT)
                             & met.family.isin(STRUCTURAL)])
    _o_pri = met[(met.variant == "biolog_only") & (met.model == "source_prior_3level")
                 ].set_index("split_type").auroc_fold_mean.to_dict()
    _o_bad = [r for r in _o.itertuples()
              if r.auroc_ci_low <= _o_pri.get(r.split_type, 0.5)]
    _below_prior_other = (
        ("On the other split types this does not hold: "
         + "; ".join(f"{NICE.get(r.model, r.model)} on {r.split_type} has a CI lower bound of "
                     f"{r.auroc_ci_low:.3f}, at or below the per-fold prior of "
                     f"{_o_pri.get(r.split_type, 0.5):.3f}" for r in _o_bad) + ".")
        if _o_bad else "On the other split types every structural CI still clears the per-fold prior.")
    neutral_b = row("biolog_only", "ag_morfeus3d_neutral")
    prior_clause = describe(
        n_clear_prior / max(len(struct_b), 1),
        [(lambda f: f == 1, f"On the **Biolog-only** random split every structural model's 95% "
                            f"CI lies above that subset's no-molecule prior **pooled point "
                            f"estimate** "
                            f"({prior_b_auroc:.3f}; its unbiased "
                            f"per-fold value is {prior_b_fold:.3f} — limitation 9 — and every "
                            f"structural CI clears that too); against the prior's full CI "
                            f"({prior_b.auroc_ci_low:.3f}–{prior_b.auroc_ci_high:.3f}) "
                            f"{n_clear_prior_ci} of {len(struct_b)} clear the upper bound "
                            f"(D-MPNN vs the prior on that primary split: {fmt_pw(p_prior_b)}). "
                            f"{_below_prior_other}"),
         (lambda f: f > 0, f"{n_clear_prior} of {len(struct_b)} structural models have a 95% CI "
                           f"above the no-molecule prior's point estimate ({prior_b_auroc:.3f}) "
                           f"on the primary random split (D-MPNN vs the prior: {fmt_pw(p_prior_b)})")],
        f"no structural model's 95% CI lies above the no-molecule prior's point estimate "
        f"({prior_b_auroc:.3f}) on the primary random split "
        f"(D-MPNN vs the prior: {fmt_pw(p_prior_b)})")
    # best_nested_c leaves out UNSCORED_MODELS, so the sentence must say "scored" and name the
    # nested AutoGluon arm's own value; otherwise it reads as if AutoML was compared and lost.
    _unscored_ag = unscored_arm_clause(met, "ag_nested_best", UNSCORED_MODELS, PRIMARY_SPLIT)
    ceiling_clause = describe(
        ceil_c - best_auroc_c,
        [(lambda d: d > 0.05, f"well above the best **scored** pre-registered arm "
                              f"({float(best_nested_c.auroc):.3f}, "
                              f"{NICE.get(best_nested_c.model, best_nested_c.model)}"
                              + (f", {UNSCORED_MARK}" if best_nested_c.model in UNSCORED_MODELS else "")
                              + _unscored_ag + "), so the "
                              f"ceiling is not what limits these models. (The fixed kNN panel's "
                              f"maximum, {best_auroc_c:.3f} for `{best_c.model}`, is higher still, "
                              f"but it is selected on the outer folds and is an upper envelope, "
                              f"not a model's performance)")],
        f"close to the best scored pre-registered arm ({float(best_nested_c.auroc):.3f}, "
        f"{NICE.get(best_nested_c.model, best_nested_c.model)}{_unscored_ag}), so stereo-blindness is a "
        "binding constraint")
    cliff_acc = cliffs[cliffs.split_type == PRIMARY_SPLIT].pair_ranking_accuracy
    # Which pre-registered rungs beat chance is read from the artefact, not asserted: a row
    # counts as above chance only when its own 95% interval excludes 0.5.
    # The neutral-species arm is spec 030's FR-003 ablation, not a plan.md §1 comparison, so it
    # is counted apart from the pre-registered rows and reported on its own.
    _pre = cliffs[(cliffs.split_type == PRIMARY_SPLIT)
                  & cliffs.model.isin(PRE_REGISTERED)
                  & ~cliffs.model.str.endswith("_neutral")].copy()
    _abl = cliffs[(cliffs.split_type == PRIMARY_SPLIT)
                  & cliffs.model.str.endswith("_neutral")].copy()
    _above = _pre[_pre.pair_accuracy_ci_low > 0.5].sort_values(
        "pair_ranking_accuracy", ascending=False)
    # "Above chance" and "materially above chance" are different claims; a row can clear 0.5
    # by 0.04 with a near-degenerate interval. Both groups are named from the data rather
    # than described, so the sentence cannot assert a pattern the rows do not have.
    MATERIAL = MATERIAL_ABOVE_CHANCE
    _big = _above[_above.pair_ranking_accuracy >= MATERIAL]
    _marginal = _above[_above.pair_ranking_accuracy < MATERIAL]

    _rest = _pre[~_pre.index.isin(_above.index)].sort_values(
        "pair_ranking_accuracy", ascending=False)
    _flat = _pre[_pre.model.isin(("ag_rdkit2d", "lr_rdkit2d", "gbm_ecfp4",
                                  "dmpnn_rdkit", "dmpnn_graph"))]
    _flat_hi = float(_flat.pair_ranking_accuracy.max()) if len(_flat) else float("nan")

    def _name_rows(df):
        return "; ".join(f"{NICE.get(r.model, r.model)} ({r.variant}) {r.pair_ranking_accuracy:.3f} "
                         f"[{r.pair_accuracy_ci_low:.3f}, {r.pair_accuracy_ci_high:.3f}]"
                         for r in df.itertuples())

    _rest_hi = (f"{NICE.get(_rest.model.iloc[0], _rest.model.iloc[0])} "
                f"({_rest.variant.iloc[0]}) {_rest.pair_ranking_accuracy.iloc[0]:.3f} "
                f"[{_rest.pair_accuracy_ci_low.iloc[0]:.3f}, "
                f"{_rest.pair_accuracy_ci_high.iloc[0]:.3f}]") if len(_rest) else "none"
    stereo_cost_clause = describe(
        len(_above),
        [(lambda n: n == 0, f"no pre-registered rung ranks the stereo pairs better than chance "
                            f"(best {float(_pre.pair_ranking_accuracy.max()):.3f} of "
                            f"{len(_pre)} rows; 0.5 = cannot tell D from L)")],
        f"**{len(_above)} of {len(_pre)} pre-registered rows clear 0.5 with an interval that "
        f"excludes it**"
        + (f". {len(_big)} do so materially (>= {MATERIAL:.2f}): {_name_rows(_big)} — every one a "
           f"Morfeus 3D-descriptor rung" if len(_big) and
           all(m.startswith("ag_morfeus3d") or m == "ag_combined" for m in _big.model)
           else (f". The largest are: {_name_rows(_big)}" if len(_big) else ""))
        + (f". The rest clear it only marginally (point estimate below {MATERIAL:.2f}): {_name_rows(_marginal)}" if len(_marginal) else "")
        + f". Of the rest, the highest is {_rest_hi} — above 0.5 on the point estimate but with "
          f"an interval that contains it — and every 2D, fingerprint or graph rung "
          f"(`ag_rdkit2d`, `lr_rdkit2d`, `gbm_ecfp4`, both D-MPNN arms) sits at or below "
          f"{_flat_hi:.3f} (0.5 = cannot tell D from L)"
        + (f". Reported apart from these {len(_pre)} rows, the FR-003 neutral-species ablation: "
           f"{_name_rows(_abl)}" if len(_abl) else ""))

    # The count table is built from out/attrition_putida.csv; the two figures the manuscript
    # states are listed beside it precisely because no artefact produces them.
    n_biolog = int(att[(att.variant == "biolog_only") & (att.stage == "modelling table")].n_structures.iloc[0])
    count_rows = ["| Rows | Structures | Stage | Source |", "|---|---|---|---|"]
    for _, r in att.iterrows():
        n_struct = f"{int(r.n_structures)}" if pd.notna(r.n_structures) else "—"
        what = f"{r.stage}" + (f" ({r.variant})" if r.variant != "all" else "")
        b = "**" if r.stage == "modelling table" else ""
        count_rows.append(f"| {b}{int(r.n_rows)}{b} | {b}{n_struct}{b} | {what} | "
                          f"`out/attrition_putida.csv` step {int(r.step)} |")
    for n, claim in ((265, 'Methods: "the final compiled dataset comprised 265"'),
                     (220, "Table 2/3 and the Results (n = 220)")):
        count_rows.append(f"| — | {n} | {claim} | **no artefact produces it** |")
    counts_table = "\n".join(count_rows)

    # The minconf rung crashed in every cell, so it has no row in pairwise_tests.csv. An
    # attempted analysis that is absent from the grid reads as never run (criterion D).
    failed_rows = [f"| AutoGluon, Morfeus 3D vs AutoGluon, 3D lowest conformer | **post hoc** | "
                   f"{minconf_status} | — |"]
    grid_table = comparison_grid_table(pw, NICE, PRIMARY_SPLIT, failed_rows)

    # ---------------------------------------------------------------- VERDICT
    ver = f"""# Verdict — *P. putida* model comparison (spec 032)

> Generated by `analysis/putida/scripts/34_write_reports.py` from committed artefacts. Pre-registered
> comparison and decision rule: `sdd/specs/032-putida-model-comparison/plan.md` §1 (approved before any
> result existed; ADR-022).

## The claim under test

> "The GNN-based approach (AUROC 0.86, AUPRC 0.87) substantially outperformed both the Morfeus-AutoML
> baseline (AUROC 0.76) and Tanimoto similarity with k-nearest neighbor (0.71)" — manuscript abstract.

## Verdict: **{word.upper()}**

On the pre-registered primary comparison — AUROC, random stratified group split, combined table, 5×5
repeated CV on identical committed folds — the D-MPNN + RDKit model scored **{v['auroc_dmpnn']:.3f}** and
the nested-selected kNN similarity baseline **{v['auroc_knn']:.3f}**: ΔAUROC **{v['delta']:+.3f}**, 95% BCa
CI **{lo:+.3f} to {hi:+.3f}** (paired bootstrap over n = {v['n']} compounds, B = 2,000; bootstrap p
{v['bootstrap_p']:.3f}; Nadeau–Bengio corrected t-test p {v['nadeau_bengio_p']:.3f}). The decision rule
(upheld only if the CI excludes 0 in the D-MPNN's favour) returns **{word}**.

Three further facts bound what can be said, and each is at least as consequential as the verdict:

1. **The combined table is confounded by its assembly.** A comparator that sees no molecule — only
   which source reported the compound (Biolog, Fitness Browser, or both) — scores
   **{ci(prior_c)}**. The D-MPNN's {ci(dm_c)} {'lies inside' if conf_c else 'lies outside'} that interval
   ({fmt_pw(p_prior_c)}). The Fitness Browser records growth only, so every compound it contributes is
   a positive; {n_fb_struct} of {n_comb} structures carry that source (ADR-023). **On MCC the
   prior is not merely matched but ahead**: {ci(prior_c, 'mcc')} against {ci(dm_c, 'mcc')} for the
   D-MPNN and at most {ci(mcc_c, 'mcc')} for any structural model ({best_mcc_model_c}).
2. **On the Biolog-only subset, where the source prior is uninformative by construction
   ({ci(prior_b)}), the D-MPNN scores {ci(dm_b)}** (MCC {ci(dm_b, 'mcc')}) against the kNN
   floor's {ci(kn_b)} (MCC {ci(kn_b, 'mcc')}):
   {fmt_pw(p_b)}. Against the descriptor-matched L2-logistic model, which receives the same 200
   RDKit descriptors (the D-MPNN additionally receives the molecular graph) — **a post hoc
   comparison**, not named in `plan.md` §1:
   {fmt_pw(p_lr_b)}.
3. **The published 0.86 is not a cross-validated estimate.** It came from one unseeded 80/20 split of
   {pub_n_test} test compounds, {pub_n_stereo_dup} of which share a stereo-stripped structure with a training compound
   (`out/published_run_forensics.md`). Under the corrected protocol the same model family scores
   {dm_c.auroc:.3f} on the combined table.

**What the data do support.** Structure carries growth signal beyond the assay of origin on the
Biolog-only subset. Point by point, so each can be checked on its own:

- {prior_clause}
- {nulls_clause}

**What they do not support**, at n = 226 / 172, is a statistically resolved advantage of the
learned graph representation over a tuned similarity or descriptor baseline. {n_sig} of {len(pw)} comparisons in the
grid survive Benjamini–Hochberg on the bootstrap p ({n_sig_nb} on the Nadeau–Bengio p), as FR-012
anticipated{sig_discount}.
{sign_note}
## The comparison grid, by pre-registration status

`plan.md` §1 fixes one **primary** comparison and names its **secondaries** before any number
existed (ADR-022). Everything else below is **post hoc**: run after the results were seen, and
reported for completeness, not as a test. The status column is the pre-registration record, not
a judgement of the result.

{grid_table}

## Where any margin lies (FR-009a–c)

> Prevalence is computed over pooled out-of-fold predictions, not over distinct compounds, so
> the two counts below differ and a prevalence need not be expressible over the compound count.
> A compound's maximum-similarity bin depends on its training fold, so it can fall in different
> bins across the 5 repeats: the similarity bins therefore **sum to more than n** (combined
> {sim_sum_c} against n = {n_comb}; the subgroup partitions do sum to n). Bins whose interval
> collapses to a point have too few compounds to bootstrap and are marked. **The intervals below
> are uncorrected** across the {n_subgroup_cells} subgroup and similarity cells listed here: a CI
> excluding 0 in one cell is not a multiplicity-controlled finding, and FR-009c forbids
> generalising it beyond its own subgroup. **These are percentile bootstrap intervals**
> (`32_stratified_analysis.py`), not the bias-corrected and accelerated intervals the
> comparison grid above reports, so the same quantity has two intervals here: the `all` row
> for biolog_only is a pre-registered **secondary** comparison (the primary is the `combined`
> variant, spec 032 plan.md), and its BCa interval in the grid is the one to quote. The two differ only in the bootstrap correction, not in the data or the seed.

"""
    for var in ("combined", "biolog_only"):
        dd = deltas[(deltas.variant == var) & (deltas.model_b == "knn_nested_best")]
        for _, r in dd.iterrows():
            degenerate = float(r.ci_low) == float(r.ci_high)
            ver += (f"- {var}, {r.grouping} = {r.group} ({int(r.n_compounds)} distinct compounds, "
                    f"{int(r.n_predictions)} pooled predictions, prevalence {r.prevalence:.4f} "
                    f"over those predictions): D-MPNN − kNN {r.delta_auroc:+.3f} "
                    f"[{r.ci_low:+.3f}, {r.ci_high:+.3f}]"
                    + (" — **CI degenerate; too few compounds to interval**" if degenerate
                       else " — CI excludes 0" if r.ci_excludes_zero else "") + "\n")
    conc = deltas[(deltas.model_b == "knn_nested_best") & deltas.ci_excludes_zero & (deltas.grouping != "all")]
    ver += ("\n" + ("No subgroup or similarity bin shows a D-MPNN advantage over the kNN floor whose CI excludes 0; "
                    "there is no concentrated advantage to report (FR-009c)." if conc.empty else
                    "Subgroups with a CI excluding 0 are listed above; each is reported with its n and prevalence and is "
                    "not generalised to the whole dataset (FR-009c).") + "\n")
    ver += f"""
## Generality (FR-022, FR-024)

The abstract's "broadly applicable across phylogenetically diverse organisms" rests on *S. cerevisiae*
(AUROC 0.75) and *E. coli* Nissle (0.75). Neither supports it:

- ***S. cerevisiae*** — **confounded**: a plate-identity prior with no molecular input reaches
  AUROC {CROSS_SPEC['scerevisiae_plate_prior_auroc']} [{CROSS_SPEC['scerevisiae_plate_prior_ci'][0]}, {CROSS_SPEC['scerevisiae_plate_prior_ci'][1]}] on the published table, containing the published
  {CROSS_SPEC['scerevisiae_published_auroc']}. *(From {CROSS_SPEC['source']}; no artefact in this spec's `out/` reproduces it.)*
- ***E. coli*** — the interim name-based group prior reached {CROSS_SPEC['ecoli_name_prior_auroc']}. That estimate used the
  same first-occurrence provenance join that ADR-023 found to understate the confound for *P. putida*
  ({CROSS_SPEC['putida_prior_firstoccurrence']:.2f} → {CROSS_SPEC['putida_prior_rowwise']:.2f}); it should be re-derived row-wise before the *E. coli* number is
  quoted. *(From {CROSS_SPEC['source']}.)*
- No organism-held-out evaluation exists (`tech-stack.md` §7.13). The generality sentence must come out.

## Compound counts (FR-023)

{counts_table}

The manuscript should report **{n_comb}** (combined) and **{n_biolog}** (Biolog-only), with the attrition table.
"""
    write_text(PHASE_P_ROOT / "VERDICT.md", current_names(ver))

    # ---------------------------------------------------------------- RESULTS
    show = met[met.model.isin(list(NICE))].copy()
    show["AUROC (95% CI)"] = show.apply(ci, axis=1)
    show["AUPRC (prev.)"] = show.apply(
        lambda r: f"{ci(r, 'auprc')} ({r.prevalence:.2f})", axis=1)
    show["MCC"] = show.apply(lambda r: ci(r, "mcc"), axis=1)
    show["model_name"] = show.model.map(NICE)
    # "confounded" marks a model inside the prior's CI. A model *below* the prior is a worse
    # result, not a neutral one, and with only a "confounded" flag those rows read as clean —
    # on combined/scaffold every structural model sits below the prior.
    below = (show.auroc < show.source_prior_auroc_same_split) & (show.confounded != True)  # noqa: E712
    below &= show.family.isin(("dmpnn", "descriptor", "similarity"))
    # The neutral-species arm is a mandated ablation (spec 030 FR-003) on a species that is
    # not the one present in the assay, so it must not read as just another ranked model.
    ablation = show.model.str.endswith("_neutral")
    show["flag"] = np.where(show.confounded == True, "confounded",  # noqa: E712
                     np.where(below, "**below no-molecule prior**",
                       np.where(show.no_signal, "no signal", "")))
    show["flag"] = np.where(ablation,
                            np.where(show.flag == "", "ablation: non-assay species",
                                     show.flag + "; ablation: non-assay species"),
                            show.flag)
    unscored = show.model.isin(UNSCORED_MODELS)
    show["flag"] = np.where(unscored,
                            np.where(show.flag == "", UNSCORED_MARK, show.flag + "; " + UNSCORED_MARK),
                            show.flag)
    res = ["# Results — *P. putida* Phase P", "",
           "> Generated from committed artefacts by `scripts/34_write_reports.py`. Every number names its split, seeds "
           "(20261011–20261015, 5×5 repeated stratified group CV) and n; CIs are 2,000-resample class-stratified bootstraps. "
           "Full tables: `out/metrics_all_models.csv`, `out/pairwise_tests.csv`.", ""]
    for var in ("combined", "biolog_only"):
        n = int(met[met.variant == var].n.iloc[0])
        prev = met[met.variant == var].prevalence.iloc[0]
        res += [f"## {var} (n = {n}, prevalence {prev:.3f}) — random stratified group split (primary split; "
                + ("primary variant" if var == "combined" else "pre-registered secondary variant")
                + ")", ""]
        t = show[(show.variant == var) & (show.split_type == PRIMARY_SPLIT)].sort_values("auroc", ascending=False)
        # Rubric §5 bars a deliverable below 4 from the manuscript, and §3.3 forbids
        # re-presenting one with a caveat. Marking the AutoGluon rows was exactly that
        # re-presentation: the numbers still stood in a manuscript-bound table. They are
        # withheld from the table and named instead, with the artefact that holds them.
        held = t[t.model.isin(UNSCORED_MODELS)]
        t = t[~t.model.isin(UNSCORED_MODELS)]
        res += [table(t, ["model_name", "feature_set", "AUROC (95% CI)", "AUPRC (prev.)", "MCC", "tuning_budget", "flag"],
                      ["model", "features", "AUROC (95% CI)", "AUPRC (95% CI) (prevalence)", "MCC (95% CI)", "tuning budget", ""]), ""]
        if len(held):
            res += [withheld_rows_note(held), ""]
        res += [excluded_knn_note(met, var), "", tuning_asymmetry_note(met, var), "",
                f"> **Stereo-blind ceiling for this table: AUROC {ceil[var]['ceiling_auroc']}** "
                f"({ceil[var]['n_conflicting_groups']} stereo groups carry conflicting labels "
                f"after deduplication). Every row above that uses an achiral fingerprint or a "
                f"2D-descriptor set is bounded by it; see the Stereochemistry section for the "
                f"pair-level behaviour.", ""]
    res += ["## Other split types", ""]
    t = show[(show.split_type != PRIMARY_SPLIT) & show.model.isin(["dmpnn_rdkit", "lr_rdkit2d", "gbm_ecfp4", "knn_nested_best", "source_prior_3level"])]
    t = t.sort_values(["variant", "split_type", "auroc"], ascending=[True, True, False])
    res += [table(t, ["variant", "split_type", "model_name", "AUROC (95% CI)", "AUPRC (prev.)", "MCC", "flag"],
                  ["variant", "split", "model", "AUROC (95% CI)", "AUPRC (95% CI) (prevalence)", "MCC (95% CI)", ""]),
            "", absent_arms_note(met), 
            "", f"Scaffold = ring vs no-ring partition ({pct(frac_acyclic)} of combined compounds are acyclic); "
            "Tanimoto cluster = the leakage stress test. **confounded** = the model's point estimate lies "
            "inside the evidence-source prior's 95% CI on the same cell. **below no-molecule prior** = it "
            "is lower than the prior *and* outside that interval, i.e. knowing only which assay reported "
            "the compound beats knowing the structure.", ""]
    # The activity-cliff analysis scores 3 (every row rests on the same 14 stereo pairs, so the
    # count of rows clearing 0.5 counts restatements rather than findings; ADR-040/041). Rubric
    # §5 keeps a sub-4 deliverable out of the manuscript and §3.3 forbids re-presenting one
    # behind a caveat -- which is what this section did: the caveat stood at the top and the
    # table followed. It is withheld whole. The stereo-blind ceiling stays: it comes from the
    # label audit (02_audit_labels), is not part of this deliverable, and bounds every row above.
    res += ["## Stereochemistry", "",
            f"Stereo-blind Bayes-optimal ceiling: AUROC {ceil['combined']['ceiling_auroc']} (combined), "
            f"{ceil['biolog_only']['ceiling_auroc']} (Biolog-only) — {ceil['combined']['n_conflicting_groups']} conflicting stereo "
            f"groups after deduplication. That ceiling is {ceiling_clause}.", "",
            f"> **The activity-cliff analysis is withheld from this report.** Rubric loop 1 scored "
            f"it **3** on 2026-11-29 (`RUBRIC_SCORES.md`, \"The adversarial re-score\"): all of its "
            f"rows rest on the same {n_cliff} stereo pairs, so counting how many clear 0.5 counts "
            f"restatements of one small pair set rather than separate findings, and the intervals "
            f"are uncorrected across the {len(_pre)} pre-registered rows. Loop 2 gave each row its "
            f"own bootstrap draw and recorded that the rows are not independent, but rubric §4 "
            f"wants an adversarial re-score of that fix before the bar lifts, and none is recorded "
            f"(ADR-041). No pair accuracy from it is quoted here — including the AutoGluon rungs, "
            f"which are barred on their own ladder's score as well. Every value, for all "
            f"{n_cliff_models} models scored, is in `out/activity_cliff_performance.v2.csv`; the "
            f"stereo-blind ceiling above is unaffected, because it comes from the label audit.", ""]
    res += ["## D-MPNN diagnostics", "",
            f"- Selected configurations at a search-space boundary: {int(hp.any_at_boundary.sum())}/{len(hp)} outer folds "
            "(most often depth 6 or hidden 600, the caps). The search space is the pre-registered one; it was not widened.",
            "- Seed vs repeat variance and calibration are **diagnostics without intervals**, so "
            "no value from them is quoted in this report: no bootstrap CI was computed for an SD "
            "or for ECE/Brier. The tables are `out/dmpnn_seed_variance.csv` and "
            "`out/calibration_dmpnn_summary.csv`.",
            f"- Calibration: Platt scaling fitted on ~{n_inner_val} inner-validation compounds "
            f"{platt_clause}.",
            ]
    if nulls["dmpnn"]:
        res += ["- Label-shuffle null for the D-MPNN (rubric loop 2, ADR-031): " + "; ".join(
            f"{k}: observed {x['observed_reduced_pipeline']:.4f}, null mean {x['null_mean']:.4f} "
            f"(SD {x['null_sd']:.4f}, {x['n_shuffles']} shuffles), p {x['p']:.4f}"
            for k, x in nulls["dmpnn"].items())
            + ". Loop 2 changed the method in the two ways loop 1 was marked down for: the "
              "manifest is now written **during** the run rather than after it, and each outer "
              "fold re-runs **its own** selected configuration instead of one modal "
              "configuration pooled across folds — a null closer to the pipeline it stands in "
              "for. The search is still not repeated inside each shuffle (ADR-024), so p stays "
              "mildly anti-conservative."
              # The null's "observed" is not the headline AUROC and must not be read as it:
              # it is the same reduced pipeline the shuffles use, so the comparison is
              # like-for-like. Spelling out both numbers stops a reader treating the
              # difference as drift between two attempts at the same quantity.
              + " **The observed score here is not the headline AUROC.** It is the *reduced* "
                "pipeline the shuffles run: repeat-0 folds only and one model per fold, "
                "against the headline's 5x5 repeats and 5-member ensemble. Headline "
              + "; ".join(f"{v}: {row(v, 'dmpnn_rdkit').auroc:.4f} vs reduced "
                          f"{nulls['dmpnn'][v]['observed_reduced_pipeline']:.4f} "
                          f"({row(v, 'dmpnn_rdkit').auroc - nulls['dmpnn'][v]['observed_reduced_pipeline']:+.4f})"
                          for v in nulls["dmpnn"])
              + ". The null is a test of the reduced pipeline against itself under shuffled "
                "labels; both arms use the same reduction, so the p-value is unaffected by the "
                "gap."
              + dmpnn_null_resolution(nulls["dmpnn"])]
    res += ["", "## Descriptor model diagnostics", "",
            f"- AutoGluon internal `score_val` vs outer AUROC (FR-020): {UNSCORED_WITHHELD} "
            f"The {len(gap)} gap values are in `out/automl_optimism_gap.v2.csv`.",
            "- Importance agreement, TreeSHAP vs LOCO (top-10 cluster overlap): " + "; ".join(
                f"{r.feature_set}/{r.variant}: {r.top_k_overlap}/10, ρ {r.spearman_rank_agreement}" for r in imp.itertuples()),
            "- Label-shuffle nulls: " + "; ".join(
                f"{var} {k}: p {x['p']:.3f} ({x['n_shuffles']} shuffles"
                + (f"; at the design floor 1/{x['n_shuffles'] + 1}, so the true p may be smaller)"
                   if abs(x['p'] - 1 / (x['n_shuffles'] + 1)) < 1e-12 else ")")
                for var in ("combined", "biolog_only")
                for k, x in nulls["desc"][var].items()), "",
            "## Similarity floor and chemical space (spec 029)", "",
            scrambled_control_line(),
            within_class_null_line(nulls["knn"]),
            "- kNN label-permutation null (1,000 shuffles, whole pipeline): " + "; ".join(
                f"{var} observed {x['observed_auroc_r0']}, p {x['label_null']['p']:.3f}" for var, x in nulls["knn"].items()),
            f"- PERMANOVA on the full fingerprint-distance matrix: combined R² {sep['combined']['permanova']['R2']} (p {sep['combined']['permanova']['p']:.4f}; "
            f"PERMDISP p {sep['combined']['permdisp']['p']:.3f}), Biolog-only R² {sep['biolog_only']['permanova']['R2']} (p {sep['biolog_only']['permanova']['p']:.4f}; "
            f"PERMDISP p {sep['biolog_only']['permdisp']['p']:.3f}). Growth and no-growth compounds differ in location in "
            f"fingerprint space, but the effect explains {pct(r2_lo, 1)}–{pct(r2_hi, 1)} of the variation.",
            "", f"Citations: {int((cites.status == 'VERIFIED').sum())}/{len(cites)} verified against primary records (`out/citation_check.md`).", ""]
    write_text(PHASE_P_ROOT / "RESULTS.md", current_names("\n".join(res) + "\n"))

    # The panel is fixed, so "collect more compounds" is not available as a remedy here. The
    # size of that ceiling is measured (36_pm_panel_scope.py), not asserted (ADR-026).
    if scope:
        # Polymers / mixtures have no single structure; cyclodextrins are defined cyclic
        # oligosaccharides and are counted apart (ADR-037 corrects ADR-026 on this). The split
        # is computed and recorded by 36_pm_panel_scope.classify_uncovered, so every count in
        # this sentence traces to a field in out/pm_panel_scope.json rather than to a name list
        # kept in the report writer, where a new uncovered well would change it silently.
        _n_poly = int(scope["n_uncovered_polymer_or_mixture"])
        _n_cd = int(scope["n_uncovered_cyclodextrin"])
        _n_def = int(scope["n_uncovered_defined_structure"])
        _n_other = int(scope["n_uncovered_other"])
        _other_clause = (f"; {_n_other} match neither list and are unclassified, so this split "
                         f"needs revisiting" if _n_other else "")
        scope_limitation = (
            f"13. **More data is not available for this panel.** PM1 + PM2A define "
            f"{scope['n_test_wells']} test wells; the Biolog-only table already covers "
            f"{scope['n_panel_wells_covered']} of them, so even a perfect mine of published "
            f"KT2440 PM1/PM2A data adds at most {scope['n_panel_wells_uncovered']} compounds "
            f"(`out/pm_panel_scope.json`; an upper bound, since an unmatched well may be a "
            f"naming variant). {_n_poly} of the {scope['n_panel_wells_uncovered']} are polymers or "
            f"mixtures with no single structure, so they are not modellable at all; {_n_cd} are "
            f"cyclodextrins and {_n_def} are other single compounds, which have defined "
            f"structures and could be modelled{_other_clause}. Enlarging n "
            f"means a different panel "
            f"or a different organism, not more literature.\n")
    else:
        scope_limitation = ""

    # A negative control the model does not pass is a limitation, even when the failure is
    # uninformative rather than damning: a reader must not meet it first in a JSON file.
    # A "must" requirement that is not met has to be visible as not met.
    _wc_state = within_class_state(nulls["knn"])
    within_null_limitation = ""
    if _wc_state == "withdrawn":
        within_null_limitation = (
        "14. **One required negative control is not satisfied.** Spec 029 FR-042 asks for a "
        "within-class feature-permutation null. The implementation leaks labels — it permutes "
        "each feature column within class using the full label vector, so a held-out "
        "compound's features are shuffled among its own class and carry that class's identity "
        "into the test fold — which put its null above the real model's score. The "
        "magnitude is recorded in ADR-030 and deliberately not quoted here (rubric §3.3). The "
        "control is **withdrawn rather than published with a caveat** (ADR-030), on the same "
        "rule that holds the D-MPNN rationales out (rubric §3.3). So this requirement is "
        "**unmet**, not merely caveated. The two sound controls are unaffected: the "
        "label-permutation nulls reject for every family **reported**"
        + dmpnn_null_exclusion_clause(nulls["dmpnn"])
        + ", and the scrambled-structure "
        "control sits at chance. The fix is specified and not yet run: permute within class "
        "using training-fold labels only.\n"
        )
    elif _wc_state == "measured":
        # The control is now a test, so the limitation is whatever it found -- stated per
        # variant from the artefact, in whichever direction it falls.
        _wc = {v: x["within_class_null"] for v, x in nulls["knn"].items()}
        _inside = [v.replace("_", "-") for v, b in _wc.items() if b["p_observed_exceeds"] >= 0.05]
        _per = "; ".join(
            f"{v.replace('_', '-')}: observed {nulls['knn'][v]['observed_auroc_r0']:.4f} against a "
            f"null mean of {b['mean']:.4f} (SD {b['sd']:.4f}), p {pfmt(b['p_observed_exceeds'], b['n_shuffles'])}"
            for v, b in _wc.items())
        _n = sorted({int(b["n_shuffles"]) for b in _wc.values()})
        _head = (f"14. **The within-class feature-permutation null does not reject on "
                 f"{' or '.join(_inside)}.** " if _inside else
                 "14. **The within-class feature-permutation null is a reduced test.** ")
        within_null_limitation = (
            _head + "Spec 029 FR-042's control was run with the fold-correct construction "
            "(ADR-030's specified fix, ADR-035): each fingerprint column is permuted within class "
            "among the rows being fitted on, at every inner split and outer fold, so held-out rows "
            "keep their own features. This is a modified version of Ojala & Garriga's test 2, not "
            "test 2 itself: the train/test mismatch it creates can lower the null, which biases "
            f"it towards rejecting, so the combined rejection carries that caveat. {_per}. "
            + (f"Where it does not reject ({', '.join(_inside)}), the similarity floor's AUROC is "
               "not distinguishable from what per-feature class-conditional frequencies alone "
               "give: on that table the kNN cannot be shown to use joint fingerprint structure, "
               "so its score there should not be read as evidence of structural similarity. "
               if _inside else
               "The kNN beats the null in every variant, so it uses joint fingerprint structure "
               "beyond per-feature class-conditional frequencies. ")
            + f"The test is reduced: one repeat (fold_r0) with {'/'.join(map(str, _n))} shuffles, "
            f"so p is discrete with a floor of 1/{_n[0] + 1}; and it concerns the kNN similarity "
            "floor only, not the descriptor or D-MPNN models. The first implementation leaked "
            "labels and was withdrawn (ADR-030); no number from it is used anywhere.\n")

    # ---------------------------------------------------------------- LIMITATIONS
    lim = f"""# Limitations — *P. putida* Phase P (spec 032 FR-034)

1. **The Fitness Browser cannot supply negatives.** {n_fb_rows} of {n_label_rows} label rows ({n_fb_struct} of {n_comb} modelled structures) come
   from a source that records growth only. A no-molecule prior reaches AUROC {prior_c.auroc:.3f} on the
   combined table. Every combined-table result must be read beside it; the Biolog-only subset (n = {n_biolog},
   prevalence {prev_b:.3f}) is the unconfounded test. Treating absent Fitness-Browser negatives as censored
   (PU learning) would change the estimand and was not attempted.
2. **Small n, wide intervals.** n = {n_comb} / {n_biolog}. AUROC CIs are ±{ci_lo:.2f}–{ci_hi:.2f} (10th–90th
   percentile of the primary-split half-widths); the corrected resampled t-test inflates the fold-level SE
   by ≈{nb_infl:.1f}× at 5×5 (median `nb_se_inflation`). Differences of a few AUROC points are not resolvable.
3. **Stereochemistry.** {ceil['combined']['n_conflicting_groups']} stereo groups carry conflicting labels after deduplication
   ({facts['n_conflicting_stereo_groups']} before, of {facts['n_stereo_groups_multi']} multi-member groups; `out/dataset_facts.json`); the stereo-blind
   ceiling is AUROC {ceil['combined']['ceiling_auroc']}, {ceiling_clause}. Whether those conflicts are real
   D/L discrimination or resolution errors is not established.
4. **Scaffold split is a ring/no-ring split.** {pct(frac_acyclic)} of compounds are acyclic and share the empty Bemis-Murcko
   scaffold; the scaffold split is not evidence of scaffold generalization. The Tanimoto-cluster split is
   the leakage stress test.
5. **Single organism.** Nothing here supports transfer to other organisms; no organism-held-out
   evaluation was run.
6. **Labels are taken as given.** The 48 h OD₅₉₅ binarisation threshold is not recoverable; the
   {n_contradictory} inter-file label conflicts ({n_conflict_fb} of them Biolog-negative vs
   Fitness-Browser-positive) are reported, not adjudicated; α- and β-hydroxybutyrate share one (α) SMILES.
7. **Reduced inner loops, recorded (ADR-024, ADR-025).** The D-MPNN's 20 trials were scored on one grouped
   80/20 inner split, not inner CV; AutoGluon ran on the primary split only and its internal bagging is not
   stereo-grouped; the AutoGluon and D-MPNN label-shuffle nulls used a proxy / a fixed configuration.
8. **Search-space boundary.** {int(hp.any_at_boundary.sum())}/{len(hp)} D-MPNN folds selected a configuration at the
   pre-registered space's edge (hidden ≤ 600 cap or depth 6); a wider space might change the D-MPNN number.
9. **Pooled out-of-fold AUROC** depresses scores that are constant, or nearly constant, within a fold
   (Forman & Scholz 2010). On the random split the effect is small — the majority-class row scores
   {maj_lo:.4f}–{maj_hi:.4f} rather than 0.50 — but on the Biolog-only subset, where the evidence-source
   prior is nearly constant, it is **large**: that prior scores {pool_min:.4f} [{pool_min_lo:.3f}, {pool_min_hi:.3f}]
   on {pool_min_split} and {pool_lo:.3f}–{pool_hi:.3f} across the non-random splits, i.e. up to
   {pool_bias:.2f} AUROC below the 0.50 a constant score should give. Two consequences: the
   comparator is penalised, which errs *against* finding confounding and so does not inflate the
   confound claim; but every non-random-split number in this report carries the same pooling
   distortion, so the class-holdout and scaffold AUROCs should be read as within-split comparisons
   and not against 0.50. The unbiased companion is now published: `out/metrics_all_models.csv`
   carries `auroc_fold_mean` (with `auroc_fold_mean_ci_low/high`, a percentile bootstrap over the
   {n_fold_cells} scored folds) beside the pooled `auroc`, and `auroc_pooling_gap` is their
   difference. For this prior the per-fold mean is exactly {pool_fold_mean:.3f} on every split —
   it is constant within a fold, so pooling alone produces the apparent anti-prediction. Paired
   differences have the same companion in `nb_mean_fold_diff` (`out/pairwise_tests.csv`).
10. **Protonation reference.** Descriptors assume pH 7.0; the assay medium pH is unconfirmed. HOMO
    correlates only r = {homo_r:+.2f} between neutral and pH 7 species for charged compounds
    (`out/descriptors_neutral_ablation.csv`).
11. **Embeddings.** UMAP preserved local structure better than PCA (LCMC@10 {lcmc_umap_main:.2f} for the pre-specified
    cell {lcmc_umap_main_cell}, at most {lcmc_umap:.2f} over the {n_umap_cells}-cell sweep, vs {lcmc_pca:.2f} for PCA); PCA is shown in
    the main text by the pre-registered rule and is better on global structure. Neither embedding is
    evidence of separation; the separation tests were run in full fingerprint space.
12. **Calibration.** Platt scaling on the small inner validation fold {platt_clause}. Raw ensemble
    probabilities are reported because Platt has no demonstrated benefit, not because they are shown
    to be better calibrated.
{scope_limitation}{within_null_limitation}15. **One required descriptor ablation is unmet (spec 030 FR-007).** The lowest-energy-conformer
    ablation (`ag_morfeus3d_minconf`) failed in all 50 cells with `KeyError` on the ensemble-SD columns
    (`runs/logs/13_ag_ablations.log`) and produced no metric. It was dropped rather than repaired
    (ADR-028), so what the Boltzmann ensemble buys over a single conformer is **unanswered**.
"""
    write_text(PHASE_P_ROOT / "LIMITATIONS.md", current_names(lim))

    # ---------------------------------------------------------------- MANUSCRIPT CHANGES
    # The abstract and row 8 both describe the headline model's own negative control.
    # Both clauses are derived from the summary file rather than written by hand, so they
    # cannot outlive the artefact: before rubric loop 2 there was no reportable null
    # (ADR-031), after it there is, and the text follows whichever is on disk.
    _dmp = nulls["dmpnn"]
    _dmp_ps = ", ".join(f"{k.replace('_', '-')} p {v['p']:.4f}"
                        for k, v in sorted(_dmp.items(), reverse=True))
    _dmp_shuf = {int(v["n_shuffles"]) for v in _dmp.values()}
    dm_null_abstract = describe(
        len(_dmp),
        [(lambda n: n > 0,
          f"The D-MPNN carries its own label-permutation null: with the growth labels shuffled "
          f"a reduced version of the pipeline (repeat-0 folds, one model per fold, search not "
          f"repeated inside shuffles) falls to chance ({_dmp_ps}; "
          f"{'/'.join(str(x) for x in sorted(_dmp_shuf))} shuffles), so the result rests on a "
          f"negative control of its own as well as on the shared folds and the comparators. "
          f"The hyperparameter search is not repeated inside each shuffle, which makes those "
          f"p-values mildly anti-conservative.")],
        "The D-MPNN is reported without a label-permutation null of its own, so its result rests "
        "on the shared folds and the comparators alone.")
    dm_null_why = describe(
        len(_dmp),
        [(lambda n: n > 0,
          f"The replacement text should also state that the model's own label-shuffle null "
          f"rejects ({_dmp_ps}, ADR-031) with each outer fold shuffled under its own selected "
          f"configuration, and that `out/scrambled_control.csv` is a separate control covering "
          f"the similarity pipeline rather than this model.")],
        "The replacement text must also state that the D-MPNN has **no reportable negative "
        "control of its own** (ADR-031): its label-shuffle null is withheld and "
        "`out/scrambled_control.csv` covers the similarity pipeline, not this model.")
    mc = f"""# Manuscript change list (spec 032 FR-020 … FR-024)

> Source text: Google Doc "GNN manuscript_V2" (doc id 1SjdSV1Y0LB-MZCV3k18yQkykSfhojV-LUzoPW7yZItE), read
> 2026-10-12. Verdict: **{word}** (`VERDICT.md`). Replacement numbers are generated from artefacts; wording
> is a proposal for the author.

| # | Section | Current text | Replace with | Why |
|---|---|---|---|---|
| 1 | Abstract | "The GNN-based approach (AUROC 0.86, AUPRC 0.87) substantially outperformed both the Morfeus-AutoML baseline (AUROC 0.76) and Tanimoto similarity with k-nearest neighbor (0.71), demonstrating that graph-learned molecular representations capture biologically relevant structural features more effectively than fixed descriptor sets or fingerprint-based similarity." | "Under repeated, leakage-controlled cross-validation on identical folds, the de-confounded Biolog-only subset gives AUROC {ci(dm_b)} for the D-MPNN and {ci(kn_b)} for a tuned similarity baseline; descriptor-model values {UNSCORED_WITHHELD}. On the combined table the corresponding values are {dm_c.auroc:.3f} and {kn_c.auroc:.3f}, but that table is confounded by how it was assembled: a comparator given no molecular information at all — only which assay reported the compound — reaches {ci(prior_c)}, an interval that contains every *tuned* structural model (the untuned 1-NN label copy falls below it), so the combined numbers cannot be read as structural performance. Structure predicts substrate utilization beyond the assay of origin, but at this dataset size the graph representation's advantage over well-tuned baselines is not statistically resolved. {dm_null_abstract}" | FR-021: the margin is not supported (verdict {word}); the three published numbers came from three datasets, three splits and three feature budgets. |
| 2 | Abstract | "Initial computational testing on *Saccharomyces cerevisiae* (AUROC 0.75) and *Escherichia coli* Nissle 1917 (AUROC 0.75) indicates that the framework is broadly applicable across phylogenetically diverse organisms." | Delete, or: "Exploratory application to *S. cerevisiae* and *E. coli* is reported in the SI; the *S. cerevisiae* result is matched by a no-molecule plate-identity comparator." | FR-022, FR-024: *S. cerevisiae* is confounded; no organism-held-out evaluation exists. |
| 3 | Abstract | "A dataset of \\>250 carbon sources was compiled from Biolog PM1/PM2A assays and the Fitness Browser" | "A dataset of {n_comb} carbon-source structures ({n_biolog} from Biolog PM1/PM2A alone) was compiled from Biolog PM1/PM2A assays and the Fitness Browser, which records only conditions supporting growth" | FR-023; the source asymmetry is a property of the data the reader needs. |
| 4 | Results (Tanimoto) | "The best baselines (ECFP4/k = 5 and MACCS/k = 3) reached AUROC ≈ 0.72–0.85 … The stronger configurations performed as well or better under the scaffold split than the random split" | "A similarity-weighted kNN with fingerprint, chirality and k selected on inner folds reached AUROC {ci(kn_b)} on the Biolog-only subset and {ci(kn_c)} on the combined table — the latter inside the no-molecule evidence-source prior's interval ({ci(prior_c)}) and so confounded. The scaffold split is a ring vs no-ring partition here ({pct(frac_acyclic)} of compounds are acyclic) and is not evidence of scaffold generalization." | Selected on test data and unseeded in the published run; scaffold artefact. |
| 5 | Results (AutoML) | "an automated machine-learning model (AutoGluon) was trained on 21 three-dimensional Morfeus steric and electronic descriptors … (n = 220 …) This model achieved an AUROC of 0.76" | {UNSCORED_WITHHELD} | The published 0.76 came from a 10-resample bootstrap of one model (`out/descriptor_forensics.md`); the regenerated ladder is **withheld** from RESULTS.md under rubric §5 (it scores 3 on reproducibility); its values are only in `out/metrics_all_models.v2.csv`. |
| 6 | Results (AutoML) | "The \\~0.10 AUROC gap between the descriptor-based and graph-based models on the same dataset indicates that fixed three-dimensional descriptors do not fully capture …" | {UNSCORED_WITHHELD} | The two published numbers were not on the same dataset (ADR-015); the like-for-like comparison is **withheld** from VERDICT.md under rubric §5; its values are only in `out/pairwise_tests.v2.csv`. |
| 7 | Results (GNN) | "models such as D-MPNN (chemprop) achieve superior performance (ROC-AUC \\~0.8) and generalize across organisms (e.g., *E. coli*, *P. putida*, *S. cerevisiae*)" | Delete the generalization clause. | FR-022. |
| 8 | Results (GNN) | "performance was strongest for the *P.seudomonas putida* KT2440, which achieved an AUROC of 0.86 and an AUPRC of 0.87 on an approximately balanced dataset (n = 220; average activity 0.54)" | "on the combined table the D-MPNN reached AUROC {dm_c.auroc:.3f} ({dm_c.auroc_ci_low:.3f}–{dm_c.auroc_ci_high:.3f}) and AUPRC {dm_c.auprc:.3f} ({dm_c.auprc_ci_low:.3f}–{dm_c.auprc_ci_high:.3f}; prevalence {dm_c.prevalence:.2f}; n = {n_comb}, 5×5 repeated stratified group CV) — **a confounded figure**, since a comparator using only the evidence source reached {prior_c.auroc:.3f} ({prior_c.auroc_ci_low:.3f}–{prior_c.auroc_ci_high:.3f}), an interval that contains it, so it is reported as evidence about the table rather than as model performance. On Biolog-only (n = {n_biolog}, prevalence {prev_b:.2f}): AUROC {dm_b.auroc:.3f} ({dm_b.auroc_ci_low:.3f}–{dm_b.auroc_ci_high:.3f}), AUPRC {dm_b.auprc:.3f} ({dm_b.auprc_ci_low:.3f}–{dm_b.auprc_ci_high:.3f})." | The published value is a single unseeded 52-compound split with 12 stereo-duplicated test compounds. {dm_null_why} |
| 9 | Methods (Morfeus) | "Morfeus descriptors included steric parameters (buried volume, Sterimol L/B1/B5, cone angle, solid angle, solvent-accessible surface area), electronic properties (HOMO and LUMO energies, electrophilicity index, Fukui coefficients), and intermolecular interaction descriptors (dispersion parameter P\\_int, partial charges)." | Describe the computed set: SASA area/volume, dispersion area/volume/P_int/max/min, buried volume (graph-centre atom), xTB HOMO/LUMO/gap/IP/EA, global electrophilicity/nucleophilicity/electrofugality/nucleofugality, dipole magnitude, net charge and zwitterion state, each Boltzmann-weighted with ensemble SD; state the pH 7 protonation and ALPB water solvation. Sterimol and cone angle require a ligand attachment axis and were not computed. | FR-012: no published or regenerated file contains Sterimol, cone angle, solid angle, Fukui or partial charges. |
| 10 | Methods (training) | "All models were trained using an 80/20 train/test split. … Hyperparameter optimization was performed using the built-in Bayesian optimization module … An ensemble of 5 models … 2,000 independent models" | "All models were evaluated by 5×5 repeated stratified cross-validation on committed folds grouped by stereo-stripped structure (seeds recorded). Hyperparameters were tuned inside each outer training fold only (D-MPNN: 20 TPE trials, hidden size 300–600, depth 2–6, dropout 0–0.4, FFN layers 1–3; 5-member ensemble)." | The published run used an unseeded split, a 10-model ensemble and no recoverable tuning record (`out/published_run_forensics.md`). |
| 11 | Methods (Tanimoto) | "Each test compound was classified based on the maximum Tanimoto similarity to known substrates in the training set, using a threshold optimized on the validation set." | "Compounds were scored by similarity-weighted kNN (MinMax similarity on 2048-bit count fingerprints; eight fingerprint types × two chirality settings; k ∈ {{1,3,5,7}}), with fingerprint, chirality and k selected on inner folds." | Describes what was run. |
| 12 | Methods (dataset) | "The final compiled dataset comprised 265 carbon sources … average activity of 0.54" | "After removing {n_contradictory} structures with contradictory labels and collapsing agreeing duplicates, the modelling table comprised {n_comb} structures (prevalence {prev_c:.3f}); the Biolog-only subset {n_biolog} (prevalence {prev_b:.3f}). Every Fitness Browser compound is a positive." | FR-023. |
| 13 | Methods (metrics) | "Confidence intervals were estimated via bootstrapping (n = 1,000 resamples)." | "95% CIs from 2,000 class-stratified bootstrap resamples of compounds; paired model differences by paired bootstrap with BCa intervals and the Nadeau–Bengio corrected resampled t-test, Benjamini–Hochberg-adjusted across all comparisons." | Matches the analysis. |
| 14 | Tables 2/3 | n = 220, average activity 0.54, AUROC 0.86/0.76 | Replace with `out/metrics_all_models.csv` **excluding the AutoGluon rows (`ag_*`) until they are scored** (rubric §5) — combined and Biolog-only side by side, every row with split, seeds, folds, feature budget and tuning budget, and the no-molecule prior as a row. | FR-002, FR-004, FR-005. |

New sentence required (spec 029 FR-037a): "Because the growth label is an independent experimental measurement
rather than a cluster assignment derived from the embedding, the selective-inference critique of
clustering-then-testing does not apply to the chemical-space analysis."
"""
    write_text(PHASE_P_ROOT / "MANUSCRIPT_CHANGES.md", current_names(mc))

    # ---------------------------------------------------------------- MANIFEST
    # These four documents are manuscript-bound, so they carry the same input-hash
    # provenance as every table and figure (criteria B and E).
    sources = {
        "metrics": "metrics_all_models.csv", "pairwise": "pairwise_tests.csv",
        "verdict": "primary_verdict.json", "subgroup_deltas": "subgroup_deltas.csv",
        "stereo_ceiling": "stereo_blind_ceiling.json", "attrition": "attrition_putida.csv",
        "null_knn": "null_controls_summary.json",
        "null_descriptors": "permutation_null_descriptors_summary.json",
        "separation": "separation_test.json", "seed_variance": "dmpnn_seed_variance.csv",
        "automl_gap": "automl_optimism_gap.csv", "calibration_dmpnn": "calibration_dmpnn_summary.csv",
        "dmpnn_hyperparams": "dmpnn_hyperparams_per_fold.csv",
        "activity_cliffs": "activity_cliff_performance.csv",
        "importance_agreement": "importance_agreement.csv", "citations": "citation_check.csv",
        "dataset_combined": "dataset_combined.csv", "labels": "labels_putida.csv",
        "annotations": "annotations_putida.csv", "embedding_quality": "embedding_quality.csv",
        "published_forensics": "published_run_forensics.json",
        "descriptors_ph7": "descriptors_morfeus_v2.csv",
        "descriptors_neutral": "descriptors_neutral_ablation.csv",
    }
    for key, fname in (("null_dmpnn", "permutation_null_dmpnn_summary.json"),
                       ("pm_panel_scope", "pm_panel_scope.json")):
        if (out_path(fname)).is_file():
            sources[key] = fname
    write_manifest(
        "34_write_reports",
        inputs={k: out_path(f) for k, f in sources.items() if (out_path(f)).is_file()},
        outputs={n.lower().removesuffix(".md"): PHASE_P_ROOT / n for n in
                 ("VERDICT.md", "RESULTS.md", "LIMITATIONS.md", "MANUSCRIPT_CHANGES.md")},
        params={"primary_split": PRIMARY_SPLIT, "verdict": word,
                "best_descriptor_rung": bd, "cross_spec_quoted": CROSS_SPEC},
        notes=("Phase P numbers are read from the inputs above. Values quoted from earlier specs "
               "(CROSS_SPEC) and the manuscript's own claims are not reproducible from this "
               "spec's artefacts and are named as such in the text."),
    )
    print(f"wrote VERDICT.md ({word}), RESULTS.md, LIMITATIONS.md, MANUSCRIPT_CHANGES.md "
          f"to {PHASE_P_ROOT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
