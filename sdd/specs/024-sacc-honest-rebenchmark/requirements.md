# Requirements — 024-sacc-honest-rebenchmark

> Status: draft · Approved by: — · Last updated: 2026-09-08

## 1. Summary
Re-run the *S. cerevisiae* evaluation so that the reported number can be believed: the D-MPNN
and every baseline consume the identical committed splits, every model gets the same feature
budget, the confound probe and the similarity floor are first-class comparators, and every
metric ships with a bootstrap 95% CI and its chance level. The deliverable is a results table
plus a verdict on whether the published AUROC of 0.753 survives.

## 2. Mission & roadmap link
- Serves **M1** (leakage-controlled result exists), **M2** (headline claim survives or is
  corrected), **M4** (comparison is confound-free); principles P1, P4, P7.
- Roadmap: **Phase S, FS.4.** The Saccharomyces instance of F1.2 + F1.3 + F2.1.
- Depends on: 021, 022, 023. Blocks: 026.

## 3. User stories

### US-001 — the comparison is fair
As the `author` I want every model to consume the same features on the same folds so that
"the GNN wins" cannot be explained by a feature or tuning advantage.
Acceptance:
- THE benchmark SHALL evaluate every model on the identical fold assignment file.
- THE benchmark SHALL include a comparator receiving the same ~200 RDKit 2D descriptors that
  the D-MPNN receives via `--features_generator rdkit_2d_normalized`.
- WHEN a model is reported THE results table SHALL name its feature set.

### US-002 — the number carries its uncertainty
As a `reviewer` I want an interval, not a point, so that I can tell a real difference from
noise at n=156 with 20 positives.
Acceptance:
- THE benchmark SHALL report a bootstrap 95% CI for every AUROC and AUPRC.
- THE benchmark SHALL report the prevalence beside every AUPRC.
- IF two models' CIs overlap THEN THE verdict memo SHALL NOT claim one outperforms the other.

## 4. Functional requirements

| ID | Requirement | Priority |
|---|---|---|
| FR-001 | THE benchmark SHALL evaluate every model on all three splits of all three dataset variants. | must |
| FR-002 | THE benchmark SHALL pool out-of-fold predictions and report the pooled metric, not the mean of per-fold metrics. | must |
| FR-003 | THE benchmark SHALL report a bootstrap 95% CI (n = 2,000 resamples) for every AUROC and AUPRC. | must |
| FR-004 | THE benchmark SHALL report prevalence beside every AUPRC. | must |
| FR-005 | THE benchmark SHALL include the comparators `plate_prior`, `heteroatom_lr`, `tanimoto_1nn`, `ecfp_logreg`, `ecfp_gbm`, `rdkit2d_gbm`, and `dmpnn`. | must |
| FR-006 | THE D-MPNN SHALL use the architecture and hyperparameters of the original run verbatim, so that only the target and the split differ. | must |
| FR-007 | THE benchmark SHALL write the per-compound out-of-fold prediction for every model, so that error analysis and calibration are possible without retraining. | must |
| FR-008 | THE benchmark SHALL carve the D-MPNN's validation set from the training folds only, seeded and stratified, never from the test fold. | must |
| FR-009 | IF a fold contains a single class THEN THE benchmark SHALL skip that fold's per-fold metric and record the skip. | must |
| FR-010 | THE results table SHALL record the feature set and the tuning budget of every model. | must |
| FR-011 | WHERE a variant has fewer than 20 positives THE results table SHALL flag it as under-powered. | should |
| FR-012 | THE verdict memo SHALL state whether the published AUROC of 0.753 is upheld, superseded or withdrawn, and SHALL quote the CI comparison that justifies the verdict. | must |
| FR-013 | THE benchmark SHALL emit a calibration measurement (reliability curve data and expected calibration error) for the reported model. | should |
| FR-014 | THE benchmark SHALL emit an applicability-domain table: per held-out compound, its maximum training Tanimoto and whether it is in domain, with performance stratified by domain. | should |

## 5. Non-functional requirements

| ID | Requirement | Threshold | Measured by |
|---|---|---|---|
| NFR-001 | Metric rows carrying a 95% CI | 100% | `metrics_pooled.csv` non-null `*_lo`/`*_hi` |
| NFR-002 | Models sharing the identical fold assignment | 100% | row-alignment assertion in both benchmark scripts |
| NFR-003 | D-MPNN wall clock per fold, CPU only | ≤ 180 s | printed per fold |
| NFR-004 | Total benchmark wall clock, CPU only | ≤ 120 min | `time` on both scripts |
| NFR-005 | Re-run reproducibility of the pooled metric | ±0.01 AUROC | two runs at the same seed |

## 6. Constraints

| ID | Constraint | Source |
|---|---|---|
| CON-001 | CPU only; no GPU assumed. | mission §8 |
| CON-002 | Hyperparameters are frozen at the original values; no tuning in this spec. | FR-006 |
| CON-003 | n = 156 carbon structures, 20 positives. Point comparisons between models are not supportable. | 022 CON-002 |
| CON-004 | chemprop 1.7.1, the version in the tree. | `pipeline/.../chemprop/setup.py` |

## 7. Interfaces & data

```
python analysis/sacc/scripts/04_benchmark_baselines.py     # 6 comparators, ~15 min
python analysis/sacc/scripts/05_benchmark_dmpnn.py         # D-MPNN, 45 folds, ~60 min
  [--datasets ...] [--splits ...] [--epochs N] [--smoke] [--keep-runs]
```

### `metrics_pooled.csv`

| Field | Type | Notes |
|---|---|---|
| dataset, split, model | str | the three keys of every claim |
| n, prevalence | int, float | pooled out-of-fold sample and chance level |
| auroc, auroc_lo, auroc_hi | float | point + bootstrap 95% CI |
| auprc, auprc_lo, auprc_hi | float | point + bootstrap 95% CI |
| feature_set, tuning_budget | str | FR-010 |
| underpowered | bool | FR-011 |

### Comparator definitions

| Model | Features | Tuning budget | Question it answers |
|---|---|---|---|
| `plate_prior` | **none** — source plate category only | none | is the metric explained without the molecule? |
| `heteroatom_lr` | P, S, N, heavy-atom counts | none | can four integers do it? |
| `tanimoto_1nn` | ECFP4 | none | can nearest-neighbour similarity do it? |
| `ecfp_logreg` | ECFP4 2048 | fixed C = 0.1, balanced | fingerprint + linear |
| `ecfp_gbm` | ECFP4 2048 | fixed 300 iters, lr 0.06 | fingerprint + trees |
| `rdkit2d_gbm` | ~200 RDKit 2D | fixed 300 iters, lr 0.06 | **feature-matched to the D-MPNN** |
| `dmpnn` | learned graph + ~200 RDKit 2D normalized | original hyperparameters, 30 epochs | the manuscript's model |

## 8. Flows

**Happy path**
1. Load a variant and its split file; assert row alignment.
2. For each model, for each fold: fit on `fold != k`, predict `fold == k`, store the prediction.
3. Pool out-of-fold predictions; compute AUROC/AUPRC and bootstrap CIs.
4. Write per-fold metrics, per-compound predictions, and the pooled table.
5. Compute calibration and applicability-domain stratification from the stored predictions.
6. Write the verdict memo.

**Alternate paths**
- chemprop absent from PATH → exit 2 with the remediation pointer, not a traceback.
- A fold fails to train → the fold is skipped, logged, and the pooled metric is computed over
  the folds that succeeded, with the count of skips reported.

## 9. Edge cases & failure modes

| Case | Expected behaviour | Requirement |
|---|---|---|
| single-class fold | per-fold metric skipped and counted | FR-009 |
| no positives in training folds | model skipped for that fold with a printed reason | FR-009 |
| `plate_prior` on a single-category variant | comparator omitted; omission stated | 022 FR-008 |
| chemprop training crash | fold skipped, stdout/stderr tail printed, run continues | flows |
| bootstrap resample with one class | resample discarded, not counted toward the 2,000 | FR-003 |
| RDKit descriptor returns NaN/inf | median-imputed inside the pipeline; imputation stated | FR-010 |
| variant with < 20 positives | flagged under-powered | FR-011 |
| the D-MPNN loses to a baseline | reported as the result | mission P1 |
| re-run drift | ≤ 0.01 AUROC | NFR-005 |

## 10. Reuse (existing code to build on)

| What | Path | Used for |
|---|---|---|
| Committed splits + leakage report | `analysis/sacc/out/splits_*.csv`, `leakage_report.csv` | partitions and their leakage context |
| Original D-MPNN hyperparameters | `pipeline/.../chemprop/hyperparameters.json`, `checkpoints_rdkit/0/args.json` | FR-006 fidelity |
| chemprop 1.7.1 source in the tree | `pipeline/.../chemprop/` | installed with `--no-deps` to pin the exact version |
| Metric + curve code from the original evaluation | `pipeline/.../eval_V1.ipynb` cells 4–6 | AUPRC/AUROC definitions kept identical |
| Threshold-sweep / F1 code | `eval_V1.ipynb` cell 10 | operating-point selection in spec 026 |

## 11. Out of scope (mandatory)
- **Hyperparameter tuning.** Frozen by CON-002 so the comparison isolates target and split.
  Tuning with a nested inner loop and an equal budget for every model is a follow-up.
- **New architectures** — no ChemBERTa, MolFormer, GIN or attentive-FP. Roadmap defers learned
  embeddings until n > 2,000.
- **Ensembling across seeds.** The original run averaged 10 seeds; this spec runs one seed per
  fold to keep the 45-fold matrix affordable. Seed variance is spec 026's figure, not a
  performance claim.
- **Other organisms.** *E. coli* and *P. putida* re-benchmarks are spec 027's consequence.
- **Prospective wet-lab validation.**

## 12. Decisions made while shaping

| Decision | Rationale | Alternative rejected |
|---|---|---|
| Pooled out-of-fold metric, not mean-of-folds | At 20 positives a fold holds ~4; per-fold AUPRC is unstable and averaging it is biased | mean ± SD across folds |
| One seed per fold instead of a 10-seed ensemble | 45 folds × 10 seeds is 450 chemprop runs on CPU; the ensemble raises the number but does not change the confound verdict | reproduce the 10-seed ensemble first |
| `rdkit2d_gbm` is mandatory, not optional | It is the only comparator that isolates architecture from feature budget, and it is the reviewer's C2 objection | ECFP baselines only |
| Freeze hyperparameters | Any retuning would confound the target/split change with a tuning change | retune per variant |
| `plate_prior` reported first in every table | It is the result that changes the interpretation, so it must not be buried | supplementary only |

## 13. Assumptions
- `[DERIVED: checkpoints_rdkit/*/args.json]` The original run used depth 3, dropout 0.05,
  hidden 1500, FFN 3×1500, batch 50, 30 epochs, `rdkit_2d_normalized`, no features scaling,
  CPU, 10 seeds, chemprop internal random 0.8/0.1/0.1.
- `[DERIVED: performance_results.txt]` The published numbers are AUROC 0.753, AUPRC 0.605 on
  73 test compounds with 24 positives.
- `[ASSUMED]` 30 epochs remains adequate on the smaller carbon-only variant. Validation AUC in
  the original logs plateaued by epoch ~27, so this is likely but unverified per variant.
- `[ASSUMED]` A single seed per fold gives a pooled metric within ~0.03 AUROC of a 10-seed
  ensemble. Untested — flagged as an open question.

## 14. Open questions

| Question | Owner | Needed by phase |
|---|---|---|
| Is one seed per fold acceptable, or must the 10-seed ensemble be reproduced before the verdict is written? Cost: ~10× (roughly 10 h CPU). | user | **blocks FR-012's final wording** |
| Should the headline *S. cerevisiae* row be `carbon_only` or `carbon_only_strict`? Strict excludes the 12 structures with known-wrong SMILES but drops to 18 positives. | user | blocks 026 |
| Which split is the headline: scaffold (the leakage control) or class (the stricter extrapolation test)? | user | blocks 026 |
| Should a nested-CV tuning comparison be added, giving every model an equal and reported tuning budget? It is the strongest form of mission M4 but roughly doubles the compute. | user | Phase S exit |
