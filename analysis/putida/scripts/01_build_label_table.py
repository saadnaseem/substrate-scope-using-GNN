#!/usr/bin/env python
"""Build the canonical *P. putida* label table and its two modelling variants.

Serves: sdd/specs/029-putida-tanimoto-chemspace TG-01 (FR-001 … FR-012, NFR-001…NFR-003).
This is FP.0: every model in Phase P reads what this script writes, and nothing else.

Why it exists
-------------
The label file ``activity_putida.csv`` carries ``SMILES, ACTIVITY`` and nothing else. The
evidence source -- Biolog PM1/PM2A, or the Fitness Browser (RB-TnSeq), which records only
conditions in which the organism grew and so cannot contain a negative -- was stripped. So
were the compound names. Both live in the raw workbook.

Provenance is recovered **row by row** (ADR-023). A sequence alignment shows the label file
is the workbook's SMILES-bearing rows with exactly ten rows deleted and nothing changed or
reordered, so each label row maps to exactly one workbook row. A join on canonical SMILES
would not: 25 structures appear in both evidence blocks, and a first-occurrence join assigns
the Fitness-Browser copy to Biolog. That is the error ADR-023 corrects.

The Biolog block is workbook rows 0-177: row 177 is 3-Hydroxy-2-Butanone, PM2A well H12, the
final well of the final Biolog plate (``PM data/pm_plate_maps.csv``). The script re-checks
this against the plate map at run time rather than trusting the constant.

Outputs (all under ``analysis/putida/out/``)
--------------------------------------------
labels_putida.csv           one row per label row (261), full provenance (FR-010)
dataset_combined.csv        one row per structure; contradictory structures dropped
dataset_biolog_only.csv     the same code path over Biolog rows only (FR-009)
attrition_putida.csv        every step from the workbook to each modelling table (FR-008)
audit_label_conflicts.csv   exact-structure conflicts and inter-file conflicts (FR-006, FR-011)
manifest_01_build_label_table.json

Usage:
    python analysis/putida/scripts/01_build_label_table.py [--check-schema]
"""

from __future__ import annotations

import argparse
import difflib
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from rdkit import Chem, RDLogger

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import (  # noqa: E402
    CANONICAL_LABELS,
    COMPOUND_DONOR,
    OUT_DIR,
    PM_PLATE_MAPS,
    RAW_WORKBOOK,
    file_hash,
    write_dataframe,
    write_manifest,
)
from _common import out_path  # noqa: E402  (ADR-034 version resolver)

RDLogger.DisableLog("rdApp.*")

#: First workbook row (0-based, after dropping rows without SMILES) of the Fitness Browser
#: block. Evidence: row 177 is the last PM2A well (H12); see module docstring and ADR-023.
FITNESS_BLOCK_START = 178

#: The compound that must sit in the last Biolog row, and the plate/well it occupies.
LAST_BIOLOG_COMPOUND = ("3-Hydroxy-2-Butanone", "PM2A", "H12")

LABEL_COLUMNS = [
    "inchikey",
    "smiles_canonical",
    "structure_key_flat",
    "compound_name",
    "activity",
    "evidence_source",
    "variant_membership",
    "name_source",
    "provenance_ref",
]

DATASET_COLUMNS = [
    "inchikey",
    "smiles_canonical",
    "structure_key_flat",
    "compound_name",
    "activity",
    "evidence_group",
    "n_label_rows",
    "provenance_ref",
]


class BuildError(RuntimeError):
    """A condition under which the table must not be emitted (spec 029 §8)."""


# ---------------------------------------------------------------- chemistry


def _mol(smiles: str, where: str) -> Chem.Mol:
    mol = Chem.MolFromSmiles(smiles) if isinstance(smiles, str) else None
    if mol is None:
        raise BuildError(f"FR-004: SMILES does not parse ({where}): {smiles!r}")
    return mol


def canonical_isomeric(smiles: str, where: str) -> str:
    return Chem.MolToSmiles(_mol(smiles, where), isomericSmiles=True)


def flat_key(smiles: str, where: str) -> str:
    """Stereochemistry-stripped canonical SMILES (FR-005, ADR-009, ADR-017)."""
    return Chem.MolToSmiles(_mol(smiles, where), isomericSmiles=False)


def inchikey(smiles: str, where: str) -> str:
    key = Chem.MolToInchiKey(_mol(smiles, where))
    if not key:
        raise BuildError(f"FR-004: no InChIKey ({where}): {smiles!r}")
    return key


def _norm_name(name: object) -> str:
    return re.sub(r"[^a-z0-9]", "", str(name).lower())


# ---------------------------------------------------------------- provenance


def align_rows(workbook_smiles: list[str], label_smiles: list[str]) -> dict[int, int]:
    """Map each label row to its workbook row by sequence alignment.

    Aborts unless the alignment consists only of matches and workbook-side deletions -- i.e.
    the label file is an ordered subset of the workbook. Any substitution or insertion means
    the row-wise join is not exact and must not be used (FR-002).
    """
    sm = difflib.SequenceMatcher(a=workbook_smiles, b=label_smiles, autojunk=False)
    mapping: dict[int, int] = {}
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            for k in range(i2 - i1):
                mapping[j1 + k] = i1 + k
        elif tag != "delete":
            raise BuildError(
                f"FR-002: label file is not an ordered subset of the workbook "
                f"({tag} at workbook {i1}:{i2}, labels {j1}:{j2}); row-wise join is not exact"
            )
    return mapping


def confirm_block_boundary(workbook: pd.DataFrame) -> str:
    """Check the boundary against the PM plate map; return the confirmation sentence."""
    name, plate, well = LAST_BIOLOG_COMPOUND
    last_biolog = workbook.loc[FITNESS_BLOCK_START - 1, "Chemical Name"]
    if _norm_name(last_biolog) != _norm_name(name):
        raise BuildError(
            f"FR-002: expected {name!r} as the last Biolog row ({FITNESS_BLOCK_START - 1}), "
            f"found {last_biolog!r}"
        )
    plates = pd.read_csv(PM_PLATE_MAPS)
    hit = plates[(plates.plate_id == plate) & (plates.well == well)]
    if hit.empty or _norm_name(hit.compound.iloc[0]) != _norm_name(name):
        raise BuildError(f"FR-002: plate map does not place {name!r} at {plate} {well}")
    test_wells = plates[(plates.plate_id == plate) & (plates.well_type == "test")]
    if well != sorted(test_wells.well)[-1]:
        raise BuildError(f"FR-002: {plate} {well} is not the plate's final test well")
    return (
        f"boundary confirmed: workbook row {FITNESS_BLOCK_START - 1} is {last_biolog!r} = "
        f"{plate} {well}, the final test well of the final Biolog plate; rows "
        f">= {FITNESS_BLOCK_START} are the Fitness Browser block"
    )


def load_rows() -> tuple[pd.DataFrame, pd.DataFrame, str]:
    """Return (label rows with provenance, workbook rows deleted from the label file, note)."""
    labels = pd.read_csv(CANONICAL_LABELS, encoding="utf-8-sig")  # FR-001: sole label authority
    workbook = pd.read_excel(RAW_WORKBOOK).dropna(subset=["SMILES"]).reset_index(drop=True)

    boundary_note = confirm_block_boundary(workbook)
    mapping = align_rows(workbook.SMILES.tolist(), labels.SMILES.tolist())
    if len(mapping) != len(labels):  # NFR-001
        raise BuildError(f"FR-002: provenance recovered for {len(mapping)}/{len(labels)} rows")

    rows = labels.rename(columns={"SMILES": "smiles_raw", "ACTIVITY": "activity"}).copy()
    rows["label_row"] = rows.index
    rows["workbook_row"] = rows.label_row.map(mapping)
    wb_activity = workbook.loc[rows.workbook_row, "ACTIVITY"].to_numpy()
    if not np.array_equal(wb_activity.astype(int), rows.activity.to_numpy()):
        raise BuildError("FR-002: aligned rows disagree on ACTIVITY")
    rows["evidence_source"] = np.where(
        rows.workbook_row < FITNESS_BLOCK_START, "biolog", "fitness_browser"
    )
    rows["workbook_name"] = workbook.loc[rows.workbook_row, "Chemical Name"].to_numpy()

    deleted_idx = sorted(set(workbook.index) - set(mapping.values()))
    deleted = workbook.loc[deleted_idx, ["SMILES", "ACTIVITY", "Chemical Name"]].copy()
    deleted["workbook_row"] = deleted_idx
    deleted["evidence_source"] = np.where(
        deleted.workbook_row < FITNESS_BLOCK_START, "biolog", "fitness_browser"
    )
    return rows, deleted, boundary_note


def attach_chemistry(rows: pd.DataFrame) -> pd.DataFrame:
    where = [f"label row {i}" for i in rows.label_row]
    rows["smiles_canonical"] = [canonical_isomeric(s, w) for s, w in zip(rows.smiles_raw, where)]
    rows["structure_key_flat"] = [flat_key(s, w) for s, w in zip(rows.smiles_raw, where)]
    rows["inchikey"] = [inchikey(s, w) for s, w in zip(rows.smiles_raw, where)]
    return rows


def attach_names(rows: pd.DataFrame) -> pd.DataFrame:
    """FR-003: workbook name first, ``compound.csv`` as a fallback, never a label source."""
    donor = pd.read_csv(COMPOUND_DONOR)
    donor["smiles_canonical"] = [
        Chem.MolToSmiles(m) if (m := Chem.MolFromSmiles(s)) is not None else None
        for s in donor.SMILES.astype(str)
    ]
    donor_names = donor.dropna(subset=["smiles_canonical"]).drop_duplicates("smiles_canonical")
    donor_names = donor_names.set_index("smiles_canonical").compound

    wb_name = rows.workbook_name.astype("string").str.strip()
    has_wb = wb_name.notna() & (wb_name != "")
    fallback = rows.smiles_canonical.map(donor_names)
    rows["compound_name"] = np.where(has_wb, wb_name, fallback)
    rows["name_source"] = np.select(
        [has_wb, fallback.notna()], ["workbook", "compound_csv"], default="none"
    )
    rows.loc[rows.name_source == "none", "compound_name"] = pd.NA
    return rows


# ---------------------------------------------------------------- deduplication


def collapse(rows: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, dict[str, int]]:
    """One row per exact structure; contradictory structures are dropped (FR-006, FR-007).

    Returns (dataset, dropped conflict rows, counts). Voting or max-ing a contradiction would
    fabricate a label the assay never produced (ADR-008, ``tech-stack.md`` §7.15).
    """
    grouped = rows.groupby("smiles_canonical", sort=True)
    n_labels = grouped.activity.transform("nunique")
    conflict_rows = rows[n_labels > 1].copy()
    kept = rows[n_labels == 1]

    def _join(values: pd.Series) -> str:
        return " | ".join(dict.fromkeys(str(v) for v in values if pd.notna(v)))

    def _group(sources: pd.Series) -> str:
        s = set(sources)
        return "both" if len(s) > 1 else s.pop()

    dataset = (
        kept.groupby("smiles_canonical", sort=True)
        .agg(
            inchikey=("inchikey", "first"),
            structure_key_flat=("structure_key_flat", "first"),
            compound_name=("compound_name", _join),
            activity=("activity", "first"),
            evidence_group=("evidence_source", _group),
            n_label_rows=("activity", "size"),
            provenance_ref=("provenance_ref", lambda v: ";".join(v)),
        )
        .reset_index()
    )
    dataset["compound_name"] = dataset.compound_name.replace("", pd.NA)
    dataset = dataset.sort_values("inchikey", kind="stable").reset_index(drop=True)[DATASET_COLUMNS]
    counts = {
        "rows_in": int(len(rows)),
        "structures_in": int(rows.smiles_canonical.nunique()),
        "conflict_structures": int(conflict_rows.smiles_canonical.nunique()),
        "conflict_rows": int(len(conflict_rows)),
        "agreeing_duplicate_rows_collapsed": int(len(kept) - len(dataset)),
        "structures_out": int(len(dataset)),
    }
    return dataset, conflict_rows, counts


# ---------------------------------------------------------------- main


def inter_file_conflicts(rows: pd.DataFrame) -> pd.DataFrame:
    """FR-011: structures whose label differs between the canonical file and ``compound.csv``.

    Reported, never reconciled: the canonical file governs (ADR-015).
    """
    donor = pd.read_csv(COMPOUND_DONOR)
    donor["smiles_canonical"] = [
        Chem.MolToSmiles(m) if (m := Chem.MolFromSmiles(s)) is not None else None
        for s in donor.SMILES.astype(str)
    ]
    donor = donor.dropna(subset=["smiles_canonical"])
    merged = rows.merge(
        donor[["smiles_canonical", "activity", "compound"]].rename(
            columns={"activity": "activity_compound_csv", "compound": "name_compound_csv"}
        ),
        on="smiles_canonical",
    )
    bad = merged[merged.activity != merged.activity_compound_csv]
    out = (
        bad.groupby("smiles_canonical", sort=True)
        .agg(
            compound_name=("compound_name", lambda v: " | ".join(dict.fromkeys(map(str, v)))),
            name_compound_csv=("name_compound_csv", "first"),
            activity_canonical=("activity", lambda v: ",".join(map(str, v))),
            evidence_sources=("evidence_source", lambda v: ",".join(v)),
            activity_compound_csv=("activity_compound_csv", "first"),
            provenance_ref=("provenance_ref", lambda v: ";".join(dict.fromkeys(v))),
        )
        .reset_index()
    )
    out.insert(0, "conflict_type", "inter_file_vs_compound_csv")
    return out


def build(args: argparse.Namespace) -> int:
    rows, deleted, boundary_note = load_rows()
    rows = attach_chemistry(rows)
    rows["provenance_ref"] = [
        f"label_row={a};workbook_row={b}" for a, b in zip(rows.label_row, rows.workbook_row)
    ]
    rows = attach_names(rows)

    # one code path, two variants (FR-009)
    variants = {
        "combined": rows,
        "biolog_only": rows[rows.evidence_source == "biolog"],
    }
    datasets, conflicts, counts = {}, [], {}
    for name, sub in variants.items():
        ds, dropped, c = collapse(sub)
        datasets[name], counts[name] = ds, c
        if not dropped.empty:
            d = (
                dropped.groupby("smiles_canonical", sort=True)
                .agg(
                    compound_name=("compound_name", lambda v: " | ".join(map(str, v))),
                    activity_canonical=("activity", lambda v: ",".join(map(str, v))),
                    evidence_sources=("evidence_source", lambda v: ",".join(v)),
                    provenance_ref=("provenance_ref", lambda v: ";".join(v)),
                )
                .reset_index()
            )
            d.insert(0, "conflict_type", f"exact_structure_dropped_from_{name}")
            conflicts.append(d)
        # NFR-002: zero contradictory structures in any emitted variant
        if ds.groupby("smiles_canonical").activity.nunique().max() > 1:
            raise BuildError(f"NFR-002: contradictory structure survived in {name}")

    # membership per label row
    member = {name: set(ds.smiles_canonical) for name, ds in datasets.items()}

    def _membership(r: pd.Series) -> str:
        tags = [n for n in ("combined", "biolog_only") if r.smiles_canonical in member[n]
                and (n == "combined" or r.evidence_source == "biolog")]
        return ";".join(tags) if tags else "dropped:conflicting_label"

    rows["variant_membership"] = rows.apply(_membership, axis=1)
    labels_out = rows[LABEL_COLUMNS].copy()

    conflict_table = pd.concat(conflicts + [inter_file_conflicts(rows)], ignore_index=True)

    # attrition (FR-008)
    att = [
        dict(step=0, variant="all", stage="workbook rows with a SMILES", n_rows=len(deleted) + len(rows),
             n_structures=np.nan, reason="raw workbook, rows lacking SMILES removed"),
        dict(step=1, variant="all", stage="rows in activity_putida.csv", n_rows=len(rows),
             n_structures=rows.smiles_canonical.nunique(),
             reason=f"{len(deleted)} workbook rows absent from the canonical label file "
                    f"(pre-existing; not removed here): "
                    + "; ".join(f"{n} [{s}]" for n, s in zip(deleted["Chemical Name"], deleted.evidence_source))),
        dict(step=2, variant="all", stage="SMILES parse + canonicalise", n_rows=len(rows),
             n_structures=rows.smiles_canonical.nunique(), reason="0 parse failures (FR-004 aborts otherwise)"),
    ]
    for name in ("combined", "biolog_only"):
        c = counts[name]
        att += [
            dict(step=3, variant=name, stage="rows in scope", n_rows=c["rows_in"],
                 n_structures=c["structures_in"],
                 reason="all rows" if name == "combined" else
                 f"evidence_source == biolog ({len(rows) - c['rows_in']} Fitness Browser rows excluded)"),
            dict(step=4, variant=name, stage="drop contradictory structures", n_rows=c["rows_in"] - c["conflict_rows"],
                 n_structures=c["structures_in"] - c["conflict_structures"],
                 reason=f"{c['conflict_structures']} structures ({c['conflict_rows']} rows) carry both labels; dropped, never voted"),
            dict(step=5, variant=name, stage="collapse agreeing duplicates", n_rows=c["structures_out"],
                 n_structures=c["structures_out"],
                 reason=f"{c['agreeing_duplicate_rows_collapsed']} duplicate rows with identical labels collapsed"),
            dict(step=6, variant=name, stage="modelling table", n_rows=c["structures_out"],
                 n_structures=c["structures_out"],
                 reason=f"prevalence {datasets[name].activity.mean():.4f}; "
                        + ", ".join(f"{g}={n}" for g, n in datasets[name].evidence_group.value_counts().sort_index().items())),
        ]
    attrition = pd.DataFrame(att)

    paths = {
        "labels": write_dataframe(labels_out, out_path("labels_putida.csv")),
        "dataset_combined": write_dataframe(datasets["combined"], out_path("dataset_combined.csv")),
        "dataset_biolog_only": write_dataframe(datasets["biolog_only"], out_path("dataset_biolog_only.csv")),
        "attrition": write_dataframe(attrition, out_path("attrition_putida.csv")),
        "audit_label_conflicts": write_dataframe(conflict_table, out_path("audit_label_conflicts.csv")),
    }
    write_manifest(
        "01_build_label_table",
        inputs={"canonical_labels": CANONICAL_LABELS, "raw_workbook": RAW_WORKBOOK,
                "pm_plate_maps": PM_PLATE_MAPS, "compound_donor": COMPOUND_DONOR},
        outputs=paths,
        params={"fitness_block_start": FITNESS_BLOCK_START, "join": "row-wise sequence alignment"},
        notes=boundary_note + ". Evidence source recovered row-wise (ADR-023).",
    )

    # ---- report ---------------------------------------------------------
    print(boundary_note)
    print(f"provenance recovered for {len(rows)}/{len(rows)} label rows (NFR-001)")
    print("evidence source (rows):", rows.evidence_source.value_counts().to_dict(),
          "prevalence", rows.groupby("evidence_source").activity.mean().round(4).to_dict())
    print("name_source:", rows.name_source.value_counts().to_dict())
    for name, ds in datasets.items():
        print(f"{name:12s} n={len(ds)} prevalence={ds.activity.mean():.4f} "
              f"groups={ds.evidence_group.value_counts().to_dict()} counts={counts[name]}")
    print(f"inter-file conflicts (FR-011): {(conflict_table.conflict_type == 'inter_file_vs_compound_csv').sum()}")
    for name, p in paths.items():
        print(f"  {file_hash(p)[:16]}  {p.name}")

    if args.check_schema:  # CK-01
        missing = [c for c in LABEL_COLUMNS if c not in labels_out.columns]
        assert not missing, f"missing columns {missing}"
        assert labels_out[["inchikey", "smiles_canonical", "structure_key_flat",
                           "evidence_source"]].notna().all().all()
        print("CK-01 schema check: PASS — every contracted column present; labels from activity_putida.csv only")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check-schema", action="store_true")
    try:
        return build(ap.parse_args())
    except BuildError as exc:
        print(f"ABORT: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
