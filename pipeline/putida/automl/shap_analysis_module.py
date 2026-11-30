#!/usr/bin/env python3
"""
================================================================================
SHAP-BASED INTERPRETABILITY MODULE
================================================================================
Advanced feature interpretability using SHAP (SHapley Additive exPlanations)
for the substrate prediction model.

This module provides:
1. Global SHAP feature importance
2. Local explanations for individual compounds
3. SHAP summary plots and dependence plots
4. Feature interaction analysis
5. Analysis of misclassified compounds

Reference: Lundberg & Lee, "A Unified Approach to Interpreting Model Predictions" (NeurIPS 2017)
================================================================================
"""

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
from pathlib import Path
from typing import Dict, List, Tuple, Optional, Any

try:
    import shap
    SHAP_AVAILABLE = True
except ImportError:
    SHAP_AVAILABLE = False
    print("Warning: SHAP not installed. Install with: pip install shap")

from sklearn.ensemble import RandomForestClassifier, GradientBoostingClassifier
from sklearn.model_selection import train_test_split


class SHAPAnalyzer:
    """
    SHAP-based model interpretability for substrate prediction.
    
    Provides both global and local interpretability through:
    - TreeExplainer for tree-based models
    - KernelExplainer as fallback for any model
    """
    
    def __init__(self, model, X_train: pd.DataFrame, X_test: pd.DataFrame):
        """
        Initialize SHAP analyzer.
        
        Parameters
        ----------
        model : trained model
            Trained classification model (supports sklearn, XGBoost, LightGBM)
        X_train : pd.DataFrame
            Training feature matrix
        X_test : pd.DataFrame
            Test feature matrix
        """
        self.model = model
        self.X_train = X_train
        self.X_test = X_test
        self.shap_values = None
        self.explainer = None
        
        self._initialize_explainer()
    
    def _initialize_explainer(self):
        """Initialize appropriate SHAP explainer based on model type."""
        if not SHAP_AVAILABLE:
            raise ImportError("SHAP library not available")
        
        model_type = type(self.model).__name__
        
        try:
            # Try TreeExplainer first (faster for tree-based models)
            if hasattr(self.model, 'booster_') or 'Boost' in model_type or 'Forest' in model_type:
                self.explainer = shap.TreeExplainer(self.model)
                print(f"Using TreeExplainer for {model_type}")
            else:
                # Fallback to KernelExplainer
                background = shap.sample(self.X_train, min(100, len(self.X_train)))
                
                # Create prediction function
                if hasattr(self.model, 'predict_proba'):
                    predict_fn = lambda x: self.model.predict_proba(x)[:, 1]
                else:
                    predict_fn = self.model.predict
                
                self.explainer = shap.KernelExplainer(predict_fn, background)
                print(f"Using KernelExplainer for {model_type}")
                
        except Exception as e:
            print(f"Warning: Could not initialize explainer: {e}")
            self.explainer = None
    
    def calculate_shap_values(self, X: pd.DataFrame = None) -> np.ndarray:
        """
        Calculate SHAP values for given data.
        
        Parameters
        ----------
        X : pd.DataFrame, optional
            Data to explain (default: X_test)
            
        Returns
        -------
        np.ndarray
            SHAP values matrix
        """
        if self.explainer is None:
            raise ValueError("Explainer not initialized")
        
        X = X if X is not None else self.X_test
        
        print(f"Calculating SHAP values for {len(X)} samples...")
        self.shap_values = self.explainer.shap_values(X)
        
        # Handle multi-output (binary classification may return list)
        if isinstance(self.shap_values, list):
            self.shap_values = self.shap_values[1]  # Take positive class
        
        return self.shap_values
    
    def get_global_importance(self) -> pd.DataFrame:
        """
        Calculate global SHAP feature importance.
        
        Returns mean absolute SHAP values per feature.
        
        Returns
        -------
        pd.DataFrame
            Feature importance ranking
        """
        if self.shap_values is None:
            self.calculate_shap_values()
        
        importance = np.abs(self.shap_values).mean(axis=0)
        
        importance_df = pd.DataFrame({
            'feature': self.X_test.columns,
            'shap_importance': importance,
            'shap_std': np.abs(self.shap_values).std(axis=0)
        }).sort_values('shap_importance', ascending=False)
        
        return importance_df.reset_index(drop=True)
    
    def explain_compound(
        self, 
        compound_idx: int = None,
        compound_name: str = None,
        X: pd.DataFrame = None
    ) -> Dict[str, Any]:
        """
        Get local SHAP explanation for a specific compound.
        
        Parameters
        ----------
        compound_idx : int, optional
            Index of compound to explain
        compound_name : str, optional
            Name/identifier of compound
        X : pd.DataFrame, optional
            Data containing the compound
            
        Returns
        -------
        Dict containing feature contributions for the compound
        """
        X = X if X is not None else self.X_test
        
        if compound_name is not None:
            if compound_name in X.index:
                compound_idx = X.index.get_loc(compound_name)
            else:
                raise ValueError(f"Compound {compound_name} not found in data")
        
        if compound_idx is None:
            compound_idx = 0
        
        if self.shap_values is None:
            self.calculate_shap_values(X)
        
        # Get SHAP values for this compound
        compound_shap = self.shap_values[compound_idx]
        compound_features = X.iloc[compound_idx]
        
        explanation = {
            'compound': X.index[compound_idx] if isinstance(X.index[0], str) else compound_idx,
            'feature_values': compound_features.to_dict(),
            'shap_values': dict(zip(X.columns, compound_shap)),
            'base_value': self.explainer.expected_value if hasattr(self.explainer, 'expected_value') else None,
            'prediction_contribution': compound_shap.sum()
        }
        
        return explanation
    
    def analyze_misclassified(
        self,
        y_true: np.ndarray,
        y_pred: np.ndarray,
        X: pd.DataFrame = None
    ) -> pd.DataFrame:
        """
        Analyze SHAP explanations for misclassified compounds.
        
        Parameters
        ----------
        y_true : np.ndarray
            True labels
        y_pred : np.ndarray
            Predicted labels
        X : pd.DataFrame, optional
            Feature data
            
        Returns
        -------
        pd.DataFrame
            Analysis of misclassified compounds with SHAP explanations
        """
        X = X if X is not None else self.X_test
        
        if self.shap_values is None:
            self.calculate_shap_values(X)
        
        # Find misclassified
        misclassified_idx = np.where(y_true != y_pred)[0]
        
        if len(misclassified_idx) == 0:
            print("No misclassified compounds found")
            return pd.DataFrame()
        
        results = []
        for idx in misclassified_idx:
            compound_shap = self.shap_values[idx]
            
            # Find top positive and negative contributors
            sorted_idx = np.argsort(compound_shap)
            top_positive = [(X.columns[i], compound_shap[i]) for i in sorted_idx[-3:]]
            top_negative = [(X.columns[i], compound_shap[i]) for i in sorted_idx[:3]]
            
            results.append({
                'compound': X.index[idx] if isinstance(X.index[0], str) else idx,
                'true_label': y_true[idx],
                'predicted_label': y_pred[idx],
                'total_shap': compound_shap.sum(),
                'top_positive_features': top_positive,
                'top_negative_features': top_negative,
                'max_positive_shap': max(compound_shap),
                'max_negative_shap': min(compound_shap)
            })
        
        return pd.DataFrame(results)


# =============================================================================
# VISUALIZATION FUNCTIONS
# =============================================================================

def plot_shap_summary(
    shap_values: np.ndarray,
    X: pd.DataFrame,
    output_path: str,
    plot_type: str = 'dot'
):
    """
    Create SHAP summary plot.
    
    Parameters
    ----------
    shap_values : np.ndarray
        SHAP values matrix
    X : pd.DataFrame
        Feature data
    output_path : str
        Path to save the plot
    plot_type : str
        'dot' or 'bar'
    """
    if not SHAP_AVAILABLE:
        print("SHAP not available for plotting")
        return
    
    plt.figure(figsize=(12, 10))
    shap.summary_plot(shap_values, X, plot_type=plot_type, show=False)
    plt.tight_layout()
    plt.savefig(output_path, dpi=300, bbox_inches='tight')
    plt.close()
    print(f"SHAP summary plot saved to: {output_path}")


def plot_shap_dependence(
    shap_values: np.ndarray,
    X: pd.DataFrame,
    feature: str,
    output_path: str,
    interaction_feature: str = 'auto'
):
    """
    Create SHAP dependence plot for a specific feature.
    
    Shows how the SHAP value varies with feature value,
    colored by an interaction feature.
    """
    if not SHAP_AVAILABLE:
        print("SHAP not available for plotting")
        return
    
    plt.figure(figsize=(10, 6))
    shap.dependence_plot(
        feature, 
        shap_values, 
        X, 
        interaction_index=interaction_feature,
        show=False
    )
    plt.tight_layout()
    plt.savefig(output_path, dpi=300, bbox_inches='tight')
    plt.close()


def plot_shap_force(
    explainer,
    shap_values: np.ndarray,
    X: pd.DataFrame,
    compound_idx: int,
    output_path: str
):
    """
    Create SHAP force plot for a single prediction.
    """
    if not SHAP_AVAILABLE:
        print("SHAP not available for plotting")
        return
    
    shap.force_plot(
        explainer.expected_value if hasattr(explainer, 'expected_value') else 0,
        shap_values[compound_idx],
        X.iloc[compound_idx],
        matplotlib=True,
        show=False
    )
    plt.tight_layout()
    plt.savefig(output_path, dpi=300, bbox_inches='tight')
    plt.close()


def plot_shap_waterfall(
    explainer,
    shap_values: np.ndarray,
    X: pd.DataFrame,
    compound_idx: int,
    output_path: str
):
    """
    Create SHAP waterfall plot showing feature contributions.
    """
    if not SHAP_AVAILABLE:
        print("SHAP not available for plotting")
        return
    
    # Create explanation object
    base_value = explainer.expected_value if hasattr(explainer, 'expected_value') else 0
    if isinstance(base_value, np.ndarray):
        base_value = base_value[1] if len(base_value) > 1 else base_value[0]
    
    explanation = shap.Explanation(
        values=shap_values[compound_idx],
        base_values=base_value,
        data=X.iloc[compound_idx].values,
        feature_names=list(X.columns)
    )
    
    plt.figure(figsize=(10, 8))
    shap.waterfall_plot(explanation, show=False)
    plt.tight_layout()
    plt.savefig(output_path, dpi=300, bbox_inches='tight')
    plt.close()


def create_shap_interaction_heatmap(
    shap_interaction_values: np.ndarray,
    feature_names: List[str],
    output_path: str
):
    """
    Create heatmap of SHAP interaction values.
    """
    # Average across samples
    mean_interactions = np.abs(shap_interaction_values).mean(axis=0)
    
    plt.figure(figsize=(12, 10))
    sns.heatmap(
        mean_interactions,
        xticklabels=feature_names,
        yticklabels=feature_names,
        cmap='RdBu_r',
        center=0,
        annot=True,
        fmt='.3f',
        square=True
    )
    plt.title('Mean Absolute SHAP Interaction Values')
    plt.tight_layout()
    plt.savefig(output_path, dpi=300, bbox_inches='tight')
    plt.close()


# =============================================================================
# FULL SHAP ANALYSIS PIPELINE
# =============================================================================

def run_shap_analysis(
    model,
    X_train: pd.DataFrame,
    X_test: pd.DataFrame,
    y_test: np.ndarray,
    y_pred: np.ndarray,
    output_dir: Path,
    top_features: int = 10
) -> Dict[str, Any]:
    """
    Run complete SHAP analysis pipeline.
    
    Parameters
    ----------
    model : trained model
        Trained classification model
    X_train : pd.DataFrame
        Training features
    X_test : pd.DataFrame
        Test features
    y_test : np.ndarray
        True test labels
    y_pred : np.ndarray
        Predicted labels
    output_dir : Path
        Directory to save outputs
    top_features : int
        Number of top features for dependence plots
        
    Returns
    -------
    Dict containing all SHAP analysis results
    """
    if not SHAP_AVAILABLE:
        print("SHAP not available. Skipping SHAP analysis.")
        return {}
    
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    
    print("\n" + "="*60)
    print("RUNNING SHAP ANALYSIS")
    print("="*60)
    
    # Initialize analyzer
    analyzer = SHAPAnalyzer(model, X_train, X_test)
    
    # Calculate SHAP values
    shap_values = analyzer.calculate_shap_values()
    
    # 1. Global importance
    print("\n1. Calculating global SHAP importance...")
    global_importance = analyzer.get_global_importance()
    global_importance.to_csv(output_dir / 'shap_global_importance.csv', index=False)
    print(f"   Top 5 features: {list(global_importance['feature'].head())}")
    
    # 2. Summary plot (dot)
    print("\n2. Creating SHAP summary plot...")
    plot_shap_summary(
        shap_values, X_test,
        str(output_dir / 'shap_summary_dot.png'),
        plot_type='dot'
    )
    
    # 3. Summary plot (bar)
    plot_shap_summary(
        shap_values, X_test,
        str(output_dir / 'shap_summary_bar.png'),
        plot_type='bar'
    )
    
    # 4. Dependence plots for top features
    print("\n3. Creating dependence plots for top features...")
    top_feature_names = global_importance['feature'].head(top_features).tolist()
    
    for feature in top_feature_names:
        try:
            plot_shap_dependence(
                shap_values, X_test, feature,
                str(output_dir / f'shap_dependence_{feature}.png')
            )
        except Exception as e:
            print(f"   Warning: Could not create dependence plot for {feature}: {e}")
    
    # 5. Analyze misclassified compounds
    print("\n4. Analyzing misclassified compounds...")
    misclassified_analysis = analyzer.analyze_misclassified(y_test, y_pred)
    
    if len(misclassified_analysis) > 0:
        misclassified_analysis.to_csv(
            output_dir / 'shap_misclassified_analysis.csv',
            index=False
        )
        
        # Create waterfall plots for first few misclassified
        print("\n5. Creating waterfall plots for misclassified compounds...")
        for i, row in misclassified_analysis.head(5).iterrows():
            try:
                compound_idx = X_test.index.get_loc(row['compound']) if row['compound'] in X_test.index else i
                plot_shap_waterfall(
                    analyzer.explainer,
                    shap_values,
                    X_test,
                    compound_idx,
                    str(output_dir / f'shap_waterfall_misclassified_{i}.png')
                )
            except Exception as e:
                print(f"   Warning: Could not create waterfall plot: {e}")
    
    # 6. Feature interactions (if TreeExplainer)
    print("\n6. Calculating feature interactions...")
    interaction_values = None
    try:
        if hasattr(analyzer.explainer, 'shap_interaction_values'):
            interaction_values = analyzer.explainer.shap_interaction_values(X_test)
            create_shap_interaction_heatmap(
                interaction_values,
                list(X_test.columns),
                str(output_dir / 'shap_interactions_heatmap.png')
            )
    except Exception as e:
        print(f"   Warning: Could not calculate interactions: {e}")
    
    results = {
        'shap_values': shap_values,
        'global_importance': global_importance,
        'misclassified_analysis': misclassified_analysis,
        'interaction_values': interaction_values,
        'analyzer': analyzer
    }
    
    print("\nSHAP analysis complete!")
    return results


# =============================================================================
# STANDALONE USAGE EXAMPLE
# =============================================================================

if __name__ == "__main__":
    """
    Example usage of SHAP analysis module.
    """
    print("SHAP Analysis Module")
    print("="*40)
    
    if not SHAP_AVAILABLE:
        print("SHAP is not installed. Install with:")
        print("  pip install shap")
        exit(1)
    
    # Example with synthetic data
    from sklearn.datasets import make_classification
    
    # Create synthetic data
    X, y = make_classification(
        n_samples=500, n_features=10, n_informative=5,
        n_redundant=2, random_state=42
    )
    
    feature_names = [f'feature_{i}' for i in range(10)]
    X = pd.DataFrame(X, columns=feature_names)
    
    # Split data
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42
    )
    
    # Train a simple model
    model = GradientBoostingClassifier(n_estimators=100, random_state=42)
    model.fit(X_train, y_train)
    y_pred = model.predict(X_test)
    
    # Run SHAP analysis
    results = run_shap_analysis(
        model=model,
        X_train=X_train,
        X_test=X_test,
        y_test=y_test,
        y_pred=y_pred,
        output_dir=Path('./shap_example_output')
    )
    
    print("\nGlobal Feature Importance (SHAP):")
    print(results['global_importance'].head(10))
