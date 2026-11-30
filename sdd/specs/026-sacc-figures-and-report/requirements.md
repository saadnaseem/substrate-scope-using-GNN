# Requirements — 026-sacc-figures-and-report

> Status: draft · Approved by: — · Last updated: 2026-09-08

## 1. Summary
Turn the Phase S results into the figures and prose the manuscript needs: ten script-generated
figures, one results table, a verdict memo, and the manuscript text changes the verdict
implies. Every figure regenerates from a committed CSV with one command, so no number in the
paper exists only inside a notebook output cell.

## 2. Mission & roadmap link
- Serves **M2** (claim survives or is corrected), **M3** (cold-clone reproducibility),
  **M4** (confound-free tables); roadmap **Phase S, FS.6**, the Saccharomyces instance of
  F3.1 + F3.2 + F1.5.
- Depends on: 021–024. Blocks: manuscript resubmission.

## 3. User stories

### US-001 — figures regenerate from committed data
As a `reviewer/reproducer` I want `python 06_figures.py` to rebuild every figure so that no
panel depends on a hand-edit.
Acceptance:
- WHEN the figure script runs against a clean checkout THE script SHALL write every figure in
  both PNG and PDF plus a manifest naming each figure's caption.
- IF an input CSV is missing THEN THE script SHALL skip that figure and name it, rather than
  emitting a partial or stale panel.

### US-002 — the correction is legible
As the `author` I want a figure that shows the confound in one glance so that the correction
reads as a finding rather than as an erratum.
Acceptance:
- THE figure set SHALL include one panel placing the published metric inside the plate-prior
  comparator's confidence interval.

## 4. Functional requirements

| ID | Requirement | Priority |
|---|---|---|
| FR-001 | THE figure script SHALL generate every figure from files under `analysis/sacc/out/`, never from an interactive session. | must |
| FR-002 | THE figure script SHALL write each figure as both PNG (300 dpi) and PDF (vector). | must |
| FR-003 | THE figure script SHALL write a manifest mapping each figure slug to its caption. | must |
| FR-004 | THE figure set SHALL use a colourblind-safe palette and remain interpretable in greyscale. | must |
| FR-005 | THE figure set SHALL draw the chance level on every precision-recall panel and on every AUPRC axis. | must |
| FR-006 | THE figure set SHALL draw a 95% CI on every point estimate. | must |
| FR-007 | THE figure set SHALL include: plate confound (F1), attrition (F2), leakage (F3), confound-vs-models (F4), carbon-only results (F5), ROC/PR curves (F6), calibration (F7), applicability domain (F8), chemical space (F9), published-result re-examination (F10). | must |
| FR-008 | THE results table SHALL name, for every row, the dataset variant, the split, the model, n, prevalence, and both metrics with CIs. | must |
| FR-009 | THE verdict memo SHALL state whether the published AUROC of 0.753 is upheld, superseded or withdrawn, and quote the comparison that justifies it. | must |
| FR-010 | THE report SHALL bound every *S. cerevisiae* claim to carbon-source utilization and to the compounds actually evaluated. | must |
| FR-011 | IF the verdict supersedes the published number THEN THE report SHALL specify the exact manuscript sentences to change. | must |
| FR-012 | THE report SHALL record the SHA-256 of the original published artefacts so the superseded numbers stay attributable. | should |
| FR-013 | THE figure script SHALL NOT read any file under `pipeline/` for writing, only for reading. | must |

## 5. Non-functional requirements

| ID | Requirement | Threshold | Measured by |
|---|---|---|---|
| NFR-001 | Figure regeneration time | ≤ 180 s for all ten | `time python 06_figures.py` |
| NFR-002 | Figures reproducible byte-for-byte given identical inputs | PNG digests stable across runs | digest comparison |
| NFR-003 | Every figure has a caption in the manifest | 100% | manifest length equals figure count |
| NFR-004 | Minimum font size in any panel | ≥ 6 pt at final size | inspection |
| NFR-005 | No figure exceeds a two-column width at 300 dpi | ≤ 3400 px wide | `identify`/PIL check |

## 6. Constraints

| ID | Constraint | Source |
|---|---|---|
| CON-001 | Matplotlib only; no seaborn styling that shifts between versions. | reproducibility |
| CON-002 | Figures are generated headless (`Agg`), so they work in CI. | tech-stack.md |
| CON-003 | The verdict cannot be written before 024 TG-02 completes. | 024 |
| CON-004 | Claims are bounded to *S. cerevisiae* S288c, carbon sources, PM1+PM2A. | mission §9 |

## 7. Interfaces & data

```
python analysis/sacc/scripts/06_figures.py
  reads   analysis/sacc/out/{labels,attrition,leakage_report,metrics_pooled,oof_*}.csv
          pipeline/biolog_data_V9_saccromyces_09242025 copy/{test_20_results_rdkit,activity_20}.csv
  writes  analysis/sacc/figures/F<n>_<slug>.png and .pdf
          analysis/sacc/figures/figure_manifest.json
          analysis/sacc/out/metrics_all_models.csv
```

| Figure | Slug | Shows |
|---|---|---|
| F1 | `F1_plate_confound` | prevalence by plate + why labels contradict |
| F2 | `F2_attrition` | 384 wells → usable positives |
| F3 | `F3_leakage` | leakage by split type vs the published partition |
| F4 | `F4_confound_vs_models` | plate prior vs every model, merged target |
| F5 | `F5_carbon_only` | the mission-scope result across three splits |
| F6 | `F6_roc_pr_curves` | pooled OOF ROC and PR, scaffold split |
| F7 | `F7_calibration` | reliability + ECE |
| F8 | `F8_applicability_domain` | max training Tanimoto; AUROC in/out of domain |
| F9 | `F9_chemical_space` | ECFP4 PCA coloured by plate, then by carbon activity |
| F10 | `F10_published_reproduction` | the published result with its missing CI and its plate-tracking |

## 8. Flows

**Happy path**
1. Load every available CSV; merge baseline and D-MPNN metrics into `metrics_all_models.csv`.
2. Generate F1–F10; write the manifest.
3. Write `RESULTS.md` (the summary) and `VERDICT.md` (the claim decision).
4. List the manuscript sentences to change.

**Alternate paths**
- `oof_dmpnn.csv` absent → F4/F5 render the six baselines and the manifest records that the
  D-MPNN row is pending; the figure is not silently drawn as if complete.

## 9. Edge cases & failure modes

| Case | Expected behaviour | Requirement |
|---|---|---|
| an input CSV missing | figure skipped and named | US-001 |
| a model has a single class in a subgroup | that subgroup omitted from the panel, not plotted as 0.5 | FR-006 |
| a CI is wider than the axis | axis expanded, never clipped | FR-006 |
| fewer than 3 points in a calibration bin | bin dropped from the reliability curve | FR-006 |
| the D-MPNN run is incomplete | F4/F5 render without it; manifest says so | flows |
| a figure would need red/green to carry meaning | palette forbids it | FR-004 |
| the verdict is "upheld" | the report says so plainly; no correction text is written | FR-009 |
| the published artefacts have been moved | script names the missing path and skips F10 | FR-013 |

## 10. Reuse (existing code to build on)

| What | Path | Used for |
|---|---|---|
| Original curve code | `pipeline/.../eval_V1.ipynb` cells 4–6 | ROC/PR definitions kept identical to the published ones |
| Original threshold sweep | `eval_V1.ipynb` cell 10 | operating-point panel |
| Published performance curves | `pipeline/.../performance_curves.png` | visual comparison target for F10 |
| Existing figure directory | `GNN_manuscript /Figures/` | where the final selection is copied for the manuscript |
| Metrics and predictions | `analysis/sacc/out/*` | all inputs |

## 11. Out of scope (mandatory)
- **Rewriting the whole manuscript.** This spec produces the figures, the table, the verdict
  and a list of sentences to change — not the revised prose.
- **Figures for *P. putida* or *E. coli*.** Their re-benchmarks are specs 027 and later.
- **Interactive or web figures.** Mission non-goal.
- **The Morfeus / descriptor-space figures** already in the manuscript. Untouched here.
- **Deciding the target journal's figure format.** Open question in the constitution.

## 12. Decisions made while shaping

| Decision | Rationale | Alternative rejected |
|---|---|---|
| Ten figures, of which F1/F4/F10 carry the correction | The confound needs to be shown three ways — as prevalence, as a comparator, and in the published model's own predictions — because each answers a different reviewer objection | one summary figure |
| PNG **and** PDF for every figure | Journals want vector; drafts want raster | PDF only |
| Chance level drawn on every PR panel | An AUPRC of 0.28 is meaningless without knowing prevalence is 0.128 | state it in the caption only |
| F10 is computed from the original prediction file, not re-derived | It must be demonstrably the published result, not a reconstruction | re-run the original pipeline |
| Captions live in a manifest, not only in the paper | Keeps figure and caption versioned together | captions in the manuscript only |

## 13. Assumptions
- `[DERIVED: performance_results.txt, test_20_results_rdkit.csv, activity_20.csv]` The
  published *S. cerevisiae* result is recoverable from its stored predictions, so F10 can be
  computed exactly rather than approximated.
- `[DERIVED: metrics_pooled.csv]` 51 baseline metric rows are available with full CIs.
- `[ASSUMED]` The manuscript's *S. cerevisiae* paragraph currently reports 0.753/0.605 without
  a CI and without naming the plate scope. **Not verified** — the manuscript is a `.gdoc` and
  was not read. Flagged as an open question.
- `[ASSUMED]` Greyscale legibility is required; no target journal has been fixed.

## 14. Open questions

| Question | Owner | Needed by phase |
|---|---|---|
| **What does the manuscript currently claim about *S. cerevisiae*?** The text lives in `GNN manuscript_V2.gdoc` / `June2026/GNN manuscript.md` and was not read in this pass. FR-011 cannot list sentences to change without it. | user | **blocks FR-011** |
| Which figures go in the main text and which in supplementary? F1, F4, F5 are the argument; F2, F3, F6–F10 are support. | user | before submission |
| Should the *S. cerevisiae* section become a "limitations and transfer bound" subsection rather than a results subsection, given 20 positives? | user | blocks the report's structure |
| Is a greyscale-only figure set required, or is colour acceptable in the target venue? | user | before final render |
