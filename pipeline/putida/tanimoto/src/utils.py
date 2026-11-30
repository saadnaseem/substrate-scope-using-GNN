"""Shared utilities for the Tanimoto kNN baseline pipeline."""

import numpy as np
import pandas as pd
from pathlib import Path
from rdkit import Chem
from rdkit.Chem import AllChem, MACCSkeys, Descriptors, rdMolDescriptors
from rdkit import DataStructs

# ── Paths ─────────────────────────────────────────────────────────────────────
ROOT = Path(__file__).resolve().parent.parent
DATA_DIR    = ROOT / "data"
RESULTS_DIR = ROOT / "results"
FIGURES_DIR = RESULTS_DIR / "figures"
METRICS_DIR = RESULTS_DIR / "metrics"
SPLITS_DIR  = RESULTS_DIR / "splits"


def ensure_dirs():
    for d in [DATA_DIR, FIGURES_DIR, METRICS_DIR, SPLITS_DIR]:
        d.mkdir(parents=True, exist_ok=True)


# ── Fingerprint helpers ───────────────────────────────────────────────────────
FP_TYPES = ["ecfp2", "ecfp4", "ecfp6", "maccs"]


def mol_to_fps(mol, use_chirality=True):
    """Return dict of fingerprint types → RDKit ExplicitBitVect objects."""
    fps = {}
    for radius, name in [(1, "ecfp2"), (2, "ecfp4"), (3, "ecfp6")]:
        fps[name] = AllChem.GetMorganFingerprintAsBitVect(
            mol, radius, nBits=2048, useChirality=use_chirality
        )
    fps["maccs"] = MACCSkeys.GenMACCSKeys(mol)
    return fps


def fps_to_array(fps_dict):
    """Convert dict of ExplicitBitVect → dict of numpy bool arrays."""
    return {name: np.array(bv) for name, bv in fps_dict.items()}


def bulk_tanimoto(query_fp, train_fps):
    """Compute Tanimoto from one query to list of training fps. Returns np.array."""
    return np.array(DataStructs.BulkTanimotoSimilarity(query_fp, train_fps))


# ── Chemical-class SMARTS labels ──────────────────────────────────────────────
CHEM_CLASSES = {
    "Sugar/Polyol":    "[OX2H][CX4][CX4][OX2H]",          # vicinal diols
    "Amino Acid":      "[NX3H2,NX3H1][CX4][CX3](=O)[OX2H,OX1-]",
    "Organic Acid":    "[CX3](=O)[OX2H]",
    "Aromatic":        "c1ccccc1",
    "Amine":           "[NX3;H2,H1;!$(NC=O)]",
    "Nucleobase":      "n1ccnc1",
    "Fatty Acid":      "CCCCCC",
}

_COMPILED = {name: Chem.MolFromSmarts(pat) for name, pat in CHEM_CLASSES.items()}


def classify_compound(mol):
    """Return the first matching chemical class label (priority order)."""
    for name, patt in _COMPILED.items():
        if patt is not None and mol.HasSubstructMatch(patt):
            return name
    return "Other"


# ── Plotting style ─────────────────────────────────────────────────────────────
import matplotlib
matplotlib.rcParams.update({
    "font.family": "sans-serif",
    "axes.spines.top": False,
    "axes.spines.right": False,
    "figure.dpi": 150,
    "savefig.bbox": "tight",
    "savefig.dpi": 200,
})

LABEL_COLORS = {0: "#e74c3c", 1: "#2ecc71"}
LABEL_NAMES  = {0: "No growth", 1: "Growth"}
