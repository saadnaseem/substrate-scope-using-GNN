# Plan — 032-putida-model-comparison

> Status: draft · Last updated: 2026-10-11
> **TG-01 (pre-registration) must be approved and timestamped before any result is seen.**

## 1. Approach

Consume the out-of-fold prediction files from 029, 030 and 031 — never re-train anything — and
decide the comparison with paired statistics on the shared folds. Because every model wrote
per-compound out-of-fold predictions against the identical committed partition, every pairwise
comparison is paired at the compound level, which is the only reason a test has any power at
n≈233.

The order is deliberate: **pre-register first, compute second, write the verdict third.** The
failure mode this guards against is the one that produced the current manuscript — three numbers
assembled after the fact into a claim that no single experiment tested.

### Pre-registration (TG-01) — **APPROVED by the user 2026-10-12T06:25:59Z, before any Phase P model result existed**

| Item | Proposed value |
|---|---|
| Primary metric | AUROC |
| Primary split | `random` stratified (scaffold is degenerate here — ~65% acyclic) |
| Primary variant | `combined` |
| Primary comparison | best D-MPNN arm vs. best Tanimoto baseline |
| Directional prediction | **D-MPNN > Tanimoto baseline** (ADR-020 — the manuscript's thesis, stated in advance) |
| Primary test | paired stratified bootstrap of the AUROC difference, B = 2,000, BCa |
| Secondary, all marked secondary | D-MPNN vs. AutoML; AutoML vs. Tanimoto; every model vs. the evidence-source prior; subgroup and similarity-bin differences (FR-009a/b); all of the above on `biolog_only` and on the other three split types |
| Decision rule | **upheld** if the primary difference's 95% CI excludes 0 in the D-MPNN's favour; **weakened** if it contains 0 but the point estimate favours the D-MPNN; **withdrawn** if the baseline's point estimate equals or exceeds the D-MPNN's |

### Rejected alternatives

- **Pick the headline comparison after seeing the numbers.** How the current claim was assembled.
- **Unpaired comparison of published point estimates.** The three published numbers come from
  three datasets; the comparison is undefined.
- **Naive paired t-test across CV folds.** Folds share training data; its Type-I error is grossly
  inflated. Prohibited by FR-011.
- **DeLong as the primary test.** Asymptotic and anti-conservative below ~30 per class; fine as a
  single-split sensitivity check, not as the decision.
- **Report only the best split type.** Selective reporting; every split goes in the table.

**Pre-registration record.** Approved `USER` at 2026-10-12T06:25:59Z. At that moment no Phase P artefact
beyond `out/dataset_facts.json` (spec 029 TG-01a, a label-only diagnostic) existed: no folds, no
model, no metric. The commit that adds this paragraph is the timestamp of record. "Best D-MPNN
arm" is fixed by spec 031 `plan.md` §7 (`+RDKit features`, random split, combined); "best Tanimoto
baseline" is fixed by spec 029 `plan.md` §7 (best panel member by inner-fold validation AUROC,
chosen without reference to any other spec's result). CV depth is 5×5 (`USER`, same timestamp).

## 2. Files to touch

| Path | Purpose |
|---|---|
| `analysis/putida/scripts/30_unify_metrics.py` | TG-02 |
| `analysis/putida/scripts/31_pairwise_tests.py` | TG-03…TG-05 |
| `analysis/putida/scripts/32_stratified_analysis.py` | TG-06 |
| `analysis/putida/scripts/33_figures.py` | TG-07 |
| `analysis/putida/RESULTS.md`, `VERDICT.md`, `LIMITATIONS.md`, `MANUSCRIPT_CHANGES.md` | TG-08 |
| `analysis/putida/REPRODUCE.md`, `run_all.sh` | TG-09 |

## 3. Task groups

### TG-01 — pre-registration *(gate; before any result is seen)*
- **Objective.** Fix the primary metric, split, variant, comparison, test and decision rule.
- **Acceptance.** The table above is approved by the user and timestamped in this file. No
  comparison runs before it is.
- **Satisfies.** FR-017, FR-018, NFR-006.

### TG-02 — the unified table
- **Objective.** One table, every model, both variants, every split, with fold-hash verification.
- **Acceptance.** Every row carries model, feature set and dimensionality, split, seed, folds,
  tuning budget and variant; the evidence-source prior and majority-class rows are present; the
  `confounded` flag fires automatically per FR-006.
- **Satisfies.** FR-001…FR-006.

### TG-03 — paired bootstrap
- **Objective.** Primary test, B ≥ 2,000, BCa, seed recorded.
- **Acceptance.** Effect size with CI for every pair; the primary comparison identified as such.
- **Satisfies.** FR-010.

### TG-04 — corrected resampled t-test
- **Objective.** Nadeau–Bengio across folds, with the naive t-test explicitly absent.
- **Acceptance.** The artefact states the SE inflation factor and that few comparisons are
  expected to reach significance at this n.
- **Satisfies.** FR-011…FR-014.

### TG-05 — multiplicity
- **Objective.** Benjamini–Hochberg across the model × feature-set × split grid.
- **Acceptance.** Corrected and uncorrected p-values reported together with effect sizes and CIs.
- **Satisfies.** FR-015, FR-016.

### TG-06 — stratified and subset analyses
- **Objective.** Performance binned by similarity to training; the activity-cliff subset; the
  stereo-blind ceiling placed beside every stereo-blind model's score.
- **Acceptance.** All three present for every model family.
- **Satisfies.** FR-007…FR-009.

### TG-07 — figures
- **Objective.** The full figure set from committed artefacts, with an input-hash manifest.
- **Acceptance.** Every figure regenerates; stale inputs abort generation; PNG + PDF; every legend
  carries split, folds, seed, n and prevalence; no notebook anywhere in the chain.
- **Satisfies.** FR-025…FR-030.

### TG-08 — the verdict and the change list
- **Objective.** `VERDICT.md`, `MANUSCRIPT_CHANGES.md`, `LIMITATIONS.md`, `RESULTS.md`.
- **Acceptance.** The verdict is one of upheld/weakened/withdrawn with the deciding numbers in
  the first paragraph; the change list quotes the exact manuscript sentences and their
  replacements; the limitations section covers at least the five items in FR-034.
- **Satisfies.** FR-019…FR-024, FR-034.

### TG-09 — reproduction
- **Objective.** `REPRODUCE.md` and a one-command entry point for all of Phase P.
- **Acceptance.** A cold run regenerates every number to ±0.01 and every figure; pinned
  environments recorded per family; every citation verified.
- **Satisfies.** FR-031…FR-033, NFR-005, NFR-007.

## 4. Sequencing

```
TG-01 (gate) ──► [029, 030, 031 complete] ──► TG-02 ──► TG-03 ──► TG-04 ──► TG-05 ──┐
                                                          └──► TG-06 ──────────────┼──► TG-07 ──► TG-08 ──► TG-09
```

## 5. Coverage matrix

| Task group | Requirement IDs |
|---|---|
| TG-01 | FR-017, FR-018, NFR-006 |
| TG-02 | FR-001…FR-006, NFR-001, NFR-002 |
| TG-03 | FR-010, NFR-003 |
| TG-04 | FR-011…FR-014 |
| TG-05 | FR-015, FR-016 |
| TG-06 | FR-007…FR-009 |
| TG-07 | FR-025…FR-030, NFR-004 |
| TG-08 | FR-019…FR-024, FR-034 |
| TG-09 | FR-031…FR-033, NFR-005, NFR-007 |

## 6. Risks

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| No comparison survives multiplicity correction | **Likely at n≈233** | High for the narrative, zero for the spec | FR-012 states the expectation up front; FR-021 handles the rewrite |
| The verdict is "withdrawn" and the manuscript's framing collapses | Medium | High | The reframing question is an open user question, raised now rather than at the end |
| Models could not score identical row sets | Medium | Medium | Report on the intersection and on each family's own rows |
| Pre-registration is skipped under time pressure | Medium | **High — it is the integrity control** | TG-01 is a hard gate; the plan cannot proceed without a timestamped entry |
| Figures drift from artefacts because the tree is unversioned | Medium | High | Input-hash manifest aborts on mismatch; escalate `git init` (ADR-002) |
| The *S. cerevisiae* and *E. coli* abstract claims survive into the paper unexamined | Medium | High | FR-022, FR-024 force both into the verdict memo |

## 7. What "success" means here

The manuscript argues that the GNN approach is meaningful and successful (ADR-020). This spec's
job is to make that argument survive a hostile reading.

Success for the **paper** is an upheld verdict that a reviewer cannot dismantle: the D-MPNN
beating both the similarity floor and the evidence-source prior with intervals that separate,
holding on the Biolog-only subset, with the advantage located in the chemistry where graph
structure plausibly matters.

Success for the **spec** is that the verdict — whichever it is — is one the numbers actually
support. A claim the protocol cannot break is worth printing; one it can is worth knowing about
before a reviewer finds it. Note which failure mode is cheap and which is expensive: a
correction found here costs a re-run, and the same correction found after publication costs the
paper.
