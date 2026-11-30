# The `inner_seed` in these cell JSONs did not govern the AutoGluon fit

Every file under `runs/automl/*/` records `"inner_seed": 30030`. That seed governs the
`RandomizedSearchCV` rungs of `13_automl_ladder.py`. It did **not** govern the AutoGluon fit:
`fit_ag` took a `seed` argument and never used it, so the 200 AutoGluon cells are unseeded and
cannot be reproduced from the seed they record.

This was found by the adversarial rubric re-score on 2026-11-29 (ADR-040) and verified by reading
the function. The deliverable scores **3 on reproducibility**, and rubric §5 therefore keeps every
AutoGluon number out of the manuscript-bound reports: `34_write_reports.py` withholds the rows
rather than marking them, and the values remain only in `out/metrics_all_models.v2.csv`.

**The cells are left exactly as the runs wrote them.** Rewriting 600 committed artefacts to add a
corrective field would replace execution records in place, which ADR-021 and ADR-034 forbid, and
would leave the 63 cells added in this change annotated while the 537 older ones were not.
(63 cell JSONs are new here — 127 staged files, since each cell is a `.json` and a `.csv` — against
600 cell JSONs on disk in total.) The
correction is recorded instead where a reader meets the artefacts: here, and in
`out/manifest_13_automl_ladder.v2.json`, whose `params.ag_fit_seeded` is `false` and whose
`params.inner_seed_note` says what the recorded seed does and does not cover.

**The remedy is a run, not an edit.** Seeding AutoGluon is not a one-line change — the portfolio's
models take seeds individually and `TabularPredictor.fit` has no single knob — so all 200 cells
must be re-run under explicit seeds (~10 h, owner `USER`, ADR-040) before the ladder can be
re-scored and its numbers can return to the reports.
