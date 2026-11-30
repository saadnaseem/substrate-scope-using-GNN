# Substrate Prediction Model: Comprehensive Analysis Report

Generated: 2026-01-26 10:09:41


## 1. Executive Summary


This report presents the results of a binary classification model for predicting 
microbial substrate utilization based on Morfeus molecular descriptors.


**Key Performance Metrics (Bootstrap N=10):**


| Metric | Mean ± Std | 95% CI |

|--------|------------|--------|

| Balanced Accuracy | 0.696 ± 0.040 | [0.624, 0.752] |

| Roc Auc | 0.770 ± 0.040 | [0.705, 0.826] |

| Pr Auc | 0.756 ± 0.042 | [0.698, 0.825] |

| F1 Score | 0.682 ± 0.062 | [0.583, 0.768] |

| Mcc | 0.397 ± 0.081 | [0.252, 0.515] |


## 2. Detailed Performance Metrics


### 2.1 All Metrics with Confidence Intervals


| Metric | Mean | Std | Median | 95% CI Lower | 95% CI Upper | Min | Max |

|--------|------|-----|--------|--------------|--------------|-----|-----|

| accuracy | 0.6959 | 0.0390 | 0.6939 | 
0.6260 | 0.7505 | 0.6122 | 0.7551 |

| balanced_accuracy | 0.6956 | 0.0402 | 0.6946 | 
0.6241 | 0.7524 | 0.6108 | 0.7575 |

| brier_score | 0.2114 | 0.0243 | 0.2117 | 
0.1765 | 0.2536 | 0.1738 | 0.2604 |

| f1_score | 0.6819 | 0.0625 | 0.6948 | 
0.5828 | 0.7681 | 0.5778 | 0.7778 |

| false_negatives | 7.7000 | 2.8304 | 7.5000 | 
3.4500 | 11.7750 | 3.0000 | 12.0000 |

| false_positives | 7.2000 | 1.6865 | 7.5000 | 
4.4500 | 9.0000 | 4.0000 | 9.0000 |

| log_loss | 0.6562 | 0.1048 | 0.6250 | 
0.5341 | 0.8509 | 0.5225 | 0.8613 |

| mcc | 0.3968 | 0.0808 | 0.3904 | 
0.2521 | 0.5152 | 0.2239 | 0.5284 |

| npv | 0.7071 | 0.0683 | 0.7060 | 
0.6137 | 0.8241 | 0.6071 | 0.8421 |

| ppv | 0.6956 | 0.0368 | 0.7000 | 
0.6298 | 0.7449 | 0.6190 | 0.7500 |

| pr_auc | 0.7555 | 0.0420 | 0.7563 | 
0.6978 | 0.8247 | 0.6920 | 0.8306 |

| precision | 0.6956 | 0.0368 | 0.7000 | 
0.6298 | 0.7449 | 0.6190 | 0.7500 |

| recall | 0.6792 | 0.1179 | 0.6875 | 
0.5094 | 0.8563 | 0.5000 | 0.8750 |

| roc_auc | 0.7697 | 0.0397 | 0.7775 | 
0.7055 | 0.8260 | 0.6950 | 0.8350 |

| specificity | 0.7120 | 0.0675 | 0.7000 | 
0.6400 | 0.8220 | 0.6400 | 0.8400 |

| true_negatives | 17.8000 | 1.6865 | 17.5000 | 
16.0000 | 20.5500 | 16.0000 | 21.0000 |

| true_positives | 16.3000 | 2.8304 | 16.5000 | 
12.2250 | 20.5500 | 12.0000 | 21.0000 |


## 3. Compound-Level Analysis


### 3.1 Prediction Consistency Categories


| Category | Count | Percentage |

|----------|-------|------------|

| Always Correct | 131 | 62.4% |

| Variable | 36 | 17.1% |

| Always Wrong | 43 | 20.5% |


### 3.2 Consistently Misclassified Compounds


| Compound | True Label | Avg Probability | N Predictions |

|----------|------------|-----------------|---------------|

| Quinic Acid | Substrate | 0.157 | 2 |

| p-Hydroxy Phenyl Acetic Acid | Non-substrate | 0.649 | 4 |

| oleic | Substrate | 0.295 | 1 |

| Sebacic Acid | Non-substrate | 0.750 | 1 |

| butyl stearate | Substrate | 0.205 | 2 |

| Acetamide | Non-substrate | 0.804 | 3 |

| 3-Hydroxy-2-Butanone | Non-substrate | 0.692 | 2 |

| L-Galactonic Acid-γ-Lactone | Substrate | 0.344 | 3 |

| L-Serine | Substrate | 0.378 | 1 |

| Sorbic Acid | Non-substrate | 0.787 | 1 |

| D-Mannose | Substrate | 0.124 | 3 |

| D-Ribono-1,4-Lactone | Substrate | 0.284 | 3 |

| Glycine | Non-substrate | 0.824 | 3 |

| Mucic Acid | Substrate | 0.132 | 1 |

| Glycyl-L-Proline | Non-substrate | 0.604 | 2 |

| Uridine | Substrate | 0.156 | 4 |

| 1,2-Propanediol | Non-substrate | 0.838 | 3 |

| i-Erythritol | Non-substrate | 0.967 | 1 |

| Fumaric Acid | Substrate | 0.290 | 1 |

| L-Leucine | Non-substrate | 0.771 | 2 |


## 4. Feature Importance Analysis


### 4.1 Permutation Feature Importance (Top Features)


| Feature | Importance | Std Dev | p-value |

|---------|------------|---------|----------|

| mass | 0.0508 | 0.0323 | 0.0004 |

| lumo | 0.0476 | 0.0350 | 0.0010 |

| radius | 0.0405 | 0.0253 | 0.0003 |

| dipole_y | 0.0360 | 0.0330 | 0.0036 |

| homo | 0.0336 | 0.0454 | 0.0220 |

| ip | 0.0225 | 0.0341 | 0.0333 |

| disp_area | 0.0223 | 0.0225 | 0.0061 |

| dipole_x | 0.0220 | 0.0281 | 0.0176 |

| dipole_z | 0.0173 | 0.0494 | 0.1489 |

| disp_volume | 0.0173 | 0.0365 | 0.0845 |

| sasa_volume | 0.0163 | 0.0285 | 0.0516 |

| nucleophilicity | 0.0127 | 0.0410 | 0.1768 |

| disp_p_min | 0.0101 | 0.0271 | 0.1349 |

| electrophilicity | 0.0044 | 0.0128 | 0.1521 |

| nucleofugality | 0.0025 | 0.0148 | 0.3032 |


## 5. Methods (Publication-Ready)


### 5.1 Model Training


Binary classification models were trained using AutoGluon (version X.X) with 
the 'medium_quality' preset, which employs multi-layer stacking 
and bagged ensembles of diverse model types including gradient boosting machines 
(LightGBM, CatBoost, XGBoost) and neural networks. 
The evaluation metric was balanced_accuracy.


### 5.2 Validation Strategy


Model performance was assessed using bootstrap validation with N=10 
iterations. In each iteration, data was randomly split into training (80%) 
and test (20%) sets with stratified sampling to preserve class balance. 
Confidence intervals (95%) were calculated from the bootstrap distribution.


### 5.3 Molecular Descriptors


The following Morfeus molecular descriptors were used as features:


1. mass

2. radius

3. charge

4. ip

5. ea

6. homo

7. lumo

8. electrophilicity

9. nucleophilicity

10. electrofugality

11. nucleofugality

12. dipole_x

13. dipole_y

14. dipole_z

15. sasa_area

16. sasa_volume

17. disp_area

18. disp_volume

19. disp_p_int

20. disp_p_max

21. disp_p_min


## 6. Interpretation of Results


### 6.1 Why Certain Compounds May Be Misclassified


Consistently misclassified compounds may indicate:


1. **Activity cliffs**: Structurally similar compounds with different activities

2. **Descriptor limitations**: Morfeus descriptors may not capture relevant structural features

3. **Experimental noise**: Original activity measurements may have errors

4. **Multi-mode binding**: Compounds may interact through mechanisms not captured by descriptors


### 6.2 Feature Importance Interpretation


- **Positive importance**: Shuffling the feature decreases model performance

- **Negative importance**: Feature may be noise or harmful to predictions

- **Low p-value**: High confidence that feature contributes to predictions
