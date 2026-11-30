#!/usr/bin/env python
"""Stereochemistry audit and the stereo-blind error floor.

Serves: sdd/specs/029-putida-tanimoto-chemspace TG-02 (FR-013 … FR-015; CK-05, CK-10 … CK-12).

Why it exists
-------------
Default Morgan fingerprints, most RDKit 2D descriptors and a D-MPNN without chiral atom
features cannot tell D- from L-. Where two stereoisomers carry opposite labels, any such model
must give both the same score, so part of its error is forced by the representation, not by
the biology. This script measures that floor so a stereo-blind model's score is read against
its true ceiling rather than against 1.0.

The ceiling is the Bayes-optimal performance of a scorer that is constant within each
stereo-collapsed group (``structure_key_flat``): score each compound by its group's positive
fraction. That ordering maximises AUROC among group-constant scorers (it sorts groups by
likelihood ratio), and predicting each group's majority label maximises accuracy. Both are
reproducible by hand from the per-group counts this script publishes.

Outputs
-------
out/audit_stereo_groups.csv     every multi-member stereo group, per variant, with names
out/stereo_blind_ceiling.json   the ceiling per variant + the counts it is derived from
out/activity_cliffs.csv         stereo-only pairs with opposite labels (FR-015)

Usage:
    python analysis/putida/scripts/02_audit_labels.py [--variant all|combined|biolog_only]
"""

from __future__ import annotations

import argparse
import itertools
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score, roc_auc_score

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import OUT_DIR, write_dataframe, write_manifest, write_text  # noqa: E402
from _common import out_path  # noqa: E402  (ADR-034 version resolver)

VARIANTS = ("combined", "biolog_only")


def audit_variant(name: str) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    ds = pd.read_csv(out_path(f"dataset_{name}.csv"))

    # CK-05 / NFR-002: the emitted variant must hold no contradictory exact structure
    n_contra = int((ds.groupby("smiles_canonical").activity.nunique() > 1).sum())
    if n_contra:
        raise SystemExit(f"CK-05 FAIL: {n_contra} contradictory structures in {name}")

    g = ds.groupby("structure_key_flat")
    sizes = g.activity.transform("size")
    multi = ds[sizes > 1].copy()
    groups = (
        multi.groupby("structure_key_flat", sort=True)
        .agg(
            n_members=("activity", "size"),
            n_pos=("activity", "sum"),
            members=("smiles_canonical", lambda v: " | ".join(v)),
            names=("compound_name", lambda v: " | ".join(map(str, v))),
            labels=("activity", lambda v: ",".join(map(str, v))),
            evidence_groups=("evidence_group", lambda v: ",".join(v)),
        )
        .reset_index()
    )
    groups["n_neg"] = groups.n_members - groups.n_pos
    groups["conflicting"] = (groups.n_pos > 0) & (groups.n_neg > 0)
    groups.insert(0, "variant", name)

    # activity cliffs: stereo-only pairs (same flat key, different isomeric SMILES) with
    # opposite labels
    cliffs = []
    for key, sub in multi.groupby("structure_key_flat", sort=True):
        for a, b in itertools.combinations(sub.itertuples(index=False), 2):
            if a.activity != b.activity:
                pos, neg = (a, b) if a.activity == 1 else (b, a)
                cliffs.append(dict(
                    variant=name, structure_key_flat=key,
                    smiles_positive=pos.smiles_canonical, name_positive=pos.compound_name,
                    smiles_negative=neg.smiles_canonical, name_negative=neg.compound_name,
                    evidence_positive=pos.evidence_group, evidence_negative=neg.evidence_group,
                ))
    cliffs = pd.DataFrame(cliffs)

    # Bayes-optimal stereo-blind ceiling
    y = ds.activity.to_numpy()
    frac = g.activity.transform("mean").to_numpy()
    majority_correct = g.activity.agg(lambda v: max(v.sum(), len(v) - v.sum())).sum()
    conflicting = groups[groups.conflicting]
    ceiling = dict(
        variant=name,
        n=int(len(ds)),
        n_pos=int(y.sum()),
        prevalence=round(float(y.mean()), 4),
        n_flat_groups=int(ds.structure_key_flat.nunique()),
        n_multi_member_groups=int(len(groups)),
        n_conflicting_groups=int(len(conflicting)),
        n_compounds_in_conflicting_groups=int(conflicting.n_members.sum()),
        conflicting_group_counts=[
            dict(structure_key_flat=r.structure_key_flat, n_pos=int(r.n_pos), n_neg=int(r.n_neg),
                 names=r.names)
            for r in conflicting.itertuples()
        ],
        ceiling_auroc=round(float(roc_auc_score(y, frac)), 4),
        ceiling_auprc=round(float(average_precision_score(y, frac)), 4),
        ceiling_accuracy=round(float(majority_correct / len(ds)), 4),
        forced_errors=int(len(ds) - majority_correct),
        derivation=(
            "Score each compound by the positive fraction of its structure_key_flat group "
            "(Bayes-optimal for any scorer constant within a group). Accuracy ceiling = "
            "(N - sum over conflicting groups of min(n_pos, n_neg)) / N. AUROC ceiling: every "
            "pos/neg pair is ordered correctly except pairs inside the same conflicting group, "
            "which tie (0.5), and pairs across groups ordered by group fraction."
        ),
    )
    return groups, cliffs, ceiling


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--variant", default="all", choices=("all",) + VARIANTS)
    args = ap.parse_args()
    names = VARIANTS if args.variant == "all" else (args.variant,)

    all_groups, all_cliffs, ceilings = [], [], {}
    for name in names:
        groups, cliffs, ceiling = audit_variant(name)
        all_groups.append(groups)
        all_cliffs.append(cliffs)
        ceilings[name] = ceiling
        print(f"CK-05 {name}: 0 contradictory exact structures (PASS)")
        print(f"  stereo groups >1 member: {ceiling['n_multi_member_groups']}, conflicting: "
              f"{ceiling['n_conflicting_groups']} ({ceiling['n_compounds_in_conflicting_groups']} compounds)")
        print(f"  stereo-blind ceiling: AUROC {ceiling['ceiling_auroc']}  AUPRC "
              f"{ceiling['ceiling_auprc']}  accuracy {ceiling['ceiling_accuracy']}  "
              f"forced errors {ceiling['forced_errors']}/{ceiling['n']}")
        for c in ceiling["conflicting_group_counts"]:
            print(f"    +{c['n_pos']}/-{c['n_neg']}  {c['names']}")

    groups = pd.concat(all_groups, ignore_index=True)
    cliffs = pd.concat(all_cliffs, ignore_index=True)
    if cliffs.empty:
        raise SystemExit("CK-12 FAIL: no activity cliffs found")
    paths = {
        "audit_stereo_groups": write_dataframe(groups, out_path("audit_stereo_groups.csv")),
        "activity_cliffs": write_dataframe(cliffs, out_path("activity_cliffs.csv")),
        "stereo_blind_ceiling": write_text(
            out_path("stereo_blind_ceiling.json"), json.dumps(ceilings, indent=2, ensure_ascii=False) + "\n"),
    }
    write_manifest(
        "02_audit_labels",
        inputs={f"dataset_{n}": out_path(f"dataset_{n}.csv") for n in names},
        outputs=paths,
        notes="Stereo-blind Bayes-optimal ceiling per variant (FR-014); activity cliffs (FR-015).",
    )
    print(f"activity cliffs: {len(cliffs)} pairs")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
