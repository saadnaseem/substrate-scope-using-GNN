#!/usr/bin/env python
"""How much chemistry a perfect literature mine could add for KT2440 (ADR-026).

ADR-026 keeps `pm_mining` scale-up deferred on the ground that PM1 + PM2A is a *fixed*
panel: no amount of mining adds a compound the panel does not contain. That argument rests
on three counts, which this script measures instead of asserting them:

1. how many distinct test wells PM1 + PM2A actually define (`PM data/pm_plate_maps.csv`);
2. how many of them the Biolog-only modelling table already covers, matched by name;
3. the residual -- the most a perfect mine of published KT2440 PM1/PM2A data could add.

`PM data/pm_plate_maps.csv` carries **no** SMILES or InChIKey for any PM1/PM2A test well, so
wells are matched to the modelling table by name. The matching is deliberately **strict**: it
folds only case, punctuation, spacing and genuine character confusions (a German `ß` typed for
a Greek `β`, `alpha`/`α`), and it **keeps** every prefix that names a different well --
`D-`/`L-`/`DL-`, `α-`/`β-`, `m-`/`p-`, `cis-`/`trans-`, `R-`/`S-`. PM1 holds D-Serine at B01
and L-Serine at G03; folding that prefix would mark one covered because the other is modelled.

That strictness is what makes the residual an **upper bound**: a strict match can fail to
recognise a true naming variant, moving a well from "covered" to "uncovered", but it cannot do
the reverse. Every uncovered well is written out so the residual can be read compound by
compound rather than taken on trust.

Outputs: out/pm_panel_scope.csv (one row per PM1/PM2A test well),
         out/pm_panel_scope.json (the counts ADR-026 cites),
         out/manifest_36_pm_panel_scope.json
"""

from __future__ import annotations

import json
import re
import sys
import unicodedata
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import OUT_DIR, PM_PLATE_MAPS, write_dataframe, write_manifest, write_text  # noqa: E402


# --------------------------------------------------------------- classifying the residual
# LIMITATIONS item 13 turns the residual into a claim about what mining could add, and that
# depends on *what kind* of compound each uncovered well holds: a polymer or mixture has no
# single structure and can never enter a structure-based model, while a cyclodextrin is a
# defined cyclic oligosaccharide and could. ADR-026 made that split by eye and miscounted it
# (12 of 17); ADR-037 corrected it. The split therefore lives here, in the step that produces
# the residual, and is written into the artefact, so the reported count is traceable to a
# field rather than retyped in the report writer.
#
# Both classes are *explicit name lists*, and anything in neither lands in "other" rather than
# defaulting into a bucket. A silently wrong count is the failure mode being guarded against,
# so a new uncovered well forces a classification decision instead of quietly inflating or
# deflating one of the two counts the report quotes.

#: No single defined structure: polydisperse polymers, undefined hydrolysates, surfactant mixtures.
POLYMER_OR_MIXTURE = (
    "Dextrin", "Gelatin", "Glycogen", "Laminarin", "Mannan", "Pectin",
    "Tween 20", "Tween 40", "Tween 80",
)
#: Single defined structures among the residual -- modellable in principle.
DEFINED_STRUCTURE = (
    "2-Aminoethanol", "Glucuronamide", "α-Hydroxy Butyric Acid",
    "β-Hydroxy Butyric Acid", "γ-Amino Butyric Acid",
)


def classify_uncovered(names) -> dict[str, list[str]]:
    """Split uncovered well names into polymer/mixture, cyclodextrin, defined structure, other.

    Cyclodextrins are tested **first** so that no later rule can claim them: they are defined
    cyclic oligosaccharides, not polymers, and an earlier prefix rule on ``Dextrin`` would have
    swallowed them. Matching is on the casefolded name, so spacing and capitalisation in the
    plate map cannot move a well between classes.
    """
    poly = {n.casefold() for n in POLYMER_OR_MIXTURE}
    defined = {n.casefold() for n in DEFINED_STRUCTURE}
    out: dict[str, list[str]] = {"polymer_or_mixture": [], "cyclodextrin": [],
                                 "defined_structure": [], "other": []}
    for name in names:
        key = str(name).strip().casefold()
        if "cyclodextrin" in key:
            out["cyclodextrin"].append(name)
        elif key in poly:
            out["polymer_or_mixture"].append(name)
        elif key in defined:
            out["defined_structure"].append(name)
        else:
            out["other"].append(name)
    return {k: sorted(v) for k, v in out.items()}
from _common import out_path  # noqa: E402  (ADR-034 version resolver)

PANEL_PLATES = ("PM1", "PM2A")

#: Characters that are written two ways for the *same* compound. A German sharp s typed for
#: a Greek beta is the one real typo in this workbook; the spelled-out Greek names are the
#: same prefix in ASCII. Nothing here changes which well a name refers to.
SAME_CHARACTER = {"ß": "β", "ǝ": "e"}
GREEK_SPELLED = {"α": "alpha", "β": "beta", "γ": "gamma", "δ": "delta",
                 "ε": "epsilon", "ω": "omega"}


def norm_name(s: str) -> str:
    """Fold a compound name to a comparison key, keeping everything that names a well.

    Folds case, punctuation, spacing and the character confusions above. **Keeps** the
    stereo and position prefixes (``D-``/``L-``/``DL-``, ``alpha``/``beta``, ``m``/``p``,
    ``cis``/``trans``, ``R``/``S``): PM1 holds D-Serine at B01 and L-Serine at G03, so
    folding those prefixes would mark one well covered because the other is modelled, and
    the uncovered count would stop being an upper bound (ADR-026).

    ``D,L-`` and ``DL-`` are the same prefix written two ways and are folded onto ``dl``.
    """
    if not isinstance(s, str):
        return ""
    s = unicodedata.normalize("NFKC", str(s)).strip().lower()
    for k, v in SAME_CHARACTER.items():
        s = s.replace(k, v)
    for k, v in GREEK_SPELLED.items():
        s = s.replace(k, v)
    # "d,l-malic acid" and "dl-malic acid" are one prefix written two ways.
    s = re.sub(r"\bd\s*,\s*l\b", "dl", s)
    s = re.sub(r"[\s\-_,'`’()\[\].]+", " ", s)
    return re.sub(r"\s+", "", s).strip()


def main() -> int:
    pm = pd.read_csv(PM_PLATE_MAPS)
    panel = pm[(pm.plate_id.isin(PANEL_PLATES)) & (pm.well_type == "test")].copy()
    ds = pd.read_csv(out_path("dataset_biolog_only.csv"))

    panel["name_key"] = panel.compound.map(norm_name)
    # Duplicate collapse joins the names of merged rows with " | " (e.g.
    # "N-Acetyl-D-Glucosamine | N-Acetyl-D-Glucosaminitol"), so a compound can be present
    # under an alias the whole-string key never matches. Every alias counts as coverage;
    # this only *adds* recognised matches, so it tightens the upper bound rather than
    # loosening it, and it never merges two panel wells (the prefixes are still kept).
    ds["aliases"] = ds.compound_name.fillna("").map(
        lambda n: [norm_name(a) for a in str(n).split("|")])
    ds["name_key"] = ds.compound_name.map(norm_name)
    have_names = {k for ks in ds.aliases for k in ks} | set(ds.name_key)
    have_names -= {""}
    have_keys = set(ds.inchikey.dropna())

    panel["covered_by_name"] = panel.name_key.isin(have_names)
    # pm_plate_maps.csv carries no InChIKey for any PM1/PM2A test well today, so the name is
    # the only join available; the column is kept so a future map with keys in it tightens the
    # match without new code.
    panel["covered_by_inchikey"] = panel.inchikey.fillna("").isin(have_keys)
    panel["covered"] = panel.covered_by_name | panel.covered_by_inchikey

    n_wells = int(len(panel))
    n_distinct = int(panel.name_key.nunique())
    n_cov = int(panel.covered.sum())
    uncovered = panel[~panel.covered]

    out = panel[["plate_id", "well", "compound", "compound_full", "assay_category", "name_key",
                 "inchikey", "covered", "covered_by_name", "covered_by_inchikey"]]
    write_dataframe(out.sort_values(["plate_id", "well"]), out_path("pm_panel_scope.csv"))

    _classes = classify_uncovered(sorted(uncovered.compound.astype(str).tolist()))
    assert sum(len(v) for v in _classes.values()) == len(uncovered), \
        "every uncovered well must land in exactly one class, 'other' included"

    summary = {
        "panel_plates": list(PANEL_PLATES),
        "n_test_wells": n_wells,
        "n_distinct_compound_names": n_distinct,
        "n_wells_minus_distinct_note": (
            f"{n_wells - n_distinct} well(s) repeat a compound across the two plates, so the "
            f"panel holds {n_distinct} distinct compounds in {n_wells} test wells."),
        "n_biolog_only_modelled": int(len(ds)),
        "n_panel_wells_covered": n_cov,
        "n_panel_wells_uncovered": int(len(uncovered)),
        "uncovered_upper_bound_note": (
            "Matching keeps D-/L-, alpha/beta, m-/p- and cis-/trans- prefixes, so two different "
            "wells never share a key. A strict match can only move a true variant from covered "
            "to uncovered, never the reverse, so n_panel_wells_uncovered is an upper bound on "
            "what a perfect mine could add."),
        "uncovered_compounds": sorted(uncovered.compound.astype(str).tolist()),
        "uncovered_classified": _classes,
        "n_uncovered_polymer_or_mixture": len(_classes["polymer_or_mixture"]),
        "n_uncovered_cyclodextrin": len(_classes["cyclodextrin"]),
        "n_uncovered_defined_structure": len(_classes["defined_structure"]),
        "n_uncovered_other": len(_classes["other"]),
        "uncovered_classification_note": (
            "Polymers and mixtures have no single structure and cannot enter a structure-based "
            "model at all; cyclodextrins are defined cyclic oligosaccharides and could be "
            "modelled, as could the other single structures (ADR-037 corrects ADR-026, which "
            "counted 12 of 17 as polymers). Classification is by explicit name list in "
            "36_pm_panel_scope.classify_uncovered; a well matching neither list is counted "
            "under 'other' rather than defaulting into a class, so n_uncovered_other > 0 means "
            "the residual changed and the classification needs revisiting."),
        "matching": "strict normalised name, matched against every ' | '-separated alias of a "
                    "modelled compound: case, punctuation, spacing and the sharp-s/Greek spellings "
                    "folded; D-/L-/DL-, alpha/beta, m-/p-, cis-/trans- and R-/S- kept",
        "residual_is_loose_note": (
            "The residual is an upper bound, and a visibly loose one: it is name-based, so a "
            "panel well present under a synonym this matcher does not know still counts as "
            "uncovered. Resolving the remainder to structures would only lower it."),
        "source": "PM data/pm_plate_maps.csv (read-only input, ADR-021)",
    }
    write_text(out_path("pm_panel_scope.json"), json.dumps(summary, indent=2) + "\n")
    write_manifest(
        "36_pm_panel_scope",
        inputs={"plate_maps": PM_PLATE_MAPS, "biolog_only": out_path("dataset_biolog_only.csv")},
        outputs={"wells": out_path("pm_panel_scope.csv"), "summary": out_path("pm_panel_scope.json")},
        params={"panel_plates": list(PANEL_PLATES), "match": "normalised name or InChIKey"},
        notes="Measures the ceiling ADR-026 cites for pm_mining scale-up on a fixed PM panel.",
    )
    print(json.dumps({k: v for k, v in summary.items() if k != "uncovered_compounds"}, indent=1))
    print(f"uncovered ({len(uncovered)}): {summary['uncovered_compounds'][:12]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
