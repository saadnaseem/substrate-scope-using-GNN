"""
Milestone 1 — SMILES Validation and Cleaning
Input:  data/compounds.csv
Output: data/compounds_clean.csv  +  printed validation report
"""

import sys
import warnings
warnings.filterwarnings("ignore")
from pathlib import Path

import pandas as pd
import numpy as np
from rdkit import Chem
from rdkit.Chem import Descriptors, rdMolDescriptors, AllChem
from rdkit.Chem.MolStandardize import rdMolStandardize

sys.path.insert(0, str(Path(__file__).parent))
from utils import DATA_DIR, ensure_dirs, classify_compound


def desalt(mol):
    """Keep largest fragment (removes counterions / salts)."""
    try:
        remover = rdMolStandardize.LargestFragmentChooser()
        return remover.choose(mol)
    except Exception:
        return mol


def validate_and_clean(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """
    Validate, canonicalize, and clean SMILES.

    Returns
    -------
    clean_df : rows that passed validation
    invalid_df : rows that failed
    """
    records = []
    invalid_records = []

    for _, row in df.iterrows():
        name   = row.get("compound", "")
        label  = row.get("activity", np.nan)
        smi    = str(row.get("SMILES", "")).strip()

        base = {"compound": name, "activity": label, "smiles_original": smi}

        # ── Empty / placeholder ───────────────────────────────────────────────
        if not smi or smi.lower() in ("nan", "", "no smiles found"):
            invalid_records.append({**base, "reason": "missing_smiles"})
            continue

        # ── Parse ─────────────────────────────────────────────────────────────
        mol = Chem.MolFromSmiles(smi)
        if mol is None:
            invalid_records.append({**base, "reason": "invalid_smiles"})
            continue

        # ── Salt flag & desalt ─────────────────────────────────────────────────
        salt_flag = "." in smi
        if salt_flag:
            mol = desalt(mol)

        # ── Remove explicit Hs before fingerprinting ──────────────────────────
        mol = Chem.RemoveHs(mol)

        # ── Canonicalize ─────────────────────────────────────────────────────
        smi_canon = Chem.MolToSmiles(mol, canonical=True)

        # ── Basic descriptors ─────────────────────────────────────────────────
        mw           = Descriptors.ExactMolWt(mol)
        num_atoms    = mol.GetNumAtoms()
        num_heavy    = rdMolDescriptors.CalcNumHeavyAtoms(mol)
        num_rings    = rdMolDescriptors.CalcNumRings(mol)
        num_hbd      = rdMolDescriptors.CalcNumHBD(mol)
        num_hba      = rdMolDescriptors.CalcNumHBA(mol)
        logp         = Descriptors.MolLogP(mol)
        chem_class   = classify_compound(mol)

        # ── Outlier flags ─────────────────────────────────────────────────────
        mw_flag = "high_mw" if mw > 1000 else ("low_mw" if mw < 30 else "ok")

        records.append({
            "compound":        name,
            "activity":        int(label),
            "smiles_original": smi,
            "smiles_canonical": smi_canon,
            "mol_valid":       True,
            "salt_flag":       salt_flag,
            "MW":              round(mw, 3),
            "num_atoms":       num_atoms,
            "num_heavy_atoms": num_heavy,
            "num_rings":       num_rings,
            "num_hbd":         num_hbd,
            "num_hba":         num_hba,
            "logp":            round(logp, 3),
            "chem_class":      chem_class,
            "mw_flag":         mw_flag,
        })

    clean_df   = pd.DataFrame(records)
    invalid_df = pd.DataFrame(invalid_records)
    return clean_df, invalid_df


def remove_duplicates(df: pd.DataFrame) -> tuple[pd.DataFrame, int]:
    """Deduplicate on canonical SMILES, keeping the first occurrence."""
    before = len(df)
    df = df.drop_duplicates(subset="smiles_canonical", keep="first")
    return df, before - len(df)


def print_report(df_raw, clean_df, invalid_df, n_dupes):
    sep = "─" * 60
    print(sep)
    print("SMILES VALIDATION REPORT")
    print(sep)
    print(f"  Total compounds (raw):      {len(df_raw)}")
    print(f"  Valid SMILES parsed:        {len(clean_df) + n_dupes}")
    print(f"  Invalid / missing SMILES:   {len(invalid_df)}")
    if len(invalid_df):
        for _, r in invalid_df.iterrows():
            print(f"    → {r['compound']!r:40s}  [{r['reason']}]")
    print(f"  Salt / mixture flags:       {clean_df['salt_flag'].sum()}")
    if clean_df["salt_flag"].any():
        for _, r in clean_df[clean_df["salt_flag"]].iterrows():
            print(f"    → {r['compound']!r}")
    print(f"  Duplicates removed:         {n_dupes}")
    print(f"  Final clean dataset:        {len(clean_df)}")
    print(sep)
    print(f"\n  Activity balance:")
    vc = clean_df["activity"].value_counts().sort_index()
    for lbl, cnt in vc.items():
        print(f"    label={lbl}: {cnt}  ({cnt/len(clean_df):.1%})")
    print(sep)
    print(f"\n  Chemical class distribution:")
    cc = clean_df["chem_class"].value_counts()
    for cls, cnt in cc.items():
        print(f"    {cls:20s}: {cnt}")
    print(sep)


def main():
    ensure_dirs()
    raw_path  = DATA_DIR / "compounds.csv"
    out_path  = DATA_DIR / "compounds_clean.csv"
    fail_path = DATA_DIR / "compounds_invalid.csv"

    df_raw = pd.read_csv(raw_path)
    print(f"Loaded {len(df_raw)} rows from {raw_path}")

    clean_df, invalid_df = validate_and_clean(df_raw)
    clean_df, n_dupes    = remove_duplicates(clean_df)

    clean_df.to_csv(out_path,  index=False)
    invalid_df.to_csv(fail_path, index=False)

    print_report(df_raw, clean_df, invalid_df, n_dupes)
    print(f"\n  Saved: {out_path}")
    print(f"  Saved: {fail_path}")


if __name__ == "__main__":
    main()
