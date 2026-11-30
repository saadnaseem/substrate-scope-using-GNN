"""
Milestone 5 — Core Tanimoto k-NN Classifier
Input:  results/splits/*.csv  +  data/compounds_clean.csv
Output: results/metrics/knn_predictions_*.pkl
"""

import sys
import pickle
import warnings
warnings.filterwarnings("ignore")
from pathlib import Path

import numpy as np
import pandas as pd
from rdkit import Chem, DataStructs
from rdkit.Chem import AllChem, MACCSkeys

sys.path.insert(0, str(Path(__file__).parent))
from utils import DATA_DIR, RESULTS_DIR, SPLITS_DIR, METRICS_DIR, ensure_dirs


class TanimotoKNNClassifier:
    """
    Tanimoto k-nearest neighbor classifier using Morgan/MACCS fingerprints.

    Prediction modes
    ----------------
    weighted=True  : prob = Σ(sim_i * label_i) / Σ(sim_i)   [k neighbors]
    weighted=False : prob = mean(label_i)  over k neighbors
    """

    def __init__(self, k=1, fp_type="ecfp4", radius=2, n_bits=2048,
                 use_chirality=True, weighted=True):
        self.k             = k
        self.fp_type       = fp_type
        self.radius        = radius
        self.n_bits        = n_bits
        self.use_chirality = use_chirality
        self.weighted      = weighted

    # ── Fingerprint generation ────────────────────────────────────────────────

    def _mol_to_fp(self, smi: str):
        mol = Chem.MolFromSmiles(smi)
        if mol is None:
            raise ValueError(f"Invalid SMILES: {smi!r}")
        mol = Chem.RemoveHs(mol)
        if self.fp_type == "maccs":
            return MACCSkeys.GenMACCSKeys(mol)
        return AllChem.GetMorganFingerprintAsBitVect(
            mol, self.radius, nBits=self.n_bits,
            useChirality=self.use_chirality)

    # ── Fit / predict ─────────────────────────────────────────────────────────

    def fit(self, train_smiles, train_labels):
        self.train_fps    = [self._mol_to_fp(s) for s in train_smiles]
        self.train_labels = np.array(train_labels)
        self.train_smiles = list(train_smiles)
        return self

    def predict_proba(self, test_smiles):
        """
        Returns
        -------
        proba       : np.ndarray  (n_test,)  P(growth)
        neighbors   : list of dicts with neighbor info
        """
        probas        = []
        neighbor_info = []

        for smi in test_smiles:
            query_fp = self._mol_to_fp(smi)
            sims = np.array(DataStructs.BulkTanimotoSimilarity(
                query_fp, self.train_fps))

            top_k_idx    = np.argsort(sims)[::-1][: self.k]
            top_k_sims   = sims[top_k_idx]
            top_k_labels = self.train_labels[top_k_idx]

            if self.weighted and top_k_sims.sum() > 0:
                prob = float(np.dot(top_k_sims, top_k_labels) / top_k_sims.sum())
            else:
                prob = float(top_k_labels.mean())

            probas.append(prob)
            neighbor_info.append({
                "max_tanimoto":  float(top_k_sims[0]),
                "top_k_sims":    top_k_sims.tolist(),
                "top_k_labels":  top_k_labels.tolist(),
                "top_k_smiles":  [self.train_smiles[i] for i in top_k_idx],
            })

        return np.array(probas), neighbor_info

    def predict(self, test_smiles, threshold=0.5):
        proba, neighbors = self.predict_proba(test_smiles)
        preds = (proba >= threshold).astype(int)
        return preds, proba, neighbors


# ── Run all configurations ────────────────────────────────────────────────────

CONFIGS = [
    {"k": 1, "fp_type": "ecfp4",  "radius": 2, "label": "kNN k=1 (ECFP4)"},
    {"k": 3, "fp_type": "ecfp4",  "radius": 2, "label": "kNN k=3 (ECFP4)"},
    {"k": 5, "fp_type": "ecfp4",  "radius": 2, "label": "kNN k=5 (ECFP4)"},
    {"k": 1, "fp_type": "ecfp2",  "radius": 1, "label": "kNN k=1 (ECFP2)"},
    {"k": 1, "fp_type": "ecfp6",  "radius": 3, "label": "kNN k=1 (ECFP6)"},
    {"k": 1, "fp_type": "maccs",  "radius": None, "label": "kNN k=1 (MACCS)"},
    {"k": 3, "fp_type": "maccs",  "radius": None, "label": "kNN k=3 (MACCS)"},
]

SPLITS = ["random", "scaffold"]


def run_all():
    ensure_dirs()
    all_results = []

    for split in SPLITS:
        train_df = pd.read_csv(SPLITS_DIR / f"{split}_train.csv")
        test_df  = pd.read_csv(SPLITS_DIR / f"{split}_test.csv")

        train_smiles = train_df["smiles_canonical"].tolist()
        train_labels = train_df["activity"].tolist()
        test_smiles  = test_df["smiles_canonical"].tolist()
        test_labels  = test_df["activity"].tolist()

        print(f"\n{'─'*55}")
        print(f"  Split: {split.upper()}  |  Train={len(train_df)}  Test={len(test_df)}")
        print(f"{'─'*55}")

        for cfg in CONFIGS:
            lbl = cfg["label"]
            clf = TanimotoKNNClassifier(
                k=cfg["k"], fp_type=cfg["fp_type"],
                radius=cfg["radius"] if cfg["radius"] is not None else 2,
                weighted=True)

            clf.fit(train_smiles, train_labels)
            preds, proba, neighbors = clf.predict(test_smiles)

            max_tani = np.array([n["max_tanimoto"] for n in neighbors])

            record = {
                "config_label":  lbl,
                "split":         split,
                "k":             cfg["k"],
                "fp_type":       cfg["fp_type"],
                "y_true":        np.array(test_labels),
                "y_pred":        preds,
                "y_prob":        proba,
                "max_tanimoto":  max_tani,
                "neighbors":     neighbors,
                "test_smiles":   test_smiles,
                "test_compounds": test_df["compound"].tolist(),
                "train_size":    len(train_df),
                "test_size":     len(test_df),
            }
            all_results.append(record)

            ood = (max_tani < 0.2).sum()
            print(f"  [{lbl:22s} | {split:8s}]  "
                  f"N_OOD={ood:2d}  "
                  f"Mean_maxT={max_tani.mean():.3f}  ✓")

    out_path = METRICS_DIR / "knn_predictions.pkl"
    with open(out_path, "wb") as f:
        pickle.dump(all_results, f)

    print(f"\n  Saved predictions: {out_path}")
    return all_results


if __name__ == "__main__":
    run_all()
