# Validation — 031-putida-chemprop-dmpnn

> Status: draft · Last updated: 2026-10-11
> **Nothing in this spec has been run.** Every verdict below is ⬜ and is filled in only
> from pasted real output, never from expectation.

Verdict symbols: ⬜ not run · ✅ pass · ❌ fail · ⚠ partial or accepted exception.

## 1. Definition of done

- [ ] The published run is reconstructed, or what cannot be determined is explicitly recorded.
- [ ] chemprop 1.7.1 + descriptastorus pinned; a smoke run completes.
- [ ] The harness consumes spec 029's committed folds; `--num_folds` appears nowhere.
- [ ] Hyperparameters are searched inside each outer fold, on inner folds only, 20 trials.
- [ ] Four arms run: {+RDKit features, graph-only} x {combined, biolog_only}.
- [ ] `--class_balance` is absent from every invocation.
- [ ] Calibration fitted on inner folds only; reliability, ECE and Brier reported.
- [ ] Seed variance reported for every headline metric.
- [ ] Performance reported by chemical subgroup and similarity bin, so any advantage can be located (ADR-020).
- [ ] Per-fold archive holds args, checkpoints, splits, configs and pip freeze.
- [ ] The final record was produced on CPU.

## 2. Traceability matrix

| ID | Requirement (short) | Task group | Check | Type | Verdict | Evidence |
|---|---|---|---|---|---|---|
| FR-001 | committed folds via --folds_file; --num_folds prohibited | TG-03 | CK-01 | automated | ⬜ | |
| FR-002 | fold-manifest hash verified, aborts on mismatch | TG-03 | CK-02 | automated | ⬜ | |
| FR-003 | 5x5 repeated stratified CV | TG-03 | CK-03 | automated | ⬜ | |
| FR-004 | hyperopt inside each outer fold only | TG-04 | CK-04 | automated | ⬜ | |
| FR-005 | 20 trials, budget recorded, equal to spec 030 | TG-04 | CK-05 | automated | ⬜ | |
| FR-006 | basic space, hidden size capped at 600 | TG-04 | CK-06 | automated | ⬜ | |
| FR-007 | ensemble_size 5; seeds varied across repeats | TG-05 | CK-07 | automated | ⬜ | |
| FR-008 | --class_balance prohibited | TG-05 | CK-08 | automated | ⬜ | |
| FR-009 | rdkit_2d_normalized with --no_features_scaling | TG-02 | CK-09 | automated | ⬜ | |
| FR-010 | graph-only arm reported | TG-05 | CK-10 | automated | ⬜ | |
| FR-011 | both dataset variants | TG-05 | CK-10 | automated | ⬜ | |
| FR-012 | out-of-fold predictions emitted | TG-05 | CK-11 | automated | ⬜ | |
| FR-013 | random stratified is primary | TG-05 | CK-12 | automated | ⬜ | |
| FR-014 | scaffold reported with the ring/no-ring caveat | TG-05 | CK-12 | automated | ⬜ | |
| FR-015 | tanimoto-cluster stress test reported | TG-05 | CK-12 | automated | ⬜ | |
| FR-016 | every metric names split/seed/folds/budget | TG-05 | CK-13 | automated | ⬜ | |
| FR-017 | metric set; AUPRC baseline ~0.5 stated | TG-05 | CK-14 | automated | ⬜ | |
| FR-018 | bootstrap CIs, B>=2,000 | TG-05 | CK-14 | automated | ⬜ | |
| FR-019 | reliability, ECE, Brier | TG-06 | CK-15 | automated | ⬜ | |
| FR-020 | calibration fitted on inner folds only | TG-06 | CK-16 | automated | ⬜ | |
| FR-021 | ensemble-variance uncertainty as a figure | TG-07 | CK-17 | automated | ⬜ | |
| FR-022 | UQ-literature caveat stated | TG-07 | CK-18 | automated | ⬜ | |
| FR-023 | seed variance reported | TG-07 | CK-19 | automated | ⬜ | |
| FR-024 | applicability domain per prediction | TG-07 | CK-20 | automated | ⬜ | |
| FR-025 | interpret labelled hypothesis-generating; MIN_ATOMS caveat | TG-09 | CK-21 | automated | ⬜ | |
| FR-026 | no mechanism claimed from rationales | TG-09 | CK-21 | automated | ⬜ | |
| FR-027 | label-shuffle null | TG-08 | CK-22 | automated | ⬜ | |
| FR-028 | both seeds recorded | TG-05 | CK-23 | automated | ⬜ | |
| FR-029 | per-fold archive complete | TG-08 | CK-24 | automated | ⬜ | |
| FR-030 | final record produced on CPU | TG-05 | CK-25 | automated | ⬜ | |
| FR-031 | pinned to chemprop 1.7.1 | TG-02 | CK-26 | automated | ⬜ | |
| FR-032 | published-run forensics | TG-01 | CK-27 | automated | ⬜ | |
| FR-033 | not executed as a reproduction of 0.868 | TG-01 | CK-28 | automated | ⬜ | |
| FR-033a | performance by ring-containing vs acyclic subgroup and similarity bin | TG-05 | CK-31 | automated | ⬜ | |
| FR-034 | citations verified | TG-09 | CK-29 | automated | ⬜ | |
| NFR-001 | fold agreement 100% | — | CK-02 | automated | ⬜ | |
| NFR-002 | outer loop 5x5 repeated stratified | — | CK-03 | automated | ⬜ | |
| NFR-003 | 20 hyperopt trials per outer fold | — | CK-05 | automated | ⬜ | |
| NFR-004 | tuning parity with spec 030 | — | CK-05 | automated | ⬜ | |
| NFR-005 | ensemble size 5 | — | CK-07 | automated | ⬜ | |
| NFR-006 | >=2,000 bootstrap resamples | — | CK-14 | automated | ⬜ | |
| NFR-007 | seed SD reported per headline metric | — | CK-19 | automated | ⬜ | |
| NFR-008 | <= 24 h CPU, checkpointed | — | CK-30 | automated | ⬜ | |
| NFR-009 | archived artefacts per fold | — | CK-24 | automated | ⬜ | |

Every FR and NFR appears in at least one check. No check exists without a requirement.

## 3. Checks

| ID | Command / procedure | Pass condition |
|---|---|---|
| CK-01 | `grep -r "num_folds" analysis/putida/scripts/` | no match; every invocation uses --split_type predetermined --folds_file |
| CK-02 | negative test: corrupt the manifest hash and run | the harness exits non-zero before training |
| CK-03 | inspect `metrics_dmpnn.csv` | 25 outer folds per split type per variant |
| CK-04 | inspect per-fold hyperopt logs | each search sees only its outer fold training data; a winning config recorded per fold |
| CK-05 | inspect `dmpnn_hyperparams_per_fold.csv` and both manifests | 20 trials per fold; budget equals spec 030 and both are recorded |
| CK-06 | inspect the search space config | basic space; hidden size upper bound 600 |
| CK-07 | inspect `args.json` per fold | ensemble_size 5; seeds differ across repeats |
| CK-08 | `grep -r "class_balance" analysis/putida/scripts/` | no match |
| CK-09 | inspect the training command | --features_generator rdkit_2d_normalized present with --no_features_scaling; descriptastorus version recorded |
| CK-10 | inspect `metrics_dmpnn.csv` | four arms present |
| CK-11 | inspect `oof_dmpnn.csv` | one prediction per compound per repeat per arm |
| CK-12 | inspect `metrics_dmpnn.csv` | random, scaffold and tanimoto_cluster rows present; the scaffold row carries the caveat field |
| CK-13 | schema check | split, seed, fold count and feature budget non-null in every row |
| CK-14 | inspect `metrics_dmpnn.csv` | auc + prc-auc + balanced_accuracy + mcc + f1, each with a CI; AUPRC prevalence baseline stated beside it |
| CK-15 | inspect `calibration_dmpnn.csv` | reliability bins, ECE and Brier present |
| CK-16 | code inspection of `22_dmpnn_calibration.py` | the calibrator is fitted on inner-fold predictions only |
| CK-17 | inspect `figures/` | per-compound ensemble-variance figure present |
| CK-18 | inspect the uncertainty section | states that no UQ method is established as consistently superior and that the principal study was regression-only |
| CK-19 | inspect `dmpnn_seed_variance.csv` | seed SD present for every headline metric |
| CK-20 | inspect AD output | reuses spec 029 metrics; fingerprint named |
| CK-21 | inspect the interpret output | labelled hypothesis-generating; empty-rationale rate reported; MIN_ATOMS=15 caveat present; no mechanistic claim; threshold not lowered |
| CK-22 | run `24_dmpnn_controls.py` | null distribution emitted at the run count recorded in plan.md |
| CK-23 | inspect `args.json` | both --seed and --pytorch_seed recorded |
| CK-24 | listing of `runs/*/` | args.json, checkpoints, smiles splits, hyperopt config and pip freeze present for every fold |
| CK-25 | inspect the run manifest | device = cpu for the archived record |
| CK-26 | `pip freeze | grep chemprop` | chemprop==1.7.1 |
| CK-27 | inspect `published_run_forensics.md` | split, seed, hyperparameters, ensemble size and tuning provenance each answered or explicitly recorded as undeterminable |
| CK-28 | inspect `metrics_dmpnn.csv` against the published 0.868 | the spec reports its own controlled number; no tuning was done toward reproducing 0.868 |
| CK-29 | citation verification pass | every citation resolves to a primary record |
| CK-31 | inspect `metrics_dmpnn.csv` | subgroup rows present using spec 029's `ring_containing` key, each with n, prevalence and a CI; similarity-bin rows present |
| CK-30 | `time` the full nested run | <= 24 h CPU; a killed run resumes from checkpoint |

## 4. Manual verification script

1. Read `published_run_forensics.md`. Confirm that every statement is sourced to a stored artefact and that nothing is inferred to fill a gap. An honest 'undeterminable' is the correct outcome where the artefacts are silent.
2. Open `dmpnn_seed_variance.csv` and compare the seed SD against the gap between the D-MPNN and the best baseline. If the SD is the larger, that is the headline finding and it goes to spec 032 as such.
3. Confirm by eye that no invocation anywhere contains --num_folds or --class_balance.
4. If interpret was run: read three rationales and confirm none is phrased as a mechanism.

## 5. Non-functional checks

| NFR | How verified | Verdict |
|---|---|---|
| NFR-001 | CK-02 | ⬜ |
| NFR-002 | CK-03 | ⬜ |
| NFR-003 | CK-05 | ⬜ |
| NFR-004 | CK-05 | ⬜ |
| NFR-005 | CK-07 | ⬜ |
| NFR-006 | CK-14 | ⬜ |
| NFR-007 | CK-19 | ⬜ |
| NFR-008 | CK-30 | ⬜ |
| NFR-009 | CK-24 | ⬜ |

## 5b. Rubric scores (ADR-019 · `sdd/standards/rubric.md`)

Every deliverable in this spec is scored 1–5 on validity, rigour, reproducibility, honesty and
communication. **The score is the minimum across dimensions.** Below 4 on any dimension triggers
the improvement loop: diagnose, change the method, re-run, re-score. Scores are appended, never
overwritten, so the trajectory stays visible. After three failed loops the shortfall is declared
irreducible and published as a named limitation.

Scored 2026-11-22. The D-MPNN deliverables of this spec that *are* part of the 032 change are
scored in `sdd/specs/032-putida-model-comparison/validation.md` §5b and rolled up in
`analysis/putida/RUBRIC_SCORES.md`. The row below is the one this spec must carry itself,
because it is the one that did not pass.

| Deliverable | Loop | Validity | Rigour | Reproducibility | Honesty | Communication | Score (min) | Verdict |
|---|---|---|---|---|---|---|---|---|
| D-MPNN label-shuffle null (`24`, FR-027) | 1 | 4 | 4 | **3** | 5 | 4 | **3** | **Fails D3** — the manifest was written after the run with `--manifest-only`, so it does not record the inputs the run consumed, and the null fixed one modal configuration across all five outer folds. |
| D-MPNN label-shuffle null — loop 2 | 2 | 4 | 4 | 4 | 5 | 4 | **4** | **Pass, 2026-11-22.** Method changed on both counts: manifest written during the run, and each outer fold re-runs its own selected configuration. Combined p 0.0196, Biolog-only p 0.0392, both rejecting; the per-fold null is more conservative than the pooled one. D2/D3 stay 4 — the search is not repeated inside shuffles (ADR-024) and chemprop is not bit-reproducible. |
| `chemprop_interpret` rationales (`25`, FR-025/FR-026) | 1 | **3** | 4 | 4 | 5 | 4 | **3** | **Fails D1 — no comparator.** There is no null-rationale baseline, so a rationale cannot be told apart from what the method returns for any model; the explained model is the *combined* D-MPNN (0.838, confounded), and 70% of its positive predictions yield an empty rationale. |
| `chemprop_interpret` rationales — loop 2 | 2 | ⬜ | ⬜ | ⬜ | ⬜ | ⬜ | ⬜ | **OPEN — not yet run.** Changed method required by rubric §3.3: interpret a label-shuffled or random-weight model under identical settings and compare the empty-rationale and whole-molecule rates against the trained model's. Until that runs, the deliverable is **held out of the repository** (ADR-029): the artefacts stay on disk, are git-ignored, and no report quotes them. |

**Loop schedule (added 2026-11-22, on review).** An open loop with no owner and no date is a
deliverable abandoned rather than improved, which the rubric's three-loop rule exists to prevent.

| Loop | What it runs | Cost | Owner | Trigger |
|---|---|---|---|---|
| 2 | Interpret a label-shuffled or random-weight model under identical settings; compare its empty-rationale and whole-molecule rates against the trained model's | ~1 h per cell x 5 cells, chemprop environment | `USER` | Before any manuscript text cites a rationale. Not before: nothing currently does |
| 3 | Only if loop 2 shows the rationales are distinguishable from the null: score the separation and decide whether it licenses a hypothesis-generating claim | as loop 2 | `USER` | Only if loop 2 passes |

If loop 2 is not run, the honest terminal state is **not** "irreducible after three loops" — it is
"withdrawn at loop 1 and never pursued", which is what `RUBRIC_SCORES.md` records. The rationales
stay out of the repository either way (ADR-029).

**Why the deliverable is held rather than published with a caveat.** Rubric §3.3 forbids
re-presenting a sub-4 artefact instead of re-running it, and §3.5 allows "irreducible" only after
three loops. One loop has run. Publishing the rationales as a named limitation would therefore
claim a stop condition that has not been reached, so the honest state is: scored, failed, held,
with the next loop specified above.

## 6. Review checklist

- [ ] --num_folds and --class_balance appear nowhere.
- [ ] No hyperparameter was chosen using data it is evaluated on.
- [ ] The tuning budget equals spec 030's and both are recorded.
- [ ] Seed variance accompanies every headline number.
- [ ] The calibrator never saw an evaluation fold.
- [ ] The spec was not steered toward reproducing 0.868.
- [ ] Nothing from interpret is presented as biochemistry.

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
