"""
Milestone 4 — Dataset Splitting
Input:  data/compounds_clean.csv
Output: results/splits/random_{train,test}.csv
        results/splits/scaffold_{train,test}.csv
"""

import sys
import warnings
warnings.filterwarnings("ignore")
from pathlib import Path
from collections import defaultdict

import numpy as np
import pandas as pd
from sklearn.model_selection import train_test_split
from rdkit import Chem
from rdkit.Chem.Scaffolds import MurckoScaffold

sys.path.insert(0, str(Path(__file__).parent))
from utils import DATA_DIR, SPLITS_DIR, ensure_dirs


# ── Random split ──────────────────────────────────────────────────────────────

def random_split(df: pd.DataFrame, test_size=0.2, seed=42):
    train_df, test_df = train_test_split(
        df, test_size=test_size, random_state=seed,
        stratify=df["activity"]
    )
    return train_df.reset_index(drop=True), test_df.reset_index(drop=True)


# ── Scaffold split (Bemis-Murcko) ─────────────────────────────────────────────

def get_scaffold(smi: str) -> str:
    """Return Bemis-Murcko scaffold SMILES (empty string for acyclic)."""
    try:
        mol = Chem.MolFromSmiles(smi)
        if mol is None:
            return smi  # fall back to full SMILES as key
        scaffold = MurckoScaffold.MurckoScaffoldSmiles(
            mol=mol, includeChirality=False)
        return scaffold if scaffold else ""
    except Exception:
        return smi


def scaffold_split(df: pd.DataFrame, test_size=0.2, seed=42):
    """
    Bemis-Murcko scaffold split (DeepChem convention):
    1. Group molecules by scaffold
    2. Sort scaffold groups by size (largest first)
    3. Fill test set up to target ratio, rest goes to train
    """
    rng = np.random.default_rng(seed)

    smiles_list = df["smiles_canonical"].tolist()
    scaffolds   = defaultdict(list)

    for i, smi in enumerate(smiles_list):
        sc = get_scaffold(smi)
        scaffolds[sc].append(i)

    # Sort scaffold groups by size descending, shuffle ties
    scaffold_sets = sorted(scaffolds.values(), key=len, reverse=True)

    n_total     = len(df)
    n_train_tgt = int(n_total * (1 - test_size))

    train_idx, test_idx = [], []
    for scaffold_set in scaffold_sets:
        # DeepChem convention: fill train first (largest scaffolds → train)
        if len(train_idx) < n_train_tgt:
            train_idx.extend(scaffold_set)
        else:
            test_idx.extend(scaffold_set)

    train_df = df.iloc[train_idx].reset_index(drop=True)
    test_df  = df.iloc[test_idx].reset_index(drop=True)

    return train_df, test_df, scaffolds


def print_split_report(name, train_df, test_df, scaffolds=None):
    n_train = len(train_df); n_test = len(test_df)
    act_train = train_df["activity"].mean()
    act_test  = test_df["activity"].mean()
    sep = "─" * 50
    print(f"\n  {name} split:")
    print(f"    Train: {n_train:3d} compounds  (activity={act_train:.2f})")
    print(f"    Test:  {n_test:3d} compounds  (activity={act_test:.2f})")
    if scaffolds is not None:
        n_scaffolds = len(scaffolds)
        n_empty     = len(scaffolds.get("", []))
        print(f"    Unique scaffolds: {n_scaffolds}")
        print(f"    Acyclic (empty scaffold): {n_empty}")


def main():
    ensure_dirs()
    df = pd.read_csv(DATA_DIR / "compounds_clean.csv")
    print(f"Loaded {len(df)} clean compounds")

    sep = "─" * 50
    print(sep)
    print("DATASET SPLIT REPORT")
    print(sep)

    # Random split
    r_train, r_test = random_split(df)
    print_split_report("Random (80/20)", r_train, r_test)
    r_train.to_csv(SPLITS_DIR / "random_train.csv", index=False)
    r_test.to_csv(SPLITS_DIR  / "random_test.csv",  index=False)

    # Scaffold split
    s_train, s_test, scaffolds = scaffold_split(df)
    print_split_report("Scaffold", s_train, s_test, scaffolds)
    s_train.to_csv(SPLITS_DIR / "scaffold_train.csv", index=False)
    s_test.to_csv(SPLITS_DIR  / "scaffold_test.csv",  index=False)

    print(f"\n  Saved splits to: {SPLITS_DIR}")
    print(sep)

    # Sanity-check: check for data leakage
    r_train_smis = set(r_train["smiles_canonical"])
    r_test_smis  = set(r_test["smiles_canonical"])
    overlap = r_train_smis & r_test_smis
    print(f"\n  Leakage check (random split): {len(overlap)} overlapping SMILES")

    s_train_smis = set(s_train["smiles_canonical"])
    s_test_smis  = set(s_test["smiles_canonical"])
    overlap_s = s_train_smis & s_test_smis
    print(f"  Leakage check (scaffold split): {len(overlap_s)} overlapping SMILES")


if __name__ == "__main__":
    main()
