# Tanimoto k-NN Baseline for Microbial Substrate Prediction
## Implementation Plan — Coding Assistant Instructions

**Project context:** *P. putida* KT2440 substrate utilization prediction (~220 compounds, binary growth labels).  
**Input:** CSV with columns `smiles`, `label` (1=growth, 0=no growth), `compound_name` (optional).  
**Goal:** Establish a chemically rigorous baseline *before* any ML, quantify chemical space coverage, and produce publication-ready figures and a metrics table.
SMILES is in column "SMILES"
y-output or activity is in column "activity"

---

## 0. Pre-flight Questions (Answer Before Starting)

> **Clarify these with the user before writing a single line of code:**

1. **Input file format:** Is the CSV already split into train/test, or is it a single file? If single file, what split ratio do you want (default: 80/20)?
2. **Label column name:** Is it `label`, `activity`, `growth`, or something else?
3. **Duplicate SMILES:** Are there any duplicate SMILES in the dataset that should be deduplicated?
4. **Stereochemistry:** Should chirality be preserved in fingerprints (`useChirality=True`)? For metabolic predictions, chirality can matter (e.g., L- vs D-amino acids).
5. **Output directory:** Where should results be saved?

---

## 1. Project Structure

```
tanimoto_baseline/
├── data/
│   └── compounds.csv              # Input: smiles, label, compound_name
├── src/
│   ├── 00_validate_smiles.py      # Milestone 1: SMILES validation & cleaning
│   ├── 01_fingerprints.py         # Milestone 2: Fingerprint generation
│   ├── 02_chemical_space.py       # Milestone 3: Chemical space visualization
│   ├── 03_split.py                # Milestone 4: Random + scaffold splits
│   ├── 04_knn_baseline.py         # Milestone 5: Core kNN classifier
│   ├── 05_evaluate.py             # Milestone 6: Metrics + plots
│   └── utils.py                   # Shared utilities
├── results/
│   ├── figures/                   # All publication figures
│   ├── metrics/                   # CSV metric tables
│   └── splits/                    # Train/test split CSVs
├── requirements.txt
└── run_all.sh                     # Single command to run pipeline
```

---

## 2. Dependencies

```
# requirements.txt
rdkit>=2023.9.1
numpy>=1.24
pandas>=2.0
scikit-learn>=1.3
matplotlib>=3.7
seaborn>=0.12
umap-learn>=0.5
tqdm>=4.65
```

```bash
pip install rdkit numpy pandas scikit-learn matplotlib seaborn umap-learn tqdm
```

> **Gotcha:** `rdkit` pip install is `rdkit`, NOT `rdkit-pypi` (deprecated). On some systems you may need `conda install -c conda-forge rdkit`.

---

## 3. Milestones

---

### Milestone 1 — SMILES Validation and Cleaning
**File:** `src/00_validate_smiles.py`  
**Input:** `data/compounds.csv`  
**Output:** `data/compounds_clean.csv` + validation report

**What to implement:**
```python
from rdkit import Chem
from rdkit.Chem import Descriptors, rdMolDescriptors
import pandas as pd

def validate_smiles(df):
    """
    For each SMILES:
    1. Attempt Chem.MolFromSmiles() — if None, flag as invalid
    2. Canonicalize: Chem.MolToSmiles(mol) — normalize representation
    3. Check for salts/mixtures: '.' in SMILES → flag for manual review
    4. Compute basic properties: MW, num_atoms, num_heavy_atoms
    5. Flag outliers: MW > 1000 (unusual for carbon sources), MW < 30 (very small)
    
    Returns:
        clean_df: validated + canonicalized rows
        invalid_df: rows that failed validation
    """
    pass
```

**Expected output columns:** `smiles_original`, `smiles_canonical`, `mol_valid`, `MW`, `num_heavy_atoms`, `salt_flag`

**Print a summary:**
```
Total compounds: 265
Valid SMILES: 261
Invalid SMILES: 4  ← list them
Salt/mixture flags: 3  ← list them
Duplicates removed: 2
Final clean dataset: 259
```

**Gotchas:**
- `Chem.MolFromSmiles("")` returns None silently — check for empty strings first
- Some SMILES have explicit Hs that inflate atom count — use `Chem.RemoveHs(mol)` before fingerprinting
- Canonical SMILES may differ from original: always store both columns
- Ionic compounds (salts) have `.` in SMILES. For metabolic assays, you usually want the parent compound only. Use `rdkit.Chem.MolStandardize` to desalt.

---

### Milestone 2 — Fingerprint Generation
**File:** `src/01_fingerprints.py`  
**Input:** `data/compounds_clean.csv`  
**Output:** `results/fingerprints.npz` (numpy arrays)

**What to implement — generate ALL of these:**

```python
from rdkit.Chem import AllChem, MACCSkeys, rdMolDescriptors
from rdkit import DataStructs
import numpy as np

def generate_fingerprints(mol):
    """
    Generate multiple fingerprint types for comparison.
    Store all as numpy boolean arrays.
    """
    fps = {}
    
    # 1. Morgan/ECFP2 (radius=1) — local environment, good for small molecules
    fp_ecfp2 = AllChem.GetMorganFingerprintAsBitVect(
        mol, radius=1, nBits=2048, useChirality=True)
    fps['ecfp2'] = np.array(fp_ecfp2)
    
    # 2. Morgan/ECFP4 (radius=2) — standard, use this as PRIMARY
    fp_ecfp4 = AllChem.GetMorganFingerprintAsBitVect(
        mol, radius=2, nBits=2048, useChirality=True)
    fps['ecfp4'] = np.array(fp_ecfp4)
    
    # 3. Morgan/ECFP6 (radius=3) — larger neighborhoods, potentially over-specific
    fp_ecfp6 = AllChem.GetMorganFingerprintAsBitVect(
        mol, radius=3, nBits=2048, useChirality=True)
    fps['ecfp6'] = np.array(fp_ecfp6)
    
    # 4. MACCS keys (166 bits) — structural keys, interpretable
    fp_maccs = MACCSkeys.GenMACCSKeys(mol)
    fps['maccs'] = np.array(fp_maccs)
    
    return fps
```

**Important — also store RDKit ExplicitBitVect objects for BulkTanimotoSimilarity:**
```python
# Keep native RDKit objects for fast Tanimoto computation
rdkit_fps = {
    'ecfp4': AllChem.GetMorganFingerprintAsBitVect(mol, radius=2, nBits=2048, useChirality=True)
}
```

**Gotchas:**
- `useChirality=True` is important for stereoisomers (L-/D-amino acids have same SMILES backbone but different biology)
- `nBits=2048` preferred over 1024 — fewer hash collisions. The Oxford OPIG blog confirms minimal difference but recommends larger sizes.
- Do NOT use `GetMorganFingerprint` (returns sparse IntSparseIntVect) for Tanimoto — use `GetMorganFingerprintAsBitVect` (returns ExplicitBitVect). BulkTanimotoSimilarity requires ExplicitBitVect.
- Radius choice: For metabolic predictions, ECFP4 (radius=2) is standard. ECFP2 may be better for very small molecules (<6 heavy atoms) like acetate, formate.

---

### Milestone 3 — Chemical Space Visualization
**File:** `src/02_chemical_space.py`  
**Input:** `data/compounds_clean.csv` + fingerprints  
**Output:** `results/figures/chemical_space_*.png`

**What to implement:**

```python
import umap
from sklearn.decomposition import PCA
import matplotlib.pyplot as plt

def plot_chemical_space(fps_matrix, labels, compound_names):
    """
    1. PCA (2D) — fast, shows global structure
    2. UMAP (2D) — better local clustering, use for publication figure
    
    Color: label (green=growth, red=no growth)
    Hover: compound name (use matplotlib annotation or plotly)
    
    Also plot:
    3. Pairwise Tanimoto distribution — histogram of ALL compound-compound Tanimoto scores
       This reveals how chemically diverse your dataset is.
       Bimodal distribution → distinct chemical clusters (good)
       All high scores → similar compounds (limited coverage)
       All low scores → very diverse but low interpolation power
    """
    pass
```

**Figure specifications:**
- Figure 1: PCA + UMAP side-by-side, colored by growth label
- Figure 2: Histogram of pairwise Tanimoto similarities (ECFP4), annotated with median + mean
- Figure 3: UMAP colored by compound class (sugar, amino acid, aromatic, fatty acid, etc.) — requires manual class annotation or SMARTS-based classification

**Gotchas:**
- UMAP is stochastic — set `random_state=42` for reproducibility
- For ~260 compounds, use `n_neighbors=15, min_dist=0.1` as UMAP defaults
- Pairwise Tanimoto matrix for 260 compounds = 260×260 = 67,600 pairs — fast with BulkTanimotoSimilarity
- Store the pairwise matrix as a numpy array — you'll reuse it for the kNN step

---

### Milestone 4 — Dataset Splitting (Random AND Scaffold)
**File:** `src/03_split.py`  
**Input:** `data/compounds_clean.csv`  
**Output:** `results/splits/random_train.csv`, `results/splits/random_test.csv`, `results/splits/scaffold_train.csv`, `results/splits/scaffold_test.csv`

**What to implement:**

#### 4a. Random split (80/20)
```python
from sklearn.model_selection import train_test_split

X_train, X_test, y_train, y_test = train_test_split(
    smiles_list, labels, 
    test_size=0.2, 
    random_state=42, 
    stratify=labels  # CRITICAL: preserve class balance
)
```

#### 4b. Scaffold split (Bemis-Murcko)
```python
from rdkit.Chem.Scaffolds import MurckoScaffold
from collections import defaultdict

def scaffold_split(smiles_list, labels, test_size=0.2, seed=42):
    """
    1. Compute Bemis-Murcko scaffold for each molecule
    2. Group molecules by scaffold
    3. Sort scaffold groups by size (largest first — per DeepChem convention)
    4. Assign largest scaffold groups to train, fill test to target ratio
    5. Return train/test indices
    
    Key insight: 
    - Scaffold split tests generalization to NEW chemical scaffolds
    - If model performs much worse on scaffold split vs random split,
      your model is memorizing scaffold patterns, not learning general rules
    """
    scaffolds = defaultdict(list)
    for i, smi in enumerate(smiles_list):
        mol = Chem.MolFromSmiles(smi)
        scaffold = MurckoScaffold.MurckoScaffoldSmiles(mol=mol, includeChirality=False)
        scaffolds[scaffold].append(i)
    
    # Sort by scaffold group size descending
    scaffold_sets = sorted(scaffolds.values(), key=len, reverse=True)
    
    n_total = len(smiles_list)
    n_test_target = int(n_total * test_size)
    
    train_idx, test_idx = [], []
    for scaffold_set in scaffold_sets:
        if len(test_idx) < n_test_target:
            test_idx.extend(scaffold_set)
        else:
            train_idx.extend(scaffold_set)
    
    return train_idx, test_idx
```

**Gotchas:**
- Linear/acyclic molecules (e.g., glucose open-chain form) have empty scaffolds — they all map to `""`. Group them together.
- Check: `MurckoScaffold.MurckoScaffoldSmiles(mol=mol)` may raise an error on some molecules — wrap in try/except and fall back to full SMILES as the scaffold key.
- Stratification in scaffold split is NOT guaranteed — check class balance in train vs test after splitting and report it.
- The literature (arxiv 2406.00873) warns scaffold splits can OVER-estimate generalization if similar scaffolds (e.g., benzene vs pyridine) are in both sets. For your ~260 compound dataset, report scaffold split performance as a *lower bound* on generalization ability.
- For acyclic molecules (common carbon sources: sugars, organic acids), all get scaffold = `""` and end up in the same split — this is correct behavior.

**Output report:**
```
Random split:
  Train: 208 compounds (activity=0.54)
  Test:  52 compounds  (activity=0.54)

Scaffold split:
  Unique scaffolds: 47
  Train: 201 compounds (activity=0.56)  ← check balance
  Test:  59 compounds  (activity=0.49)
  Compounds with empty scaffold (acyclic): 43 → all in train
```

---

### Milestone 5 — Core Tanimoto k-NN Classifier
**File:** `src/04_knn_baseline.py`  
**Input:** Split data + fingerprints  
**Output:** Predictions + Tanimoto similarity scores for each test compound

**This is the core deliverable. Implement a self-contained class:**

```python
import numpy as np
from rdkit import DataStructs
from sklearn.metrics import (roc_auc_score, average_precision_score, 
                              accuracy_score, f1_score, confusion_matrix,
                              precision_recall_curve, roc_curve)

class TanimotoKNNClassifier:
    """
    Tanimoto k-nearest neighbor classifier using Morgan fingerprints.
    
    Two prediction modes:
    - k=1: predict label of single most similar training compound
    - k=3: majority vote of 3 most similar training compounds (weighted by Tanimoto)
    - threshold: predict positive if max Tanimoto > threshold (calibration mode)
    """
    
    def __init__(self, k=1, fp_type='ecfp4', radius=2, n_bits=2048, use_chirality=True, weighted=True):
        self.k = k
        self.fp_type = fp_type
        self.radius = radius
        self.n_bits = n_bits
        self.use_chirality = use_chirality
        self.weighted = weighted  # weight vote by Tanimoto score
        
    def _mol_to_fp(self, smi):
        mol = Chem.MolFromSmiles(smi)
        if mol is None:
            raise ValueError(f"Invalid SMILES: {smi}")
        return AllChem.GetMorganFingerprintAsBitVect(
            mol, self.radius, nBits=self.n_bits, useChirality=self.use_chirality)
    
    def fit(self, train_smiles, train_labels):
        """Store training fingerprints and labels."""
        self.train_fps = [self._mol_to_fp(s) for s in train_smiles]
        self.train_labels = np.array(train_labels)
        self.train_smiles = list(train_smiles)
        return self
    
    def predict_proba(self, test_smiles):
        """
        For each test compound:
        1. Compute Tanimoto similarity to ALL training compounds (BulkTanimotoSimilarity)
        2. Get top-k most similar training compounds
        3. Compute weighted probability = sum(Tanimoto * label) / sum(Tanimoto)
        
        Returns:
            proba: array of shape (n_test,) — probability of growth (class 1)
            neighbors: list of dicts with top-k neighbor info for inspection
        """
        probas = []
        neighbor_info = []
        
        for smi in test_smiles:
            query_fp = self._mol_to_fp(smi)
            
            # BulkTanimotoSimilarity: fast vectorized computation
            sims = DataStructs.BulkTanimotoSimilarity(query_fp, self.train_fps)
            sims = np.array(sims)
            
            # Get top-k indices
            top_k_idx = np.argsort(sims)[::-1][:self.k]
            top_k_sims = sims[top_k_idx]
            top_k_labels = self.train_labels[top_k_idx]
            
            # Weighted vote
            if self.weighted and top_k_sims.sum() > 0:
                prob = np.dot(top_k_sims, top_k_labels) / top_k_sims.sum()
            else:
                prob = top_k_labels.mean()
            
            probas.append(prob)
            neighbor_info.append({
                'max_tanimoto': top_k_sims[0],
                'top_k_sims': top_k_sims.tolist(),
                'top_k_labels': top_k_labels.tolist(),
                'top_k_smiles': [self.train_smiles[i] for i in top_k_idx],
            })
        
        return np.array(probas), neighbor_info
    
    def predict(self, test_smiles, threshold=0.5):
        proba, neighbors = self.predict_proba(test_smiles)
        return (proba >= threshold).astype(int), proba, neighbors
```

**Run ALL combinations:**
```python
configs = [
    {'k': 1,  'fp_type': 'ecfp4', 'radius': 2},
    {'k': 3,  'fp_type': 'ecfp4', 'radius': 2},
    {'k': 5,  'fp_type': 'ecfp4', 'radius': 2},
    {'k': 1,  'fp_type': 'ecfp2', 'radius': 1},  # smaller radius for small molecules
    {'k': 1,  'fp_type': 'maccs', 'radius': None},  # MACCS keys comparison
]

splits = ['random', 'scaffold']

# Run all 10 combinations, store results in a DataFrame
```

**Gotchas:**
- If `max_tanimoto == 0.0` for a test compound, the k-NN has no useful information — flag these as "out of domain" compounds. Report count separately.
- If `k=1` and max Tanimoto = 1.0 for some test compounds → exact duplicate in training set. This means your split has data leakage. Report this.
- `BulkTanimotoSimilarity` returns Python list (not numpy array) — cast with `np.array()`.
- For the weighted vote: if all k neighbors have `label=0` with high similarity, prob=0.0. If Tanimoto=0, the weighted formula breaks. Handle division by zero.
- MACCS keys use a different fingerprint object — you cannot mix MACCS fps with Morgan fps in `BulkTanimotoSimilarity`. Keep fingerprint type consistent within a model.

---

### Milestone 6 — Evaluation and Reporting
**File:** `src/05_evaluate.py`  
**Output:** `results/metrics/knn_results.csv` + all figures

#### 6a. Metrics to compute (per model configuration):

```python
metrics = {
    'AUROC':           roc_auc_score(y_true, y_prob),
    'AUPRC':           average_precision_score(y_true, y_prob),
    'Accuracy':        accuracy_score(y_true, y_pred),
    'F1':              f1_score(y_true, y_pred),
    'Precision':       precision_score(y_true, y_pred),
    'Recall (TPR)':    recall_score(y_true, y_pred),
    'Specificity':     tn/(tn+fp),  # true negative rate
    'MCC':             matthews_corrcoef(y_true, y_pred),  # better than F1 for imbalanced
    'N_train':         len(y_train),
    'N_test':          len(y_test),
    'N_out_of_domain': sum(max_tanimoto < 0.2 for max_tanimoto in max_sims),
    'Mean_max_Tanimoto': np.mean(max_sims),  # how close test is to train
    'Split':           'random' or 'scaffold',
    'k':               k,
    'fp_type':         fp_type,
}
```

#### 6b. Required figures:

**Figure A: Summary metrics table (heatmap)**
```python
# Heatmap: rows = model configs, columns = metrics
# Color by value (green=good, red=bad)
```

**Figure B: ROC curves — all models on one plot**
```python
for config in configs:
    fpr, tpr, _ = roc_curve(y_true, y_prob[config])
    plt.plot(fpr, tpr, label=f"{config['fp_type']}_k={config['k']} (AUC={auc:.2f})")
plt.plot([0,1],[0,1],'--k', label='Random')
```

**Figure C: Max Tanimoto distribution — test vs train**
```python
# Histogram of max_tanimoto for each test compound
# Separate by correct vs incorrect predictions
# Key insight: if incorrect predictions have low max_tanimoto → out-of-domain compounds
# If incorrect predictions have HIGH max_tanimoto → model fails on interpolation (concerning)
```

**Figure D: Confusion matrix (best model)**

**Figure E: "Applicability domain" scatter**
```python
# x-axis: max Tanimoto to training set
# y-axis: predicted probability
# color: correct (green) vs incorrect (red)
# vertical line at Tanimoto=0.4 (rule of thumb threshold for "within domain")
# This is the key figure: shows WHERE the model works and fails
```

**Figure F: Chemical space UMAP colored by prediction correctness**
```python
# Show training compounds (circles) and test compounds (stars)
# Color test compounds by: correct (green) / FP (yellow) / FN (red)
# This visually shows which chemical regions the model fails in
```

**Figure G: Per-compound analysis — "most uncertain" compounds**
```python
# Bar chart: top-20 most uncertain predictions (prob near 0.5)
# Annotated with compound name, max Tanimoto, true label
```

#### 6c. Manuscript-ready metrics table:

```
Table X: Tanimoto k-NN Baseline Performance

Model              Split     k    FP-type   AUROC  AUPRC  Accuracy  F1    N_OOD  Mean_Tani
─────────────────────────────────────────────────────────────────────────────────────────────
Random baseline    random    -    -         0.50   0.54   0.54      0.70  -      -
kNN k=1            random    1    ECFP4     0.XX   0.XX   0.XX      0.XX  X      0.XX
kNN k=3 weighted   random    3    ECFP4     0.XX   0.XX   0.XX      0.XX  X      0.XX
kNN k=1            scaffold  1    ECFP4     0.XX   0.XX   0.XX      0.XX  X      0.XX
kNN k=3 weighted   scaffold  3    ECFP4     0.XX   0.XX   0.XX      0.XX  X      0.XX
kNN k=1 (MACCS)    random    1    MACCS     0.XX   0.XX   0.XX      0.XX  X      0.XX
AutoGluon (yours)  random    -    Morfeus   0.76   -      -         0.72  -      -
GNN (yours)        random    -    D-MPNN    0.86   0.87   -         -     -      -
```

---

## 4. Interpretability Extension (Bonus — adds mechanistic insight)

After the baseline works, add this analysis:

```python
def analyze_misclassified_compounds(knn, test_smiles, y_true, y_pred, neighbor_info):
    """
    For each INCORRECTLY predicted test compound:
    1. Show its structure (SMILES → image via RDKit Draw)
    2. Show its top-3 nearest neighbors from training
    3. Show their Tanimoto similarities
    4. Ask: WHY is similar ≠ same label?
    
    Common patterns to look for:
    - High Tanimoto but wrong label → enantiomers, small substituent changes that flip activity
    - Low Tanimoto wrong label → out of domain (expected)
    - Systematic errors for a chemical class (all aromatic false negatives, all sugar false positives)
    """
    pass
```

This analysis directly connects to your manuscript's discussion of model limitations.

---

## 5. Gotchas Master List

| # | Gotcha | Impact | Fix |
|---|--------|--------|-----|
| 1 | `GetMorganFingerprint` vs `GetMorganFingerprintAsBitVect` | BulkTanimoto will fail on wrong type | Always use `AsBitVect` |
| 2 | Empty SMILES strings | Silent None from RDKit | Filter before processing |
| 3 | Salt/mixture SMILES (`.` notation) | Wrong molecular structure | Desalt with MolStandardize |
| 4 | Non-stratified scaffold split | Class imbalance in test set | Report and rebalance if severe |
| 5 | Chirality consistency | L-/D- compounds get same FP | Set `useChirality=True` everywhere |
| 6 | Division by zero in weighted kNN | When all sim=0 (OOD compound) | Check sum > 0 before division |
| 7 | Tanimoto=1.0 in test set | Data leakage (duplicate in train) | Deduplicate before splitting |
| 8 | UMAP stochasticity | Different plots each run | Set `random_state=42` |
| 9 | MACCS fp different type | Cannot mix with Morgan in Bulk | Keep fp types separate per model |
| 10 | Scaffold split for acyclic molecules | All go to train set (empty scaffold) | Document and report in paper |
| 11 | `nBits=1024` hash collisions | Slightly lower Tanimoto accuracy | Use `nBits=2048` |
| 12 | Radius choice matters | ECFP6 too specific for small molecules | Use ECFP4 as primary, compare |
| 13 | Class imbalance (~54% positive) | Accuracy is misleading metric | Always report AUROC + AUPRC + MCC |
| 14 | Scaffold split with only ~40 scaffolds in 220 compounds | Very small test set | Report exact N for each split |

---

## 6. Expected Results and Interpretation Guide

```
Interpreting the Tanimoto kNN results:

AUROC(kNN) ≈ 0.70–0.80, AUROC(GNN) = 0.86
→ GOOD: GNN meaningfully outperforms similarity baseline
→ GNN learns features beyond chemical similarity
→ Manuscript message: "GNN captures properties not encoded by structural similarity alone,
   likely reflecting the complex relationship between molecular substructure and
   catabolic pathway availability in P. putida"

AUROC(kNN) > AUROC(GNN)
→ WARNING: Your GNN is underperforming a trivial baseline
→ Check: data leakage, overfitting, too small dataset
→ Fix: scaffold split, early stopping, more regularization

AUROC(kNN, random) >> AUROC(kNN, scaffold)
→ Dataset has strong scaffold bias
→ Compounds cluster by scaffold, and scaffolds predict label
→ Manuscript message: "Performance gap between random and scaffold splits
   (ΔAUROC = X) indicates partial scaffold-dependent substrate utilization
   in our dataset, consistent with pathway-level substrate specificity"

Mean_max_Tanimoto(test) > 0.6 → test compounds are chemically close to training
Mean_max_Tanimoto(test) < 0.3 → test compounds are chemically distant (extrapolation)

N_OOD (max Tanimoto < 0.2) → true out-of-domain compounds
These are the most interesting for active learning — uncertain and far from training data
```

---

## 7. File Deliverables Checklist

- [ ] `results/metrics/knn_all_results.csv` — all model × split combinations
- [ ] `results/figures/fig_roc_curves.png` — all ROC curves
- [ ] `results/figures/fig_chemical_space_umap.png` — chemical space + error analysis
- [ ] `results/figures/fig_tanimoto_distribution.png` — applicability domain
- [ ] `results/figures/fig_confusion_matrix.png` — best model confusion matrix
- [ ] `results/figures/fig_pairwise_tanimoto_hist.png` — dataset diversity
- [ ] `results/splits/random_train.csv` + `random_test.csv`
- [ ] `results/splits/scaffold_train.csv` + `scaffold_test.csv`
- [ ] `results/compounds_clean.csv` — validated + canonicalized
- [ ] `results/metrics/manuscript_table.csv` — publication-ready comparison

---

## 8. Manuscript Integration

Once complete, add to Methods section:

> "As a chemically-informed baseline, we implemented a Tanimoto k-nearest neighbor (k-NN) classifier using Morgan fingerprints (ECFP4; radius=2, 2048 bits) computed with RDKit [version]. For each test compound, growth was predicted by weighted majority vote of the k most similar training compounds, with weights proportional to their Tanimoto similarity. Models were evaluated under both random (80/20) and scaffold-based splits (Bemis-Murcko decomposition), the latter testing generalization to structurally novel chemical scaffolds. The maximum Tanimoto similarity to the training set was computed for each test compound to quantify applicability domain coverage."

Add to Results section:

> "Table X summarizes Tanimoto k-NN baseline performance. Under random split, k-NN with k=3 achieved AUROC=X.XX, providing a chemically-grounded lower bound for model evaluation. The D-MPNN model (AUROC=0.86) substantially exceeded this baseline (ΔAUROC=X.XX), confirming that graph-learned molecular representations capture substrate utilization information beyond pairwise structural similarity. Under scaffold split, performance for both models decreased, reflecting the challenge of predicting utilization for structurally novel carbon sources. The mean maximum Tanimoto similarity of test compounds to the training set was X.XX (random) and X.XX (scaffold), indicating [interpolation within / extrapolation beyond] the training chemical space."

---

*Last updated: March 2026. For questions about implementation specifics, clarify input data format before starting.*