"""
Milestone 2 — Fingerprint Generation
Input:  data/compounds_clean.csv
Output: results/fingerprints.npz  (numpy bool arrays)
        results/rdkit_fps.pkl     (native ExplicitBitVect objects for Tanimoto)
"""

import sys
import pickle
import warnings
warnings.filterwarnings("ignore")
from pathlib import Path

import numpy as np
import pandas as pd
from rdkit import Chem
from rdkit.Chem import AllChem, MACCSkeys
from tqdm import tqdm

sys.path.insert(0, str(Path(__file__).parent))
from utils import DATA_DIR, RESULTS_DIR, ensure_dirs, mol_to_fps, fps_to_array


def generate_all_fingerprints(clean_df: pd.DataFrame):
    """
    Returns
    -------
    fp_arrays : dict  name → np.ndarray  shape (N, bits)
    rdkit_fps : dict  name → list[ExplicitBitVect]
    valid_mask : np.ndarray bool  (some compounds may fail)
    """
    fp_arrays  = {name: [] for name in ["ecfp2", "ecfp4", "ecfp6", "maccs"]}
    rdkit_fps  = {name: [] for name in ["ecfp2", "ecfp4", "ecfp6", "maccs"]}
    valid_mask = []

    for _, row in tqdm(clean_df.iterrows(), total=len(clean_df), desc="Generating fingerprints"):
        mol = Chem.MolFromSmiles(row["smiles_canonical"])
        if mol is None:
            valid_mask.append(False)
            for name in fp_arrays:
                fp_arrays[name].append(None)
                rdkit_fps[name].append(None)
            continue

        fps = mol_to_fps(mol, use_chirality=True)
        valid_mask.append(True)
        for name, bv in fps.items():
            rdkit_fps[name].append(bv)
            fp_arrays[name].append(np.array(bv, dtype=bool))

    valid_mask = np.array(valid_mask)
    # convert lists to 2-D arrays (only valid rows)
    for name in fp_arrays:
        arrays = [a for a, v in zip(fp_arrays[name], valid_mask) if v]
        fp_arrays[name] = np.array(arrays, dtype=bool)

    # filter rdkit_fps to valid only
    for name in rdkit_fps:
        rdkit_fps[name] = [fp for fp, v in zip(rdkit_fps[name], valid_mask) if v]

    return fp_arrays, rdkit_fps, valid_mask


def main():
    ensure_dirs()
    clean_path = DATA_DIR / "compounds_clean.csv"
    npz_path   = RESULTS_DIR / "fingerprints.npz"
    pkl_path   = RESULTS_DIR / "rdkit_fps.pkl"

    df = pd.read_csv(clean_path)
    print(f"Loaded {len(df)} clean compounds")

    fp_arrays, rdkit_fps, valid_mask = generate_all_fingerprints(df)

    np.savez_compressed(npz_path, **fp_arrays,
                        labels=df.loc[valid_mask, "activity"].values,
                        valid_mask=valid_mask)

    with open(pkl_path, "wb") as f:
        pickle.dump(rdkit_fps, f)

    print(f"\nFingerprint shapes:")
    for name, arr in fp_arrays.items():
        print(f"  {name:8s}: {arr.shape}  ({arr.dtype})")
    print(f"\nSaved: {npz_path}")
    print(f"Saved: {pkl_path}")


if __name__ == "__main__":
    main()
