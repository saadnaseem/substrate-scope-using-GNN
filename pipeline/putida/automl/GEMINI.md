# CLAUDE.md - Instructions for Claude Code

## Project: Microbial Substrate Prediction Model

This document provides comprehensive instructions for GEMINI to understand, execute, analyze, and improve this substrate prediction pipeline.

---
API key: supplied via the GOOGLE_API_KEY environment variable, never committed.
<REDACTED: rotate this key>

<REDACTED: rotate this key>

## 1. PROJECT OVERVIEW

### 1.1 Objective
Build a publication-quality machine learning model to predict whether small molecules are substrates for a microbial system using Morfeus molecular descriptors.

### 1.2 Key Files
```
substrate_prediction/
├── GEMINI.md                      # This file - instructions for llm
├── substrate_prediction_model.py  # Main ML pipeline
├── shap_analysis_module.py        # SHAP interpretability module
├── DOCUMENTATION.md               # Detailed documentation
├── output.csv                     # Input data (user provides)
├── requirements.txt               # Dependencies
├── logs/                          # Execution logs
│   └── run_YYYYMMDD_HHMMSS.log
└── substrate_prediction_results/  # Output directory
    ├── models/
    ├── figures/
    └── reports/
```

### 1.3 Data Schema
Input file `output.csv` must contain:
- `compound`: Unique identifier (string)
- `activity`: Binary target (0 or 1)
- `SMILES`: Molecular structure (string)
- Features: `mass`, `radius`, `charge`, `ip`, `ea`, `homo`, `lumo`, `electrophilicity`, `nucleophilicity`, `electrofugality`, `nucleofugality`, `dipole_x`, `dipole_y`, `dipole_z`, `sasa_area`, `sasa_volume`, `disp_area`, `disp_volume`, `disp_p_int`, `disp_p_max`, `disp_p_min`

---

## 2. SETUP INSTRUCTIONS

### 2.1 Environment Setup
```bash
# Create virtual environment (recommended)
python -m venv venv
source venv/bin/activate  # Linux/Mac
# or: venv\Scripts\activate  # Windows

# Install dependencies
pip install -r requirements.txt

# If requirements.txt doesn't exist, install manually:
pip install autogluon pandas numpy scikit-learn matplotlib seaborn shap scipy tqdm joblib rdkit-pypi
```

### 2.2 Verify Installation
```bash
python -c "from autogluon.tabular import TabularPredictor; print('AutoGluon OK')"
python -c "import shap; print('SHAP OK')"
python -c "from rdkit import Chem; print('RDKit OK')"
```

### 2.3 Create Required Directories
```bash
mkdir -p logs substrate_prediction_results/{models,figures,reports}
```

---

## 3. EXECUTION WORKFLOW

### 3.1 Step-by-Step Execution

**IMPORTANT**: Execute each step sequentially. Log all outputs. Fix errors before proceeding.

#### Step 1: Data Validation
```bash
# First, validate the input data
python -c "
import pandas as pd
import sys

df = pd.read_csv('output.csv')
print('='*60)
print('DATA VALIDATION REPORT')
print('='*60)
print(f'Total samples: {len(df)}')
print(f'Columns: {list(df.columns)}')
print(f'\nClass distribution:')
print(df['activity'].value_counts())
print(f'\nMissing values:')
print(df.isnull().sum())
print(f'\nFeature statistics:')
print(df.describe())

# Check for required columns
required = ['compound', 'activity', 'mass', 'radius', 'charge', 'ip', 'ea', 
            'homo', 'lumo', 'electrophilicity', 'nucleophilicity']
missing = [c for c in required if c not in df.columns]
if missing:
    print(f'\n❌ MISSING COLUMNS: {missing}')
    sys.exit(1)
else:
    print(f'\n✓ All required columns present')
"
```

#### Step 2: Run Main Pipeline
```bash
# Run with logging
python substrate_prediction_model.py output.csv 2>&1 | tee logs/run_$(date +%Y%m%d_%H%M%S).log
```

#### Step 3: Run SHAP Analysis (if main pipeline succeeds)
```bash
# SHAP analysis requires a trained model
python -c "
from shap_analysis_module import run_shap_analysis
from autogluon.tabular import TabularPredictor
import pandas as pd
from pathlib import Path

# Load trained model
predictor = TabularPredictor.load('substrate_prediction_results/models/best_model')

# Load data
df = pd.read_csv('output.csv')
# ... (additional SHAP analysis code)
"
```

#### Step 4: Generate Final Report
```bash
# Compile all results into final report
python -c "
from pathlib import Path
import json

results_dir = Path('substrate_prediction_results')
print('Generated files:')
for f in results_dir.rglob('*'):
    if f.is_file():
        print(f'  {f}')
"
```

---

## 4. ERROR HANDLING PROTOCOLS

### 4.1 Common Errors and Fixes

| Error | Cause | Fix |
|-------|-------|-----|
| `ModuleNotFoundError: autogluon` | Not installed | `pip install autogluon` |
| `FileNotFoundError: output.csv` | Wrong path | Check file location, use absolute path |
| `KeyError: 'activity'` | Column missing/misspelled | Check CSV headers |
| `ValueError: Target contains NaN` | Missing labels | Drop or impute missing values |
| `MemoryError` | Dataset too large | Reduce `time_limit`, use `medium_quality` preset |
| `CUDA out of memory` | GPU memory full | Set `AG_FIT_ARGS={'num_gpus': 0}` |

### 4.2 Error Recovery Strategy
```python
# Wrap main execution in try-except with logging
import traceback
import logging
from datetime import datetime

logging.basicConfig(
    filename=f'logs/error_{datetime.now().strftime("%Y%m%d_%H%M%S")}.log',
    level=logging.DEBUG,
    format='%(asctime)s - %(levelname)s - %(message)s'
)

try:
    # Main code here
    pass
except Exception as e:
    logging.error(f"Error: {str(e)}")
    logging.error(traceback.format_exc())
    raise
```

---

## 5. ANALYSIS CHECKLIST

### 5.1 Required Analyses (Must Complete)
- [ ] Data validation and statistics
- [ ] Class distribution analysis
- [ ] Train/test split verification
- [ ] Model training with AutoGluon best_quality
- [ ] Bootstrap validation (1000 iterations)
- [ ] Metrics calculation with 95% CI
- [ ] Feature importance (permutation)
- [ ] Compound-level error analysis
- [ ] ROC and PR curve generation
- [ ] Calibration plot

### 5.2 Recommended Analyses (Should Complete)
- [ ] SHAP global importance
- [ ] SHAP summary plots
- [ ] SHAP dependence plots for top 5 features
- [ ] Misclassified compound SHAP analysis
- [ ] Feature correlation heatmap
- [ ] Learning curves
- [ ] Model comparison (vs baselines)

### 5.3 Advanced Analyses (Nice to Have)
- [ ] Activity cliff detection
- [ ] Applicability domain assessment
- [ ] Feature interaction analysis
- [ ] Sensitivity analysis (vary parameters)
- [ ] Cross-validation learning curves
- [ ] Ensemble model weights visualization

---

## 6. CODE QUALITY STANDARDS

### 6.1 Coding Practices
```python
# ALWAYS follow these practices:

# 1. Type hints
def calculate_metrics(y_true: np.ndarray, y_pred: np.ndarray) -> Dict[str, float]:
    pass

# 2. Docstrings (Google style)
def function_name(param1: type, param2: type) -> return_type:
    """
    Brief description.
    
    Parameters
    ----------
    param1 : type
        Description of param1
    param2 : type
        Description of param2
        
    Returns
    -------
    return_type
        Description of return value
        
    Raises
    ------
    ValueError
        When invalid input provided
    """
    pass

# 3. Logging instead of print
import logging
logger = logging.getLogger(__name__)
logger.info("Processing started")  # NOT: print("Processing started")

# 4. Configuration management
from dataclasses import dataclass

@dataclass
class Config:
    random_seed: int = 42
    test_size: float = 0.20
    n_bootstrap: int = 1000

# 5. Error handling
try:
    result = risky_operation()
except SpecificError as e:
    logger.error(f"Operation failed: {e}")
    raise
```

### 6.2 File Organization
```python
# Each Python file should have:
# 1. Module docstring
# 2. Imports (stdlib, third-party, local)
# 3. Constants/Config
# 4. Classes
# 5. Functions
# 6. Main block

"""
Module docstring describing purpose.
"""

# Standard library
import os
import sys
from pathlib import Path

# Third-party
import numpy as np
import pandas as pd

# Local
from .utils import helper_function

# Constants
DEFAULT_SEED = 42

# Classes
class MyClass:
    pass

# Functions
def my_function():
    pass

# Main
if __name__ == "__main__":
    main()
```

---

## 7. LOGGING REQUIREMENTS

### 7.1 What to Log

**ALWAYS log:**
- Script start/end times
- Data loading statistics
- Model training progress
- All metrics with values
- Errors with full tracebacks
- File paths of generated outputs
- Configuration parameters used
- Warnings and their resolutions

### 7.2 Logging Setup
```python
import logging
from datetime import datetime
from pathlib import Path

def setup_logging(log_dir: str = "logs") -> logging.Logger:
    """Configure comprehensive logging."""
    Path(log_dir).mkdir(exist_ok=True)
    
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    log_file = f"{log_dir}/run_{timestamp}.log"
    
    # Create logger
    logger = logging.getLogger("substrate_prediction")
    logger.setLevel(logging.DEBUG)
    
    # File handler (detailed)
    fh = logging.FileHandler(log_file)
    fh.setLevel(logging.DEBUG)
    fh.setFormatter(logging.Formatter(
        '%(asctime)s - %(name)s - %(levelname)s - %(funcName)s:%(lineno)d - %(message)s'
    ))
    
    # Console handler (summary)
    ch = logging.StreamHandler()
    ch.setLevel(logging.INFO)
    ch.setFormatter(logging.Formatter('%(levelname)s: %(message)s'))
    
    logger.addHandler(fh)
    logger.addHandler(ch)
    
    logger.info(f"Logging to: {log_file}")
    return logger
```

### 7.3 Log File Structure
```
logs/
├── run_20250126_143022.log      # Main execution log
├── error_20250126_143022.log    # Error-only log (if errors occur)
├── metrics_20250126_143022.json # Structured metrics output
└── config_20250126_143022.json  # Configuration snapshot
```

---

## 8. ITERATION AND IMPROVEMENT PROTOCOL

### 8.1 After Each Run, Evaluate:

1. **Performance Check**
   - Is balanced_accuracy > 0.70? If not, investigate data quality
   - Is ROC-AUC > 0.75? If not, consider more features
   - Are CIs narrow? If not, increase bootstrap iterations

2. **Error Analysis**
   - Which compounds are always wrong?
   - Do they share structural features?
   - Are there activity cliffs?

3. **Feature Analysis**
   - Are top features biologically meaningful?
   - Are any features highly correlated?
   - Should we add derived features?

### 8.2 Improvement Strategies

```python
# Strategy 1: Feature Engineering
def add_derived_features(df: pd.DataFrame) -> pd.DataFrame:
    """Add potentially useful derived features."""
    # Dipole magnitude
    df['dipole_magnitude'] = np.sqrt(
        df['dipole_x']**2 + df['dipole_y']**2 + df['dipole_z']**2
    )
    
    # HOMO-LUMO gap (important for reactivity)
    df['homo_lumo_gap'] = df['lumo'] - df['homo']
    
    # Polarizability range
    df['disp_p_range'] = df['disp_p_max'] - df['disp_p_min']
    
    # Surface area to volume ratio
    df['sasa_ratio'] = df['sasa_area'] / df['sasa_volume'].replace(0, np.nan)
    
    return df

# Strategy 2: Handle Class Imbalance
from imblearn.over_sampling import SMOTE

def balance_classes(X: pd.DataFrame, y: pd.Series) -> Tuple[pd.DataFrame, pd.Series]:
    """Apply SMOTE to balance classes."""
    smote = SMOTE(random_state=42)
    X_balanced, y_balanced = smote.fit_resample(X, y)
    return pd.DataFrame(X_balanced, columns=X.columns), pd.Series(y_balanced)

# Strategy 3: Optimize AutoGluon
def train_with_optimization(train_data, label):
    """Train with optimized settings."""
    predictor = TabularPredictor(
        label=label,
        eval_metric='balanced_accuracy',
        problem_type='binary'
    ).fit(
        train_data,
        presets='best_quality',
        time_limit=3600,  # More time
        num_bag_folds=10,  # More folds
        num_stack_levels=2,  # More stacking
        calibrate_decision_threshold=True  # Optimize threshold
    )
    return predictor
```

### 8.3 Version Control for Iterations
```bash
# After each significant change, save state
git add -A
git commit -m "Iteration X: [description of changes and results]"

# Tag releases
git tag -a v1.0 -m "Initial model, balanced_accuracy=0.78"
git tag -a v1.1 -m "Added derived features, balanced_accuracy=0.82"
```

---

## 9. FEATURE ADDITIONS TO IMPLEMENT

### 9.1 Priority 1: Essential Features

```python
# 1. Add comprehensive logging throughout
# Location: substrate_prediction_model.py

# 2. Add progress bars for long operations
from tqdm import tqdm
for i in tqdm(range(n_iterations), desc="Bootstrap"):
    # iteration code
    pass

# 3. Add checkpointing for bootstrap
def run_bootstrap_with_checkpoints(df, n_iterations, checkpoint_every=100):
    """Run bootstrap with periodic saving."""
    results = []
    for i in range(n_iterations):
        result = run_single_iteration(df, i)
        results.append(result)
        
        if (i + 1) % checkpoint_every == 0:
            save_checkpoint(results, f'checkpoint_{i+1}.pkl')
            logger.info(f"Checkpoint saved at iteration {i+1}")
    
    return results

# 4. Add early stopping based on CI convergence
def check_ci_convergence(metrics_list, threshold=0.01):
    """Check if confidence intervals have stabilized."""
    if len(metrics_list) < 100:
        return False
    
    recent = metrics_list[-100:]
    ci_width = np.percentile(recent, 97.5) - np.percentile(recent, 2.5)
    return ci_width < threshold
```

### 9.2 Priority 2: Analysis Enhancements

```python
# 1. Activity cliff detection
def detect_activity_cliffs(smiles_list, activities, threshold=0.8):
    """Find structurally similar compounds with opposite activities."""
    from rdkit import Chem
    from rdkit.Chem import AllChem, DataStructs
    
    mols = [Chem.MolFromSmiles(s) for s in smiles_list]
    fps = [AllChem.GetMorganFingerprintAsBitVect(m, 2) for m in mols if m]
    
    cliffs = []
    for i in range(len(fps)):
        for j in range(i+1, len(fps)):
            sim = DataStructs.TanimotoSimilarity(fps[i], fps[j])
            if sim >= threshold and activities[i] != activities[j]:
                cliffs.append({
                    'compound_1': smiles_list[i],
                    'compound_2': smiles_list[j],
                    'similarity': sim,
                    'activity_1': activities[i],
                    'activity_2': activities[j]
                })
    
    return pd.DataFrame(cliffs)

# 2. Applicability domain assessment
def assess_applicability_domain(X_train, X_test, method='leverage'):
    """Assess if test compounds are within model's applicability domain."""
    if method == 'leverage':
        # Williams plot approach
        H = X_train @ np.linalg.pinv(X_train.T @ X_train) @ X_train.T
        h_star = 3 * (X_train.shape[1] + 1) / X_train.shape[0]
        
        leverages = []
        for i in range(len(X_test)):
            x = X_test.iloc[i].values
            h = x @ np.linalg.pinv(X_train.T @ X_train) @ x.T
            leverages.append(h)
        
        in_domain = np.array(leverages) < h_star
        return in_domain, leverages, h_star
    
    elif method == 'knn':
        from sklearn.neighbors import NearestNeighbors
        nn = NearestNeighbors(n_neighbors=5).fit(X_train)
        distances, _ = nn.kneighbors(X_test)
        threshold = np.percentile(nn.kneighbors(X_train)[0].mean(axis=1), 95)
        in_domain = distances.mean(axis=1) < threshold
        return in_domain, distances.mean(axis=1), threshold

# 3. Learning curve analysis
def plot_learning_curves(X, y, predictor_class, output_path):
    """Generate learning curves to assess data sufficiency."""
    from sklearn.model_selection import learning_curve
    
    train_sizes, train_scores, test_scores = learning_curve(
        predictor_class, X, y,
        train_sizes=np.linspace(0.1, 1.0, 10),
        cv=5,
        scoring='balanced_accuracy'
    )
    
    plt.figure(figsize=(10, 6))
    plt.plot(train_sizes, train_scores.mean(axis=1), 'o-', label='Training')
    plt.plot(train_sizes, test_scores.mean(axis=1), 'o-', label='Validation')
    plt.fill_between(train_sizes, 
                     train_scores.mean(axis=1) - train_scores.std(axis=1),
                     train_scores.mean(axis=1) + train_scores.std(axis=1), alpha=0.1)
    plt.fill_between(train_sizes,
                     test_scores.mean(axis=1) - test_scores.std(axis=1),
                     test_scores.mean(axis=1) + test_scores.std(axis=1), alpha=0.1)
    plt.xlabel('Training Set Size')
    plt.ylabel('Balanced Accuracy')
    plt.title('Learning Curves')
    plt.legend()
    plt.savefig(output_path, dpi=300, bbox_inches='tight')
    plt.close()
```

### 9.3 Priority 3: Reporting Enhancements

```python
# 1. Generate LaTeX tables for publication
def generate_latex_metrics_table(metrics_summary: Dict) -> str:
    """Generate LaTeX-formatted metrics table."""
    latex = r"""
\begin{table}[htbp]
\centering
\caption{Model Performance Metrics (N=1000 Bootstrap Iterations)}
\label{tab:metrics}
\begin{tabular}{lccc}
\toprule
Metric & Mean $\pm$ SD & 95\% CI & Median \\
\midrule
"""
    for metric, stats in metrics_summary.items():
        latex += f"{metric.replace('_', ' ').title()} & "
        latex += f"{stats['mean']:.3f} $\\pm$ {stats['std']:.3f} & "
        latex += f"[{stats['ci_lower']:.3f}, {stats['ci_upper']:.3f}] & "
        latex += f"{stats['median']:.3f} \\\\\n"
    
    latex += r"""
\bottomrule
\end{tabular}
\end{table}
"""
    return latex

# 2. Generate publication-ready figures
def create_publication_figure(metrics_df, output_path):
    """Create multi-panel publication figure."""
    fig = plt.figure(figsize=(12, 10))
    
    # Use publication-quality settings
    plt.rcParams.update({
        'font.size': 10,
        'font.family': 'Arial',
        'axes.linewidth': 1.2,
        'xtick.major.width': 1.2,
        'ytick.major.width': 1.2
    })
    
    # Panel A: ROC curve
    ax1 = fig.add_subplot(221)
    # ... ROC plot code
    ax1.text(-0.1, 1.1, 'A', transform=ax1.transAxes, fontsize=14, fontweight='bold')
    
    # Panel B: PR curve
    ax2 = fig.add_subplot(222)
    # ... PR plot code
    ax2.text(-0.1, 1.1, 'B', transform=ax2.transAxes, fontsize=14, fontweight='bold')
    
    # etc.
    
    plt.tight_layout()
    plt.savefig(output_path, dpi=300, bbox_inches='tight')
    plt.close()
```

---

## 10. FINAL CHECKLIST BEFORE COMPLETION

### 10.1 Code Quality
- [ ] All functions have docstrings
- [ ] Type hints on all function signatures
- [ ] No hardcoded paths (use config or arguments)
- [ ] All imports at top of files
- [ ] No unused imports or variables
- [ ] Consistent naming conventions
- [ ] Error handling for all I/O operations

### 10.2 Analysis Quality
- [ ] Metrics have confidence intervals
- [ ] Feature importance has p-values
- [ ] Misclassified compounds analyzed
- [ ] Results are reproducible (seeds set)
- [ ] All figures have labels and legends
- [ ] All tables have captions

### 10.3 Documentation
- [ ] README.md complete
- [ ] CLAUDE.md up to date
- [ ] requirements.txt complete
- [ ] Example usage provided
- [ ] Output format documented

### 10.4 Output Files
- [ ] `reports/analysis_report.md` - Main report
- [ ] `reports/metrics_summary.csv` - All metrics
- [ ] `reports/compound_analysis.csv` - Per-compound results
- [ ] `figures/roc_pr_curves.png` - ROC and PR curves
- [ ] `figures/feature_importance.png` - Feature importance
- [ ] `figures/shap_summary.png` - SHAP analysis
- [ ] `figures/compound_analysis.png` - Error analysis
- [ ] `logs/run_*.log` - Execution logs

---

## 11. COMMANDS REFERENCE

### Quick Commands
```bash
# Full pipeline
python substrate_prediction_model.py output.csv

# Validate data only
python -c "import pandas as pd; df=pd.read_csv('output.csv'); print(df.info())"

# Quick test (reduced iterations)
python -c "
from substrate_prediction_model import Config
Config.N_BOOTSTRAP_ITERATIONS = 10
Config.TIME_LIMIT = 60
from substrate_prediction_model import run_full_pipeline
run_full_pipeline('output.csv')
"

# Generate just figures
python -c "
from substrate_prediction_model import *
# load results and regenerate figures
"

# Check results
ls -la substrate_prediction_results/**/*
```

### Debug Commands
```bash
# Check AutoGluon models
python -c "
from autogluon.tabular import TabularPredictor
p = TabularPredictor.load('substrate_prediction_results/models/best_model')
print(p.leaderboard())
"

# Check feature importance
python -c "
import pandas as pd
fi = pd.read_csv('substrate_prediction_results/reports/feature_importance.csv')
print(fi.head(10))
"
```

---

## 12. CONTACT AND SUPPORT

For issues with:
- **AutoGluon**: https://github.com/autogluon/autogluon/issues
- **SHAP**: https://github.com/slundberg/shap/issues
- **This pipeline**: Create detailed issue with logs

Remember: **Always include full error logs and data statistics when reporting issues.**
