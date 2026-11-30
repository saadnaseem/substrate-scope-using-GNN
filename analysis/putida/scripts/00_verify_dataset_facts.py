#!/usr/bin/env python
"""Re-derive every dataset fact that ADR-015 … ADR-017 rest on.

Those ADRs made scope decisions for the whole of Phase P on the basis of numbers
computed interactively. This script recomputes them from the raw inputs so the
claims are reproducible, and so ``tests/test_dataset_facts.py`` can assert them.

The important check is **robustness of the evidence-source assignment**. The
workbook has no source column; the Biolog block is identified positionally. A
conclusion that depended on guessing the boundary row would not be publishable,
so this script sweeps the boundary and additionally assigns the source by a
completely independent route -- membership of the PM1/PM2A plate catalogue by
compound name -- and reports whether the conclusion survives both.

Writes ``out/dataset_facts.json`` and prints a human-readable summary.
Read-only with respect to every input (ADR-021).

Usage:
    python analysis/putida/scripts/00_verify_dataset_facts.py
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import (  # noqa: E402
    CANONICAL_LABELS,
    COMPOUND_DONOR,
    OUT_DIR,
    PM_PLATE_MAPS,
    RAW_WORKBOOK,
    canonical_smiles,
    write_manifest,
    write_text,
)
from _common import out_path  # noqa: E402  (ADR-034 version resolver)

#: Boundary rows swept in the sensitivity analysis. The interactive estimate was
#: 182; the plate-map cross-check puts the last PM1/PM2A row at 179.
BOUNDARY_SWEEP = range(176, 186)

#: Boundary adopted for the headline figures, from the plate-map evidence.
ADOPTED_BOUNDARY = 180

#: Boundaries below this are ruled out by the data itself: they pull known Biolog
#: negatives (2,3-butanediol, 2,3-butanedione, 3-hydroxy-2-butanone -- all on
#: PM1/PM2A and all labelled 0) into the Fitness Browser block, which cannot
#: contain a negative. The lower bound is therefore evidence, not an assumption.
PLAUSIBLE_MIN_BOUNDARY = 178


def _norm(name: object) -> str:
    """Lowercase alphanumeric form of a compound name, for catalogue matching."""
    return re.sub(r"[^a-z0-9]", "", str(name).lower())


def load_inputs() -> tuple[pd.DataFrame, pd.DataFrame, set[str]]:
    """Load the canonical labels, the raw workbook, and the PM1/PM2A name set."""
    labels = pd.read_csv(CANONICAL_LABELS, encoding="utf-8-sig")
    labels["canonical"] = labels.SMILES.map(canonical_smiles)
    labels["flat"] = labels.SMILES.map(lambda s: canonical_smiles(s, isomeric=False))

    workbook = pd.read_excel(RAW_WORKBOOK)
    workbook = workbook.dropna(subset=["SMILES"]).reset_index(drop=True)
    workbook["canonical"] = workbook.SMILES.map(canonical_smiles)

    plates = pd.read_csv(PM_PLATE_MAPS)
    carbon = plates[plates.plate_id.isin(["PM1", "PM2A"]) & (plates.well_type == "test")]
    pm_names = set(carbon.compound.map(_norm)) | set(carbon.compound_full.map(_norm))
    return labels, workbook, pm_names


def source_prior_auroc(frame: pd.DataFrame, source_col: str) -> float:
    """AUROC of a classifier that sees only the evidence source, never a molecule.

    This is the comparator ADR-014 makes mandatory: each compound is scored with
    the observed prevalence of its own source group. Computed in-sample, which is
    the *generous* direction for the confound -- it is a diagnostic of how much
    label information the grouping carries, not a model performance estimate.
    """
    prior = frame.groupby(source_col).ACTIVITY.transform("mean")
    return float(roc_auc_score(frame.ACTIVITY, prior))


def assign_positionally(labels: pd.DataFrame, workbook: pd.DataFrame, boundary: int) -> pd.DataFrame:
    """Label each compound biolog/fitness by its row position in the workbook."""
    wb = workbook.copy()
    wb["source"] = np.where(wb.index < boundary, "biolog", "fitness_browser")
    first_occurrence = wb.drop_duplicates("canonical")[["canonical", "source"]]
    return labels.merge(first_occurrence, on="canonical", how="left")


def assign_by_plate_membership(
    labels: pd.DataFrame, workbook: pd.DataFrame, pm_names: set[str]
) -> pd.DataFrame:
    """Label each compound by whether its name appears on PM1/PM2A.

    Independent of row position, so agreement between this and the positional
    assignment is real evidence rather than a restatement.
    """
    wb = workbook.copy()
    wb["source"] = np.where(
        wb["Chemical Name"].map(_norm).isin(pm_names), "biolog", "fitness_browser"
    )
    first_occurrence = wb.drop_duplicates("canonical")[["canonical", "source"]]
    return labels.merge(first_occurrence, on="canonical", how="left")


def main() -> int:
    labels, workbook, pm_names = load_inputs()
    facts: dict[str, object] = {}

    # ---- structural counts (ADR-017) ----------------------------------
    facts["n_rows"] = int(len(labels))
    facts["n_unparsable_smiles"] = int(labels.canonical.isna().sum())
    facts["n_unique_structures"] = int(labels.canonical.nunique())
    facts["n_unique_structures_stereo_stripped"] = int(labels.flat.nunique())

    by_structure = labels.groupby("canonical").ACTIVITY.agg(["size", "nunique"])
    facts["n_duplicate_rows"] = int(facts["n_rows"] - facts["n_unique_structures"])
    facts["n_conflicting_exact_structures"] = int((by_structure["nunique"] > 1).sum())

    by_flat = labels.groupby("flat").ACTIVITY.agg(["size", "nunique"])
    facts["n_stereo_groups_multi"] = int((by_flat["size"] > 1).sum())
    facts["n_conflicting_stereo_groups"] = int((by_flat["nunique"] > 1).sum())

    # ---- evidence source: positional sweep (ADR-016) -------------------
    sweep = []
    for boundary in BOUNDARY_SWEEP:
        merged = assign_positionally(labels, workbook, boundary)
        if merged.source.isna().any():
            sweep.append({"boundary": boundary, "unmatched": int(merged.source.isna().sum())})
            continue
        grouped = merged.groupby("source").ACTIVITY.agg(["size", "mean"])
        sweep.append(
            {
                "boundary": boundary,
                "unmatched": 0,
                "n_biolog": int(grouped.loc["biolog", "size"]),
                "prevalence_biolog": round(float(grouped.loc["biolog", "mean"]), 4),
                "n_fitness": int(grouped.loc["fitness_browser", "size"]),
                "prevalence_fitness": round(float(grouped.loc["fitness_browser", "mean"]), 4),
                "source_prior_auroc": round(source_prior_auroc(merged, "source"), 4),
            }
        )
    facts["boundary_sweep"] = sweep

    valid = [s for s in sweep if s.get("unmatched") == 0]
    aurocs = [s["source_prior_auroc"] for s in valid]
    facts["source_prior_auroc_min"] = min(aurocs)
    facts["source_prior_auroc_max"] = max(aurocs)
    plausible = [s for s in valid if s["boundary"] >= PLAUSIBLE_MIN_BOUNDARY]
    facts["plausible_min_boundary"] = PLAUSIBLE_MIN_BOUNDARY
    facts["fitness_prevalence_is_one_at_plausible_boundaries"] = all(
        s["prevalence_fitness"] == 1.0 for s in plausible
    )
    facts["source_prior_auroc_min_plausible"] = min(s["source_prior_auroc"] for s in plausible)
    facts["source_prior_auroc_max_plausible"] = max(s["source_prior_auroc"] for s in plausible)
    # Boundaries below the plausible minimum misassign Biolog negatives to the
    # Fitness block. Recorded so the exclusion is auditable rather than asserted.
    facts["boundaries_ruled_out_by_negative_in_fitness_block"] = [
        s["boundary"] for s in valid if s["prevalence_fitness"] < 1.0
    ]

    # ---- evidence source: independent assignment -----------------------
    by_plate = assign_by_plate_membership(labels, workbook, pm_names)
    grouped = by_plate.groupby("source").ACTIVITY.agg(["size", "mean"])
    facts["plate_membership"] = {
        "n_biolog": int(grouped.loc["biolog", "size"]),
        "prevalence_biolog": round(float(grouped.loc["biolog", "mean"]), 4),
        "n_fitness": int(grouped.loc["fitness_browser", "size"]),
        "prevalence_fitness": round(float(grouped.loc["fitness_browser", "mean"]), 4),
        "source_prior_auroc": round(source_prior_auroc(by_plate, "source"), 4),
    }

    adopted = assign_positionally(labels, workbook, ADOPTED_BOUNDARY)
    facts["adopted_boundary"] = ADOPTED_BOUNDARY
    facts["adopted"] = {
        "n_biolog": int((adopted.source == "biolog").sum()),
        "n_fitness": int((adopted.source == "fitness_browser").sum()),
        "source_prior_auroc": round(source_prior_auroc(adopted, "source"), 4),
    }

    # ---- the two files disagree (ADR-015) ------------------------------
    donor = pd.read_csv(COMPOUND_DONOR)
    donor["canonical"] = donor.SMILES.map(canonical_smiles)
    shared = labels.merge(
        donor[["canonical", "activity", "compound"]].dropna(subset=["canonical"]),
        on="canonical",
    )
    facts["n_structures_shared_with_donor"] = int(shared.canonical.nunique())
    conflicts = shared[shared.ACTIVITY != shared.activity]
    facts["n_label_conflicts_with_donor"] = int(conflicts.canonical.nunique())
    facts["label_conflict_compounds"] = sorted(conflicts.compound.unique().tolist())

    # ---- emit ----------------------------------------------------------
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    out_path = write_text(out_path("dataset_facts.json"), json.dumps(facts, indent=2) + "\n")
    write_manifest(
        "00_verify_dataset_facts",
        inputs={
            "canonical_labels": CANONICAL_LABELS,
            "raw_workbook": RAW_WORKBOOK,
            "pm_plate_maps": PM_PLATE_MAPS,
            "compound_donor": COMPOUND_DONOR,
        },
        outputs={"dataset_facts": out_path},
        params={"boundary_sweep": list(BOUNDARY_SWEEP), "adopted_boundary": ADOPTED_BOUNDARY},
        notes=(
            "Verifies ADR-015 (canonical file and its disagreement with compound.csv), "
            "ADR-016 (evidence-source confound) and ADR-017 (duplicates and stereochemistry). "
            "The source-prior AUROC is reported as a range over boundary choices plus an "
            "independent plate-membership assignment, because the workbook carries no "
            "source column and a single-boundary number would be an artefact of a guess."
        ),
    )

    # ---- summary --------------------------------------------------------
    print(f"rows {facts['n_rows']}  unique structures {facts['n_unique_structures']}  "
          f"stereo-stripped {facts['n_unique_structures_stereo_stripped']}")
    print(f"duplicate rows {facts['n_duplicate_rows']}  "
          f"conflicting exact structures {facts['n_conflicting_exact_structures']}")
    print(f"stereo groups >1 {facts['n_stereo_groups_multi']}  "
          f"conflicting {facts['n_conflicting_stereo_groups']}")
    print("\nevidence-source prior AUROC")
    print(f"  full positional sweep (rows {BOUNDARY_SWEEP.start}-{BOUNDARY_SWEEP.stop - 1}): "
          f"{facts['source_prior_auroc_min']:.4f} - {facts['source_prior_auroc_max']:.4f}")
    print(f"  plausible boundaries (>= {PLAUSIBLE_MIN_BOUNDARY}): "
          f"{facts['source_prior_auroc_min_plausible']:.4f} - "
          f"{facts['source_prior_auroc_max_plausible']:.4f}")
    print(f"  ruled out (a Biolog negative lands in the Fitness block): "
          f"{facts['boundaries_ruled_out_by_negative_in_fitness_block']}")
    pm = facts["plate_membership"]
    print(f"  independent plate-membership assignment:  {pm['source_prior_auroc']:.4f}")
    print(f"  adopted (boundary {ADOPTED_BOUNDARY}): {facts['adopted']['source_prior_auroc']:.4f}  "
          f"(biolog n={facts['adopted']['n_biolog']}, fitness n={facts['adopted']['n_fitness']})")
    print(f"  Fitness Browser prevalence is 1.000 at every plausible boundary: "
          f"{facts['fitness_prevalence_is_one_at_plausible_boundaries']}")
    print(f"\nlabel conflicts with compound.csv: {facts['n_label_conflicts_with_donor']} "
          f"of {facts['n_structures_shared_with_donor']} shared structures")
    print(f"  {', '.join(facts['label_conflict_compounds'])}")
    print(f"\nwrote {out_path.relative_to(Path(__file__).resolve().parents[3])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
