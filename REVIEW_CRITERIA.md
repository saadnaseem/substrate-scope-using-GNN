# Review Criteria — *P. putida* substrate prediction

The independent reviewer judges every change against this file. **"Must" items block approval;
"should" items do not.**

This project's deliverable is a manuscript claiming that a graph neural network predicts
*P. putida* carbon-source utilization. The criteria below exist because a prior audit of the
*S. cerevisiae* arm of the same work found a published AUROC of 0.75 that a comparator seeing **no
molecule at all** matched (0.767), on a split that could not be regenerated, with an identical
structure in training for 37% of the test set. Every "must" below is there to stop a specific
defect of that kind reaching print.

Authority and detail live in `sdd/`: the evaluation bars are `sdd/product/tech-stack.md` §7, the
scope decisions are `sdd/product/decisions.md` (ADR-001 … ADR-021), and the quality rubric is
`sdd/standards/rubric.md`. Where this file and `sdd/` disagree, `sdd/` governs and this file is
the defect.

---

## Scope — which criteria apply to this change

Judge only what the change touches. Mark the rest **n/a**, not "not met".

| The change contains | Apply |
|---|---|
| Specs, ADRs, README, briefs — no code, no results | A, F |
| Code that computes a number or writes an artefact | A, B, C, D, F |
| A new or changed reported metric, table or figure | A, B, C, D, E, F |
| Environment, tooling, config only | A, F |

A doc-only commit is not required to ship tests. A commit that changes a reported number is.

---

## A. Non-negotiable, every change

- [ ] **Nothing outside `analysis/putida/` was created, modified or deleted.** The raw data,
      `GNN_manuscript `, `pipeline/`, `analysis/sacc/` and `compound_features_morfeus.csv` are
      read-only (ADR-021). Regenerated artefacts take new names; nothing is replaced in place.
      *Check:* `git status --short` and `git diff --stat`. Exempt: `sdd/`, `REVIEW_CRITERIA.md`,
      `environment/`, `.gitignore`, and files the user explicitly asked to change.
- [ ] **No secrets, credentials or tokens.** *Check:* `git diff` for key-shaped strings.
- [ ] **No large binaries.** No `.pkl`, `.pt`, `.ckpt`, archive or vendored source tree is
      staged. *Check:* `git diff --stat` for files over ~5 MB.
- [ ] **Claims in prose match the artefacts.** Any number stated in a commit message, README,
      spec or memo appears with that value in a committed file. A number that cannot be traced to
      an artefact is a fabrication, whichever direction it points.

## B. The work runs and is reproducible

- [ ] **`python -m pytest analysis/putida/tests -q` passes.** *Check:* run it.
- [ ] **New logic has at least one test**, and a new guard, abort path or exclusion rule has a
      **negative** test proving it actually fires. A guard without a test asserting it refuses is
      not a guard.
- [ ] **Runs end to end from a clean checkout** with the documented command: no hidden state, no
      absolute paths outside the documented inputs, no notebook step. *Check:* grep the diff for
      `/Users/`, `Untitled`, `.ipynb` in the execution path.
- [ ] **Every seed is set and recorded** in the artefact or its manifest — not only in code.
      An unseeded shuffle cannot be regenerated and therefore cannot support a reported number
      (`tech-stack.md` §7.17).
- [ ] **Outputs are deterministic**: a second run reproduces the manifest hashes.

## C. The science is sound *(the heart of this file)*

- [ ] **No data leakage.** Splits are fixed, seeded, hashed and committed before any model sees
      them, and every model consumes the identical folds (§7.3). Compounds sharing a
      stereochemistry-stripped structure never straddle a split (ADR-009, ADR-017).
- [ ] **No test-set peeking.** Hyperparameters, thresholds, feature selection, scaling,
      imputation and calibration are fitted on inner/training folds only (§7.11). A single global
      hyperparameter search followed by cross-validation is leakage, not tuning.
- [ ] **Leakage is measured, not asserted.** Every split reports, per fold, the fraction of
      held-out compounds with maximum Tanimoto to training ≥ 0.999 and ≥ 0.7, plus the median
      (§7.16). "Scaffold split" without that table is an unsupported claim.
- [ ] **A no-molecular-input comparator is in the same table as the headline.** For *P. putida*
      that is the **evidence-source prior**; it is a row, not a footnote (ADR-014, ADR-016). If a
      structural model's point estimate falls inside that comparator's 95% CI, the result is
      labelled **confounded** in the table itself.
- [ ] **The Biolog-only sensitivity row accompanies every combined-table headline metric**
      (ADR-016). The Fitness Browser contributes **no negatives by construction**, so the combined
      table's ~53% prevalence is an artefact of assembly; a claim that holds only there is not a
      claim about chemistry.
- [ ] **Single-split point estimates are not reported as evidence.** Repeated stratified
      cross-validation (≥5×5), nested wherever anything is tuned (§7.4).
- [ ] **Every reported metric carries a bootstrap 95% CI** (B ≥ 2,000, seed recorded) and names
      its split type, seed, fold count and feature budget (§7.1, §7.7). At n≈233 a point estimate
      without an interval is not interpretable.
- [ ] **AUROC and AUPRC are both reported, with prevalence printed beside AUPRC.** Here
      prevalence is ≈0.5, so AUPRC is **not** the informative metric it is in the 1–5% antibiotic
      literature; lead with AUROC and MCC.
- [ ] **Comparisons are feature-budget and tuning-budget matched**, or the difference is stated
      in that table's caption (§7.5, §7.6). Comparing a model given ~200 descriptors against one
      given 21 is a confound, not a result.
- [ ] **Contradictory labels are dropped, never voted or averaged** (ADR-008, §7.15), and the
      dropped count is published. Voting fabricates a value the assay never produced.
- [ ] **Statistical tests suit repeated CV.** Paired bootstrap of the metric difference on pooled
      out-of-fold predictions as primary; Nadeau–Bengio corrected resampled t-test across folds.
      **A naive paired t-test across CV folds is prohibited** — folds share training data and its
      Type-I error is grossly inflated. DeLong only as a single-split sensitivity check; McNemar
      only single-split and labelled descriptive. Multiplicity corrected across the grid.
- [ ] **The stereo-blind ceiling is stated beside any stereo-blind model's score.** 13 stereo
      pairs carry opposite labels and default Morgan fingerprints cannot tell them apart, so such
      a model is read against its real ceiling, not against 1.0.
- [ ] **A negative control is present and passes.** A label-permutation null and a
      scrambled-structure control score at chance. If a scrambled control performs, that is a
      leak and the run is invalid.
- [ ] **Prohibited chemprop flags appear nowhere:** `--num_folds` (v1.7.1 re-splits at
      `seed + fold`, producing overlapping, non-partitioning test sets) and `--class_balance`
      (discards majority-class data and distorts the probabilities calibration depends on).
      *Check:* `git grep -n "num_folds\|class_balance" -- analysis/putida` — restrict to code and
      invocations; prose in `analysis/sacc/RESULTS.md` discusses these flags by name and is not a
      violation.
- [ ] **3D/electronic descriptors are computed on the species present in the assay.** Carboxylic
      acids are anionic and amino acids zwitterionic at assay pH; neutral-form electronic
      descriptors for 41% of this dataset are a physical error, not a modelling choice.
- [ ] **Every citation resolves to a primary record** before it enters a manuscript-bound
      artefact. Verify the DOI and that the title, authors, year and venue match the claim. A
      plausible-looking DOI that does not resolve, or resolves to a different paper, is a
      fabrication — this has already happened twice in this project's research briefs.
- [ ] **Metric target:** *there is deliberately no threshold on any metric's value.* A numeric
      gate would reward tuning until the number appears, which is the failure this project is
      correcting. The target is **process**: every reported metric names its split, seed and fold
      count, carries a bootstrap 95% CI, and sits beside both the no-molecular-input comparator
      and the Biolog-only row. A lower, well-controlled number **passes**; a higher number
      without those **fails**.

## D. Honesty

- [ ] **The claim matches the evidence.** Conclusions are bounded by what was tested. No
      generality claim across organisms without an organism-held-out evaluation (§7.13).
- [ ] **Unfavourable results are reported with equal prominence.** If a comparator or a split was
      run, it appears in the table. Running an analysis and omitting it because it was
      inconvenient is the most serious defect this file covers.
- [ ] **The pre-registered primary comparison was fixed before results were seen**, and any
      comparison not pre-registered is marked secondary (spec 032 FR-017). *Check:* the
      pre-registration timestamp in `sdd/specs/032-putida-model-comparison/plan.md` against the
      metrics artefacts' history in `git log`.
- [ ] **Known limitations are stated, not buried**: the Fitness Browser's structural absence of
      negatives, the stereo-blind ceiling, the ~65% acyclic fraction that makes a Murcko scaffold
      split a ring/no-ring split, small n with wide CIs, and single-organism scope.
- [ ] **The rubric is applied.** Each new experiment, analysis and figure is scored on validity,
      rigour, reproducibility, honesty and communication; **the score is the minimum across
      dimensions, not the mean**. Below 4 on any dimension, the deliverable is re-run under a
      changed method — not re-presented, and not re-scored more leniently
      (`sdd/standards/rubric.md`, ADR-019).

## E. Figures and tables

- [ ] **Generated by a committed script from committed artefacts**, with an input-hash manifest.
      Never by a notebook, never hand-edited (§7.1).
- [ ] **Every legend is self-contained**: split, fold count, seed, n and prevalence.
- [ ] **Axes labelled with units**; intervals shown wherever a quantity is estimated, and the
      legend says what they represent.
- [ ] **Any 2D embedding ships with its quantitative companions** — trustworthiness and
      continuity across several k, kNN label preservation in the embedding versus full space, and
      a separation test computed on the **full-space distance matrix, not the embedding** — plus
      the caveat that inter-cluster distances, cluster sizes and apparent densities are not
      quantitatively meaningful.
- [ ] **PNG and vector PDF**, and a CSV beside every rendered table so a reader can recompute.

## F. Craft

- [ ] Functions have docstrings; non-obvious choices (featurisation, hyperparameters, exclusions)
      say **why**, not what.
- [ ] A baseline comparison is included — at minimum a tuned similarity/fingerprint model.
- [ ] `sdd/` is updated in the same change when behaviour or scope moves: the spec is the source
      of truth and code is its build artefact, so code that outruns its spec is the defect.
- [ ] No dead code, debug prints or commented-out blocks.
- [ ] The commit message says what changed and why, and states any number it quotes.

---

## Reviewer notes

- You may run `python -m pytest analysis/putida/tests -q`, plus `git status`, `git diff`,
  `git log`, `ls`, `cat`, Read, Grep and Glob. You cannot run the analysis pipeline, so judge
  results from **committed artefacts** — `analysis/putida/out/*.json`, `*.csv` and the manifests —
  not by re-executing.
- `analysis/putida/out/dataset_facts.json` holds the verified dataset facts; the tests in
  `analysis/putida/tests/` assert them against the raw inputs.
- Prefer a FAIL with one specific, located, fixable defect over a general complaint. Cite
  `file:line`.
- Do not fail a change for not doing work it did not claim to do. Judge the change in front of
  you against its own scope row above.
