# Validation — 032-putida-model-comparison

> Status: draft · Last updated: 2026-10-11
> **Nothing in this spec has been run.** Every verdict below is ⬜ and is filled in only
> from pasted real output, never from expectation.

Verdict symbols: ⬜ not run · ✅ pass · ❌ fail · ⚠ partial or accepted exception.

## 0. Pre-registration status (recorded here, not in `plan.md`)

The approval status of the pre-registration is recorded in this file rather than in `plan.md`
itself. An earlier version stamped "**approved** · Not amended after results" into the plan's
header on 2026-11-22 — after the results existed. The statement was true, but writing it into
the frozen document is the one edit that makes the document unable to attest to itself, since a
reader can no longer tell which lines predate the results. The plan is therefore back to its
pre-registration bytes, and the attestation lives here, where later edits are expected.

| | |
|---|---|
| **Status** | approved as the pre-registration (ADR-022, ADR-027) |
| **Pre-registration commit** | `cd86873`, 2026-10-11 23:25 |
| **First metrics commit** | `13a088b`, 2026-10-12 00:50 — 85 minutes later |
| **Amended after results?** | No. `git log --follow -p sdd/specs/032-putida-model-comparison/plan.md` shows no commit to the plan after `13a088b`. |
| **How to check** | `git log --format='%h %ci %s' -- sdd/specs/032-putida-model-comparison/plan.md` against the first commit that adds `analysis/putida/out/metrics_all_models.csv`. |

The §1 primary comparison, its direction and its decision rule are what that commit fixed;
everything else in the grid is labelled `pre-registered secondary` or `post hoc` in
`out/pairwise_tests.csv` and in `VERDICT.md`.

## 1. Definition of done

- [ ] The primary comparison was pre-registered and timestamped BEFORE any result was seen.
- [ ] One unified table holds every model, both variants, every split, with fold-hash verification.
- [ ] The evidence-source prior and majority-class comparators are rows in the main table.
- [ ] Paired bootstrap, corrected resampled t-test and BH correction all reported.
- [ ] The naive paired t-test across CV folds appears nowhere.
- [ ] Performance stratified by similarity to training, plus the activity-cliff subset and the stereo-blind ceiling.
- [ ] Every figure regenerates from committed artefacts via an input-hash manifest.
- [ ] A verdict of upheld / weakened / withdrawn, with a manuscript change list.
- [ ] `REPRODUCE.md` regenerates all of Phase P with one command.

## 2. Traceability matrix

| ID | Requirement (short) | Task group | Check | Type | Verdict | Evidence |
|---|---|---|---|---|---|---|
| FR-001 | unified table, identical folds, hash check | TG-02 | CK-02 | automated | ⬜ | |
| FR-002 | every row states model/features/split/seed/folds/budget/variant | TG-02 | CK-03 | automated | ⬜ | |
| FR-003 | full metric set with bootstrap CIs | TG-02 | CK-04 | automated | ⬜ | |
| FR-004 | source prior and majority-class as rows | TG-02 | CK-05 | automated | ⬜ | |
| FR-005 | both variants side by side | TG-02 | CK-06 | automated | ⬜ | |
| FR-006 | confounded flag fires automatically | TG-02 | CK-07 | automated | ⬜ | |
| FR-007 | performance stratified by similarity to training | TG-06 | CK-08 | automated | ⬜ | |
| FR-008 | activity-cliff subset reported separately | TG-06 | CK-09 | automated | ⬜ | |
| FR-009 | stereo-blind ceiling stated beside stereo-blind models | TG-06 | CK-10 | automated | ⬜ | |
| FR-009a | performance by chemical subgroup on identical folds | TG-06 | CK-10a | automated | ⬜ | |
| FR-009b | D-MPNN minus best baseline per subgroup and similarity bin, with CIs | TG-06 | CK-10b | automated | ⬜ | |
| FR-009c | a concentrated advantage reported as such, not generalised | TG-08 | CK-10c | inspection | ⬜ | |
| FR-010 | paired stratified bootstrap, B>=2,000, BCa | TG-03 | CK-11 | automated | ⬜ | |
| FR-011 | Nadeau-Bengio corrected t-test; naive t-test prohibited | TG-04 | CK-12 | automated | ⬜ | |
| FR-012 | SE inflation and low expected significance stated | TG-04 | CK-13 | automated | ⬜ | |
| FR-013 | DeLong only as a single-split sensitivity check | TG-04 | CK-14 | automated | ⬜ | |
| FR-014 | McNemar only single-split, labelled descriptive | TG-04 | CK-14 | automated | ⬜ | |
| FR-015 | Benjamini-Hochberg across the grid | TG-05 | CK-15 | automated | ⬜ | |
| FR-016 | corrected and uncorrected p-values with effect sizes | TG-05 | CK-15 | automated | ⬜ | |
| FR-017 | primary comparison pre-registered before results | TG-01 | CK-01 | automated | ⬜ | |
| FR-018 | secondary comparisons marked secondary | TG-01 | CK-01 | automated | ⬜ | |
| FR-019 | verdict memo with deciding numbers first | TG-08 | CK-16 | automated | ⬜ | |
| FR-020 | manuscript change list with exact sentences | TG-08 | CK-17 | automated | ⬜ | |
| FR-021 | abstract rewritten if the margin is unsupported | TG-08 | CK-18 | automated | ⬜ | |
| FR-022 | generalization claim bounded by organisms evaluated | TG-08 | CK-19 | automated | ⬜ | |
| FR-023 | compound count reconciled | TG-08 | CK-20 | automated | ⬜ | |
| FR-024 | S. cerevisiae and E. coli status stated | TG-08 | CK-19 | automated | ⬜ | |
| FR-025 | figures from committed artefacts with a manifest | TG-07 | CK-21 | automated | ⬜ | |
| FR-026 | the required figure set present | TG-07 | CK-22 | automated | ⬜ | |
| FR-027 | legends state split/folds/seed/n/prevalence | TG-07 | CK-23 | automated | ⬜ | |
| FR-028 | PNG and PDF at publication resolution | TG-07 | CK-24 | automated | ⬜ | |
| FR-029 | no figure from a notebook or hand-edited | TG-07 | CK-25 | automated | ⬜ | |
| FR-030 | tables emitted as CSV alongside rendered form | TG-07 | CK-26 | automated | ⬜ | |
| FR-031 | REPRODUCE.md + one-command entry point | TG-09 | CK-27 | automated | ⬜ | |
| FR-032 | pinned environment per model family | TG-09 | CK-28 | automated | ⬜ | |
| FR-033 | citations verified | TG-09 | CK-29 | automated | ⬜ | |
| FR-034 | limitations section covers the five named items | TG-08 | CK-30 | automated | ⬜ | |
| NFR-001 | models share identical folds | — | CK-02 | automated | ⬜ | |
| NFR-002 | no row missing split/seed/budget | — | CK-03 | automated | ⬜ | |
| NFR-003 | >=2,000 resamples per CI and per test | — | CK-11 | automated | ⬜ | |
| NFR-004 | 100% of figures script-generated | — | CK-25 | automated | ⬜ | |
| NFR-005 | cold regeneration to +/-0.01, one command | — | CK-27 | automated | ⬜ | |
| NFR-006 | pre-registration timestamped before results | — | CK-01 | automated | ⬜ | |
| NFR-007 | citations verified | — | CK-29 | automated | ⬜ | |

Every FR and NFR appears in at least one check. No check exists without a requirement.

## 3. Checks

| ID | Command / procedure | Pass condition |
|---|---|---|
| CK-01 | inspect `plan.md` SS1 pre-registration table and its approval timestamp | approved and timestamped earlier than the first metrics artefact mtime; secondary comparisons marked |
| CK-02 | run `30_unify_metrics.py` | every input fold-manifest hash matches; mismatch aborts |
| CK-03 | schema check on `metrics_all_models.csv` | model, feature set + dimensionality, split, seed, folds, tuning budget and variant non-null in every row |
| CK-04 | inspect `metrics_all_models.csv` | every metric carries a CI with B recorded |
| CK-05 | inspect `metrics_all_models.csv` | evidence-source prior and majority-class rows present |
| CK-06 | inspect `metrics_all_models.csv` | combined and biolog_only both present for every model |
| CK-07 | inspect the confounded column | fires automatically wherever a structural point estimate lies inside the prior CI |
| CK-08 | inspect `stratified_by_similarity.csv` | binned performance for every model family |
| CK-09 | inspect `activity_cliff_performance.csv` | every model family scored on the cliff subset |
| CK-10 | inspect `RESULTS.md` | the stereo-blind ceiling appears beside every stereo-blind model score |
| CK-10a | inspect `out/subgroup_performance.csv` | every model scored on ring-containing and acyclic subgroups, each with n, prevalence and a CI |
| CK-10b | inspect `out/subgroup_performance.csv` | the D-MPNN-minus-best-baseline difference per subgroup and per similarity bin, each with a CI |
| CK-10c | inspect `VERDICT.md` | where the advantage is concentrated, the subgroup's n and prevalence are stated and the claim is NOT generalised to the whole dataset |
| CK-11 | inspect `pairwise_tests.csv` | paired bootstrap difference with BCa CI, B >= 2,000, seed recorded |
| CK-12 | `grep -ri "ttest_rel" analysis/putida/scripts/` | no naive paired t-test across CV folds; the Nadeau-Bengio correction is implemented and used |
| CK-13 | inspect `pairwise_tests.csv` header notes | SE inflation factor stated; the low expected significance rate stated |
| CK-14 | inspect `pairwise_tests.csv` | any DeLong or McNemar result is labelled single-split and sensitivity/descriptive |
| CK-15 | inspect `pairwise_tests.csv` | BH-corrected and uncorrected p-values both present with effect sizes and CIs |
| CK-16 | inspect `VERDICT.md` | one of upheld/weakened/withdrawn; the deciding numbers are in the first paragraph |
| CK-17 | inspect `MANUSCRIPT_CHANGES.md` | each entry quotes the exact current sentence and its replacement |
| CK-18 | inspect `MANUSCRIPT_CHANGES.md` | if the margin is unsupported, the abstract's "substantially outperformed" has a replacement |
| CK-19 | inspect `VERDICT.md` | generalization claim bounded; S. cerevisiae and E. coli status stated |
| CK-20 | inspect `VERDICT.md` | the compound count is reconciled against spec 029's attrition flow |
| CK-21 | run `33_figures.py` twice | identical output; a corrupted input hash aborts generation |
| CK-22 | listing of `figures/` | every figure named in FR-026 present |
| CK-23 | inspection of every legend | split, folds, seed, n and prevalence present |
| CK-24 | listing of `figures/` | PNG and PDF for every figure |
| CK-25 | `grep -rl "ipynb" analysis/putida/scripts/` | no match; the figure manifest lists only script inputs |
| CK-26 | listing of `out/` | a CSV accompanies every rendered table |
| CK-27 | cold run of `run_all.sh` | every Phase P number regenerates to +/-0.01; transcript pasted |
| CK-28 | inspect the environment records | a pinned lockfile per model family |
| CK-29 | citation verification pass | every citation resolves to a primary record |
| CK-30 | inspect `LIMITATIONS.md` | covers the Fitness Browser positives-only structure, the stereo-blind ceiling, the acyclic scaffold degeneracy, small n and wide CIs, and single-organism scope |

## 4. Manual verification script

1. Check the pre-registration timestamp against the first metrics file's modification time. If the pre-registration is not demonstrably earlier, the headline claim is not pre-registered and must be reported as exploratory.
2. Read `VERDICT.md`'s first paragraph. If you cannot tell from it alone whether the claim survived, rewrite it.
3. Read `MANUSCRIPT_CHANGES.md` beside the manuscript. Confirm each quoted sentence actually appears in the current draft.
4. Look at the main results figure and ask whether a reader who sees only it would reach the same conclusion as the verdict memo.

## 5. Non-functional checks

| NFR | How verified | Verdict |
|---|---|---|
| NFR-001 | CK-02 | ⬜ |
| NFR-002 | CK-03 | ⬜ |
| NFR-003 | CK-11 | ⬜ |
| NFR-004 | CK-25 | ⬜ |
| NFR-005 | CK-27 | ⬜ |
| NFR-006 | CK-01 | ⬜ |
| NFR-007 | CK-29 | ⬜ |

## 5b. Rubric scores (ADR-019 · `sdd/standards/rubric.md`)

Every deliverable in this spec is scored 1–5 on validity, rigour, reproducibility, honesty and
communication. **The score is the minimum across dimensions.** Below 4 on any dimension triggers
the improvement loop: diagnose, change the method, re-run, re-score. Scores are appended, never
overwritten, so the trajectory stays visible. After three failed loops the shortfall is declared
irreducible and published as a named limitation.

Scored 2026-11-22 against `sdd/standards/rubric.md`, adversarially: the question asked of each
row was "what would stop a reviewer believing this", not "is it good enough".

| Deliverable | Loop | Validity | Rigour | Reproducibility | Honesty | Communication | Score (min) | Verdict |
|---|---|---|---|---|---|---|---|---|
| Pre-registered primary verdict, `combined` table (`31`, `primary_verdict.json`) | 1 | **3** | 5 | 5 | 5 | 5 | **3** | **Fails D1, and stays failed.** The comparator *does* partly explain the result: the no-molecule prior, 0.831 [0.779, 0.880], contains the D-MPNN's 0.838, and 13 of 26 structural rows exceed the prior on the point estimate with none separable. **No improvement loop is opened.** The cause is the Fitness Browser's absent negatives, which rubric §3 names as an irreducible constraint that belongs in the limitations section rather than in a retry loop; the estimand is fixed by ADR-022 and is not re-opened after the fact. Adding `confounded: true` to the verdict and pointing at the Biolog-only rows is presentation, and rubric §3.3 forbids re-scoring on it. **Consequence (rubric §5): this row is below 4, so the combined-table AUROC does not enter the manuscript as a performance claim.** It appears only beside its comparator, as the evidence that the table is confounded (`MANUSCRIPT_CHANGES.md` rows 1 and 8), and as the published verdict of the pre-registered rule. Limitation 1. |
| De-confounded comparison, `biolog_only` table (`31`, `pairwise_tests.csv`) | 1 | 5 | **4** | 5 | 5 | 5 | **4** | **Pass, scored down from 5/5 on review.** D2 = 4: the pooled bootstrap and the per-fold Nadeau–Bengio statistic disagree inside this deliverable — p 0.026 vs 0.289 on the headline comparison, and opposite signs on the scaffold split (+0.128 vs −0.005). Both are published side by side and the sign flip is flagged, which is why it is still a pass; but a difference that depends on whether compounds or folds are the resampling unit has not survived a hostile re-analysis, so 5 was too generous. This is the row that carries the manuscript's performance claims. The no-molecule prior is uninformative here by construction (0.484 [0.441, 0.528]) and every structural model's CI lies above its point estimate; identical committed folds, nested selection, BCa intervals and Nadeau–Bengio corrected tests, BH across all 46 comparisons, with the uncorrected and corrected values reported together. |
| `VERDICT/RESULTS/LIMITATIONS/MANUSCRIPT_CHANGES` (`34`) | 1 | 5 | 4 | 5 | 5 | 5 | **4** | **Pass.** D2 = 4: the four documents re-state measurements rather than making them, and the two spec-027 values they quote cannot be re-derived from this spec's artefacts — they are attributed inline and collected in `CROSS_SPEC`. Numbers are read from artefacts, conclusions are chosen by the values they describe, and `verify_fixed()` aborts on a quoted claim that stops matching. |
| D-MPNN label-shuffle null (`24`, `permutation_null_dmpnn.*`) | 1 | 5 | 4 | 4 | 5 | 4 | **4** | **Pass.** D2 = 4: the hyperparameter search is not repeated inside each shuffle (ADR-024), so p is mildly anti-conservative — recorded in the artefact. D3 = 4: the manifest was written after the run with `--manifest-only` and says so. |
| Descriptor controls: calibration + nulls (`15`) | 1 | 5 | 4 | 5 | 5 | 4 | **4** | **Pass.** D2 = 4: a fixed-configuration LightGBM stands in for AutoGluon inside the shuffles (ADR-025), stated beside the result. D5 = 4: `oof_descriptors_with_ad` is now gzipped, so its manifest hash is of the compressed file. |
| PM1/PM2A panel scope (`36`, `pm_panel_scope.*`) | 1 | 5 | 4 | 5 | 5 | 5 | **4** | **Pass.** D2 = 4: the plate map carries no structure, so wells are matched by name; the match is strict (stereo and position prefixes kept) and 10 negative tests assert that two different wells never share a key, which is what makes the residual an upper bound. |
| `chemprop_interpret` rationales (`25`, `interpret_dmpnn.*`) | 1 | **3** | 4 | 4 | 5 | 4 | **3** | **Fails D1** — no comparator. There is no null-rationale baseline, so a rationale cannot be distinguished from what the method returns on any model; the underlying model is at 0.714 on the de-confounded table and 70% of positive predictions yield an empty rationale. **Withdrawn from the scored set, not declared irreducible.** "Irreducible" needs three recorded loops (rubric §3.5) and only one was run, so claiming it here would be unearned. The remaining loops are not run because the deliverable is being removed from the claim set rather than improved: a null-rationale baseline costs a full interpretation run per shuffle (~1 h per cell) and, at this model's accuracy, could not license a mechanistic claim whatever it returned. **Action:** the artefact keeps its `HYPOTHESIS-GENERATING ONLY` label, supports no claim in `VERDICT.md` or `MANUSCRIPT_CHANGES.md`, and is published as `LIMITATIONS.md` item 14. If it is ever to carry weight, it re-enters this table at loop 2 with the null baseline run. |
| `fig_calibration` | 1 | 5 | 4 | 5 | 5 | 5 | **4** | **Pass.** D2 = 4: Platt is fitted on ~36 inner-validation compounds. The legend now states what the markers are and that they carry no interval. |
| `fig_importance` | 1 | 4 | 4 | 5 | 5 | 5 | **4** | **Pass.** D1 = 4: cluster-level attribution is argued from the correlation structure rather than from an independent feature-selection experiment. The LOCO drops (≈0.014) are smaller than the AUROC CI half-width, and the figure is drawn so that is visible. |
| `fig_subgroup_deltas` | 1 | 5 | 4 | 5 | 5 | 4 | **4** | **Pass.** D5 = 4: similarity bins are not a partition — a compound changes bin across repeats, so the bins sum to more than n. Stated both in `VERDICT.md` and in the figure's own legend, so the figure is self-contained. |
| `si_uncertainty` | 1 | 4 | 4 | 5 | 5 | 5 | **4** | **Pass.** D1 = 4: ensemble SD is used as the uncertainty measure with no comparison against alternatives; no UQ method is established as superior for classification (Hirschfeld et al. 2020 covers regression), stated in the artefact. |
| Figure legends and `--check` (`_figlib`, `09 --check`) | 1 | 4 | 4 | 5 | 5 | 5 | **4** | **Pass, scored down from an initial 5/5 on review.** Every legend states split, folds, seeds, n and prevalence, and `09_figures.py --check` exits non-zero if any omits n or prevalence — now with 12 tests, including four thin-legend cases, a subprocess test that `--check` really exits 1, and an abort when the cohort line cannot be built. D1/D2 = 4, not 5: the cohort line is **appended boilerplate from the label tables**, so it certifies the *table's* n and prevalence, not that the figure was drawn on exactly those rows. A legend can therefore be self-contained and still not describe its own subset. Closing that needs each figure to declare the rows it plotted. |
| Stereo activity-cliff analysis (`32`, `activity_cliff_performance.v2.csv`) — **author score, 2026-11-29** | 1 | 4 | 4 | 5 | 4 | 4 | **4** | **D1 = 4**: the no-molecule prior is a row in the same table, and on the combined table it scores above 0.5 on stereo pairs, so only the Biolog-only rows bear on stereochemistry at all — stated in RESULTS rather than designed out. **D2 = 4**: the whole analysis rests on **14 stereo pairs**, so one pair moves an accuracy by 0.07, and the per-model intervals are **not corrected** for selecting among the 18 pre-registered rows (30 models are in the table). Both reductions are stated beside the numbers; a stricter reading scores this 3 on the selection effect, and that disagreement is recorded rather than resolved in the analysis's favour. **D3 = 5**: deterministic from committed artefacts, bootstrap seed 20261011 recorded. **D4 = 4**: "7 of 18 rows clear 0.5" is bounded by three stated caveats, but the bounding of the "largest" rows is implicit in the ordering. **D5 = 4**: the pair counts and per-type breakdowns are columns in the published CSV. |
| `fig_model_comparison` — **author score, 2026-11-29** | 1 | 4 | 4 | 5 | 4 | 4 | **4** | **D1 = 4**: the unmatched inner loops (ADR-024 — the D-MPNN's 20 trials on one grouped 80/20 inner split against 5-fold inner CV for the other arms) are a named confounder of any gap in this panel, stated in the legend rather than corrected. **D2 = 4**: each marker inherits its own arm's reductions, including the AutoGluon rows' primary-split-only coverage. **D4/D5 = 4**: open markers mark every point inside the prior's band, and the feature- and tuning-budget mismatches are named in the legend; the reader must still go to `metrics_all_models.v2.csv` for each arm's budget. |
| `fig_confound` — **author score, 2026-11-29** | 1 | 4 | 4 | 5 | 4 | 4 | **4** | **D1 = 4**: the confounder is *measured* — the no-molecule prior is drawn as its own band — but the claim the figure makes is an **upper bound**, because the two points per model are different cohorts (226 vs 172 compounds, prevalence 0.496 vs 0.302), so the cohort component of the drop is argued rather than separated. **D5 = 4**: the tuning-budget mismatch was added to this legend on 2026-11-29; before that the figure invited a representation reading of a pipeline difference. |
| `fig_pairwise` — **author score, 2026-11-29** | 1 | 4 | 4 | 5 | 4 | 4 | **4** | **D1/D2 = 4**: the cells are not independent — 46 comparisons over shared out-of-fold predictions — and BH is applied across the grid, but the panel still shows every cell at once. **D4 = 4**: two cells have a pooled interval excluding 0 whose **mean per-fold difference has the opposite sign**; they are flagged in the legend and in `VERDICT.md` rather than dropped, which is honest but leaves the figure showing a difference the per-fold column does not support. **D5 = 4**: dark/light encodes significance by lightness, so it survives greyscale, and the diamond marks the pre-registered comparison. |
| `fig_roc_pr` — **author score, 2026-11-29** | 1 | 4 | 4 | 5 | 4 | 4 | **4** | **D2 = 4**: the curves are **pooled across folds**, which can depress AUROC for scores that are constant within a fold (Forman & Scholz 2010) — stated in the legend, with the interval-bearing numbers kept in the metrics table. **§2 requirement, failed and fixed on 2026-11-29**: three of the four curves were distinguishable by hue alone. Each curve now carries its own dash pattern and the legend names it, so the panel reads in greyscale. |
| `fig_similarity_stratified` — **author score, 2026-11-29** | 1 | 4 | 4 | 5 | 4 | 4 | **4** | **D1 = 4**: the bins are **not a fixed partition** — a compound's maximum similarity to its training fold changes with the fold, so membership moves across repeats; stated in the legend. **D2 = 4**: the lowest bin holds 10 compounds (combined) and 6 (Biolog-only) at extreme prevalence, so its interval cannot carry a trend; the n is printed under every bin. **§2 requirement, failed and fixed on 2026-11-29**: every series used one marker shape and differed only in colour; each now has its own marker and dash pattern, named in the legend. |
| `si_split_types` — **author score, 2026-11-29** | 1 | 4 | 4 | 5 | 4 | 4 | **4** | **D1 = 4**: on this chemotype the scaffold split is a **ring vs no-ring partition** (67% acyclic, one shared empty scaffold), not evidence of scaffold generalisation — stated in the legend, which is what keeps the panel from being read as four independent stress tests. **D2 = 4**: the AutoGluon arms are absent because they ran on the primary split only (ADR-025), so the panel compares a subset of the ladder. **§2 requirement, failed and fixed on 2026-11-29**: all five series used `o` markers in different colours; each now has its own marker. |
| `si_nulls` — **author score, 2026-11-29** | 1 | 4 | 4 | 4 | 4 | 4 | **4** | **D2 = 4**: three reductions, each recorded — the hyperparameter search is not repeated inside each shuffle (ADR-024, so p is mildly anti-conservative); the shuffle counts differ by family (kNN 1,000, descriptors 100, D-MPNN 50) so the D-MPNN p cannot go below 1/51 and **sits exactly on that floor on combined**; and a fixed-configuration LightGBM stands in for AutoGluon, which has no null of its own (ADR-025). **D3 = 4**: the D-MPNN null reproduces within a declared tolerance rather than by hash (`dmpnn_null_replication.json`); the kNN null is hash-reproducible. **D1/D4/D5 = 4**: each panel is its own family with its own title, and the black observed line is not a colour-only cue. |
| **Adversarial re-score, 2026-11-29 (rubric §4) — these are the scores that stand** | | | | | | | | Six of the eight rows above were scored lower by an independent reviewer agent; the lower stands. Full reasoning and the verification of each claim is in `analysis/putida/RUBRIC_SCORES.md`, "The adversarial re-score", and ADR-040. |
| Stereo activity-cliff analysis (`32`) — re-score | 1 | 4 | **3** | 5 | 4 | 4 | **3** | **Fails D2.** `32_stratified_analysis.py` re-created `np.random.default_rng(BOOT_SEED)` **inside** the per-model loop — verified — so all 30 rows bootstrapped the identical resample and "4 of 4 Morfeus-3D rows clear 0.5" restated one resample four times. **Loop 2 ran (2026-11-29):** one rng per row, keyed by integers only, step 32 re-run in 49 s, and the table now carries `pair_accuracy_shared_pairs_note` — the rows share the same 14 pairs, which no seeding changes, so the count is not independent evidence. 13 of 60 rows now have an interval above 0.5. **Still barred** until loop 2 is re-scored adversarially. |
| `fig_roc_pr` — re-score | 1 | 4 | 4 | 5 | 4 | **3** | **3** | **Fails D5 and §2 bullet 4**: not one interval appeared anywhere in the figure. **Loop 2 ran:** every panel now prints each curve's AUROC or AUPRC with its 95% bootstrap interval. Drawing them showed what the figure had been hiding — on the combined panels the no-molecule prior's AUPRC (0.876 [0.838, 0.913]) is the highest of the four — and the legend now says so. Barred until loop 2 is re-scored. |
| `fig_similarity_stratified` — re-score | 1 | 4 | **3** | 5 | 4 | 4 | **3** | **Fails D2.** 40 plotted cells (5 series × 4 bins × 2 variants) with uncorrected intervals, the extreme bins resting on 10 and 6 compounds; nothing states the 40-cell multiplicity, though the sibling `fig_subgroup_deltas` legend states exactly that for its own cells. Not fixed by redrawing: the remedy is either correction across the cells or dropping the under-populated bins, both of which change what the figure claims. **Barred.** |
| `si_nulls` — re-score | 1 | 4 | **3** | 4 | 4 | **2** | **2** | **Fails D5 at level 2** — "a figure's axes or units are ambiguous", literally: **no x- or y-axis label on any of the eight panels**, and column titles drawn at y=1.22 overprinting each other. Verified by reading the function. **Loop 2 ran:** axis labels on every panel, titles moved to a reserved wrapped band, and each p sitting on its design floor marked `(= floor)`. D2 = 3 stands regardless: four reductions compound in one panel set (repeat-0 folds, 50/100 shuffles, search not repeated inside shuffles, a proxy model for AutoGluon). **Barred.** |
| `fig_model_comparison`, `fig_confound`, `fig_pairwise`, `si_split_types` — re-score | 1 | 4 | 4 | 5 | 4 | 4 | **4** | **Confirmed at 4** by the re-score, with the defects named in `RUBRIC_SCORES.md`. These four are clear of the §5 bar. |

**Two deliverables sit below 4, and neither was re-scored upward.**

1. The **combined-table primary verdict** stays at 3. Its confounding is structural — it comes
   with the pre-registered estimand and with a source that cannot supply negatives — so under
   rubric §3 it is a limitation, not a retry. Under rubric §5 it therefore does not enter the
   manuscript as a performance claim; the `biolog_only` row (scored 5) carries those claims
   instead, which is what ADR-016 and ADR-023 already direct.
2. The **`chemprop_interpret` rationales** stay at 3 and are **withdrawn from the scored set**
   rather than declared irreducible, because only one loop was run and §3.5 requires three.
   They are published as a named limitation (item 14) and support nothing.

Phase roll-up: `analysis/putida/RUBRIC_SCORES.md`.

## 6. Review checklist

- [ ] The primary comparison was fixed before the numbers were seen.
- [ ] No naive paired t-test across CV folds anywhere.
- [ ] Every table carries the no-molecular-input comparator.
- [ ] A subgroup advantage is reported with its n and prevalence and is not generalised beyond the subgroup.
- [ ] The biolog_only variant is reported beside combined throughout.
- [ ] No figure originates from a notebook.
- [ ] A negative verdict, if that is the result, is stated plainly and not hedged.

## 7. Merge criteria

- Every check in §3 passes, with real pasted output.
- The traceability matrix has no ⬜ and no ❌.
- The manual verification script has been walked by a human.
- Every deliverable scores ≥ 4 on all five rubric dimensions, or carries a published irreducible-limitation note after three loops (ADR-019).

## 8. Sign-off

| Role | Name | Date | Verdict |
|---|---|---|---|
| Author | — | — | — |
| Reviewer | — | — | — |
