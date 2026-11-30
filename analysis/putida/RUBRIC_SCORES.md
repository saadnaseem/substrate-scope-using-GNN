# Phase P rubric roll-up (`sdd/standards/rubric.md` §5)

> One row per deliverable, with its loop count and final score. **A deliverable may not enter the
> manuscript while its row is below 4** (rubric §5). The score is the **minimum** across the five
> dimensions, never the mean. Scores are appended, never overwritten; the per-loop detail and the
> diagnosis for every row live in each spec's `validation.md` §5b.
>
> Scored 2026-11-22. Scoring is adversarial (rubric §4): the question asked of each row was what
> would stop a reviewer believing it. Where an author score and a review score differ, the lower
> one stands.

| Deliverable | Spec | Loops | Final score | May enter the manuscript | Note |
|---|---|---|---|---|---|
| De-confounded comparison, `biolog_only` (`31`) | 032 | 1 | **4** | yes | Carries the performance claims. Scored down from 5 on review: **D2 = 4 for pooling discordance inside the deliverable** — the pooled bootstrap and the per-fold Nadeau–Bengio statistic disagree on the headline comparison (p 0.026 vs 0.289) and disagree in *sign* on the scaffold split (+0.128 vs −0.005). Both are reported together and the sign flip is flagged in `VERDICT.md`, but a result that changes with the resampling unit has not survived hostile re-analysis. |
| Figure legends and `09_figures.py --check` | 032 | 1 | **4** | yes | Scored down from 5 on review: `--check` fails the run if any legend omits n or prevalence (12 tests, incl. a subprocess exit-1 case), but the cohort line was appended from the label tables, so it certified the table's n, not the figure's own subset. **Fixed 2026-11-22, not caveated:** the two figures whose every point is a subset (`fig_similarity_stratified`, `fig_subgroup_deltas`) now pass their own per-group n and prevalence through `save(cohort=...)`, and the table-level line names its scope ("whole modelling tables, which these panels summarise"). Two tests hold both halves. The row stays at 4 on D2: the remaining panels are model-level summaries of a whole table, which is the right cohort for them, but that correspondence is argued here rather than checked by a script. |
| `VERDICT/RESULTS/LIMITATIONS/MANUSCRIPT_CHANGES` (`34`) | 032 | 1 | **4** | yes | D2 = 4: restates measurements; two spec-027 values are quoted and attributed, not re-derived. |
| D-MPNN label-shuffle null (`24`) | 031 | **3** | **4** | yes | D2 = 4: search not repeated inside shuffles (ADR-024). **D3 = 4 as of loop 3**, and only because the evidence exists. Loop 1 scored 3 (manifest written after the run; one modal configuration pooled across folds). Loop 2 fixed both and the null still rejected, but D3 stayed 3: fixing the manifest does not demonstrate reproducibility, and chemprop sets no deterministic algorithms, so hashes are unavailable to this step. Loop 3 ran the whole null a second time under identical seeds (`24_dmpnn_controls.py --replicate`) and compared it field by field against per-field tolerances: **every reported quantity moved 0.0000** (`out/dmpnn_null_replication.json`, `max_abs_diff` 0.0, manifest 24b). That is agreement within tolerance, which is weaker than matching hashes and is labelled as such wherever it is used. `34_write_reports.py` and `33_figures.py` both read `within_tolerance` from that file, so the reports and the `si_nulls` panel appear only while it holds. Its inputs do not come from `oof_all_models`, so the 2026-11-22 re-run of 30 → 34 does not touch this score. |
| Descriptor controls: calibration + nulls (`15`) | 030 | 1 | **4** | yes | D2 = 4: LightGBM proxy for AutoGluon inside shuffles (ADR-025). |
| PM1/PM2A panel scope (`36`) | 032 | 1 | **4** | yes | D2 = 4: name matching, kept strict; 10 negative tests hold the upper bound. |
| `fig_calibration` | 032 | 1 | **4** | yes | D2 = 4: Platt fitted on ~36 inner-validation compounds. |
| `fig_importance` | 030 | 1 | **4** | yes | D1 = 4: cluster-level attribution argued from correlation structure; LOCO drops below CI width. |
| `fig_subgroup_deltas` | 032 | 1 | **4** | yes | D5 = 4: similarity bins are not a partition — stated in the legend and in `VERDICT.md`, and the intervals are uncorrected across the 14 cells. |
| `si_uncertainty` | 031 | 1 | **4** | yes | D1 = 4: ensemble SD used without comparison; no UQ method established for classification. |
| Primary verdict, `combined` table (`31`) | 032 | 1 | **3** | **not as a performance claim** — only beside the no-molecule prior, labelled confounded, and as the pre-registered rule's published outcome (ADR-023, ADR-027) | Structural confound from the pre-registered estimand and a source with no negatives. Rubric §3: a limitation, not a retry loop. Appears only beside its comparator and as the pre-registered verdict. Limitation 1. |
| Within-class feature-permutation null (`08`, FR-042) | 029 | 1 | **2** | **no — withdrawn** | *Loop-1 record, superseded by the loop-2 row below (ADR-035): FR-042 is now met.* D1 = 2: the control performs because it leaks labels (permutes within class using the full label vector, so held-out rows carry their own class identity), not because of anything it measures. Withdrawn rather than published with a caveat (ADR-030), on the same rule as the rationales. **Spec 029 FR-042 is unmet.** The fix — permute using training-fold labels only — is specified and not run. |
| Within-class feature-permutation null (`08`, FR-042) — **loop 2, re-scored 2026-11-22** | 029 | **2** | **4** | yes | Supersedes the loop-1 row above (ADR-035), which stays as it was scored. Method changed, not wording: the permutation is rebuilt at every inner split and outer fold, on the rows being fitted only (`within_class_null.v2.csv`). **D1 = 4**: it is a modified, fit-point-only version of Ojala & Garriga's test 2, not test 2 itself (the `USER`'s choice, ADR-035). Training rows are permuted while held-out rows stay real, and that mismatch can lower the null on its own. That bias is argued, not measured, and is stated wherever the control appears. It bears on the combined rejection only. **D2 = 4**: the whole nested pipeline, including inner selection, runs inside every shuffle; the test is reduced to repeat 0 and 200 shuffles (p floor 0.0050), and that reduction is recorded. **D3 = 5**: one command, seeds recorded, integer-only permutation keys. A second run reproduced `within_class_null.v2.csv` byte for byte (SHA-256 `1645dc6b594f9b18…`, in manifest 08 v2; ADR-035), and a committed test checks that the draw is the same under different `PYTHONHASHSEED` values. **D4 = 4**: reported both ways with equal prominence, and the Biolog-only non-rejection (p 0.587) is LIMITATIONS item 14; the bound that it concerns the kNN floor only is stated there and in the RESULTS line. **D5 = 4**: the `si_null_controls` legend names the split, folds, seed, n and prevalence. |
| `chemprop_interpret` rationales (`25`) | 031 | 1 of 3 | **3** | **no — held out of the repository** | No null-rationale comparator. One loop has run, so neither "irreducible" (§3.5 needs three) nor a published caveat (§3.3 forbids re-presentation) is available. The artefacts are git-ignored and **no report quotes them** (ADR-029); loop 2 is specified in `sdd/specs/031-putida-chemprop-dmpnn/validation.md` §5b. |

## Deliverables not yet scored (recorded 2026-11-22) — **superseded 2026-11-29: all ten are now scored below**

> The section as written on 2026-11-22 is kept for the trajectory (rubric §3.1: append, never
> overwrite). Its conclusion no longer holds: deferring the scores was itself the defect, and
> independent review named it. Every deliverable it lists carries a row in
> "Scored 2026-11-29" below, and in its spec's `validation.md` §5b.

These deliverables are in this change but have no rubric row. Rubric §4 has the author score
first and a reviewer re-score adversarially. Scoring them falls outside the consistency pass
that found the gap, so they are listed here as **unscored**. Rubric §5 bars a deliverable from
the manuscript until its row reaches 4, so **none of these may enter the manuscript until it
is scored**. An unscored row is not a passing one.

| Deliverable | Spec | Status | May enter the manuscript |
|---|---|---|---|
| AutoGluon descriptor ladder (`13_automl_ladder.py`), incl. the `ag_morfeus3d_neutral` (50 cells) and added `ag_rdkit2d` Biolog-only cells | 030 | unscored; spec 030 §5b is still the placeholder | no, until scored |
| Stereo activity-cliff analysis (`32`, `out/activity_cliff_performance.v2.csv`) | 032 | unscored | no, until scored |
| `fig_model_comparison`, `fig_confound`, `fig_pairwise`, `fig_roc_pr`, `fig_similarity_stratified` | 032 | unscored as figures; the "Figure legends" row above scores the legend check only | no, until scored |
| `si_split_types`, `si_nulls`, `si_null_controls` | 029/032 | unscored as figures | no, until scored |

## Scored 2026-11-29 (round 3) — the ten deliverables the 2026-11-22 section deferred

**Author scores first, then the adversarial re-score (rubric §4), which is now in and recorded
below this table. Where the two differ the lower stands, so the scores that govern are the
re-score's, not the author's.** The re-score disagreed on six of ten, and it was right on every
claim I could check in the code: the defects it names are verified below. The author column is
kept so the gap between what the author believed and what an adversarial reading found stays
visible — that gap is the point of §4. Two §2 figure requirements failed on first inspection
and were **fixed, not scored around** — three figures encoded their series by colour alone, which
is recorded in the rows and in ADR-039.

| Deliverable | Spec | Loop | D1 | D2 | D3 | D4 | D5 | Score | The defect behind the lowest dimension |
|---|---|---|---|---|---|---|---|---|---|
| AutoGluon descriptor ladder (`13`) | 030 | 1 | 4 | 4 | 4 | 4 | 4 | **4** | D2: two recorded reductions, not one — no label-permutation null of its own (LightGBM stands in, ADR-025) and primary split only. A stricter reading gives 3; recorded, not resolved in the ladder's favour. |
| Stereo activity-cliff analysis (`32`) | 032 | 1 | 4 | 4 | 5 | 4 | 4 | **4** | D2: 14 pairs, and intervals uncorrected across 18 pre-registered rows. One pair moves an accuracy by 0.07. |
| `fig_model_comparison` | 032 | 1 | 4 | 4 | 5 | 4 | 4 | **4** | D1: the unmatched inner loops (ADR-024) confound any gap in the panel; stated, not corrected. |
| `fig_confound` | 032 | 1 | 4 | 4 | 5 | 4 | 4 | **4** | D1: the drop between the two markers is an upper bound — different cohorts — so the cohort share is argued, not separated. |
| `fig_pairwise` | 032 | 1 | 4 | 4 | 5 | 4 | 4 | **4** | D4: two cells' pooled intervals exclude 0 while their per-fold means have the opposite sign; flagged, not dropped. |
| `fig_roc_pr` | 032 | 1 | 4 | 4 | 5 | 4 | 4 | **4** | D2: curves pooled across folds (Forman & Scholz). **§2 failure found and fixed:** three of four curves were hue-only; each now has its own dash pattern. |
| `fig_similarity_stratified` | 032 | 1 | 4 | 4 | 5 | 4 | 4 | **4** | D1: the bins are not a fixed partition — membership moves across repeats. **§2 failure found and fixed:** one marker shape in five colours; now one marker and dash per series. |
| `si_split_types` | 032 | 1 | 4 | 4 | 5 | 4 | 4 | **4** | D1: the scaffold split is ring vs no-ring on this chemotype. **§2 failure found and fixed:** as above. |
| `si_nulls` | 032 | 1 | 4 | 4 | 4 | 4 | 4 | **4** | D2: three recorded reductions — search not repeated inside shuffles, shuffle counts differ by family, LightGBM stands in for AutoGluon; the D-MPNN p sits on its 1/51 floor on combined. |
| `si_null_controls` | 029 | 1 | 4 | 4 | 5 | 4 | 4 | **4** | D1: a modified, fit-point-only Ojala & Garriga test 2; the train/test mismatch can lower the null — argued, stated wherever it appears. |

### The adversarial re-score (rubric §4), 2026-11-29 — **the scores that stand**

Independent reviewer agent, instructed to find the reason not to believe each deliverable, scoring
against the §1 level descriptions and the §2 figure gate. **Six of ten fall below 4.**

| Deliverable | author | **re-score** | lowest dimension and the verified defect |
|---|---|---|---|
| AutoGluon descriptor ladder (`13`) | 4 | **3** | **D3 = 3.** `fit_ag` (`13_automl_ladder.fit_ag`) takes a `seed` argument and **never uses it**, while every cell JSON records `inner_seed` as though it governed the fit — *verified by reading the function body*. `manifest_13_automl_ladder.v2.json` hashes only `splits_manifest.json`, not the feature tables, so a stale feature table is invisible; and no replication run exists for the 200 AutoGluon cells. |
| Stereo activity-cliff analysis (`32`) | 4 | **3** | **D2 = 3.** `32_stratified_analysis.py:226` re-creates `np.random.default_rng(BOOT_SEED)` **inside the per-model loop** — *verified* — so all 30 rows bootstrap the identical resample of the same 14 pairs. "4 of 4 Morfeus-3D rows clear 0.5" is therefore four perfectly correlated restatements of one resample, not four findings, and 4 of the 7 above-chance rows have lower bounds within 0.045 of 0.5. |
| `fig_model_comparison` | 4 | 4 | **D4 = 4.** Five plotted rows are AutoGluon arms the reports mark "unscored — not for the manuscript", and the figure carries no such mark. |
| `fig_confound` | 4 | 4 | **D1 = 4.** The drop is between two cohorts (226→172, prevalence 0.496→0.302); the cohort share is argued, not measured by a prevalence-matched control. |
| `fig_pairwise` | 4 | 4 | **D2 = 4.** Only the pooled BCa interval is drawn; the Nadeau–Bengio companion, which disagrees on the headline comparison (p 0.026 vs 0.289), stays in the CSV — the figure shows the more favourable of two discordant statistics. |
| `fig_roc_pr` | 4 | **3** | **D5 = 3, §2 bullet 4 fails.** Not one interval appears anywhere in the figure; the CIs are deferred to the metrics table, while every other estimate figure in this set draws its own. |
| `fig_similarity_stratified` | 4 | **3** | **D2 = 3.** 40 plotted cells (5 series × 4 bins × 2 variants) with uncorrected intervals, the extreme bins resting on 10 and 6 compounds; nothing states the 40-cell multiplicity, though the sibling `fig_subgroup_deltas` legend states exactly that for its own cells. |
| `si_split_types` | 4 | 4 | **D1 = 4.** The comparator plotted on the non-random splits is the **pooled** prior, which LIMITATIONS 9 shows is biased low by up to 0.18 AUROC; the unbiased per-fold companion is in the same CSV but not in the figure. |
| `si_nulls` | 4 | **2** | **D5 = 2, §2 fails.** **No x- or y-axis label on any of the eight panels** — *verified: the function sets none* — so a reader cannot tell that x is AUROC and y is shuffle count, and the column titles drawn with `ax.text(0, 1.22, …)` overprint each other. Rubric D5 level 2 is "a figure's axes or units are ambiguous"; this is that, literally. D2 = 3 besides: four reductions compound in one panel set. |
| `si_null_controls` | 4 | **3** | **D5 = 3, §2 bullet 5 fails.** The two histograms are distinguished by colour alone (`#9ec5f4` vs `#c9b3e6`, no hatch) — *verified in `09_figures.py`* — and on the Biolog-only panel they overlap exactly where the result lives, so they merge in greyscale. |

**Consequence (rubric §5), corrected.** My earlier draft of this section claimed all ten reached 4
and that the `UNSCORED_MODELS` withholding was therefore lifted. That was written against the
author scores while the re-score was still running, and it was wrong twice over: the re-score put
six below 4, and the code it described was never changed. **The withholding stays in place and
widens.** Six deliverables — the AutoGluon ladder, the activity-cliff analysis, `fig_roc_pr`,
`fig_similarity_stratified`, `si_nulls` and `si_null_controls` — are **barred from the manuscript**
until they are re-run under a changed method and re-scored (§3.3: re-wording or re-scoring the same
artefact is prohibited). Four reach 4 and are clear: `fig_model_comparison`, `fig_confound`,
`fig_pairwise`, `si_split_types`.

### Loop 2, 2026-11-29 (ADR-040) — author scores only

Four of the six fall on defects in the deliverable itself rather than in its description, so they
were fixed and re-run. **These are author scores. Every one of these four stays barred** until an
adversarial re-score of loop 2 is recorded — §4 requires it, and scoring one's own fix is the
mistake the first pass of this section made. Their figure legends say so, in the figures
themselves.

| Deliverable | loop | what changed in the method | author D-min | status |
|---|---|---|---|---|
| `si_nulls` | 2 | Axis labels on all eight panels (there were none); column titles moved to a reserved wrapped band so they stop overprinting; every p sitting on its design floor marked `(= floor)`. D5 rises from 2; **D2 stays 3** — four compounded reductions are a property of the null design, not of the drawing, and no redraw touches them. | **3** | barred (D2) |
| `si_null_controls` | 2 | The within-class null is hatched, so the two nulls separate in greyscale where they overlap at 0.64–0.72; the legend names the cue. | **4** | barred pending re-score |
| `fig_roc_pr` | 2 | Every panel prints each curve's AUROC or AUPRC with its 95% bootstrap interval. Drawing them exposed that the no-molecule prior's AUPRC (0.876 [0.838, 0.913]) is the highest of the four on the combined panels; the legend now says so. | **4** | barred pending re-score |
| Stereo activity-cliff analysis | 2 | One rng per row, keyed by `crc32` of the whole `model\|variant\|split` string — the first fix truncated the key to 24 characters, which collides for model names of 23 characters or more and silently restored the shared resample for exactly those rows. Step 32 re-run; the table now records `pair_accuracy_shared_pairs_note`: the rows share the same 14 pairs, which no seeding changes, so counting how many clear 0.5 counts restatements and not findings. | **4** | barred pending re-score |

`fig_similarity_stratified` is **not** in this table: its D2 = 3 is 40 uncorrected cells, and the
remedy is correction across the cells or dropping the under-populated bins — both change what the
figure claims, so neither is a loop-2 redraw. It stays at 3.

The AutoGluon ladder needs compute, not drawing: a seeded re-run of all 200 cells (~10 h, owner
`USER`, ADR-040). Its `fit_ag` no longer takes a seed it ignores, the manifest now hashes every
feature table it reads, and `runs/automl/README_SEEDS.md` records that the `inner_seed` in the
600 committed cell JSONs did not govern the AutoGluon fit. **Its numbers are now withheld from
`RESULTS.md` and `VERDICT.md` rather than marked** — marking them left sub-4 values standing in
manuscript-bound tables, which is the re-presentation §3.3 forbids. They remain in
`out/metrics_all_models.v2.csv`.

## What the three sub-4 rows mean in practice

> **Update, 2026-11-22 (ADR-035).** The within-class null left this list in the same way the
> D-MPNN null did: by running a changed method. Its fold-correct loop 2 scores 4 (row above).
> Two rows now sit below 4: the combined-table verdict and the `chemprop_interpret`
> rationales. The paragraph and bullets below are the loop-1 record and are kept unchanged. The
> loop-2 reading is that the control rejects on combined (p 0.0100) and **does not reject on
> Biolog-only (p 0.587)**. That is a finding about the kNN similarity floor, and it is
> reported as LIMITATIONS item 14. It is not a defect in the control.

*(Loop-1 record: two rows sit below 4 since ADR-035, see the update note above.)* Three rows sat below 4, and they failed in three different ways. One is a **structural
limitation** — the result is what it is, and no amount of re-running changes it. One is
**defective**: it measures a leak. One is **unsupported**: it may well be sound, but the
comparator that would demonstrate it does not exist. **None supplies a performance claim.** Two
are kept out of the manuscript entirely. The third — the combined-table verdict — is not kept
out, and saying so would be false: it is the headline of `VERDICT.md`. It appears there in one
restricted role only, as the pre-registered rule's published outcome stated beside the
no-molecule comparator that makes the table confounded, never as a measurement of model
performance; every performance number in the manuscript comes from the Biolog-only rows. That
restriction is the column entry on its row, and it is why a 3 can appear in a manuscript-bound
document at all. None was re-scored upward on a softer reading — rubric §3.3 prohibits that, and every
failure below stands as recorded. A fourth row, the D-MPNN label-shuffle null, sat here through
loops 1 and 2 and left it at loop 3 the only way the rubric allows: by producing the missing
evidence, not by rewording the gap.

- **Combined-table primary verdict (3).** Not a performance claim anywhere in the manuscript. It
  is reported together with the no-molecule prior as the evidence that the table is confounded,
  and as the published outcome of the pre-registered rule (`weakened`). The Biolog-only row
  supplies every performance number. The confound is structural — it comes with the
  pre-registered estimand and a source that cannot supply negatives — so under rubric §3 it is a
  limitation, not a retry.
- **Within-class feature-permutation null (2).** *Loop-1 record, superseded by loop 2 (ADR-035), which scores 4 and meets FR-042.* *Defective.* It permutes using the full label
  vector, so held-out rows carry their own class's identity into the test fold, which put its
  null above the real model's score — a leak rather than a result. Withdrawn from the repository (ADR-030); the withdrawn bytes'
  SHA-256 is recorded in `out/withdrawn_artefacts.json` so the decision can be audited. **Spec
  029 FR-042 is unmet** — running an invalid control does not discharge a must. The fix is
  specified: permute within class using training-fold labels only.
- **`chemprop_interpret` rationales (3).** *Unsupported.* No null-rationale comparator exists, so
  a rationale cannot be told apart from what the method returns for any model. Held out of the
  repository (ADR-029) rather than published with a caveat: with one of the three loops §3.5
  requires having run, a caveat is the re-presentation §3.3 forbids. The artefacts are
  git-ignored, no report quotes them, and `LIMITATIONS.md` has no item for them. They re-enter
  the scored set only when loop 2 — the null-rationale comparator specified in spec 031's
  `validation.md` §5b — has been run.

Two rows were re-scored **downward** on review: figure legends 5 → 4, and the Biolog-only
comparison 5 → 4 for the pooled-vs-per-fold discordance described in its row. **One row moved
up, after three loops and two full re-runs of the job:** the D-MPNN null, 3 → 4 at loop 3. Loop 2
fixed the two faults loop 1 named and was still scored 3, because the reproducibility evidence is
a separate requirement that fixing a manifest does not supply; loop 3 produced it.

**Reproducibility re-check, 2026-11-22.** `oof_all_models` was briefly compressed by hand, which
left every downstream artefact resting on an input no producer manifest accounted for. It was
regenerated properly by `30_unify_metrics.py`, and `31 → 32 → 09/33 → 34` were re-run on it; every
downstream manifest input hash now equals manifest 30's recorded output hash. The D3 scores above
were confirmed after that re-run, not carried over from before it.
