# To-do — 032-putida-model-comparison

> Status **specified, not built** · Last updated 2026-10-11

## Must happen BEFORE any result is seen

- [ ] **TG-01** — pre-register the primary comparison in `plan.md`, timestamped
      - Metric, split type, dataset variant, and the single primary model pair.
      - Proposed: D-MPNN vs best Tanimoto baseline, AUROC, RANDOM stratified split
        (not scaffold — degenerate on this chemotype), combined variant.
      - This is what stops the headline claim being chosen after the numbers are in.

## Blocked on 029, 030, 031

- [ ] **TG-02** — unified results table, fold-manifest hash check, both variants
- [ ] **TG-03** — paired stratified bootstrap of metric differences (B>=2000, BCa)
- [ ] **TG-04** — Nadeau-Bengio corrected resampled t-test across folds
      - The naive paired t-test across CV folds is PROHIBITED (folds share training data).
        The correction widens the SE ~3.7x; expect few significances and say so.
- [ ] **TG-05** — Benjamini-Hochberg across the model x feature-set x split grid;
        report corrected and uncorrected p-values with effect sizes
- [ ] **TG-06** — performance stratified by similarity to training; activity-cliff subset;
        the stereo-blind ceiling placed beside every stereo-blind model's score
- [ ] **TG-07** — figures from committed artefacts with an input-hash manifest
- [ ] **TG-08** — VERDICT.md (upheld / weakened / withdrawn), MANUSCRIPT_CHANGES.md,
        LIMITATIONS.md, RESULTS.md
- [ ] **TG-09** — REPRODUCE.md and the one-command entry point for all of Phase P

## Blocked on the user

- Confirm the pre-registered primary comparison before anything runs (TG-01).
- If the verdict is weakened/withdrawn: reframe the manuscript around the honest comparison,
  or hold for more data?
- The abstract cites S. cerevisiae (0.75) and E. coli (0.75) as evidence of generality, but
  the S. cerevisiae result is recorded as confounded. Does the generality claim come out?
- Which compound count is authoritative? Table 3 says 220; the file has 261.
