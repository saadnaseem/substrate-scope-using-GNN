# Requirements — 032-putida-model-comparison

> Status: draft · Approved by: — · Last updated: 2026-10-11
> The spec that produces the manuscript's results section. Consumes 029, 030 and 031.

## 1. Summary
Put all three model families in one table on identical folds with honest intervals; decide by
statistical test rather than by point estimate whether structure predicts *P. putida*
carbon-source utilization better than nearest-neighbour lookup and better than knowing only which
assay reported the compound; and generate every manuscript figure and table by script from
committed artefacts.

The claim under test is the manuscript's: **"The GNN-based approach (AUROC 0.86, AUPRC 0.87)
substantially outperformed both the Morfeus-AutoML baseline (AUROC 0.76) and Tanimoto
similarity."** Those three numbers come from three datasets, three splits and three feature
budgets (ADR-015, ADR-018), each from one unseeded 80/20 split whose 95% CI at this sample size
is roughly ±0.10 — wider than the differences claimed.

**The manuscript's thesis is that the GNN approach is meaningful and successful** (ADR-020).
This spec is the instrument that tests it to a standard a reviewer will accept, and the
pre-registered comparison is a **directional hypothesis test**, not a neutral survey. The
protocol's severity is what makes a confirmation worth printing: the present evidence could not
support the thesis at all, because the three numbers come from different datasets and the
headline rests on 52 compounds from an unseeded split.

The verdict vocabulary remains **upheld** · **weakened** · **withdrawn**, because a prediction
that cannot fail is not evidence (ADR-020).

## 2. Mission & roadmap link
- Serves **M1** (leakage-controlled result), **M2** (claim survives or is corrected), **M4**
  (confound-free comparison); mission principle 1 (honest evaluation over a favourable number).
- Roadmap **Phase P, FP.4** — the phase exit.
- Depends on: 029, 030, 031. **Blocks: the manuscript's results and discussion.**

## 3. User stories

### US-001 — the comparison is decided by a test, not by eyeballing point estimates
As the `author` I need to know whether the D-MPNN's margin exceeds the noise, so that the
manuscript's central claim is supported by a statistic rather than by a gap between two numbers.
Acceptance:
- EVERY pairwise model comparison SHALL report an effect size with a confidence interval and a
  test appropriate to repeated cross-validation.
- THE manuscript claim SHALL be rewritten to match whichever verdict the test returns.

### US-002 — the reader can see what each model was given
As a `reviewer` I need every row of the results table to state its feature budget, split, seed and
tuning budget, so that I can judge the comparison myself.
Acceptance:
- THE results table SHALL carry those four columns for every row.

### US-003 — the floor and the confound are in the same table as the headline
As a `reviewer` I need the no-molecular-input comparator and the similarity floor in the main
results table, not in an appendix.
Acceptance:
- THE main results table SHALL include the evidence-source prior and the best Tanimoto baseline.

### US-004 — the figures regenerate from committed artefacts
As a `reproducer` I need every figure produced by a script from committed inputs with one command.
Acceptance:
- NO figure in the manuscript SHALL originate from a notebook or a manual edit.

## 4. Functional requirements

### Group A — the unified results table

| ID | Requirement | Priority |
|---|---|---|
| FR-001 | THE results table SHALL contain every model from 029, 030 and 031, evaluated on the identical committed folds, with a fold-manifest hash check that aborts on any mismatch. | must |
| FR-002 | EVERY row SHALL state: model, feature set and its dimensionality, split type, seed, fold count, tuning budget, and the dataset variant (`combined` or `biolog_only`). | must |
| FR-003 | EVERY row SHALL report AUROC, AUPRC with prevalence beside it, MCC, F1, precision, recall and balanced accuracy, each with a bootstrap 95% CI (B ≥ 2,000, seed recorded). | must |
| FR-004 | THE table SHALL include the **evidence-source prior** and a **majority-class** comparator as rows, not footnotes (ADR-014, ADR-016). | must |
| FR-005 | THE table SHALL be emitted for both the `combined` and `biolog_only` variants, and the manuscript SHALL present them side by side. | must |
| FR-006 | IF any structural model's point estimate falls inside the evidence-source prior's 95% CI THEN THE result SHALL be recorded as **confounded** and labelled so in the table itself. | must |
| FR-007 | THE table SHALL additionally report performance **stratified by similarity to training** (binned max-Tanimoto), which is the headline evaluation format used by comparable substrate-prediction work. | must |
| FR-008 | THE table SHALL report every model's performance on the **activity-cliff subset** — stereo-only pairs with opposite labels — separately (spec 029 FR-015). | must |
| FR-009 | THE table SHALL state the **stereo-blind Bayes-optimal ceiling** (spec 029 FR-014) so that a stereo-blind model's score is read against its true ceiling rather than against 1.0. | must |
| FR-009a | THE analysis SHALL report every model's performance **by chemical subgroup** — at minimum aromatic/ring-containing versus acyclic (sugars, polyols, organic acids, amino acids) — on the identical folds, so that *where* a representation-learning advantage arises is located rather than averaged away (ADR-020). | must |
| FR-009b | THE analysis SHALL report the **D-MPNN-minus-best-baseline difference per subgroup and per similarity-to-training bin**, each with a CI, so a concentrated advantage is distinguishable from a uniform one. | must |
| FR-009c | WHERE the D-MPNN's advantage is concentrated in a subgroup THE verdict memo SHALL report it as the substantive finding, with the subgroup's n and prevalence stated, and SHALL NOT generalise it to the whole dataset. | must |

### Group B — statistics

| ID | Requirement | Priority |
|---|---|---|
| FR-010 | THE primary pairwise test SHALL be a **paired stratified bootstrap of the metric difference** on pooled out-of-fold predictions, B ≥ 2,000, seed recorded, reporting a BCa interval. | must |
| FR-011 | THE spec SHALL additionally report the **Nadeau–Bengio corrected resampled t-test** across folds, and SHALL NOT report a naive paired t-test across CV folds, whose Type-I error is inflated because folds share training data. | must |
| FR-012 | THE spec SHALL state that the correction widens the standard error substantially (≈3.7× at 10×5 folds) and that **few comparisons are expected to reach significance** at this sample size. | must |
| FR-013 | DeLong's test MAY be reported only as a sensitivity check on a single fixed split, SHALL be labelled as such, and SHALL NOT be applied per fold with p-values averaged. | must |
| FR-014 | McNemar's test, if reported, SHALL be confined to a single split at one threshold and labelled descriptive, not inferential. | must |
| FR-015 | THE spec SHALL correct for multiplicity across the model × feature-set × split grid using Benjamini–Hochberg, and SHALL report corrected and uncorrected p-values together with effect sizes and CIs. | must |
| FR-016 | THE spec SHALL report a label-permutation null for the best model of each family, with the whole pipeline re-run inside each shuffle. | must |
| FR-017 | THE spec SHALL pre-register, in `plan.md` before any comparison is run, the **primary metric, the primary split type, the primary dataset variant and the single primary comparison**, so that the headline claim is not selected after seeing the results. | must |
| FR-018 | WHERE a secondary comparison is reported THE table SHALL mark it as secondary. | must |

### Group C — the verdict

| ID | Requirement | Priority |
|---|---|---|
| FR-019 | THE spec SHALL emit a verdict memo recording one of **upheld**, **weakened** or **withdrawn** for the manuscript's claim, with the deciding numbers in the first paragraph. | must |
| FR-020 | THE memo SHALL state the exact manuscript sentences requiring change and their replacements, as a change list. | must |
| FR-021 | IF the D-MPNN's advantage over the best baseline is not statistically supported THEN THE memo SHALL say so plainly and the abstract's "substantially outperformed" SHALL be rewritten. | must |
| FR-022 | THE memo SHALL bound the generalization claim by the organisms actually evaluated; "broadly applicable across phylogenetically diverse organisms" SHALL NOT stand without an organism-held-out evaluation (`tech-stack.md` §7.13). | must |
| FR-023 | THE memo SHALL reconcile the compound count against the manuscript's reported figures (220 / 261 / 265 / 233 / 272) using spec 029's attrition flow. | must |
| FR-024 | THE memo SHALL state the *S. cerevisiae* and *E. coli* numbers' status, since the abstract cites them as evidence of generality and the *S. cerevisiae* result is recorded as confounded. | must |

### Group D — figures and tables

| ID | Requirement | Priority |
|---|---|---|
| FR-025 | EVERY figure SHALL be produced by a committed script from committed artefacts, with a figure manifest recording the input hashes. | must |
| FR-026 | THE figure set SHALL include, at minimum: dataset composition and attrition; chemical space (PCA primary, UMAP in SI per spec 029 FR-038); model comparison with CIs; ROC and PR curves; calibration; performance stratified by similarity to training; feature importance by correlation cluster; and the confound panel showing the evidence-source prior. | must |
| FR-027 | EVERY figure legend SHALL state the split, the fold count, the seed, n, and the prevalence. | must |
| FR-028 | Figures SHALL be emitted as both PNG and PDF (vector) at publication resolution. | must |
| FR-029 | NO figure SHALL be produced by a notebook or edited by hand (`tech-stack.md` §1). | must |
| FR-030 | THE spec SHALL emit the results tables as CSV alongside the rendered form, so a reader can recompute. | must |

### Group E — honesty and reproducibility

| ID | Requirement | Priority |
|---|---|---|
| FR-031 | THE spec SHALL emit a single `REPRODUCE.md` and a one-command entry point regenerating every number and figure in Phase P from the canonical inputs. | must |
| FR-032 | THE spec SHALL record the pinned environment for every model family. | must |
| FR-033 | EVERY citation in any manuscript-bound artefact SHALL be verified against a primary record; unverifiable citations SHALL be removed. | must |
| FR-034 | THE spec SHALL emit a limitations section enumerating at least: the Fitness Browser's structural absence of negatives; the stereo-blind ceiling; the ~65% acyclic fraction that makes the scaffold split a ring/no-ring split; the small n and wide CIs; and the single-organism scope. | must |

## 5. Non-functional requirements

| ID | Requirement | Threshold | Measured by |
|---|---|---|---|
| NFR-001 | Models in the unified table sharing identical folds | 100% | manifest hash check |
| NFR-002 | Rows missing a split/seed/feature-budget annotation | 0 | table schema check |
| NFR-003 | Bootstrap resamples per CI and per paired test | ≥ 2,000 | metrics CSV |
| NFR-004 | Figures generated by script | 100% | figure manifest |
| NFR-005 | Cold-regeneration of every Phase P number | one command, ±0.01 | reproduction transcript |
| NFR-006 | Pre-registration recorded before results are seen | timestamped in `plan.md` | file history |
| NFR-007 | Citations verified | 100% | citation-check artefact |

## 6. Constraints

| ID | Constraint | Source |
|---|---|---|
| CON-001 | Identical committed folds for every model. | `tech-stack.md` §7.3 |
| CON-002 | Feature-budget parity, or the difference is stated in the caption. | `tech-stack.md` §7.5 |
| CON-003 | Equal tuning budget across families, recorded. | `tech-stack.md` §7.6 |
| CON-004 | A no-molecular-input comparator in every table. | ADR-014, ADR-016 |
| CON-005 | Biolog-only sensitivity row beside every headline metric. | ADR-016 (`USER`) |
| CON-006 | The verdict is whatever the statistics return; a negative result is a publishable outcome. | mission principle 1 |
| CON-007 | No notebooks in the dependency graph. | `tech-stack.md` §1 |
| CON-008 | The project is unversioned; the figure manifest's input hashes are the only defence against silent artefact drift. | ADR-002 |
| CON-009 | **Writes are confined to `analysis/putida/`.** Every other path — `Data/`, `GNN_manuscript `, `pipeline/`, `analysis/sacc/`, `compound_features_morfeus.csv` — is read-only. A path guard raises on any write outside the Phase P tree. Regenerated artefacts take new names; nothing is replaced in place. | ADR-021 (`USER`) |

## 7. Interfaces & data shapes

**Inputs** — `metrics_baselines.csv`, `oof_baselines.csv` (029); `metrics_descriptors.csv`,
`oof_descriptors.csv` (030); `metrics_dmpnn.csv`, `oof_dmpnn.csv` (031); `splits_manifest.json`,
`leakage_report.csv`, `attrition_putida.csv`, `audit_stereo_groups.csv` (029).

**Outputs (under `analysis/putida/`)**
- `out/metrics_all_models.csv` — the unified table
- `out/pairwise_tests.csv` — effect sizes, CIs, corrected and uncorrected p-values
- `out/stratified_by_similarity.csv`, `out/activity_cliff_performance.csv`
- `RESULTS.md`, `VERDICT.md`, `LIMITATIONS.md`, `MANUSCRIPT_CHANGES.md`
- `figures/` + `figures/figure_manifest.json`
- `REPRODUCE.md`

## 8. Edge cases

| Case | Expected behaviour |
|---|---|
| Two model families disagree about which rows they could score (descriptor failures) | Report on the intersection **and** on each family's own rows; never compare across different row sets silently. |
| No pairwise comparison survives multiplicity correction | That is the result. Report it and rewrite the claim (FR-021). |
| The D-MPNN wins on `combined` but not on `biolog_only` | Report both; the headline claim is bounded to where it holds. |
| The similarity baseline matches the D-MPNN | Expected at this sample size; report as the central finding, not as a baseline-tuning problem. |
| A model's CI spans the majority-class baseline | Flag the row as not demonstrating signal. |
| The verdict is "withdrawn" | Proceed; the memo's job is the change list, not a defence. |
| An input artefact's hash differs from the figure manifest | Abort figure generation; stale figures are a reproducibility defect. |
| A pre-registered primary comparison turns out underpowered | Report it as pre-registered and underpowered. Do not substitute a comparison that worked. |

## 9. Out of scope (non-goals)

- **Not new models.** No architecture not already specified in 029–031.
- **Not re-running the other organisms.** *E. coli* and *S. cerevisiae* status is cited from
  Phase S, not recomputed (mission §9: transfer probes, not supported targets).
- **Not prospective wet-lab validation.** Deferred by the roadmap.
- **Not the manuscript's prose.** This spec emits a change list and the results artefacts;
  writing the manuscript is the next phase.
- **Not mechanism.** No transporter or pathway attribution from feature importance (mission §9).
- **Not a hosted predictor or a packaged library.** Mission non-goal this cycle.

## 10. Decisions & assumptions

- `[DECIDED — ADR-018]` One protocol; no family reports a number produced outside this harness.
- `[DECIDED — FR-017]` The primary comparison is pre-registered before results are seen.
- `[DECIDED — USER 2026-10-12T06:25:59Z]` The primary comparison is **D-MPNN vs. the best Tanimoto baseline, AUROC,
  `random` stratified split, `combined` variant** (plan.md §1). An earlier draft said scaffold; superseded
  because ~65% of compounds are acyclic (spec 029 FR-017a).
- `[ASSUMED]` Pooled out-of-fold predictions are an acceptable basis for the paired bootstrap at
  this sample size. The fold-level corrected t-test is reported alongside precisely because this
  assumption is contestable.
- `[ASSUMED]` The manuscript's figures can be rebuilt from Phase P artefacts without re-running
  the published pipeline; the published `Figures/` tree is treated as superseded, not as input.

## 11. Open questions

| Question | Blocks | Owner |
|---|---|---|
| Subgroup sizes are small — the dataset holds ~4 aromatics by the previous class annotation. If the ring-containing subgroup is too small for a CI that separates, is the subgroup analysis reported as exploratory, or is the chemical-class grouping redefined to something better powered (e.g. ring-containing vs acyclic rather than aromatic vs not)? | FR-009a's grouping definition | user |
| Confirm the pre-registered primary comparison (metric, split, variant, model pair) before any result is seen. | FR-017, and the integrity of the headline claim | user |
| If the verdict is **withdrawn** or **weakened**, is the manuscript reframed around the honest comparison — "at n≈233, a similarity baseline is competitive with a D-MPNN for microbial substrate prediction" — or held for more data? | the manuscript's framing and timeline | user |
| The abstract cites *S. cerevisiae* (0.75) and *E. coli* (0.75) as evidence of generality, but the *S. cerevisiae* result is recorded as confounded. Does the generality claim come out of the abstract? | FR-022, FR-024 | user |
| Which compound count is authoritative for the manuscript? Spec 029's attrition flow will give a defensible answer, but Table 3 must then be corrected. | FR-023 | user |
| Target journal — does it impose a reporting checklist that changes the figure or table format? | FR-026 | user |

## 12. Changelog
- 2026-10-11 — created.
- 2026-10-12T06:25:59Z — pre-registration approved; §10 primary split corrected scaffold → random.
