# SCEREVISIAE — Carbon

- Compounds modelled: **179** (26 grow / 153 no-grow; prevalence 0.15), in 140 stereo-blind structure groups.
- Wells left out: 11 (see `dropped.csv` for each one and why).
- Validation: 5 x 5-fold, stratified, grouped on the InChIKey skeleton; seed 20261125.
- Reducing sugars are described in their **cyclic** form (37 of the modelled compounds); the folds are the same under either setting.
- Predictions for 0 unmeasured compounds of this category are in `predictions.csv`.

| model | features | ROC-AUC | PR-AUC | MCC | balanced acc. |
|---|---|---|---|---|---|
| majority | - | 0.500 ± 0.000 | 0.145 ± 0.012 | 0.000 ± 0.000 | 0.500 ± 0.000 |
| lr, labels shuffled | combined | 0.498 ± 0.076 | | | |
| lr | combined | 0.780 ± 0.102 | 0.437 ± 0.157 | 0.103 ± 0.189 | 0.559 ± 0.097 |
| rf | combined | 0.752 ± 0.098 | 0.382 ± 0.151 | 0.101 ± 0.206 | 0.542 ± 0.088 |
| lr, labels shuffled | morfeus | 0.499 ± 0.091 | | | |
| lr | morfeus | 0.587 ± 0.113 | 0.239 ± 0.071 | 0.028 ± 0.101 | 0.519 ± 0.050 |
| rf | morfeus | 0.721 ± 0.093 | 0.368 ± 0.157 | 0.127 ± 0.190 | 0.561 ± 0.094 |
| lr, labels shuffled | rdkit2d | 0.500 ± 0.073 | | | |
| lr | rdkit2d | 0.801 ± 0.120 | 0.501 ± 0.170 | 0.097 ± 0.199 | 0.543 ± 0.095 |
| rf | rdkit2d | 0.730 ± 0.124 | 0.391 ± 0.119 | 0.072 ± 0.212 | 0.539 ± 0.108 |

Values are mean ± SD over outer folds (for the shuffled-label row: over permutations).
A model is only informative where it clears both the majority row (ROC-AUC 0.5) and the shuffled-label row. The SD across folds is not a confidence interval.
