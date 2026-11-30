# ECOLI — Carbon

- Compounds modelled: **179** (86 grow / 93 no-grow; prevalence 0.48), in 140 stereo-blind structure groups.
- Wells left out: 11 (see `dropped.csv` for each one and why).
- Validation: 5 x 5-fold, stratified, grouped on the InChIKey skeleton; seed 20261125.
- Reducing sugars are described in their **open-chain** form (37 of the modelled compounds); the folds are the same under either setting.
- Predictions for 0 unmeasured compounds of this category are in `predictions.csv`.

| model | features | ROC-AUC | PR-AUC | MCC | balanced acc. |
|---|---|---|---|---|---|
| majority | - | 0.500 ± 0.000 | 0.480 ± 0.011 | 0.000 ± 0.000 | 0.500 ± 0.000 |
| lr, labels shuffled | combined | 0.485 ± 0.085 | | | |
| lr | combined | 0.726 ± 0.081 | 0.702 ± 0.084 | 0.300 ± 0.182 | 0.644 ± 0.088 |
| rf | combined | 0.703 ± 0.092 | 0.677 ± 0.092 | 0.328 ± 0.177 | 0.661 ± 0.089 |
| lr, labels shuffled | morfeus | 0.485 ± 0.063 | | | |
| lr | morfeus | 0.606 ± 0.086 | 0.624 ± 0.086 | 0.150 ± 0.153 | 0.569 ± 0.069 |
| rf | morfeus | 0.637 ± 0.108 | 0.636 ± 0.102 | 0.215 ± 0.160 | 0.606 ± 0.079 |
| lr, labels shuffled | rdkit2d | 0.487 ± 0.077 | | | |
| lr | rdkit2d | 0.700 ± 0.103 | 0.681 ± 0.091 | 0.209 ± 0.186 | 0.602 ± 0.092 |
| rf | rdkit2d | 0.662 ± 0.080 | 0.633 ± 0.072 | 0.259 ± 0.184 | 0.627 ± 0.092 |

Values are mean ± SD over outer folds (for the shuffled-label row: over permutations).
A model is only informative where it clears both the majority row (ROC-AUC 0.5) and the shuffled-label row. The SD across folds is not a confidence interval.
