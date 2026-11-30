# Substrate Prediction Model: Documentation & Publication Strategy

## Table of Contents
1. [Project Overview](#1-project-overview)
2. [Metrics Deep Dive](#2-metrics-deep-dive)
3. [Implementation Details](#3-implementation-details)
4. [Publication Strategy](#4-publication-strategy)
5. [Additional Analyses for High-Impact Publication](#5-additional-analyses-for-high-impact-publication)
6. [Troubleshooting Guide](#6-troubleshooting-guide)

---

## 1. Project Overview

### 1.1 Objective
Build and rigorously validate a machine learning model to predict whether small molecules are substrates for a microbial system (binary classification: 1=substrate, 0=non-substrate) using Morfeus molecular descriptors.

### 1.2 Data Requirements
Input file: `output.csv` with columns:
- `compound`: Unique identifier for each molecule
- `activity`: Binary target (1 or 0)
- `SMILES`: Molecular structure
- **Morfeus Descriptors** (features):
  - `mass`: Molecular mass
  - `radius`: Molecular radius
  - `charge`: Net molecular charge
  - `ip`: Ionization potential
  - `ea`: Electron affinity
  - `homo`: Highest occupied molecular orbital energy
  - `lumo`: Lowest unoccupied molecular orbital energy
  - `electrophilicity`: Electrophilicity index
  - `nucleophilicity`: Nucleophilicity index
  - `electrofugality`: Electrofugality index
  - `nucleofugality`: Nucleofugality index
  - `dipole_x`, `dipole_y`, `dipole_z`: Dipole moment components
  - `sasa_area`, `sasa_volume`: Solvent-accessible surface area metrics
  - `disp_area`, `disp_volume`: Dispersion-related metrics
  - `disp_p_int`, `disp_p_max`, `disp_p_min`: Dispersion polarizability parameters

### 1.3 Why AutoGluon?
Based on PubMed literature and AutoGluon documentation:
- **State-of-the-art performance**: Best-quality preset uses ~100 models via TabRepo's zeroshot portfolio
- **Automatic ensemble stacking**: Multi-layer stacking with bagged ensembles
- **No hyperparameter tuning needed**: Automatically selects optimal configurations
- **Handles tabular data expertly**: Outperforms manual ML pipelines in most cases
- **Interpretability**: Built-in permutation feature importance

---

## 2. Metrics Deep Dive

### 2.1 Why Each Metric Matters

| Metric | Description | When to Use | Interpretation |
|--------|-------------|-------------|----------------|
| **Balanced Accuracy** | Average of recall for each class | Imbalanced datasets | 0.5 = random, 1.0 = perfect |
| **ROC-AUC** | Area under ROC curve | Overall discrimination | 0.5 = random, 1.0 = perfect |
| **PR-AUC** | Area under Precision-Recall curve | Imbalanced data, rare class important | Higher = better rare class detection |
| **F1 Score** | Harmonic mean of precision & recall | Balance precision/recall trade-off | Higher when both are high |
| **MCC** | Matthews Correlation Coefficient | Most informative single metric | -1 to +1, handles imbalance well |
| **Precision** | TP / (TP + FP) | When false positives are costly | High = few false positives |
| **Recall** | TP / (TP + FN) | When false negatives are costly | High = few false negatives |
| **Brier Score** | Mean squared error of predictions | Probability calibration | Lower = better calibrated |

### 2.2 Recommended Primary Metric: Balanced Accuracy + ROC-AUC

For substrate prediction with potentially imbalanced classes:
1. **Balanced Accuracy** for threshold-dependent evaluation (handles class imbalance)
2. **ROC-AUC** for threshold-independent evaluation
3. **MCC** as a single summary statistic (recommended by reviewers)
4. **PR-AUC** if positive class (substrates) is rare and important

### 2.3 Statistical Reporting Requirements

For high-impact journals, report:
- Mean ± Standard Deviation
- 95% Confidence Intervals (from bootstrap)
- Median (robust to outliers)
- Min/Max (distribution range)
- p-values for feature importance

---

## 3. Implementation Details

### 3.1 Data Splitting Strategy

```
Full Dataset
    │
    ├── 80% Training Data
    │   └── Used for cross-validation within AutoGluon
    │       (AutoGluon handles internal validation via bagging)
    │
    └── 20% Holdout Test Data
        └── Final evaluation (never seen during training)
```

**Why stratified splitting?**
- Maintains class proportions in both splits
- Critical for imbalanced datasets
- Ensures test set is representative

### 3.2 Bootstrap Validation (1000 Iterations)

Purpose: Robust uncertainty quantification

```
For each iteration i = 1 to 1000:
    1. Set random seed = base_seed + i
    2. Randomly split data (stratified, 80/20)
    3. Train model on training set
    4. Evaluate on test set
    5. Store metrics and per-compound predictions
    
Aggregate:
    - Calculate 95% CI from percentiles [2.5%, 97.5%]
    - Track which compounds were correct/incorrect
    - Identify consistently misclassified compounds
```

### 3.3 AutoGluon Configuration

```python
# Best quality preset settings (what happens under the hood):
predictor.fit(
    train_data=train_data,
    presets='best_quality',  # or 'high_quality' for faster training
    time_limit=600,  # seconds
    # Automatically includes:
    # - 8-fold bagging
    # - Multi-layer stacking
    # - ~100 diverse models (LightGBM, CatBoost, XGBoost, NN, etc.)
    # - Weighted ensemble of best models
)
```

### 3.4 Feature Importance Methods

1. **Permutation Importance** (AutoGluon built-in):
   - Shuffles each feature and measures performance drop
   - Model-agnostic
   - Provides p-values and standard deviations

2. **SHAP Values** (separate module):
   - Theoretically grounded (Shapley values from game theory)
   - Provides local and global explanations
   - Shows feature interactions
   - Publication gold standard for interpretability

---

## 4. Publication Strategy

### 4.1 Target Journals

For microbial substrate prediction with ML:

| Journal | Impact Factor | Focus | Key Requirements |
|---------|---------------|-------|------------------|
| *Nature Communications* | ~17 | Broad science | Novelty, reproducibility |
| *ACS Synthetic Biology* | ~5 | Synthetic bio | Biological validation |
| *Metabolic Engineering* | ~8 | Metab. eng. | Practical applications |
| *Journal of Cheminformatics* | ~8 | Cheminformatics | Methods rigor, code |
| *Bioinformatics* | ~6 | Computational biology | Novel algorithms |

### 4.2 Required Figures

1. **Figure 1**: Model performance (ROC curves, PR curves)
2. **Figure 2**: Bootstrap distribution of metrics with CIs
3. **Figure 3**: Feature importance (SHAP summary plot)
4. **Figure 4**: Compound-level analysis (correct/incorrect categories)
5. **Figure 5**: Mechanistic interpretation (SHAP dependence plots)

### 4.3 Required Tables

1. **Table 1**: Dataset statistics (n compounds, class distribution)
2. **Table 2**: Full metrics with CIs
3. **Table 3**: Top features with importance scores
4. **Table 4**: Misclassified compounds with potential explanations
5. **Table S1**: All molecular descriptors with descriptions

### 4.4 Code & Data Availability Statement

```
Code Availability: All code is available at [GitHub repository URL].
The machine learning pipeline was implemented using AutoGluon v1.X 
and Python 3.X. SHAP analysis used the shap library v0.X.

Data Availability: The complete dataset including molecular descriptors
and activity labels is available in Supplementary Data 1. SMILES 
structures are provided for reproducibility.
```

---

## 5. Additional Analyses for High-Impact Publication

### 5.1 Activity Cliff Analysis

**What**: Identify structurally similar compounds with opposite activities
**Why**: Explains why some compounds are hard to predict
**How**:
```python
# Calculate molecular similarity using RDKit
from rdkit import Chem
from rdkit.Chem import AllChem, DataStructs

def find_activity_cliffs(smiles_list, activities, similarity_threshold=0.8):
    """Find pairs of similar compounds with different activities."""
    fps = [AllChem.GetMorganFingerprintAsBitVect(Chem.MolFromSmiles(s), 2) 
           for s in smiles_list]
    
    cliffs = []
    for i in range(len(fps)):
        for j in range(i+1, len(fps)):
            sim = DataStructs.TanimotoSimilarity(fps[i], fps[j])
            if sim >= similarity_threshold and activities[i] != activities[j]:
                cliffs.append((i, j, sim))
    return cliffs
```

### 5.2 Applicability Domain Assessment

**What**: Define the chemical space where predictions are reliable
**Why**: Prevents extrapolation errors
**How**:
```python
# Using convex hull or k-NN distance
from sklearn.neighbors import NearestNeighbors

def check_applicability_domain(X_train, X_new, threshold_percentile=95):
    """Check if new compounds are within training domain."""
    nn = NearestNeighbors(n_neighbors=3).fit(X_train)
    distances, _ = nn.kneighbors(X_train)
    threshold = np.percentile(distances.mean(axis=1), threshold_percentile)
    
    new_distances, _ = nn.kneighbors(X_new)
    in_domain = new_distances.mean(axis=1) <= threshold
    return in_domain
```

### 5.3 Matched Molecular Pair Analysis (MMPA)

**What**: Find structural transformations that change activity
**Why**: Identifies key functional groups for activity
**Reference**: Based on PubMed articles on QSAR with MMPA (DOI: [10.1007/s11030-024-10809-9](https://doi.org/10.1007/s11030-024-10809-9))

### 5.4 External Validation

**What**: Test on completely independent dataset
**Why**: Strongest evidence of generalizability
**How**:
1. Collect literature data for same biological system
2. Calculate Morfeus descriptors for external compounds
3. Apply trained model and report metrics

### 5.5 Prospective Validation

**What**: Experimentally test top predictions
**Why**: Gold standard for practical utility
**How**:
1. Select highest-confidence predicted substrates
2. Select highest-confidence predicted non-substrates
3. Experimentally validate
4. Report prospective accuracy

### 5.6 Model Comparison

**What**: Benchmark against simpler baselines
**Why**: Demonstrates value of complex model
**Include**:
- Logistic Regression
- Random Forest (single, not ensemble)
- Simple neural network
- AutoGluon ensemble (your model)

### 5.7 Sensitivity Analysis

**What**: Test robustness to parameter choices
**Parameters to vary**:
- Test set size (10%, 20%, 30%)
- Number of bootstrap iterations
- AutoGluon time limit
- Feature subsets (electronic vs. steric vs. all)

---

## 6. Troubleshooting Guide

### 6.1 Common Issues

| Issue | Cause | Solution |
|-------|-------|----------|
| Poor performance | Class imbalance | Use balanced_accuracy metric |
| Overfitting | Small dataset | Increase regularization, use simpler model |
| High variance in bootstrap | Few samples | Use more iterations, report CIs |
| Missing values | Incomplete descriptors | Impute or drop affected rows |
| SHAP slow | Large dataset | Subsample or use TreeExplainer |

### 6.2 Performance Expectations

Based on literature for similar QSAR tasks:
- **Excellent**: ROC-AUC > 0.90, Balanced Accuracy > 0.85
- **Good**: ROC-AUC > 0.80, Balanced Accuracy > 0.75
- **Acceptable**: ROC-AUC > 0.70, Balanced Accuracy > 0.65
- **Poor**: ROC-AUC < 0.70

### 6.3 When Results Are Poor

1. Check for data leakage
2. Examine class distribution
3. Consider additional descriptors
4. Look for experimental errors in training data
5. Check if problem is inherently difficult (activity cliffs)

---

## References

1. Lundberg, S.M., Lee, S.I. (2017). A Unified Approach to Interpreting Model Predictions. NeurIPS.
2. Gomatam, A. et al. (2024). Improved QSAR models for PARP-1 inhibition using data balancing, interpretable machine learning, and matched molecular pair analysis. Molecular Diversity. DOI: [10.1007/s11030-024-10809-9](https://doi.org/10.1007/s11030-024-10809-9)
3. Wang, H. et al. (2024). Prediction of Skin Sensitization: Machine Learning and Dempster-Shafer Theory. Chemical Research in Toxicology. DOI: [10.1021/acs.chemrestox.3c00396](https://doi.org/10.1021/acs.chemrestox.3c00396)
4. AutoGluon Documentation: https://auto.gluon.ai/

---

## Quick Start

```bash
# Install dependencies
pip install autogluon pandas numpy scikit-learn matplotlib seaborn shap

# Run full pipeline
python substrate_prediction_model.py output.csv

# Results will be in ./substrate_prediction_results/
```

## Questions to Ask Before Publication

1. Is your dataset large enough for reliable conclusions?
2. Are the molecular descriptors appropriate for this biological system?
3. Can you validate computationally identified important features experimentally?
4. What is the practical application of this model?
5. How does this advance the field beyond existing methods?
