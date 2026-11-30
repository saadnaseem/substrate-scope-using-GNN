#!/usr/bin/env python3
"""
08_cross_organism_probe.py — is the plate/evidence confound specific to S. cerevisiae?

Serves: sdd/specs/027-cross-organism-label-audit (FR-001, FR-002, FR-003, FR-009, FR-010)
Reads : the four-plate layout parsed from the S. cerevisiae supplementary workbook, which is
        the SAME Biolog plate layout for every organism, and each organism's activity table:
          P. putida     GNN_manuscript /raw data_manuscript/biolog and fitness activity data in putida.xlsx
          E. coli       Data/Data with SMILES/activity_ecoli.xlsx
          S. cerevisiae analysis/sacc/out/labels_sacc.csv
Writes: analysis/sacc/out/cross_organism_probe.csv   one row per (organism, group)
        analysis/sacc/out/cross_organism_verdict.csv one row per organism

Why this script exists
----------------------
The S. cerevisiae table merges four Biolog plates whose prevalences run 0.147 (PM2A carbon) to
0.698 (PM4A phosphorus/sulfur), and a classifier given ONLY the source group beats the
published D-MPNN. Before correcting the manuscript, the same question has to be asked of the
other two organisms — it would be worse to correct one row and leave the identical defect in
the headline row.

The answer is not the same for all three, and the difference is the point: the confound's
strength depends on how much the groups' prevalences differ, not on whether a merge happened.

The Biolog compound layout is a property of the plate catalogue, not of the organism, so the
layout recovered from the S. cerevisiae workbook is reused to assign every organism's
compounds to (plate, nutrient category) by name.
"""
from __future__ import annotations

import importlib.util
import re
import unicodedata
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score, roc_auc_score

ANALYSIS = Path(__file__).resolve().parents[1]
ROOT = ANALYSIS.parents[1]
OUT = ANALYSIS / "out"

# What the manuscript's Table 3 reports, for direct comparison.
PUBLISHED = {
    "P. putida KT2440": {"auroc": 0.86, "auprc": 0.87, "n": 220, "prevalence": 0.54},
    "E. coli Nissle 1917": {"auroc": 0.75, "auprc": 0.78, "n": 286, "prevalence": 0.50},
    "S. cerevisiae S288c": {"auroc": 0.75, "auprc": 0.60, "n": 363, "prevalence": 0.37},
}

# `ß` is a sharp s, not a beta, but Biolog compound lists use it for beta throughout; `δ` and
# the mathematical-italic Greek block also appear. Folding these is required to reach a usable
# match rate — without them 78 of 272 P. putida compounds fail to map.
GREEK = {"α": "a", "β": "b", "ß": "b", "γ": "g", "δ": "d", "ε": "e", "ω": "w",
         "\U0001d6c2": "a", "\U0001d6c4": "g", "\U0001d6c3": "b"}
# Salt and hydrate wording differs between the plate catalogue and the activity tables.
JUNK = ["acid", "sodiumsalt", "disodiumsalt", "hydrate", "monohydrate"]


def norm(x: str) -> str:
    x = unicodedata.normalize("NFKD", str(x)).replace("’", "'")
    for a, b in GREEK.items():
        x = x.replace(a, b)
    x = re.sub(r"[\s\-–—,'\"().]", "", x).lower()
    for j in JUNK:
        x = x.replace(j, "")
    return x


def plate_lookup() -> tuple[pd.DataFrame, set[str]]:
    """(normalised compound name) -> (plate, category), from the PM1-PM4A layout.

    Returns the lookup and the set of names that appear on MORE than one plate. Those names
    are genuinely ambiguous under a name-based join: many amino acids sit on both a carbon
    plate and the nitrogen plate. `drop_duplicates` resolves them to the first plate in
    catalogue order, which is a carbon plate — so a name-based assignment systematically
    UNDER-counts off-scope rows. That bias is reported, not hidden.
    """
    spec = importlib.util.spec_from_file_location(
        "builder", ANALYSIS / "scripts" / "01_build_label_table.py")
    builder = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(builder)
    layout = builder.read_plate_layout()
    layout["k"] = layout.well_name.map(norm)
    ambiguous = set(layout.groupby("k").category.nunique().pipe(lambda s: s[s > 1]).index)
    return layout.drop_duplicates("k").set_index("k")[["plate", "category"]], ambiguous


def probe(organism: str, df: pd.DataFrame, name_col: str, act_col: str,
          lut: pd.DataFrame, ambiguous: set[str],
          authoritative_category: str | None = None) -> tuple[pd.DataFrame, dict]:
    """Assign every compound to a source group and measure the group-prior classifier.

    `authoritative_category` names a column already carrying the true (plate, well)-derived
    category — available only for S. cerevisiae, whose workbook was parsed positionally. When
    present it is used instead of the name lookup, because the name lookup cannot separate an
    amino acid's carbon-plate well from its nitrogen-plate well.
    """
    cols = [name_col, act_col] + ([authoritative_category] if authoritative_category else [])
    d = df[cols].dropna(subset=[name_col]).copy()
    d.columns = ["compound", "activity"] + (["category"] if authoritative_category else [])
    d["activity"] = d.activity.astype(int)
    d["k"] = d.compound.map(norm)
    d["name_ambiguous"] = d.k.isin(ambiguous)
    if authoritative_category is None:
        d = d.join(lut, on="k")
    # Compounds absent from PM1-PM4A came from another evidence source — for P. putida that is
    # RB-TnSeq. They are a group in exactly the same sense as a plate.
    d["group"] = d.category.fillna("off_PM_plates")

    y = d.activity.values
    prior = d.groupby("group").activity.transform("mean").values
    groups = (d.groupby("group").activity
              .agg(n="size", positives="sum", prevalence="mean").reset_index())
    groups.insert(0, "organism", organism)

    carbon = d[d.category == "Carbon"]
    pub = PUBLISHED[organism]
    verdict = dict(
        organism=organism,
        category_source="positional (plate, well)" if authoritative_category else "name lookup",
        n_named=len(d),
        names_ambiguous_across_plates=int(d.name_ambiguous.sum()),
        matched_to_a_plate=int(d.category.notna().sum()),
        prevalence=round(float(y.mean()), 4),
        n_groups=int(d.group.nunique()),
        prevalence_spread=round(float(groups.prevalence.max() - groups.prevalence.min()), 4),
        off_scope_rows=int((d.group != "Carbon").sum()),
        off_scope_frac=round(float((d.group != "Carbon").mean()), 4),
        carbon_n=len(carbon),
        carbon_positives=int(carbon.activity.sum()),
        carbon_prevalence=round(float(carbon.activity.mean()), 4) if len(carbon) else np.nan,
        group_prior_auroc=round(float(roc_auc_score(y, prior)), 4),
        group_prior_auprc=round(float(average_precision_score(y, prior)), 4),
        published_auroc=pub["auroc"],
        published_auprc=pub["auprc"],
        # The gap the molecule still has to explain once the group prior is subtracted.
        auroc_gap=round(float(pub["auroc"] - roc_auc_score(y, prior)), 4),
    )
    verdict["confounded"] = verdict["group_prior_auroc"] >= pub["auroc"] - 0.02
    return groups, verdict


def main() -> int:
    lut, ambiguous = plate_lookup()
    print(f"{len(ambiguous)} Biolog compound names appear on more than one plate; a name-based "
          f"assignment\nresolves each to its first plate in catalogue order, which is a carbon "
          f"plate, so\noff-scope counts from a name lookup are LOWER BOUNDS.\n")
    all_groups, verdicts = [], []

    pu = pd.ExcelFile(ROOT / "GNN_manuscript /raw data_manuscript/"
                             "biolog and fitness activity data in putida.xlsx").parse("Sheet1")
    pu = pu.rename(columns={pu.columns[0]: "SMILES", pu.columns[1]: "ACTIVITY"})
    g, v = probe("P. putida KT2440", pu, "Chemical Name", "ACTIVITY", lut, ambiguous)
    all_groups.append(g); verdicts.append(v)

    ec = pd.read_excel(ROOT / "Data/Data with SMILES/activity_ecoli.xlsx")
    g, v = probe("E. coli Nissle 1917", ec, "Compound", "Activity", lut, ambiguous)
    all_groups.append(g); verdicts.append(v)

    sa = pd.read_csv(OUT / "labels_sacc.csv")
    # S. cerevisiae keeps its positionally-derived category — the only exact assignment.
    g, v = probe("S. cerevisiae S288c", sa, "well_name", "activity", lut, ambiguous,
                 authoritative_category="category")
    all_groups.append(g); verdicts.append(v)

    groups = pd.concat(all_groups, ignore_index=True).round(4)
    vdf = pd.DataFrame(verdicts)
    groups.to_csv(OUT / "cross_organism_probe.csv", index=False)
    vdf.to_csv(OUT / "cross_organism_verdict.csv", index=False)

    print("=" * 92)
    print("GROUP COMPOSITION AND PREVALENCE, PER ORGANISM")
    print("=" * 92)
    for org, sub in groups.groupby("organism", sort=False):
        print(f"\n{org}")
        print(sub[["group", "n", "positives", "prevalence"]].to_string(index=False))

    print("\n" + "=" * 92)
    print("CONFOUND PROBE — a classifier given ONLY the source group, no molecular information")
    print("=" * 92)
    show = ["organism", "category_source", "carbon_n", "carbon_prevalence",
            "off_scope_frac", "names_ambiguous_across_plates", "prevalence_spread",
            "group_prior_auroc", "published_auroc", "auroc_gap", "confounded"]
    print(vdf[show].to_string(index=False))
    print("\nReading: `confounded` is True when the group prior alone reaches the published")
    print("AUROC (within 0.02). `auroc_gap` is what the molecule must still explain.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
