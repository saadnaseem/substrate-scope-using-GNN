# Validation — 029-putida-tanimoto-chemspace

> Status: draft · Last updated: 2026-10-11
> **Nothing in this spec has been run.** Every verdict below is ⬜. Verdicts are filled in only
> from pasted real output, never from expectation (`references/implement.md` rule 4).

Verdict symbols: ⬜ not run · ✅ pass · ❌ fail · ⚠ partial or accepted exception.

## 1. Definition of done

- [ ] `labels_putida.csv` exists, carries the full column contract, and is regenerable.
- [ ] Evidence source recovered for 261/261 rows, with the block boundary **confirmed against the
      workbook layout** rather than assumed.
- [ ] Attrition from 261 raw rows to the final modelling count is published with a reason per step.
- [ ] 0 contradictory-label structures in either emitted variant.
- [ ] The stereo-blind Bayes-optimal ceiling is computed and published.
- [ ] Four split types × two variants are seeded, hashed and committed.
- [ ] A per-fold leakage report exists at the ≥0.999 and ≥0.7 thresholds.
- [ ] The eight-fingerprint panel is reported in full, both chirality settings.
- [ ] The kNN baseline, the trivial baselines and the evidence-source prior are reported with CIs.
- [ ] Applicability domain reported on two axes.
- [ ] PCA primary; UMAP sweep with trustworthiness, label preservation and a permutation test.
- [ ] The scrambled-SMILES control scores at chance.
- [ ] Every figure regenerates from committed artefacts via the manifest.
- [ ] Every research-brief citation verified; unverifiable ones removed.

## 2. Traceability matrix

| ID | Requirement (short) | Task group | Check | Type | Verdict | Evidence |
|---|---|---|---|---|---|---|
| FR-001 | `activity_putida.csv` is sole label authority | TG-01 | CK-01 | automated | ⬜ | |
| FR-002 | evidence source recovered, 100% or abort | TG-01 | CK-02 | automated | ⬜ | |
| FR-003 | compound names recovered, source recorded | TG-01 | CK-03 | automated | ⬜ | |
| FR-004 | canonical SMILES + InChIKey; parse failure aborts | TG-01 | CK-04 | automated | ⬜ | |
| FR-005 | `structure_key_flat` emitted | TG-01 | CK-04 | automated | ⬜ | |
| FR-006 | contradictory groups dropped, never voted | TG-01 | CK-05 | automated | ⬜ | |
| FR-007 | agreeing duplicates collapsed, count recorded | TG-01 | CK-05 | automated | ⬜ | |
| FR-008 | attrition flow published | TG-01 | CK-06 | automated | ⬜ | |
| FR-009 | `biolog_only` variant from one code path | TG-01 | CK-07 | automated | ⬜ | |
| FR-010 | full column contract | TG-01 | CK-01 | automated | ⬜ | |
| FR-011 | 7 inter-file label conflicts reported | TG-01 | CK-08 | automated | ⬜ | |
| FR-012 | deterministic; manifest hashes | TG-01 | CK-09 | automated | ⬜ | |
| FR-013 | stereo-conflicting groups published | TG-02 | CK-10 | automated | ⬜ | |
| FR-014 | stereo-blind Bayes-optimal ceiling | TG-02 | CK-11 | automated | ⬜ | |
| FR-015 | activity-cliff subset designated | TG-02 | CK-12 | automated | ⬜ | |
| FR-016 | median on-bit count; low-resolution statement | TG-04 | CK-13 | automated | ⬜ | |
| FR-017 | four split types, 5×5, seeded | TG-03 | CK-14 | automated | ⬜ | |
| FR-017a | `random` is primary; scaffold carries caveat | TG-03 | CK-14 | automated | ⬜ | |
| FR-017b | `tanimoto_cluster` stress-test split | TG-03 | CK-14 | automated | ⬜ | |
| FR-018 | stereo groups never straddle a fold | TG-03 | CK-15 | automated | ⬜ | |
| FR-019 | acyclic fraction + ring/no-ring caveat in artefact | TG-03 | CK-16 | automated | ⬜ | |
| FR-020 | per-fold leakage at ≥0.999 and ≥0.7 | TG-03 | CK-17 | automated | ⬜ | |
| FR-021 | split manifest hashed, sole source for 030–032 | TG-03 | CK-18 | automated | ⬜ | |
| FR-022 | splits for both variants | TG-03 | CK-14 | automated | ⬜ | |
| FR-023 | eight-fingerprint panel, all reported | TG-04 | CK-19 | automated | ⬜ | |
| FR-024 | counts @2048 + unfolded sparse control | TG-04 | CK-20 | automated | ⬜ | |
| FR-025 | both chirality settings | TG-04 | CK-19 | automated | ⬜ | |
| FR-026 | Tanimoto / MinMax coefficient | TG-04 | CK-19 | automated | ⬜ | |
| FR-027 | k tuned on inner folds only | TG-05 | CK-21 | automated | ⬜ | |
| FR-028 | continuous similarity-weighted score | TG-05 | CK-21 | automated | ⬜ | |
| FR-029 | majority-class, 1-NN, evidence-source prior | TG-05 | CK-22 | automated | ⬜ | |
| FR-030 | out-of-fold predictions emitted | TG-05 | CK-23 | automated | ⬜ | |
| FR-031 | max-Tanimoto AD + binned performance | TG-06 | CK-24 | automated | ⬜ | |
| FR-032 | second AD axis | TG-06 | CK-24 | automated | ⬜ | |
| FR-033 | fingerprint named in every AD claim | TG-06 | CK-25 | inspection | ⬜ | |
| FR-034 | PCA primary with variance explained | TG-07 | CK-26 | automated | ⬜ | |
| FR-035 | UMAP metric, seed, sweep | TG-07 | CK-27 | automated | ⬜ | |
| FR-036 | trustworthiness, label preservation, permutation | TG-07 | CK-28 | automated | ⬜ | |
| FR-037 | legend caveat with citation | TG-09 | CK-29 | inspection | ⬜ | |
| FR-038 | PCA promoted if within 0.02 of UMAP | TG-07 | CK-28 | automated | ⬜ | |
| FR-039 | chemical-class annotation and class-wise prevalence | TG-05 | CK-30 | automated | ⬜ | |
| FR-035a | no jaccard on counts; precomputed MinMax Tanimoto | TG-07 | CK-27a | automated | ⬜ | |
| FR-035b | MDS-array initialisation | TG-07 | CK-27b | automated | ⬜ | |
| FR-035c | t-SNE parameter arithmetic stated | TG-07 | CK-27c | inspection | ⬜ | |
| FR-036a | continuity implemented; k < n/2 | TG-07 | CK-28a | automated | ⬜ | |
| FR-036b | KNC dropped, with the reason recorded | TG-07 | CK-28b | inspection | ⬜ | |
| FR-036c | separation tested in full space, not the embedding | TG-07 | CK-28c | automated | ⬜ | |
| FR-036d | PERMANOVA + PERMDISP, balance stated | TG-07 | CK-28d | automated | ⬜ | |
| FR-036e | full-space kNN and silhouette vs permutation null | TG-08 | CK-28e | automated | ⬜ | |
| FR-036e1 | no z-score/p-value against a random-overlap null | TG-07 | CK-28e1 | automated | ⬜ | |
| FR-036f | LCMC is chance-corrected | TG-07 | CK-28i | automated | ⬜ | |
| FR-036g | K' chosen by dominance over a range | TG-07 | CK-28j | automated | ⬜ | |
| FR-036h | pointwise LCMC colours the main figure | TG-07 | CK-28k | automated | ⬜ | |
| FR-037a | selective-inference critique addressed | TG-09 | CK-29a | inspection | ⬜ | |
| FR-038a | no PCs as features without comparison; fitted in-fold | TG-07 | CK-28f | automated | ⬜ | |
| FR-038b | glass-box-umap SI-only, version recorded | TG-07 | CK-28g | inspection | ⬜ | |
| FR-038c | scRNA-DR2020 not vendored; metrics reimplemented | TG-07 | CK-28h | automated | ⬜ | |
| FR-039a | ring-containing vs acyclic subgroup key | TG-05 | CK-30a | automated | ⬜ | |
| FR-040 | full metric set with bootstrap CIs | TG-05 | CK-31 | automated | ⬜ | |
| FR-041 | label-permutation null, pipeline inside shuffle | TG-08 | CK-32 | automated | ⬜ | |
| FR-042 | within-class feature permutation | TG-08 | CK-33 | automated | ✅ | **Met (ADR-035), 2026-11-22.** Loop 1's implementation leaked labels and was withdrawn (ADR-030). Loop 2 ran ADR-030's fix: the permutation is rebuilt at every inner split and outer fold and touches only the rows being fitted on, using only their labels (`08_null_controls.py`, 200 shuffles, fold_r0, seed 20261011; `out/within_class_null.v2.csv`). Reading, both ways: combined observed 0.8263 vs null mean 0.7701, p 0.0100 (rejects); **Biolog-only observed 0.6924 vs null mean 0.6961, p 0.587 (does not reject)**. The requirement is that the control be run soundly; what it shows is reported in RESULTS and LIMITATIONS item 14. **Construction caveat (`USER` decision, ADR-035):** this is a modified, fit-point-only version of Ojala & Garriga's test 2. Held-out rows keep their real features, and the train/test mismatch can lower the null, which biases the test towards rejecting. So the combined rejection carries that caveat; the Biolog-only non-rejection is not weakened by it. Tests: `tests/test_008_within_class_null.py`, `tests/test_knn_rebuilt.py`. |
| FR-043 | scrambled control at chance, else abort | TG-08 | CK-34 | automated | ⬜ | |
| FR-044 | every metric names split, seed, folds | TG-05 | CK-35 | automated | ⬜ | |
| FR-045 | citations verified | TG-09 | CK-36 | automated | ⬜ | |
| NFR-001 | evidence-source coverage 100% | TG-01 | CK-02 | automated | ⬜ | |
| NFR-002 | 0 contradictory structures per variant | TG-01 | CK-05 | automated | ⬜ | |
| NFR-003 | build determinism | TG-01 | CK-09 | automated | ⬜ | |
| NFR-004 | fold agreement across 029–032 | TG-03 | CK-18 | automated | ⬜ | |
| NFR-005 | ≥2,000 bootstrap resamples | TG-05 | CK-31 | automated | ⬜ | |
| NFR-006 | ≥1,000 permutation shuffles | TG-08 | CK-32 | automated | ⬜ | |
| NFR-007 | ≤30 min runtime | TG-09 | CK-37 | automated | ⬜ | |
| NFR-008 | citations verified before manuscript use | TG-09 | CK-36 | automated | ⬜ | |

Every FR and NFR appears in at least one check. No check exists without a requirement.

## 3. Checks

| ID | Command / procedure | Pass condition |
|---|---|---|
| CK-01 | `python analysis/putida/scripts/01_build_label_table.py --check-schema` | every contracted column present; no label column sourced from `compound.csv` |
| CK-02 | same script, provenance stage | `evidence_source` non-null for 261/261; **the block boundary is confirmed against the workbook layout and the confirmation is printed**; abort otherwise |
| CK-03 | same script, name stage | `name_source ∈ {workbook, compound_csv, none}` for every row; counts printed |
| CK-04 | same script, canonicalisation stage | 0 unparsable SMILES; `inchikey` and `structure_key_flat` non-null |
| CK-05 | `python analysis/putida/scripts/02_audit_labels.py --variant all` | 0 contradictory structures in each emitted variant; dropped groups listed with names |
| CK-06 | inspect `out/attrition_putida.csv` | row counts sum from 261 to final with a named reason per step; no unexplained delta |
| CK-07 | inspect `out/dataset_biolog_only.csv` | contains only `evidence_source == biolog`; n and prevalence printed |
| CK-08 | inspect `out/audit_label_conflicts.csv` | the 7 inter-file conflicts listed by compound name |
| CK-09 | run `01_build_label_table.py` twice; compare manifest hashes | identical |
| CK-10 | inspect `out/audit_stereo_groups.csv` | every stereo group with disagreeing labels listed with names |
| CK-11 | inspect `out/stereo_blind_ceiling.json` | ceiling recomputable by hand from the published counts |
| CK-12 | inspect `out/activity_cliffs.csv` | non-empty; each row a stereo-only pair with opposite labels |
| CK-13 | inspect `out/fingerprint_stats.csv` | median on-bit count per fingerprint; the low-resolution statement fires automatically below 15 |
| CK-14 | `python analysis/putida/scripts/03_splits.py` | 4 split types × 2 variants × 5 repeats × 5 folds emitted; seed recorded per file |
| CK-15 | assertion inside `03_splits.py` | no `structure_key_flat` group spans two folds, in any split |
| CK-16 | inspect the scaffold split artefact | acyclic fraction printed; ring/no-ring caveat present as a field, not only in prose |
| CK-17 | inspect `out/leakage_report.csv` | per fold: fraction ≥0.999, fraction ≥0.7, median max-Tanimoto |
| CK-18 | hash check in `_common.py`, invoked by 030 and 031 at fit time | manifest hash matches; mismatch aborts |
| CK-19 | inspect `out/metrics_baselines.csv` | 8 fingerprints × 2 chirality settings present; none omitted |
| CK-20 | folded-vs-unfolded comparison in `04_fingerprints.py` | Tanimoto agreement within the published tolerance, or the disagreement reported |
| CK-21 | code inspection + `oof_baselines.csv` | k selected per inner fold; selected k recorded per outer fold; score continuous |
| CK-22 | inspect `out/metrics_baselines.csv` | majority-class, 1-NN label-copy and evidence-source prior rows present |
| CK-23 | inspect `out/oof_baselines.csv` | one prediction per compound per repeat per split type |
| CK-24 | inspect `out/ad_report.csv` | max-Tanimoto, 3-NN mean similarity and PCA leverage all present; binned performance table non-empty |
| CK-25 | inspection of every AD artefact and legend | fingerprint named in each |
| CK-26 | inspect `out/embedding_quality.csv` | PCA variance explained reported for PC1 and PC2 |
| CK-27 | inspect `out/umap_sweep/` | 15 parameter cells; `random_state` recorded; main-text cell identified |
| CK-28 | inspect `out/embedding_quality.csv` | trustworthiness and continuity at k ∈ {5,10,20,50} for PCA and UMAP; kNN label preservation; permutation p-value; FR-038 rule applied mechanically |
| CK-29 | inspection of every embedding legend | required caveat present with a verified citation |
| CK-30 | inspect class annotation output | class-wise prevalence and class-wise baseline performance present |
| CK-31 | inspect `out/metrics_baselines.csv` | AUROC, AUPRC+prevalence, MCC, F1, precision, recall, balanced accuracy, each with a CI and B recorded |
| CK-32 | `python analysis/putida/scripts/08_null_controls.py` | ≥1,000 shuffles; whole pipeline inside each; null distribution emitted |
| CK-33 | same script | within-class feature-permutation null emitted |
| CK-34 | same script | scrambled-SMILES control AUROC CI contains 0.5; **harness exits non-zero if it does not** |
| CK-35 | schema check on every metrics CSV | split type, seed and fold count non-null in every row |
| CK-36 | `python analysis/putida/scripts/09_figures.py --verify-citations` | every citation resolves to a primary record; unverifiable ones removed and listed |
| CK-27a | code inspection of `07_chemical_space.py` | no `metric="jaccard"` on count input; a MinMax-Tanimoto matrix is computed and passed as `metric="precomputed"` |
| CK-27b | code inspection | `init=` receives an MDS coordinate **array**, not the string `"pca"` |
| CK-27c | inspect the t-SNE artefact or its absence | if t-SNE is shown, the perplexity/learning-rate arithmetic at n=233 is stated |
| CK-28a | inspect `out/embedding_quality.csv` | continuity present alongside trustworthiness; every k < 116; the continuity implementation's source recorded |
| CK-28b | inspect `out/embedding_quality.csv` notes | KNC recorded as considered and dropped, with the two-class reason |
| CK-28c | code inspection of the separation test | the distance matrix passed to the test is the full-space Tanimoto matrix, never embedding coordinates |
| CK-28d | inspect `out/separation_test.json` | PERMANOVA pseudo-F, R², p, permutation count and seed; PERMDISP beside it; group sizes and the balance statement present |
| CK-28e | inspect `out/separation_test.json` | full-space kNN accuracy and silhouette each with a ≥1,000-shuffle null |
| CK-28e1 | `git grep -n "zscore\|z_score" -- analysis/putida`; inspect `out/embedding_quality.csv` | no embedding-quality metric is reported as a z-score or p-value against a random-overlap null |
| CK-28i | inspect `out/embedding_quality.csv` | LCMC present in chance-corrected form; the `K'/(N−1)` baseline recorded |
| CK-28j | inspect `out/lcmc_trace.csv` and the figure | the LCMC trace over K' is plotted per embedding; the selected method dominates over a stated range of K', not at a single K' |
| CK-28k | inspect the main-text chemical-space figure and `out/lcmc_pointwise.csv` | pointwise LCMC emitted per compound and used to colour the figure |
| CK-28f | code inspection | no PCA components enter a model without a raw-feature comparison; any DR in a modelling path is fitted inside the training fold |
| CK-28g | inspect the figure manifest | any glass-box-umap panel is SI-only, with version and MIT licence recorded |
| CK-28h | `ls vendor/`; `git grep -n "scRNA-DR2020"` | the repository is not vendored; metric implementations cite the paper |
| CK-29a | inspect the manuscript-bound text | the selective-inference sentence is present |
| CK-30a | inspect the class annotation output | `ring_containing` grouping emitted with n and prevalence per group |
| CK-37 | `time bash analysis/putida/run_all.sh` | ≤ 30 min wall clock on CPU |
| CK-38 | **negative test** — call the write helper in `_common.py` with a path outside `analysis/putida/` (e.g. `Data/Data with SMILES/activity_putida.csv`) | raises before any bytes are written; the original file's mtime and hash are unchanged (ADR-021) |
| CK-39 | `git status --short` after a full run | no modification to any path outside `analysis/putida/` |

## 4. Manual verification script

1. Open `out/attrition_putida.csv`. Confirm the row counts tell a story you can follow from 261
   to the final number, with no step labelled only "filtered".
2. Open `out/audit_stereo_groups.csv`. For three conflicting groups, confirm by eye that the two
   compounds really are stereoisomers and that the labels really do differ. **This is the check
   that distinguishes a biological finding from a SMILES-resolution error, and it cannot be
   automated** (requirements §11).
3. Open the scaffold split artefact. Confirm the ring/no-ring caveat is present as a field.
4. Open `out/metrics_baselines.csv`. Confirm the evidence-source prior row is present and that no
   structural model's point estimate sits inside its CI — or that the `confounded` flag is set.
5. Open the main-text chemical-space figure. Confirm the legend states that inter-cluster
   distances and densities are not quantitatively meaningful.

## 5. Non-functional checks

| NFR | How verified | Verdict |
|---|---|---|
| NFR-001 | CK-02 abort condition | ⬜ |
| NFR-002 | CK-05 per variant | ⬜ |
| NFR-003 | CK-09 double run | ⬜ |
| NFR-004 | CK-18 invoked from 030 and 031 | ⬜ |
| NFR-005 | CK-31 records B | ⬜ |
| NFR-006 | CK-32 records shuffle count | ⬜ |
| NFR-007 | CK-37 | ⬜ |
| NFR-008 | CK-36 | ⬜ |
| CON-009 | CK-38, CK-39 — write isolation | ⬜ |

## 5b. Rubric scores (ADR-019 · `sdd/standards/rubric.md`)

Every deliverable in this spec is scored 1–5 on validity, rigour, reproducibility, honesty and
communication. **The score is the minimum across dimensions.** Below 4 on any dimension triggers
the improvement loop: diagnose, change the method, re-run, re-score. Scores are appended, never
overwritten, so the trajectory stays visible. After three failed loops the shortfall is declared
irreducible and published as a named limitation.

| Deliverable | Loop | Validity | Rigour | Reproducibility | Honesty | Communication | Score (min) | Verdict |
|---|---|---|---|---|---|---|---|---|
| _(one row per experiment, analysis and figure; filled at execution)_ | 1 | ⬜ | ⬜ | ⬜ | ⬜ | ⬜ | ⬜ | ⬜ |
| Within-class feature-permutation null (`08`, FR-042) | 1 | **2** | 4 | 4 | 4 | 4 | **2** | **Fails D1 — withdrawn, not caveated (ADR-030).** The control permuted using the full label vector, so held-out rows carried their own class identity and the null reached ~1.0. Full reasoning in `analysis/putida/RUBRIC_SCORES.md`. |
| Within-class feature-permutation null (`08`, FR-042) — **loop 2, 2026-11-22** | 2 | 4 | 4 | 5 | 4 | 4 | **4** | **Pass (ADR-035).** Method changed, not wording: the permutation is rebuilt at every inner split and outer fold, on the rows being fitted only. D1 = 4 because it is a modified, fit-point-only version of Ojala & Garriga's test 2 and the train/test mismatch can lower the null — argued, not measured. Rejects on combined (p 0.010), does not reject on Biolog-only (p 0.587); both reported. |
| `si_null_controls` — **author score, 2026-11-29** | 1 | 4 | 4 | 5 | 4 | 4 | **4** | **D1 = 4**: the purple histogram is the modified, fit-point-only Ojala & Garriga test 2 above, so the same argued bias applies to the figure and is stated in its legend. **D2 = 4**: 200 shuffles on repeat-0 folds only, so p is discrete with a floor of 1/201 — recorded in the legend. **D4 = 4**: the panel shows the Biolog-only non-rejection at the same size as the combined rejection, and the figure does not hint which is the wanted answer. **D5 = 4**: split, folds, seed, n and prevalence are in the legend, and the series are distinguished by line style (solid observed, dashed control) and fill, not by colour alone. |
| `si_null_controls` — **adversarial re-score, 2026-11-29 · the score that stands** | 1 | 4 | 4 | 5 | 4 | **3** | **3** | **Fails D5 and §2 bullet 5.** The two histograms were separated by colour alone (`#9ec5f4` against `#c9b3e6`, no hatch) — verified in `09_figures.py` — and on the Biolog-only panel they overlap at 0.64–0.72, exactly where the p 0.587 non-rejection lives, so they merge in greyscale. **Loop 2 ran (2026-11-29):** the within-class null is hatched and the legend names the cue. **Barred until loop 2 is re-scored adversarially** (rubric §4: scoring one's own fix is what the re-score exists to prevent). |

## 6. Review checklist

- [ ] No number in any artefact lacks a split, a seed and a fold count.
- [ ] No metric is reported without a confidence interval.
- [ ] The evidence-source prior appears in the same table as the structural models.
- [ ] The `biolog_only` variant is reported beside `combined` everywhere.
- [ ] No contradictory label was voted or averaged.
- [ ] No figure was produced by a notebook or edited by hand.
- [ ] The best fingerprint was not selected after seeing spec 031's results (`plan.md` §7).
- [ ] Every citation resolves.
- [ ] No file outside `analysis/putida/` was created, modified or deleted (ADR-021).

## 7. Merge criteria

- All CK-01 … CK-37 pass, with real pasted output in §3.
- The traceability matrix has no ⬜ and no ❌.
- The manual verification script has been walked, including step 2, which requires a human.
- Every deliverable scores ≥ 4 on all five rubric dimensions, or carries a published irreducible-limitation note after three loops (ADR-019).
- `out/splits_manifest.json` is hashed and committed, and specs 030 and 031 read it.

## 8. Sign-off

| Role | Name | Date | Verdict |
|---|---|---|---|
| Author | — | — | — |
| Reviewer | — | — | — |

## 5c. Loop schedule for FR-042 (within-class feature-permutation null)

Loop 1 scored **2**: the implementation permutes using the full label vector, so held-out rows
carry their own class's identity and the null reaches ~1.0. It is withdrawn (ADR-030) and FR-042
is **unmet**. The remaining loops are scheduled rather than left open-ended:

| Loop | Changed method | Cost | Owner | Trigger |
|---|---|---|---|---|
| 2 | Permute within class using **training-fold labels only**, leaving held-out rows untouched, so the control cannot write label information into the test fold. Lands with a negative test asserting held-out rows are unpermuted | ~90 min, `substrate-gnn` environment | `USER` | Before FR-042 can be marked met |
| 3 | Only if loop 2 still returns a degenerate null: report the control as uninformative *for this representation* with that evidence, which is a different claim from the leak | as loop 2 | `USER` | Only if loop 2 is inconclusive |

Until loop 2 runs, FR-042 is recorded as failed, not deferred: the requirement asks for a control
that works, and running an invalid one does not discharge it.

**Loop 2 ran on 2026-11-22 (ADR-035), and loop 3 is not needed.** The null is not degenerate:
its means are 0.7701 (combined) and 0.6961 (Biolog-only), well inside (0.5, 1.0). FR-042 is
**met**. The control rejects on combined (p 0.0100) and does not reject on Biolog-only
(p 0.587). The second result is reported as a finding about the kNN similarity floor, in
`LIMITATIONS.md` item 14, rather than treated as a failure of the control. Re-scored in
`analysis/putida/RUBRIC_SCORES.md`.
