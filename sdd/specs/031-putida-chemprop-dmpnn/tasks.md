# To-do — 031-putida-chemprop-dmpnn

> Status **specified, not built** · Last updated 2026-10-11

## Can start now (not blocked on 029)

- [ ] **TG-01** — forensic reconstruction of the published run
      - From `pipeline/putida/biolog_data_V10_trained_on_all_data/`: hyperparameters.json,
        args.json, checkpoints. Establish how 0.868 was produced; record what cannot be
        determined. "Undeterminable" is an acceptable, reportable outcome.
- [ ] **TG-02** — pin the environment; verify `descriptastorus`; confirm
        `--features_generator rdkit_2d_normalized` requires `--no_features_scaling` in this build

## Blocked on 029 TG-03 (committed folds)

- [ ] **TG-03** — nested CV harness: external folds via `--split_type predetermined --folds_file`
      - `--num_folds` IS PROHIBITED: v1.7.1 `cross_validate.py` re-splits at seed+fold and
        produces overlapping, non-partitioning test sets.
- [ ] **TG-04** — per-outer-fold hyperopt, 20 trials, hidden size capped at 600
      - Tuning runs on inner folds only. A single global search is test leakage.
- [ ] **TG-05** — the four arms: +RDKit features vs graph-only, × combined vs biolog_only
      - NO `--class_balance`: it discards majority data and distorts probabilities.
- [ ] **TG-06** — calibration (Platt on inner folds only), ECE, Brier, reliability curve
- [ ] **TG-07** — seed variance, ensemble uncertainty, applicability domain
      - Expect AUROC seed SD 0.03-0.08 at this n. A point estimate without it is a defect.
- [ ] **TG-08** — label-shuffle null; archive args/checkpoints/splits/configs/pip freeze per fold
- [ ] **TG-09** — `chemprop_interpret`, labelled hypothesis-generating only
      - v1.7.1 hard-codes MIN_ATOMS=15, larger than many compounds here. Report the empty rate;
        do not lower the threshold to manufacture rationales. Never present as mechanism.

## Blocked on the user

- Is ~24 h CPU acceptable for the full nested run? Is a GPU available? (The final record goes
  on CPU regardless — chemprop v1 sets no deterministic algorithms.)
- Did the published run tune on the test split? If TG-01 cannot establish it, the methods
  section must be corrected to what is recoverable.
- Run `chemprop_interpret` at all? Recommendation: yes, report the empty rate, claim nothing.
