# ECOLI — Carbon

- Compounds modelled: **179** (86 grow / 93 no-grow; prevalence 0.48), in 140 stereo-blind structure groups.
- Wells left out: 11 (see `dropped.csv` for each one and why).
- Validation: 5 x 5-fold, stratified, grouped on the InChIKey skeleton; seed 20261125.
- Reducing sugars are described in their **cyclic** form (37 of the modelled compounds); the folds are the same under either setting.
- Predictions for 0 unmeasured compounds of this category are in `predictions.csv`.

| model | features | ROC-AUC | PR-AUC | MCC | balanced acc. |
|---|---|---|---|---|---|
| majority | - | 0.500 ± 0.000 | 0.480 ± 0.011 | 0.000 ± 0.000 | 0.500 ± 0.000 |
| lr, labels shuffled | combined | 0.485 ± 0.060 | | | |
| lr | combined | 0.698 ± 0.101 | 0.678 ± 0.089 | 0.236 ± 0.181 | 0.614 ± 0.091 |
| rf | combined | 0.652 ± 0.072 | 0.631 ± 0.070 | 0.209 ± 0.173 | 0.603 ± 0.085 |
| lr, labels shuffled | morfeus | 0.492 ± 0.057 | | | |
| lr | morfeus | 0.574 ± 0.090 | 0.580 ± 0.079 | 0.075 ± 0.157 | 0.537 ± 0.076 |
| rf | morfeus | 0.540 ± 0.089 | 0.555 ± 0.082 | 0.076 ± 0.151 | 0.537 ± 0.073 |
| lr, labels shuffled | rdkit2d | 0.485 ± 0.077 | | | |
| lr | rdkit2d | 0.713 ± 0.103 | 0.703 ± 0.093 | 0.276 ± 0.151 | 0.632 ± 0.075 |
| rf | rdkit2d | 0.662 ± 0.076 | 0.648 ± 0.071 | 0.225 ± 0.171 | 0.609 ± 0.083 |

Values are mean ± SD over outer folds (for the shuffled-label row: over permutations).
A model is only informative where it clears both the majority row (ROC-AUC 0.5) and the shuffled-label row. The SD across folds is not a confidence interval.
