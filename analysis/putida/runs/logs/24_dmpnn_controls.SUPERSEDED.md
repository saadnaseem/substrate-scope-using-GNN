# `24_dmpnn_controls.log` is loop-1 output and is superseded

**Status:** execution record, kept. **Not** the reported D-MPNN label-permutation null.

`24_dmpnn_controls.log` holds the stdout of **rubric loop 1**, which ran the null under one
*modal* configuration pooled across all five outer folds. ADR-031 replaced that with a per-fold
construction: each outer fold shuffles under its own inner-selected configuration. The reported
null is `out/permutation_null_dmpnn_summary.json`, written by the loop-2/3 run.

No number in the log appears in any report. The note lives here rather than in the log itself so
that the log stays exactly what the run printed, and valid JSON (ADR-021: nothing replaced in
place).

Every value below is labelled by variant, because the two variants differ in both columns:

| Variant | Loop 1 (this log) | Reported (loop 2/3) |
|---|---|---|
| combined | observed 0.8568, p 0.0196 | observed 0.8386, p 0.0196 |
| Biolog-only | observed 0.7553, p 0.0196 | observed 0.7043, p 0.0392 |

Both runs use 50 shuffles on the random split's repeat-0 folds, so p is discrete with a floor of
1/51 = 0.0196; the combined p sits exactly on that floor in both loops, and the Biolog-only p moved
by one step between them. Sources: this log (loop 1) and
`out/permutation_null_dmpnn_summary.json` (reported).
