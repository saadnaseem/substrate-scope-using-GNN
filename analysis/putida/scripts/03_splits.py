#!/usr/bin/env python
"""Seeded, hashed, committed repeated 5x5 folds for every Phase P model, plus leakage.

Serves: sdd/specs/029-putida-tanimoto-chemspace TG-03 (FR-017 … FR-022, FR-039, FR-039a,
NFR-004; CK-14 … CK-18). Ported from ``analysis/sacc/scripts/03_splits.py`` and generalised.

Four split types, each repeated 5 times with 5 stratified folds:

random            StratifiedGroupKFold on ``structure_key_flat``. **Primary** (FR-017a).
scaffold          Group = Bemis-Murcko scaffold, the empty scaffold included as one group.
                  ~2/3 of this library is acyclic, so this is a ring/no-ring partition; the
                  caveat is a field in the manifest, not just prose (FR-019).
class_holdout     Group = SMARTS chemical class, so whole classes are held out.
tanimoto_cluster  Group = average-linkage cluster on the ECFP4 Tanimoto distance matrix,
                  cut at distance ``CLUSTER_DISTANCE`` -- the substantive leakage stress
                  test (FR-017b).

Every split is group-aware with ``structure_key_flat`` nested inside its group, so
stereoisomers never straddle train and test (FR-018); this is asserted, not assumed.

Leakage (FR-020, ``tech-stack.md`` §7.16) is measured per fold with Morgan r=2, 2048-bit,
chirality-blind fingerprints -- the fingerprint is named in the report.

Usage:
    python analysis/putida/scripts/03_splits.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from rdkit import Chem, DataStructs, RDLogger
from rdkit.Chem import rdFingerprintGenerator
from rdkit.Chem.Scaffolds import MurckoScaffold
from scipy.cluster.hierarchy import fcluster, linkage
from scipy.spatial.distance import squareform
from sklearn.model_selection import StratifiedGroupKFold

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import (  # noqa: E402
    N_FOLDS,
    N_REPEATS,
    OUT_DIR,
    PRIMARY_SPLIT,
    SPLIT_TYPES,
    VARIANTS,
    file_hash,
    write_dataframe,
    write_manifest,
    write_text,
)
from _common import out_path  # noqa: E402  (ADR-034 version resolver)

RDLogger.DisableLog("rdApp.*")

SEED = 20261011  # base seed; repeat r uses SEED + r. Recorded in the manifest.
CLUSTER_DISTANCE = 0.65  # average-linkage cut on 1 - Tanimoto (ECFP4); recorded
LEAKAGE_FP = "Morgan radius 2, 2048 bits, binary, includeChirality=False"

# Coarse classes, first match wins, most specific first. Each class is a LIST of SMARTS --
# never comma-join alternatives (SMARTS uses commas inside brackets as OR; see the sacc port).
CLASS_SMARTS: list[tuple[str, list[str]]] = [
    ("phosphate", ["[#15]"]),
    ("sulfur_species", ["[#16]"]),
    ("nucleoside", ["c1ncnc2[nH0,nH1]cnc12", "C1=CN(C(=O)NC1=O)", "[#7]1~[#6]~[#7]~[#6](~[#8])~[#6]~[#6]1"]),
    ("aromatic", ["a"]),
    ("amino_acid", ["[NX3;H1,H2;!$(NC=O)][CX4][CX3](=O)[OX2H1,OX1H0-]",
                    "[NX3;H1;R][CX4;R][CX3](=O)[OX2H1,OX1H0-]"]),
    ("amine_amide", ["[NX3;!$(N-[OX2])]", "[NX4+]"]),
    ("sugar", ["[OX2;r5,r6]([CX4])[CX4][OX2H]", "[CX3H1](=O)[CX4]([OX2H])[CX4][OX2H]",
               "[CX4]([OX2H])[CX3](=O)[CX4]([OX2H])[CX4][OX2H]"]),
    ("carboxylic_acid", ["[CX3](=O)[OX2H1,OX1H0-]"]),
    ("polyol", ["[CX4]([OX2H])[CX4][OX2H]", "[CX4]([OX2H])[CX4][CX4][OX2H]"]),
    ("alcohol_carbonyl", ["[OX2H]", "[CX3]=O"]),
]
_COMPILED = [(n, [Chem.MolFromSmarts(s) for s in pats]) for n, pats in CLASS_SMARTS]
for _n, _p in _COMPILED:
    if any(p is None for p in _p):
        raise ValueError(f"class {_n!r} has an unparseable SMARTS")

_MORGAN = rdFingerprintGenerator.GetMorganGenerator(radius=2, fpSize=2048, includeChirality=False)


def chem_class(smiles: str) -> str:
    mol = Chem.MolFromSmiles(smiles)
    for name, pats in _COMPILED:
        if any(mol.HasSubstructMatch(p) for p in pats):
            return name
    return "other"


def murcko(smiles: str) -> str:
    """Stereo-blind Bemis-Murcko scaffold: ring stereocentres must not split a stereo group."""
    scaf = MurckoScaffold.GetScaffoldForMol(Chem.MolFromSmiles(smiles))
    return Chem.MolToSmiles(scaf, isomericSmiles=False)


def bit_fps(smiles: list[str]):
    return [_MORGAN.GetFingerprint(Chem.MolFromSmiles(s)) for s in smiles]


def tanimoto_matrix(fps) -> np.ndarray:
    n = len(fps)
    sim = np.zeros((n, n))
    for i in range(n):
        sim[i] = DataStructs.BulkTanimotoSimilarity(fps[i], fps)
    return sim


def annotate(ds: pd.DataFrame, sim: np.ndarray) -> pd.DataFrame:
    out = ds.copy()
    out["scaffold"] = out.smiles_canonical.map(murcko)
    out["ring_containing"] = out.scaffold != ""
    out["subgroup_ring"] = np.where(out.ring_containing, "ring_containing", "acyclic")
    out["chem_class"] = out.smiles_canonical.map(chem_class)
    dist = np.clip(1.0 - sim, 0.0, 1.0)
    np.fill_diagonal(dist, 0.0)
    Z = linkage(squareform(dist, checks=False), method="average")
    out["tanimoto_cluster"] = fcluster(Z, t=CLUSTER_DISTANCE, criterion="distance")
    return out


def group_key(ann: pd.DataFrame, split_type: str) -> pd.Series:
    if split_type == "random":
        return ann.structure_key_flat
    if split_type == "scaffold":
        return "scaf:" + ann.scaffold
    if split_type == "class_holdout":
        return "class:" + ann.chem_class
    if split_type == "tanimoto_cluster":
        return "clus:" + ann.tanimoto_cluster.astype(str)
    raise ValueError(split_type)


def make_folds(ann: pd.DataFrame, groups: pd.Series, seed: int) -> np.ndarray:
    fold = np.full(len(ann), -1, dtype=int)
    sgkf = StratifiedGroupKFold(n_splits=N_FOLDS, shuffle=True, random_state=seed)
    for k, (_, te) in enumerate(sgkf.split(ann, ann.activity, groups)):
        fold[te] = k
    assert (fold >= 0).all()
    return fold


def check_stereo_nesting(ann: pd.DataFrame, fold: np.ndarray, label: str) -> None:
    """CK-15: no structure_key_flat group spans two folds."""
    spans = pd.Series(fold).groupby(ann.structure_key_flat.to_numpy()).nunique()
    if (spans > 1).any():
        raise SystemExit(f"CK-15 FAIL: {label}: {int((spans > 1).sum())} stereo groups straddle folds")


def leakage_rows(ann, sim, fold, variant, split_type, repeat, seed):
    y = ann.activity.to_numpy()
    rows = []
    for k in range(N_FOLDS):
        te = np.where(fold == k)[0]
        tr = np.where(fold != k)[0]
        mx = sim[np.ix_(te, tr)].max(axis=1)
        rows.append(dict(
            variant=variant, split_type=split_type, repeat=repeat, seed=seed, fold=k,
            n_test=len(te), n_train=len(tr),
            test_prevalence=round(float(y[te].mean()), 4),
            train_prevalence=round(float(y[tr].mean()), 4),
            single_class_test=bool(len(set(y[te])) < 2),
            single_class_train=bool(len(set(y[tr])) < 2),
            frac_ge_0_999=round(float((mx >= 0.999).mean()), 4),
            frac_ge_0_7=round(float((mx >= 0.7).mean()), 4),
            median_max_tanimoto=round(float(np.median(mx)), 4),
            fingerprint=LEAKAGE_FP,
        ))
    return rows


def main() -> int:
    manifest = {
        "base_seed": SEED, "repeat_seeds": [SEED + r for r in range(N_REPEATS)],
        "n_repeats": N_REPEATS, "n_folds": N_FOLDS, "primary_split": PRIMARY_SPLIT,
        "split_types": list(SPLIT_TYPES), "cluster_distance": CLUSTER_DISTANCE,
        "leakage_fingerprint": LEAKAGE_FP, "datasets": {}, "files": {},
    }
    leak, annotations = [], []
    outputs = {}
    for variant in VARIANTS:
        ds_path = out_path(f"dataset_{variant}.csv")
        ds = pd.read_csv(ds_path)
        sim = tanimoto_matrix(bit_fps(ds.smiles_canonical.tolist()))
        ann = annotate(ds, sim)
        acyclic = float((~ann.ring_containing).mean())
        manifest["datasets"][variant] = dict(
            sha256=file_hash(ds_path), n=len(ds), prevalence=round(float(ds.activity.mean()), 4),
            acyclic_fraction=round(acyclic, 4),
            n_scaffold_groups=int(ann.scaffold.nunique()),
            n_class_groups=int(ann.chem_class.nunique()),
            n_tanimoto_clusters=int(ann.tanimoto_cluster.nunique()),
        )
        a = ann.copy()
        a.insert(0, "variant", variant)
        annotations.append(a)

        for split_type in SPLIT_TYPES:
            groups = group_key(ann, split_type)
            cols = {}
            for r in range(N_REPEATS):
                seed = SEED + r
                fold = make_folds(ann, groups, seed)
                check_stereo_nesting(ann, fold, f"{variant}/{split_type}/r{r}")
                cols[f"fold_r{r}"] = fold
                leak += leakage_rows(ann, sim, fold, variant, split_type, r, seed)
            sp = pd.DataFrame({
                "inchikey": ann.inchikey, "smiles_canonical": ann.smiles_canonical,
                "structure_key_flat": ann.structure_key_flat, "activity": ann.activity,
                "group_key": groups, **cols,
            })
            name = f"splits_{variant}_{split_type}.csv"
            path = write_dataframe(sp, out_path(name))
            outputs[name] = path
            # the giant empty-scaffold group: where does it land?
            entry = dict(
                sha256=file_hash(path), variant=variant, split_type=split_type,
                seeds=[SEED + r for r in range(N_REPEATS)], n_repeats=N_REPEATS, n_folds=N_FOLDS,
                n=len(sp), n_groups=int(groups.nunique()),
                primary=split_type == PRIMARY_SPLIT,
            )
            if split_type == "scaffold":
                acyc_folds = {int(sp.loc[~ann.ring_containing, c].nunique()) for c in cols}
                entry["acyclic_fraction"] = round(acyclic, 4)
                entry["all_acyclic_in_one_fold"] = acyc_folds == {1}
                entry["caveat_ring_vs_noring"] = (
                    f"{acyclic:.0%} of compounds are acyclic and share the empty Bemis-Murcko "
                    "scaffold, which is one group; the split is effectively ring vs no-ring and "
                    "is NOT evidence of scaffold generalization (spec 029 FR-019)."
                )
            manifest["files"][name] = entry

    leak_df = pd.DataFrame(leak)
    ann_df = pd.concat(annotations, ignore_index=True)
    outputs["leakage_report"] = write_dataframe(leak_df, out_path("leakage_report.csv"))
    outputs["annotations"] = write_dataframe(ann_df, out_path("annotations_putida.csv"))

    # class-wise and subgroup prevalence (FR-039, FR-039a)
    prev = (ann_df.groupby(["variant", "chem_class"]).activity.agg(n="size", prevalence="mean")
            .round(4).reset_index().assign(grouping="chem_class").rename(columns={"chem_class": "group"}))
    prev2 = (ann_df.groupby(["variant", "subgroup_ring"]).activity.agg(n="size", prevalence="mean")
             .round(4).reset_index().assign(grouping="ring_containing").rename(columns={"subgroup_ring": "group"}))
    prev3 = (ann_df.groupby(["variant", "evidence_group"]).activity.agg(n="size", prevalence="mean")
             .round(4).reset_index().assign(grouping="evidence_group").rename(columns={"evidence_group": "group"}))
    outputs["class_prevalence"] = write_dataframe(pd.concat([prev, prev2, prev3]), out_path("class_prevalence.csv"))

    mpath = write_text(out_path("splits_manifest.json"), json.dumps(manifest, indent=2) + "\n")
    outputs["splits_manifest"] = mpath
    write_manifest(
        "03_splits",
        inputs={f"dataset_{v}": out_path(f"dataset_{v}.csv") for v in VARIANTS},
        outputs=outputs,
        params={"seed": SEED, "cluster_distance": CLUSTER_DISTANCE},
    )

    # ---- report ---------------------------------------------------------
    for v, d in manifest["datasets"].items():
        print(f"{v}: n={d['n']} prev={d['prevalence']} acyclic={d['acyclic_fraction']} "
              f"scaffold groups={d['n_scaffold_groups']} classes={d['n_class_groups']} "
              f"clusters={d['n_tanimoto_clusters']}")
    print(pd.concat([prev, prev2]).to_string(index=False))
    summary = (leak_df.groupby(["variant", "split_type"])
               .agg(frac_ge_0_999=("frac_ge_0_999", "mean"), frac_ge_0_7=("frac_ge_0_7", "mean"),
                    median_max_T=("median_max_tanimoto", "mean"),
                    test_size_min=("n_test", "min"), test_size_max=("n_test", "max"),
                    single_class_test_folds=("single_class_test", "sum"))
               .round(3))
    print("\nLEAKAGE (mean over 25 folds; fingerprint:", LEAKAGE_FP + ")")
    print(summary.to_string())
    for name, e in manifest["files"].items():
        if "caveat_ring_vs_noring" in e:
            print(f"{name}: all acyclic in one fold = {e['all_acyclic_in_one_fold']}")
    print(f"\nCK-14: {len(manifest['files'])} split files = {len(SPLIT_TYPES)} types x "
          f"{len(VARIANTS)} variants, each {N_REPEATS}x{N_FOLDS}; seeds {manifest['repeat_seeds']}")
    print("CK-15: stereo groups never straddle a fold (asserted for every repeat) — PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
