#!/usr/bin/env python3
"""
03_splits.py — build the modelling datasets and the committed, hashed split definitions.

Serves: sdd/specs/023-sacc-splits-and-leakage
Reads : analysis/sacc/out/labels_sacc.csv
Writes: analysis/sacc/out/dataset_<name>.csv       modelling table per dataset variant
        analysis/sacc/out/splits_<name>_<type>.csv fold assignment, one row per compound
        analysis/sacc/out/leakage_report.csv       max cross-split Tanimoto per fold
        analysis/sacc/out/splits_manifest.json     sha256 of every split file

Design rules taken from sdd/product/roadmap.md F1.1 and tech-stack.md §7:
  * splits are computed ONCE, hashed, and written to disk; every model consumes the same
    partition file, so no comparison can be confounded by a differing split;
  * every split is seeded and the seed is recorded;
  * a leakage assertion is emitted per fold — the maximum Tanimoto similarity between any
    held-out compound and any training compound — and reported next to every metric.

The original pipeline did none of this. `data_analysis_V2.ipynb` cells 7-8 call
`df.sample(frac=1)` and `df.sample(frac=0.8)` with no `random_state`, so the published
80/20 partition cannot be regenerated. That is the reproducibility defect this replaces.

Dataset variants
----------------
merged_as_published  All four plates, deduplicated by structure with conflicts dropped.
                     The closest defensible reconstruction of what was actually trained.
carbon_only          PM1 + PM2A only — the scope declared in mission.md §9.
carbon_only_strict   carbon_only, minus structures implicated in a resolver error, so the
                     result does not rest on rows where the chemistry is known to be wrong.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
from rdkit import Chem, DataStructs, RDLogger
from rdkit.Chem import AllChem
from rdkit.Chem.Scaffolds import MurckoScaffold
from sklearn.model_selection import StratifiedKFold

RDLogger.DisableLog("rdApp.*")

OUT = Path(__file__).resolve().parents[1] / "out"
SEED = 20260908  # recorded, not incidental
N_FOLDS = 5


def canon(smi: str) -> str | None:
    m = Chem.MolFromSmiles(smi)
    return Chem.MolToSmiles(m) if m else None


def scaffold_of(smi: str) -> str:
    """Bemis-Murcko scaffold, patched for an overwhelmingly acyclic library.

    Standard Bemis-Murcko returns an empty scaffold for any acyclic molecule, and most of
    this library is acyclic sugars, amino acids and short organic acids. Keying every one
    of them to `""` would put ~60% of the data in a single group and make a group-disjoint
    split impossible. Acyclic molecules are therefore keyed by their canonical SMILES with
    stereochemistry removed, which groups exactly the pairs that leakage control exists to
    separate — D-/L- enantiomers and anomers of one structure — while leaving genuinely
    different molecules (leucine vs isoleucine) in different groups.

    `MakeScaffoldGeneric` is deliberately NOT used: it raises AtomValenceException on the
    phosphates and thiophosphates in PM4A.
    """
    mol = Chem.MolFromSmiles(smi)
    scaf = Chem.MolToSmiles(MurckoScaffold.GetScaffoldForMol(mol))
    if scaf:
        return f"ring:{scaf}"
    flat = Chem.MolFromSmiles(smi)
    Chem.RemoveStereochemistry(flat)
    return f"acyclic:{Chem.MolToSmiles(flat)}"


# Coarse chemical classes for the class-holdout split required by roadmap F1.1. Patterns are
# evaluated in order and the first match wins, so the list reads most-specific-first. Each
# entry holds a LIST of SMARTS: a class matches if any of its patterns matches. Never join
# alternatives with a comma — SMARTS uses commas as in-bracket OR, so a comma-split would
# shred `[OX1H0-,OX2H1]` into two invalid patterns that silently never match.
CLASS_SMARTS: list[tuple[str, list[str]]] = [
    ("phosphate",       ["[#15]"]),
    ("sulfonate",       ["[#16X4](=O)(=O)[OX2,NX3]"]),
    ("sulfur_species",  ["[#16]"]),
    ("nucleoside",      ["c1ncnc2[nH0,nH1]cnc12", "[nX2,nX3]1ccnc1", "C1=CN(C(=O)NC1=O)"]),
    ("amino_acid",      ["[NX3;H1,H2;!$(NC=O)][CX4][CX3](=O)[OX2H1,OX1H0-]"]),
    ("peptide",         ["[CX3](=O)[NX3;H1][CX4]"]),
    ("amide_amine",     ["[NX3;H1,H2]"]),
    ("sugar_ring",      ["[OX2;r5,r6]([CX4])[CX4][OX2H]"]),
    ("carboxylic_acid", ["[CX3](=O)[OX2H1,OX1H0-]"]),
    ("polyol",          ["[CX4]([OX2H])[CX4][OX2H]"]),
    ("alcohol",         ["[OX2H]"]),
]
_COMPILED = [(name, [Chem.MolFromSmarts(s) for s in pats]) for name, pats in CLASS_SMARTS]
for _name, _pats in _COMPILED:
    if any(p is None for p in _pats):
        raise ValueError(f"class {_name!r} has an unparseable SMARTS; fix CLASS_SMARTS")


def class_of(smi: str) -> str:
    mol = Chem.MolFromSmiles(smi)
    for name, pats in _COMPILED:
        if any(mol.HasSubstructMatch(p) for p in pats):
            return name
    return "other"


def fps(smiles: list[str]):
    return [AllChem.GetMorganFingerprintAsBitVect(Chem.MolFromSmiles(s), 2, nBits=2048)
            for s in smiles]


def build_datasets(labels: pd.DataFrame) -> dict[str, pd.DataFrame]:
    df = labels.dropna(subset=["smiles"]).copy()
    df["canonical"] = df.smiles.map(canon)
    df = df.dropna(subset=["canonical"])

    resolver_bad: set[str] = set()
    p = OUT / "audit_resolver_errors.csv"
    if p.exists():
        resolver_bad = set(pd.read_csv(p).iloc[:, 0].astype(str))

    def collapse(sub: pd.DataFrame, name: str) -> pd.DataFrame:
        """One row per structure. Structures with contradictory labels are DROPPED, not voted.

        Majority-voting a contradiction would invent a label the assay never produced.
        Dropping is lossy but honest, and the count is reported.
        """
        g = sub.groupby("canonical").agg(
            activity=("activity", "max"),
            n_wells=("activity", "size"),
            n_labels=("activity", "nunique"),
            plates=("plate", lambda s: ";".join(sorted(set(s)))),
            categories=("category", lambda s: ";".join(sorted(set(s)))),
            compounds=("compound", lambda s: " | ".join(sorted(set(s)))))
        conflicted = int((g.n_labels > 1).sum())
        g = g[g.n_labels == 1].reset_index()
        g = g.rename(columns={"canonical": "smiles"})
        print(f"  {name:22s} structures={len(g):4d} positives={int(g.activity.sum()):3d} "
              f"prevalence={g.activity.mean():.3f}  (dropped {conflicted} conflicted)")
        return g[["smiles", "activity", "n_wells", "plates", "categories", "compounds"]]

    print("dataset variants:")
    carbon = df[df.category == "Carbon"]
    return {
        "merged_as_published": collapse(df, "merged_as_published"),
        "carbon_only": collapse(carbon, "carbon_only"),
        "carbon_only_strict": collapse(
            carbon[~carbon.canonical.isin(resolver_bad)], "carbon_only_strict"),
    }


def random_folds(df: pd.DataFrame, seed: int) -> np.ndarray:
    fold = np.empty(len(df), dtype=int)
    skf = StratifiedKFold(N_FOLDS, shuffle=True, random_state=seed)
    for k, (_, te) in enumerate(skf.split(df, df.activity)):
        fold[te] = k
    return fold


def group_folds(df: pd.DataFrame, seed: int, col: str = "scaffold") -> np.ndarray:
    """Group-disjoint folds: a group never straddles train and test.

    Groups are assigned largest-first to the fold that is currently emptiest, which keeps
    fold sizes and — as far as group granularity allows — class balance comparable.
    """
    groups = df.groupby(col).indices
    order = sorted(groups.items(), key=lambda kv: (-len(kv[1]), kv[0]))
    rng = np.random.default_rng(seed)
    sizes = np.zeros(N_FOLDS)
    pos = np.zeros(N_FOLDS)
    fold = np.empty(len(df), dtype=int)
    for _, idx in order:
        # tie-break with the seeded rng so the assignment is reproducible but not
        # systematically biased toward fold 0
        cost = sizes + 0.5 * pos + rng.random(N_FOLDS) * 1e-6
        k = int(np.argmin(cost))
        fold[idx] = k
        sizes[k] += len(idx)
        pos[k] += df.activity.values[idx].sum()
    return fold


def leakage(df: pd.DataFrame, fold: np.ndarray) -> list[dict]:
    f = fps(df.smiles.tolist())
    rows = []
    for k in range(N_FOLDS):
        te = np.where(fold == k)[0]
        tr = np.where(fold != k)[0]
        if len(te) == 0 or len(tr) == 0:
            continue
        trf = [f[i] for i in tr]
        mx = np.array([max(DataStructs.BulkTanimotoSimilarity(f[i], trf)) for i in te])
        rows.append(dict(
            fold=k, n_test=len(te), n_train=len(tr),
            test_prevalence=round(float(df.activity.values[te].mean()), 3),
            identical_in_train=int((mx >= 0.999).sum()),
            frac_identical=round(float((mx >= 0.999).mean()), 3),
            frac_ge_0_7=round(float((mx >= 0.7).mean()), 3),
            median_max_tanimoto=round(float(np.median(mx)), 3),
            mean_max_tanimoto=round(float(mx.mean()), 3)))
    return rows


def main() -> int:
    labels = pd.read_csv(OUT / "labels_sacc.csv")
    datasets = build_datasets(labels)

    manifest, leak_rows = {}, []
    for name, df in datasets.items():
        df = df.reset_index(drop=True)
        df["scaffold"] = df.smiles.map(scaffold_of)
        df["chem_class"] = df.smiles.map(class_of)
        df.to_csv(OUT / f"dataset_{name}.csv", index=False)

        split_fns = {
            "random": lambda d, s: random_folds(d, s),
            "scaffold": lambda d, s: group_folds(d, s, "scaffold"),
            "class": lambda d, s: group_folds(d, s, "chem_class"),
        }
        for stype, fn in split_fns.items():
            fold = fn(df, SEED)
            sp = pd.DataFrame(dict(smiles=df.smiles, activity=df.activity,
                                   scaffold=df.scaffold, chem_class=df.chem_class, fold=fold))
            path = OUT / f"splits_{name}_{stype}.csv"
            sp.to_csv(path, index=False)
            manifest[path.name] = dict(
                sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                seed=SEED, n_folds=N_FOLDS, n=len(df),
                prevalence=round(float(df.activity.mean()), 4),
                n_scaffold_groups=int(df.scaffold.nunique()),
                n_class_groups=int(df.chem_class.nunique()))
            for r in leakage(df, fold):
                leak_rows.append(dict(dataset=name, split=stype, **r))

    lk = pd.DataFrame(leak_rows)
    lk.to_csv(OUT / "leakage_report.csv", index=False)
    (OUT / "splits_manifest.json").write_text(json.dumps(manifest, indent=2))

    print("\nLEAKAGE REPORT — fraction of held-out compounds with an identical structure in train")
    print(lk.groupby(["dataset", "split"]).agg(
        frac_identical=("frac_identical", "mean"),
        frac_ge_0_7=("frac_ge_0_7", "mean"),
        median_max_T=("median_max_tanimoto", "mean")).round(3).to_string())
    print(f"\nwrote {len(manifest)} split files + leakage_report.csv to {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
