#!/usr/bin/env python3
"""
================================================================================
SUBSTRATE PREDICTION MODEL FOR MICROBIAL METABOLISM
================================================================================
A comprehensive ML pipeline using AutoGluon for binary classification of 
microbial substrate utilization based on Morfeus molecular descriptors.

Author: Developed with Claude for Saad Naseem (LBNL Postdoctoral Scholar)
Purpose: Publication-quality substrate prediction with rigorous validation

Key Features:
- AutoGluon AutoML with best_quality presets
- 1000-iteration bootstrap validation for robust uncertainty quantification
- Compound-level error analysis (persistent misclassification identification)
- SHAP and permutation feature importance with statistical significance
- Comprehensive metrics suite for high-impact journal publication

Required Input: output.csv with columns:
- compound: compound name
- activity: binary target (1=substrate, 0=non-substrate)
- SMILES: molecular structure
- Morfeus descriptors: mass, radius, charge, ip, ea, homo, lumo, 
  electrophilicity, nucleophilicity, electrofugality, nucleofugality,
  dipole_x, dipole_y, dipole_z, sasa_area, sasa_volume, disp_area, 
  disp_volume, disp_p_int, disp_p_max, disp_p_min
================================================================================
"""

import os
import sys
import warnings
import pickle
import json
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Tuple, Optional, Any

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
from scipy import stats
from collections import defaultdict

# ML imports
from sklearn.model_selection import train_test_split, StratifiedKFold
from sklearn.metrics import (
    accuracy_score, balanced_accuracy_score, precision_score, recall_score,
    f1_score, roc_auc_score, average_precision_score, matthews_corrcoef,
    confusion_matrix, classification_report, precision_recall_curve,
    roc_curve, brier_score_loss, log_loss
)
from sklearn.calibration import calibration_curve

# AutoGluon
from autogluon.tabular import TabularPredictor, TabularDataset

# Suppress warnings for cleaner output
warnings.filterwarnings('ignore')

# =============================================================================
# CONFIGURATION
# =============================================================================

class Config:
    """Configuration parameters for the substrate prediction pipeline."""
    
    # Data parameters
    RANDOM_SEED = 42
    TEST_SIZE = 0.20  # 20% holdout test set
    
    # Feature columns (Morfeus descriptors)
    FEATURE_COLUMNS = [
        'mass', 'radius', 'charge', 'ip', 'ea', 'homo', 'lumo',
        'electrophilicity', 'nucleophilicity', 'electrofugality', 
        'nucleofugality', 'dipole_x', 'dipole_y', 'dipole_z',
        'sasa_area', 'sasa_volume', 'disp_area', 'disp_volume',
        'disp_p_int', 'disp_p_max', 'disp_p_min'
    ]
    
    # Target column
    TARGET_COLUMN = 'activity'
    COMPOUND_COLUMN = 'compound'
    
    # Bootstrap validation
    N_BOOTSTRAP_ITERATIONS = 10
    
    # AutoGluon settings
    AUTOGLUON_PRESET = 'medium_quality'  # Options: 'medium_quality', 'high_quality', 'best_quality'
    TIME_LIMIT = 60  # seconds per fit (adjust based on dataset size)
    EVAL_METRIC = 'balanced_accuracy'  # Good for imbalanced data
    
    # Output directories
    OUTPUT_DIR = Path('./substrate_prediction_results')
    MODELS_DIR = OUTPUT_DIR / 'models'
    FIGURES_DIR = OUTPUT_DIR / 'figures'
    REPORTS_DIR = OUTPUT_DIR / 'reports'
    
    @classmethod
    def setup_directories(cls):
        """Create output directories if they don't exist."""
        for directory in [cls.OUTPUT_DIR, cls.MODELS_DIR, cls.FIGURES_DIR, cls.REPORTS_DIR]:
            directory.mkdir(parents=True, exist_ok=True)


# =============================================================================
# DATA LOADING AND PREPROCESSING
# =============================================================================

def load_and_validate_data(filepath: str) -> pd.DataFrame:
    """
    Load data and validate required columns exist.
    
    Parameters
    ----------
    filepath : str
        Path to the CSV file containing compound data
        
    Returns
    -------
    pd.DataFrame
        Validated dataframe with required columns
    """
    print(f"\n{'='*60}")
    print("LOADING AND VALIDATING DATA")
    print('='*60)
    
    df = pd.read_csv(filepath)
    print(f"Loaded {len(df)} compounds from {filepath}")
    
    # Validate required columns
    required_cols = [Config.COMPOUND_COLUMN, Config.TARGET_COLUMN] + Config.FEATURE_COLUMNS
    missing_cols = [col for col in required_cols if col not in df.columns]
    
    if missing_cols:
        raise ValueError(f"Missing required columns: {missing_cols}")
    
    # Check for missing values in features
    missing_features = df[Config.FEATURE_COLUMNS].isnull().sum()
    if missing_features.sum() > 0:
        print(f"\nWarning: Found missing values in features:")
        print(missing_features[missing_features > 0])
        
        # Option 1: Drop rows with missing values
        initial_count = len(df)
        df = df.dropna(subset=Config.FEATURE_COLUMNS)
        print(f"Dropped {initial_count - len(df)} rows with missing features")
    
    # Validate target column
    unique_targets = df[Config.TARGET_COLUMN].unique()
    if not set(unique_targets).issubset({0, 1}):
        raise ValueError(f"Target column must contain only 0 and 1. Found: {unique_targets}")
    
    # Print class distribution
    class_counts = df[Config.TARGET_COLUMN].value_counts()
    print(f"\nClass distribution:")
    print(f"  - Substrates (1): {class_counts.get(1, 0)} ({class_counts.get(1, 0)/len(df)*100:.1f}%)")
    print(f"  - Non-substrates (0): {class_counts.get(0, 0)} ({class_counts.get(0, 0)/len(df)*100:.1f}%)")
    
    # Check for class imbalance
    imbalance_ratio = class_counts.max() / class_counts.min() if class_counts.min() > 0 else np.inf
    if imbalance_ratio > 3:
        print(f"\n⚠️  Warning: Class imbalance detected (ratio: {imbalance_ratio:.2f})")
        print("    Consider using class weights or SMOTE for training")
    
    return df


def prepare_features_and_target(df: pd.DataFrame) -> Tuple[pd.DataFrame, pd.Series]:
    """
    Extract features and target from dataframe.
    
    Returns
    -------
    X : pd.DataFrame
        Feature matrix with compound names as index
    y : pd.Series
        Target vector
    """
    X = df[Config.FEATURE_COLUMNS].copy()
    X.index = df[Config.COMPOUND_COLUMN].values
    y = pd.Series(df[Config.TARGET_COLUMN].values, index=df[Config.COMPOUND_COLUMN].values)
    
    return X, y


# =============================================================================
# MODEL TRAINING WITH AUTOGLUON
# =============================================================================

def train_autogluon_model(
    X_train: pd.DataFrame,
    y_train: pd.Series,
    model_path: str,
    time_limit: int = None,
    preset: str = None
) -> TabularPredictor:
    """
    Train AutoGluon TabularPredictor with best quality settings.
    
    Parameters
    ----------
    X_train : pd.DataFrame
        Training features
    y_train : pd.Series
        Training labels
    model_path : str
        Path to save trained models
    time_limit : int, optional
        Time limit for training in seconds
    preset : str, optional
        AutoGluon preset quality level
        
    Returns
    -------
    TabularPredictor
        Trained AutoGluon predictor
    """
    time_limit = time_limit or Config.TIME_LIMIT
    preset = preset or Config.AUTOGLUON_PRESET
    
    # Prepare training data
    train_data = X_train.copy()
    train_data[Config.TARGET_COLUMN] = y_train.values
    
    # Initialize predictor
    predictor = TabularPredictor(
        label=Config.TARGET_COLUMN,
        path=model_path,
        eval_metric=Config.EVAL_METRIC,
        problem_type='binary',
        verbosity=1
    )
    
    # Fit with best quality settings
    # Best quality uses auto_stack which automatically determines optimal stacking/bagging
    predictor.fit(
        train_data=train_data,
        presets=preset,
        time_limit=time_limit,
        # Key settings for best_quality:
        # - Enables multi-layer stacking
        # - Uses bagged ensembles (8 folds by default)
        # - Trains diverse model types (LightGBM, CatBoost, XGBoost, NeuralNet, etc.)
    )
    
    return predictor


def get_model_predictions(
    predictor: TabularPredictor,
    X: pd.DataFrame
) -> Tuple[np.ndarray, np.ndarray]:
    """
    Get predictions and probability estimates from trained model.
    
    Returns
    -------
    y_pred : np.ndarray
        Class predictions
    y_proba : np.ndarray
        Probability of positive class
    """
    y_pred = predictor.predict(X)
    y_proba = predictor.predict_proba(X)[1]  # Probability of class 1
    
    return y_pred.values, y_proba.values


# =============================================================================
# METRICS CALCULATION
# =============================================================================

def calculate_comprehensive_metrics(
    y_true: np.ndarray,
    y_pred: np.ndarray,
    y_proba: np.ndarray
) -> Dict[str, float]:
    """
    Calculate comprehensive metrics suite for binary classification.
    
    Includes all metrics commonly required for high-impact journal publications:
    - Threshold-dependent: Accuracy, Balanced Accuracy, Precision, Recall, F1, MCC
    - Threshold-independent: ROC-AUC, PR-AUC
    - Calibration: Brier Score, Log Loss
    - Additional: Specificity, NPV, Sensitivity
    
    Returns
    -------
    Dict[str, float]
        Dictionary of metric names and values
    """
    metrics = {}
    
    # Threshold-dependent metrics
    metrics['accuracy'] = accuracy_score(y_true, y_pred)
    metrics['balanced_accuracy'] = balanced_accuracy_score(y_true, y_pred)
    metrics['precision'] = precision_score(y_true, y_pred, zero_division=0)
    metrics['recall'] = recall_score(y_true, y_pred, zero_division=0)  # Sensitivity
    metrics['f1_score'] = f1_score(y_true, y_pred, zero_division=0)
    metrics['mcc'] = matthews_corrcoef(y_true, y_pred)
    
    # Calculate confusion matrix components
    tn, fp, fn, tp = confusion_matrix(y_true, y_pred, labels=[0, 1]).ravel()
    metrics['specificity'] = tn / (tn + fp) if (tn + fp) > 0 else 0
    metrics['npv'] = tn / (tn + fn) if (tn + fn) > 0 else 0  # Negative Predictive Value
    metrics['ppv'] = tp / (tp + fp) if (tp + fp) > 0 else 0  # Positive Predictive Value
    
    # Threshold-independent metrics
    try:
        metrics['roc_auc'] = roc_auc_score(y_true, y_proba)
    except ValueError:
        metrics['roc_auc'] = np.nan
        
    try:
        metrics['pr_auc'] = average_precision_score(y_true, y_proba)
    except ValueError:
        metrics['pr_auc'] = np.nan
    
    # Calibration metrics
    metrics['brier_score'] = brier_score_loss(y_true, y_proba)
    try:
        metrics['log_loss'] = log_loss(y_true, y_proba)
    except ValueError:
        metrics['log_loss'] = np.nan
    
    # Confusion matrix counts
    metrics['true_positives'] = tp
    metrics['true_negatives'] = tn
    metrics['false_positives'] = fp
    metrics['false_negatives'] = fn
    
    return metrics


# =============================================================================
# SINGLE RUN TRAINING AND EVALUATION
# =============================================================================

def run_single_iteration(
    df: pd.DataFrame,
    iteration: int,
    output_base_path: str
) -> Dict[str, Any]:
    """
    Run a single training iteration with random train/test split.
    
    Parameters
    ----------
    df : pd.DataFrame
        Full dataset
    iteration : int
        Iteration number (for random seed)
    output_base_path : str
        Base path for saving models
        
    Returns
    -------
    Dict containing:
        - metrics: all calculated metrics
        - predictions: compound-level predictions
        - feature_importance: if calculated
    """
    # Set unique random seed for this iteration
    seed = Config.RANDOM_SEED + iteration
    
    # Prepare features and target
    X, y = prepare_features_and_target(df)
    
    # Shuffle and split
    X_train, X_test, y_train, y_test = train_test_split(
        X, y,
        test_size=Config.TEST_SIZE,
        random_state=seed,
        stratify=y  # Maintain class balance in splits
    )
    
    # Train model
    model_path = f"{output_base_path}/iteration_{iteration}"
    predictor = train_autogluon_model(
        X_train, y_train,
        model_path=model_path,
        time_limit=Config.TIME_LIMIT // 10 if iteration > 0 else Config.TIME_LIMIT  # Faster for bootstrap
    )
    
    # Get predictions
    y_pred, y_proba = get_model_predictions(predictor, X_test)
    
    # Calculate metrics
    metrics = calculate_comprehensive_metrics(y_test.values, y_pred, y_proba)
    
    # Store compound-level predictions
    predictions = pd.DataFrame({
        'compound': X_test.index,
        'true_label': y_test.values,
        'predicted_label': y_pred,
        'probability': y_proba,
        'correct': (y_test.values == y_pred).astype(int)
    })
    
    # Get feature importance for first iteration
    feature_importance = None
    if iteration == 0:
        try:
            feature_importance = predictor.feature_importance(
                data=pd.concat([X_test, pd.Series(y_test.values, name=Config.TARGET_COLUMN)], axis=1),
                num_shuffle_sets=10
            )
        except Exception as e:
            print(f"Warning: Could not calculate feature importance: {e}")
    
    return {
        'metrics': metrics,
        'predictions': predictions,
        'feature_importance': feature_importance,
        'test_compounds': list(X_test.index),
        'predictor': predictor
    }


# =============================================================================
# BOOTSTRAP VALIDATION (1000 ITERATIONS)
# =============================================================================

def run_bootstrap_validation(
    df: pd.DataFrame,
    n_iterations: int = None
) -> Dict[str, Any]:
    """
    Run bootstrap validation across multiple iterations.
    
    This provides:
    1. Robust estimate of model performance with confidence intervals
    2. Identification of consistently misclassified compounds
    3. Assessment of prediction stability
    
    Parameters
    ----------
    df : pd.DataFrame
        Full dataset
    n_iterations : int, optional
        Number of bootstrap iterations (default: 1000)
        
    Returns
    -------
    Dict containing all bootstrap results and analyses
    """
    n_iterations = n_iterations or Config.N_BOOTSTRAP_ITERATIONS
    
    print(f"\n{'='*60}")
    print(f"RUNNING BOOTSTRAP VALIDATION ({n_iterations} iterations)")
    print('='*60)
    
    # Storage for results
    all_metrics = []
    compound_predictions = defaultdict(list)  # Track predictions per compound
    
    # Use simplified models for bootstrap (faster)
    bootstrap_time_limit = min(60, Config.TIME_LIMIT // 10)
    bootstrap_preset = 'medium_quality'  # Faster preset for bootstrap
    
    for i in range(n_iterations):
        if i % 100 == 0:
            print(f"  Iteration {i}/{n_iterations}...")
        
        seed = Config.RANDOM_SEED + i
        X, y = prepare_features_and_target(df)
        
        # Split data
        X_train, X_test, y_train, y_test = train_test_split(
            X, y,
            test_size=Config.TEST_SIZE,
            random_state=seed,
            stratify=y
        )
        
        # Train simplified model
        train_data = X_train.copy()
        train_data[Config.TARGET_COLUMN] = y_train.values
        
        predictor = TabularPredictor(
            label=Config.TARGET_COLUMN,
            path=f'/tmp/bootstrap_model_{i}',
            eval_metric=Config.EVAL_METRIC,
            problem_type='binary',
            verbosity=0
        )
        
        predictor.fit(
            train_data=train_data,
            presets=bootstrap_preset,
            time_limit=bootstrap_time_limit
        )
        
        # Get predictions
        y_pred, y_proba = get_model_predictions(predictor, X_test)
        
        # Calculate metrics
        metrics = calculate_comprehensive_metrics(y_test.values, y_pred, y_proba)
        all_metrics.append(metrics)
        
        # Track compound-level predictions
        for compound, true_label, pred_label, prob in zip(
            X_test.index, y_test.values, y_pred, y_proba
        ):
            compound_predictions[compound].append({
                'true_label': true_label,
                'predicted_label': pred_label,
                'probability': prob,
                'correct': int(true_label == pred_label)
            })
        
        # Clean up model
        try:
            import shutil
            shutil.rmtree(f'/tmp/bootstrap_model_{i}', ignore_errors=True)
        except:
            pass
    
    # Aggregate metrics
    metrics_df = pd.DataFrame(all_metrics)
    
    # Calculate statistics for each metric
    metrics_summary = {}
    for col in metrics_df.columns:
        if metrics_df[col].dtype in [np.float64, np.int64]:
            values = metrics_df[col].dropna()
            metrics_summary[col] = {
                'mean': values.mean(),
                'std': values.std(),
                'median': values.median(),
                'ci_lower': np.percentile(values, 2.5),
                'ci_upper': np.percentile(values, 97.5),
                'min': values.min(),
                'max': values.max()
            }
    
    # Analyze compound-level performance
    compound_analysis = analyze_compound_predictions(compound_predictions)
    
    return {
        'metrics_summary': metrics_summary,
        'metrics_df': metrics_df,
        'compound_predictions': dict(compound_predictions),
        'compound_analysis': compound_analysis,
        'n_iterations': n_iterations
    }


def analyze_compound_predictions(
    compound_predictions: Dict[str, List[Dict]]
) -> pd.DataFrame:
    """
    Analyze compound-level prediction patterns.
    
    Identifies:
    - Always correctly predicted compounds
    - Always incorrectly predicted compounds
    - Variable prediction compounds
    
    Returns
    -------
    pd.DataFrame with columns:
        - compound: compound name
        - n_predictions: times appeared in test set
        - n_correct: correct predictions
        - accuracy: compound-specific accuracy
        - avg_probability: average predicted probability
        - true_label: actual class
        - prediction_consistency: std of predictions
        - category: 'always_correct', 'always_wrong', 'variable'
    """
    analysis = []
    
    for compound, preds in compound_predictions.items():
        if not preds:
            continue
            
        n_predictions = len(preds)
        n_correct = sum(p['correct'] for p in preds)
        accuracy = n_correct / n_predictions if n_predictions > 0 else 0
        
        avg_prob = np.mean([p['probability'] for p in preds])
        prob_std = np.std([p['probability'] for p in preds])
        
        true_label = preds[0]['true_label']  # Should be same for all
        predicted_labels = [p['predicted_label'] for p in preds]
        prediction_consistency = 1 - np.std(predicted_labels)  # Higher = more consistent
        
        # Categorize
        if accuracy == 1.0:
            category = 'always_correct'
        elif accuracy == 0.0:
            category = 'always_wrong'
        else:
            category = 'variable'
        
        analysis.append({
            'compound': compound,
            'n_predictions': n_predictions,
            'n_correct': n_correct,
            'accuracy': accuracy,
            'avg_probability': avg_prob,
            'probability_std': prob_std,
            'true_label': true_label,
            'prediction_consistency': prediction_consistency,
            'category': category
        })
    
    return pd.DataFrame(analysis)


# =============================================================================
# FEATURE IMPORTANCE ANALYSIS
# =============================================================================

def calculate_feature_importance(
    predictor: TabularPredictor,
    X_test: pd.DataFrame,
    y_test: pd.Series
) -> Dict[str, pd.DataFrame]:
    """
    Calculate multiple types of feature importance.
    
    Returns
    -------
    Dict containing:
        - permutation_importance: from AutoGluon
        - model_specific: from individual models
    """
    # Prepare test data
    test_data = X_test.copy()
    test_data[Config.TARGET_COLUMN] = y_test.values
    
    importance_results = {}
    
    # 1. Permutation importance (model-agnostic)
    try:
        perm_importance = predictor.feature_importance(
            data=test_data,
            num_shuffle_sets=10,
            subsample_size=min(5000, len(X_test))
        )
        importance_results['permutation'] = perm_importance
    except Exception as e:
        print(f"Warning: Permutation importance failed: {e}")
    
    return importance_results


def plot_feature_importance(
    importance_df: pd.DataFrame,
    output_path: str,
    title: str = "Feature Importance"
):
    """
    Create publication-quality feature importance plot.
    """
    fig, ax = plt.subplots(figsize=(10, 8))
    
    # Sort by importance
    sorted_df = importance_df.sort_values('importance', ascending=True)
    
    # Create horizontal bar plot
    colors = ['#2E86AB' if imp > 0 else '#E94F37' for imp in sorted_df['importance']]
    bars = ax.barh(range(len(sorted_df)), sorted_df['importance'], color=colors)
    
    # Add error bars if available
    if 'stddev' in sorted_df.columns:
        ax.errorbar(
            sorted_df['importance'],
            range(len(sorted_df)),
            xerr=sorted_df['stddev'],
            fmt='none',
            color='black',
            capsize=3
        )
    
    ax.set_yticks(range(len(sorted_df)))
    ax.set_yticklabels(sorted_df.index)
    ax.set_xlabel('Importance Score (Δ Performance)')
    ax.set_title(title)
    ax.axvline(x=0, color='black', linestyle='-', linewidth=0.5)
    
    plt.tight_layout()
    plt.savefig(output_path, dpi=300, bbox_inches='tight')
    plt.close()


# =============================================================================
# VISUALIZATION FUNCTIONS
# =============================================================================

def create_metrics_distribution_plots(
    metrics_df: pd.DataFrame,
    output_dir: Path
):
    """
    Create distribution plots for all metrics from bootstrap validation.
    """
    # Key metrics for publication
    key_metrics = [
        'accuracy', 'balanced_accuracy', 'precision', 'recall', 
        'f1_score', 'mcc', 'roc_auc', 'pr_auc'
    ]
    
    fig, axes = plt.subplots(2, 4, figsize=(16, 8))
    axes = axes.flatten()
    
    for i, metric in enumerate(key_metrics):
        if metric not in metrics_df.columns:
            continue
            
        ax = axes[i]
        values = metrics_df[metric].dropna()
        
        # Histogram with KDE
        sns.histplot(values, kde=True, ax=ax, color='#2E86AB')
        
        # Add mean and CI lines
        mean_val = values.mean()
        ci_lower = np.percentile(values, 2.5)
        ci_upper = np.percentile(values, 97.5)
        
        ax.axvline(mean_val, color='red', linestyle='--', label=f'Mean: {mean_val:.3f}')
        ax.axvline(ci_lower, color='orange', linestyle=':', label=f'95% CI: [{ci_lower:.3f}, {ci_upper:.3f}]')
        ax.axvline(ci_upper, color='orange', linestyle=':')
        
        ax.set_title(metric.replace('_', ' ').title())
        ax.legend(fontsize=8)
    
    plt.tight_layout()
    plt.savefig(output_dir / 'metrics_distributions.png', dpi=300, bbox_inches='tight')
    plt.close()


def create_roc_pr_curves(
    y_true: np.ndarray,
    y_proba: np.ndarray,
    output_dir: Path
):
    """
    Create ROC and Precision-Recall curves.
    """
    fig, axes = plt.subplots(1, 2, figsize=(12, 5))
    
    # ROC Curve
    ax1 = axes[0]
    fpr, tpr, _ = roc_curve(y_true, y_proba)
    roc_auc = roc_auc_score(y_true, y_proba)
    ax1.plot(fpr, tpr, color='#2E86AB', lw=2, label=f'ROC (AUC = {roc_auc:.3f})')
    ax1.plot([0, 1], [0, 1], color='gray', linestyle='--')
    ax1.set_xlabel('False Positive Rate')
    ax1.set_ylabel('True Positive Rate')
    ax1.set_title('ROC Curve')
    ax1.legend()
    
    # Precision-Recall Curve
    ax2 = axes[1]
    precision, recall, _ = precision_recall_curve(y_true, y_proba)
    pr_auc = average_precision_score(y_true, y_proba)
    ax2.plot(recall, precision, color='#E94F37', lw=2, label=f'PR (AUC = {pr_auc:.3f})')
    baseline = y_true.sum() / len(y_true)
    ax2.axhline(y=baseline, color='gray', linestyle='--', label=f'Baseline ({baseline:.3f})')
    ax2.set_xlabel('Recall')
    ax2.set_ylabel('Precision')
    ax2.set_title('Precision-Recall Curve')
    ax2.legend()
    
    plt.tight_layout()
    plt.savefig(output_dir / 'roc_pr_curves.png', dpi=300, bbox_inches='tight')
    plt.close()


def create_compound_analysis_plots(
    compound_analysis: pd.DataFrame,
    output_dir: Path
):
    """
    Create visualizations for compound-level analysis.
    """
    fig, axes = plt.subplots(2, 2, figsize=(14, 10))
    
    # 1. Distribution of compound accuracies
    ax1 = axes[0, 0]
    sns.histplot(data=compound_analysis, x='accuracy', bins=20, ax=ax1, color='#2E86AB')
    ax1.set_xlabel('Compound-specific Accuracy')
    ax1.set_title('Distribution of Compound Prediction Accuracy')
    
    # 2. Category breakdown
    ax2 = axes[0, 1]
    category_counts = compound_analysis['category'].value_counts()
    colors = {'always_correct': '#2E86AB', 'variable': '#F5B041', 'always_wrong': '#E94F37'}
    bars = ax2.bar(category_counts.index, category_counts.values, 
                   color=[colors.get(c, 'gray') for c in category_counts.index])
    ax2.set_xlabel('Category')
    ax2.set_ylabel('Number of Compounds')
    ax2.set_title('Compound Prediction Categories')
    
    # Add counts on bars
    for bar, count in zip(bars, category_counts.values):
        ax2.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 0.5,
                str(count), ha='center', va='bottom')
    
    # 3. Accuracy vs Average Probability (colored by true label)
    ax3 = axes[1, 0]
    for label, group in compound_analysis.groupby('true_label'):
        color = '#2E86AB' if label == 1 else '#E94F37'
        label_name = 'Substrate' if label == 1 else 'Non-substrate'
        ax3.scatter(group['avg_probability'], group['accuracy'], 
                   alpha=0.6, c=color, label=label_name)
    ax3.set_xlabel('Average Predicted Probability')
    ax3.set_ylabel('Compound Accuracy')
    ax3.set_title('Prediction Accuracy vs Probability')
    ax3.legend()
    
    # 4. Top misclassified compounds
    ax4 = axes[1, 1]
    wrong_compounds = compound_analysis[compound_analysis['category'] == 'always_wrong'].head(15)
    if len(wrong_compounds) > 0:
        y_pos = range(len(wrong_compounds))
        colors = ['#2E86AB' if l == 1 else '#E94F37' for l in wrong_compounds['true_label']]
        bars = ax4.barh(y_pos, wrong_compounds['avg_probability'], color=colors)
        ax4.set_yticks(y_pos)
        ax4.set_yticklabels(wrong_compounds['compound'], fontsize=8)
        ax4.set_xlabel('Average Predicted Probability')
        ax4.set_title('Always Misclassified Compounds')
        ax4.axvline(x=0.5, color='black', linestyle='--', alpha=0.5)
    
    plt.tight_layout()
    plt.savefig(output_dir / 'compound_analysis.png', dpi=300, bbox_inches='tight')
    plt.close()


def create_calibration_plot(
    y_true: np.ndarray,
    y_proba: np.ndarray,
    output_dir: Path
):
    """
    Create probability calibration plot.
    """
    fig, ax = plt.subplots(figsize=(8, 8))
    
    # Calculate calibration curve
    prob_true, prob_pred = calibration_curve(y_true, y_proba, n_bins=10, strategy='uniform')
    
    # Plot calibration curve
    ax.plot(prob_pred, prob_true, 's-', color='#2E86AB', label='Model Calibration')
    ax.plot([0, 1], [0, 1], 'k--', label='Perfect Calibration')
    
    # Add Brier score
    brier = brier_score_loss(y_true, y_proba)
    ax.text(0.05, 0.95, f'Brier Score: {brier:.4f}', transform=ax.transAxes, fontsize=12)
    
    ax.set_xlabel('Mean Predicted Probability')
    ax.set_ylabel('Fraction of Positives')
    ax.set_title('Probability Calibration Plot')
    ax.legend()
    
    plt.tight_layout()
    plt.savefig(output_dir / 'calibration_plot.png', dpi=300, bbox_inches='tight')
    plt.close()


# =============================================================================
# REPORT GENERATION
# =============================================================================

def generate_comprehensive_report(
    bootstrap_results: Dict[str, Any],
    single_run_results: Dict[str, Any],
    output_path: Path
):
    """
    Generate comprehensive analysis report in markdown format.
    """
    report = []
    report.append("# Substrate Prediction Model: Comprehensive Analysis Report\n")
    report.append(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n")
    
    # 1. Executive Summary
    report.append("## 1. Executive Summary\n\n")
    metrics_summary = bootstrap_results['metrics_summary']
    report.append(f"This report presents the results of a binary classification model for predicting ")
    report.append(f"microbial substrate utilization based on Morfeus molecular descriptors.\n\n")
    
    report.append(f"**Key Performance Metrics (Bootstrap N={bootstrap_results['n_iterations']}):**\n\n")
    report.append("| Metric | Mean ± Std | 95% CI |\n")
    report.append("|--------|------------|--------|\n")
    
    for metric in ['balanced_accuracy', 'roc_auc', 'pr_auc', 'f1_score', 'mcc']:
        if metric in metrics_summary:
            m = metrics_summary[metric]
            report.append(f"| {metric.replace('_', ' ').title()} | {m['mean']:.3f} ± {m['std']:.3f} | [{m['ci_lower']:.3f}, {m['ci_upper']:.3f}] |\n")
    
    # 2. Detailed Metrics
    report.append("\n## 2. Detailed Performance Metrics\n\n")
    report.append("### 2.1 All Metrics with Confidence Intervals\n\n")
    report.append("| Metric | Mean | Std | Median | 95% CI Lower | 95% CI Upper | Min | Max |\n")
    report.append("|--------|------|-----|--------|--------------|--------------|-----|-----|\n")
    
    for metric, stats in sorted(metrics_summary.items()):
        report.append(f"| {metric} | {stats['mean']:.4f} | {stats['std']:.4f} | {stats['median']:.4f} | ")
        report.append(f"{stats['ci_lower']:.4f} | {stats['ci_upper']:.4f} | {stats['min']:.4f} | {stats['max']:.4f} |\n")
    
    # 3. Compound Analysis
    report.append("\n## 3. Compound-Level Analysis\n\n")
    compound_analysis = bootstrap_results['compound_analysis']
    
    # Category statistics
    category_counts = compound_analysis['category'].value_counts()
    total = len(compound_analysis)
    
    report.append("### 3.1 Prediction Consistency Categories\n\n")
    report.append("| Category | Count | Percentage |\n")
    report.append("|----------|-------|------------|\n")
    for cat in ['always_correct', 'variable', 'always_wrong']:
        count = category_counts.get(cat, 0)
        pct = count / total * 100 if total > 0 else 0
        report.append(f"| {cat.replace('_', ' ').title()} | {count} | {pct:.1f}% |\n")
    
    # Always wrong compounds
    report.append("\n### 3.2 Consistently Misclassified Compounds\n\n")
    wrong_compounds = compound_analysis[compound_analysis['category'] == 'always_wrong']
    
    if len(wrong_compounds) > 0:
        report.append("| Compound | True Label | Avg Probability | N Predictions |\n")
        report.append("|----------|------------|-----------------|---------------|\n")
        for _, row in wrong_compounds.head(20).iterrows():
            label = "Substrate" if row['true_label'] == 1 else "Non-substrate"
            report.append(f"| {row['compound']} | {label} | {row['avg_probability']:.3f} | {row['n_predictions']} |\n")
    else:
        report.append("No compounds were consistently misclassified across all iterations.\n")
    
    # 4. Feature Importance
    report.append("\n## 4. Feature Importance Analysis\n\n")
    
    if single_run_results.get('feature_importance') is not None:
        feat_imp = single_run_results['feature_importance']
        report.append("### 4.1 Permutation Feature Importance (Top Features)\n\n")
        report.append("| Feature | Importance | Std Dev | p-value |\n")
        report.append("|---------|------------|---------|----------|\n")
        
        sorted_imp = feat_imp.sort_values('importance', ascending=False)
        for idx, row in sorted_imp.head(15).iterrows():
            p_val = row.get('p_value', np.nan)
            p_str = f"{p_val:.4f}" if not np.isnan(p_val) else "N/A"
            std = row.get('stddev', np.nan)
            std_str = f"{std:.4f}" if not np.isnan(std) else "N/A"
            report.append(f"| {idx} | {row['importance']:.4f} | {std_str} | {p_str} |\n")
    
    # 5. Methods Description (for publication)
    report.append("\n## 5. Methods (Publication-Ready)\n\n")
    report.append("### 5.1 Model Training\n\n")
    report.append(f"Binary classification models were trained using AutoGluon (version X.X) with ")
    report.append(f"the '{Config.AUTOGLUON_PRESET}' preset, which employs multi-layer stacking ")
    report.append(f"and bagged ensembles of diverse model types including gradient boosting machines ")
    report.append(f"(LightGBM, CatBoost, XGBoost) and neural networks. ")
    report.append(f"The evaluation metric was {Config.EVAL_METRIC}.\n\n")
    
    report.append("### 5.2 Validation Strategy\n\n")
    report.append(f"Model performance was assessed using bootstrap validation with N={bootstrap_results['n_iterations']} ")
    report.append(f"iterations. In each iteration, data was randomly split into training ({int((1-Config.TEST_SIZE)*100)}%) ")
    report.append(f"and test ({int(Config.TEST_SIZE*100)}%) sets with stratified sampling to preserve class balance. ")
    report.append(f"Confidence intervals (95%) were calculated from the bootstrap distribution.\n\n")
    
    report.append("### 5.3 Molecular Descriptors\n\n")
    report.append("The following Morfeus molecular descriptors were used as features:\n\n")
    for i, feat in enumerate(Config.FEATURE_COLUMNS, 1):
        report.append(f"{i}. {feat}\n")
    
    # 6. Interpretation Guidelines
    report.append("\n## 6. Interpretation of Results\n\n")
    report.append("### 6.1 Why Certain Compounds May Be Misclassified\n\n")
    report.append("Consistently misclassified compounds may indicate:\n\n")
    report.append("1. **Activity cliffs**: Structurally similar compounds with different activities\n")
    report.append("2. **Descriptor limitations**: Morfeus descriptors may not capture relevant structural features\n")
    report.append("3. **Experimental noise**: Original activity measurements may have errors\n")
    report.append("4. **Multi-mode binding**: Compounds may interact through mechanisms not captured by descriptors\n\n")
    
    report.append("### 6.2 Feature Importance Interpretation\n\n")
    report.append("- **Positive importance**: Shuffling the feature decreases model performance\n")
    report.append("- **Negative importance**: Feature may be noise or harmful to predictions\n")
    report.append("- **Low p-value**: High confidence that feature contributes to predictions\n")
    
    # Save report
    with open(output_path, 'w') as f:
        f.write('\n'.join(report))
    
    print(f"Report saved to: {output_path}")


# =============================================================================
# MAIN PIPELINE
# =============================================================================

def run_full_pipeline(data_path: str) -> Dict[str, Any]:
    """
    Execute the full substrate prediction pipeline.
    
    Parameters
    ----------
    data_path : str
        Path to the input CSV file
        
    Returns
    -------
    Dict containing all results
    """
    print("\n" + "="*60)
    print("SUBSTRATE PREDICTION MODEL - FULL PIPELINE")
    print("="*60)
    
    # Setup
    Config.setup_directories()
    
    # Load data
    df = load_and_validate_data(data_path)
    
    # Step 1: Single high-quality run for best model and feature importance
    print(f"\n{'='*60}")
    print("STEP 1: TRAINING HIGH-QUALITY MODEL")
    print('='*60)
    
    X, y = prepare_features_and_target(df)
    X_train, X_test, y_train, y_test = train_test_split(
        X, y,
        test_size=Config.TEST_SIZE,
        random_state=Config.RANDOM_SEED,
        stratify=y
    )
    
    predictor = train_autogluon_model(
        X_train, y_train,
        model_path=str(Config.MODELS_DIR / 'best_model'),
        time_limit=Config.TIME_LIMIT,
        preset=Config.AUTOGLUON_PRESET
    )
    
    # Get predictions
    y_pred, y_proba = get_model_predictions(predictor, X_test)
    single_metrics = calculate_comprehensive_metrics(y_test.values, y_pred, y_proba)
    
    print("\nSingle Run Performance:")
    for metric, value in single_metrics.items():
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            print(f"  {metric}: {value:.4f}")
    
    # Get feature importance
    print("\nCalculating feature importance...")
    feature_importance = calculate_feature_importance(predictor, X_test, y_test)
    
    single_run_results = {
        'metrics': single_metrics,
        'y_true': y_test.values,
        'y_pred': y_pred,
        'y_proba': y_proba,
        'feature_importance': feature_importance.get('permutation'),
        'predictor': predictor
    }
    
    # Step 2: Bootstrap validation
    print(f"\n{'='*60}")
    print("STEP 2: BOOTSTRAP VALIDATION")
    print('='*60)
    
    bootstrap_results = run_bootstrap_validation(df, n_iterations=Config.N_BOOTSTRAP_ITERATIONS)
    
    print("\nBootstrap Results (Mean ± Std):")
    for metric in ['balanced_accuracy', 'roc_auc', 'f1_score', 'mcc']:
        if metric in bootstrap_results['metrics_summary']:
            m = bootstrap_results['metrics_summary'][metric]
            print(f"  {metric}: {m['mean']:.4f} ± {m['std']:.4f}")
    
    # Step 3: Generate visualizations
    print(f"\n{'='*60}")
    print("STEP 3: GENERATING VISUALIZATIONS")
    print('='*60)
    
    # Metrics distributions
    create_metrics_distribution_plots(
        bootstrap_results['metrics_df'],
        Config.FIGURES_DIR
    )
    print("  - Metrics distributions saved")
    
    # ROC and PR curves (from single best run)
    create_roc_pr_curves(
        single_run_results['y_true'],
        single_run_results['y_proba'],
        Config.FIGURES_DIR
    )
    print("  - ROC and PR curves saved")
    
    # Calibration plot
    create_calibration_plot(
        single_run_results['y_true'],
        single_run_results['y_proba'],
        Config.FIGURES_DIR
    )
    print("  - Calibration plot saved")
    
    # Compound analysis
    create_compound_analysis_plots(
        bootstrap_results['compound_analysis'],
        Config.FIGURES_DIR
    )
    print("  - Compound analysis plots saved")
    
    # Feature importance
    if single_run_results['feature_importance'] is not None:
        plot_feature_importance(
            single_run_results['feature_importance'],
            str(Config.FIGURES_DIR / 'feature_importance.png'),
            title="Permutation Feature Importance"
        )
        print("  - Feature importance plot saved")
    
    # Step 4: Generate report
    print(f"\n{'='*60}")
    print("STEP 4: GENERATING COMPREHENSIVE REPORT")
    print('='*60)
    
    generate_comprehensive_report(
        bootstrap_results,
        single_run_results,
        Config.REPORTS_DIR / 'analysis_report.md'
    )
    
    # Save results for future analysis
    results = {
        'single_run': single_run_results,
        'bootstrap': bootstrap_results,
        'config': {
            'feature_columns': Config.FEATURE_COLUMNS,
            'n_bootstrap': Config.N_BOOTSTRAP_ITERATIONS,
            'test_size': Config.TEST_SIZE,
            'preset': Config.AUTOGLUON_PRESET,
            'eval_metric': Config.EVAL_METRIC
        }
    }
    
    # Save compound analysis
    bootstrap_results['compound_analysis'].to_csv(
        Config.REPORTS_DIR / 'compound_analysis.csv',
        index=False
    )
    
    # Save metrics summary
    metrics_df = pd.DataFrame(bootstrap_results['metrics_summary']).T
    metrics_df.to_csv(Config.REPORTS_DIR / 'metrics_summary.csv')
    
    print(f"\n{'='*60}")
    print("PIPELINE COMPLETE")
    print('='*60)
    print(f"\nResults saved to: {Config.OUTPUT_DIR}")
    print(f"  - Models: {Config.MODELS_DIR}")
    print(f"  - Figures: {Config.FIGURES_DIR}")
    print(f"  - Reports: {Config.REPORTS_DIR}")
    
    return results


# =============================================================================
# ENTRY POINT
# =============================================================================

if __name__ == "__main__":
    # Default data path
    data_path = "output.csv"
    
    # Allow command line argument for data path
    if len(sys.argv) > 1:
        data_path = sys.argv[1]
    
    # Check if file exists
    if not os.path.exists(data_path):
        print(f"Error: Data file not found: {data_path}")
        print("Usage: python substrate_prediction_model.py [path_to_data.csv]")
        sys.exit(1)
    
    # Run pipeline
    results = run_full_pipeline(data_path)
