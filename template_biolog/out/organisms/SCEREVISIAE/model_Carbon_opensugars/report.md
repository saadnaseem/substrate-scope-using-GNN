# SCEREVISIAE — Carbon

- Compounds modelled: **179** (26 grow / 153 no-grow; prevalence 0.15), in 140 stereo-blind structure groups.
- Wells left out: 11 (see `dropped.csv` for each one and why).
- Validation: 5 x 5-fold, stratified, grouped on the InChIKey skeleton; seed 20261125.
- Reducing sugars are described in their **open-chain** form (37 of the modelled compounds); the folds are the same under either setting.
- Predictions for 0 unmeasured compounds of this category are in `predictions.csv`.

| model | features | ROC-AUC | PR-AUC | MCC | balanced acc. |
|---|---|---|---|---|---|
| majority | - | 0.500 ± 0.000 | 0.145 ± 0.012 | 0.000 ± 0.000 | 0.500 ± 0.000 |
| lr, labels shuffled | combined | 0.491 ± 0.075 | | | |
| lr | combined | 0.796 ± 0.122 | 0.472 ± 0.183 | 0.031 ± 0.140 | 0.517 ± 0.066 |
| rf | combined | 0.811 ± 0.115 | 0.487 ± 0.159 | 0.341 ± 0.307 | 0.693 ± 0.178 |
| lr, labels shuffled | morfeus | 0.491 ± 0.091 | | | |
| lr | morfeus | 0.774 ± 0.137 | 0.442 ± 0.220 | 0.119 ± 0.227 | 0.555 ± 0.112 |
| rf | morfeus | 0.825 ± 0.120 | 0.527 ± 0.186 | 0.382 ± 0.277 | 0.711 ± 0.168 |
| lr, labels shuffled | rdkit2d | 0.501 ± 0.079 | | | |
| lr | rdkit2d | 0.793 ± 0.115 | 0.477 ± 0.210 | 0.075 ± 0.175 | 0.537 ± 0.090 |
| rf | rdkit2d | 0.766 ± 0.112 | 0.413 ± 0.158 | 0.253 ± 0.304 | 0.645 ± 0.177 |

Values are mean ± SD over outer folds (for the shuffled-label row: over permutations).
A model is only informative where it clears both the majority row (ROC-AUC 0.5) and the shuffled-label row. The SD across folds is not a confidence interval.
