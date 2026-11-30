# Plan — 022-sacc-target-definition

> Status: draft · Last updated: 2026-09-08

## 1. Approach
Three dataset variants are emitted from one provenance-carrying label table by a filter and a
group-by. The variant is the unit of scientific claim: a metric is never reported without the
variant name, the split name, and — for any multi-category variant — the `plate_prior` number
on the identical split. The confound probe is implemented as an ordinary comparator inside the
benchmark loop, so it cannot be forgotten or run on a different partition.

- **Rationale.** The defect is not in the model, it is in the target. Fixing it therefore
  belongs in data preparation and in the comparator set, not in the architecture. Keeping the
  D-MPNN hyperparameters byte-identical to the original run means every difference in the
  reported metric is attributable to the target and the split.
- **Rejected alternative — add plate as an input feature.** Would let the model use the
  confound legitimately and would raise the metric, but the resulting predictor cannot be
  applied to a novel compound, since a hydrolysate compound has no plate. It would optimise
  the number and destroy the use case.
- **Rejected alternative — multi-task D-MPNN with three output heads.** Scientifically the
  most attractive option, and it uses all 363 rows rather than 156. Deferred: at 20 carbon
  positives the carbon head would still be the binding constraint, and it adds a tuning
  surface this cycle cannot validate. Recorded in §"Not now" below.

## 2. Constitution compliance
- Conforms to `tech-stack.md` §7 (identical splits for every comparator, prevalence beside
  every AUPRC, bootstrap CIs), mission §9 (carbon-only), mission P1 (honest evaluation over a
  favourable number), P4 (baselines get equal effort).
- Deviation: **none.**
- ADR-008 records the decision to drop rather than vote on label conflicts.

## 3. Files to touch

| Action | Path | Reason |
|---|---|---|
| create | `analysis/sacc/scripts/03_splits.py` (`build_datasets`) | FR-001…FR-006 |
| create | `analysis/sacc/out/dataset_{merged_as_published,carbon_only,carbon_only_strict}.csv` | outputs |
| create | `analysis/sacc/scripts/04_benchmark_baselines.py` (`plate_prior`) | FR-007, FR-008 |
| create | `analysis/sacc/VERDICT.md` | FR-009, FR-011 |
| modify | `analysis/sacc/scripts/02_audit_labels.py` (check A4) | FR-010 |
| modify | `sdd/product/decisions.md` | ADR-008 |

## 4. Data & contract changes
- **Schema delta:** three new derived tables. `labels_sacc.csv` is unchanged.
- **Migration plan:** none. The old `sacc_activity.csv` / `activity_80.csv` / `activity_20.csv`
  triple is superseded but retained; spec 026 records their digests so the published numbers
  stay attributable.
- **Backwards compatibility:** the original notebooks are untouched and still run.
- **Rollback plan:** delete the three `dataset_*.csv` files.

## 5. Task groups

### TG-01 — variant builder   [size: M]   [satisfies: FR-001, FR-002, FR-003, FR-004, FR-006]
- **Objective:** emit the three variants with conflict-drop counts printed.
- **Inputs:** `labels_sacc.csv`; `audit_resolver_errors.csv`; requirements §7.
- **Outputs:** `dataset_*.csv`; the summary lines in stdout.
- **Acceptance:** `carbon_only` contains exactly one distinct value in `categories`; conflict
  counts printed for all three variants.
- **Verify:** `python analysis/sacc/scripts/03_splits.py`
- **Depends on:** 021 TG-02
- [x] complete — 271 / 156 / 144 structures; 25 / 3 / 0 conflicts dropped

### TG-02 — confound probe as a comparator   [size: S]   [satisfies: FR-007, FR-008]
- **Objective:** `plate_prior` predicts the training prevalence of the row's source category
  and touches no molecular feature.
- **Inputs:** `dataset_*.csv`, `splits_*.csv`.
- **Outputs:** `plate_prior` rows in `metrics_pooled.csv`.
- **Acceptance:** present on every split of `merged_as_published`; skipped with a printed
  reason on the single-category variants.
- **Verify:** `python -c "import pandas as pd; d=pd.read_csv('analysis/sacc/out/metrics_pooled.csv'); print(d[d.model=='plate_prior'])"`
- **Depends on:** TG-01, 023 TG-01
- [x] complete — AUROC 0.767 / 0.762 / 0.762 on random / scaffold / class

### TG-03 — scope guard in the audit   [size: S]   [satisfies: FR-010]
- **Objective:** audit exits non-zero while the modelling table carries off-scope rows.
- **Inputs:** `02_audit_labels.py`.
- **Outputs:** check A4.
- **Acceptance:** A4 FAILs on `labels_sacc.csv` (all four plates) and PASSes on
  `dataset_carbon_only.csv`.
- **Verify:** `python analysis/sacc/scripts/02_audit_labels.py; echo $?`
- **Depends on:** TG-01
- [x] complete — A4 FAIL with `off_scope_rows: 192`
- **Note:** A4 currently runs only against `labels_sacc.csv`. Pointing it at the emitted
  variant is TG-06.

### TG-04 — verdict memo   [size: M]   [satisfies: FR-009, FR-011]
- **Objective:** state whether 0.753 is upheld, superseded or withdrawn, with the CI comparison.
- **Inputs:** `metrics_pooled.csv`, `metrics_dmpnn.csv`, `leakage_report.csv`.
- **Outputs:** `analysis/sacc/VERDICT.md`.
- **Acceptance:** contains the plate-prior vs best-structural-model CI comparison and one
  explicit verdict sentence.
- **Verify:** human read; cited by spec 026.
- **Depends on:** TG-02, 024 TG-02
- [ ] complete — **awaiting the D-MPNN run**

### TG-05 — under-power flag   [size: S]   [satisfies: NFR-003, edge case "positives < 20"]
- **Objective:** any variant with < 20 positives is flagged in the metrics table so no point
  comparison is drawn from it.
- **Inputs:** `dataset_*.csv`.
- **Outputs:** an `underpowered` boolean column in `metrics_pooled.csv`.
- **Acceptance:** `carbon_only_strict` (18 positives) is flagged; `carbon_only` (20) is at the
  boundary and flagged as such.
- **Verify:** column present and correct for all three variants.
- **Depends on:** TG-01
- [ ] complete — **not started**

### TG-06 — audit the emitted variant, not just the raw table   [size: S]   [satisfies: NFR-001, NFR-002]
- **Objective:** run checks A1/A4/A6 against `dataset_carbon_only.csv` and require PASS.
- **Inputs:** `02_audit_labels.py`.
- **Outputs:** a `--table` argument; a second invocation in the pre-merge gate.
- **Acceptance:** `02_audit_labels.py --table dataset_carbon_only.csv` exits 0.
- **Verify:** that exact command.
- **Depends on:** TG-01, TG-03
- [ ] complete — **not started; this is the gate that closes the spec**

### TG-07 — answer the four open questions   [size: S]
- **Objective:** resolve requirements §14 with the user; record each answer as an ADR.
- **Acceptance:** no open question remains material (R7).
- **Depends on:** user
- [ ] complete — **blocked on user input**

## 6. Coverage check

| Requirement | Task group(s) |
|---|---|
| FR-001, FR-002, FR-003, FR-004, FR-006 | TG-01 |
| FR-005 | TG-01 (`merged_as_published` variant) |
| FR-007, FR-008 | TG-02 |
| FR-009, FR-011 | TG-04 |
| FR-010 | TG-03, TG-06 |
| FR-012 | deferred by design; guaranteed by TG-01's variant mechanism |
| NFR-001, NFR-002 | TG-06 |
| NFR-003 | TG-05, 024 TG-01 |
| NFR-004 | 024 TG-01 |
| CON-001 | TG-01, TG-03 |
| CON-004 | TG-01 (conflict counts printed) |
| CON-002 | TG-01, TG-05 |
| CON-003 | TG-01 |

Orphan requirements: none · Orphan task groups: none

## 7. Parallelization
- Independent: TG-05, TG-06 can proceed while TG-04 waits on the D-MPNN run.
- Strictly sequential: TG-01 → TG-02 → TG-04; TG-01 → TG-03 → TG-06.
- TG-07 is on the user's critical path and gates approval of this spec, not its code.

## 8. Risks

| Risk | Likelihood | Impact | Mitigation | Early signal |
|---|---|---|---|---|
| Carbon-only has too few positives (20) to support any claim | **high** | high — the *S. cerevisiae* result may reduce to a limitations paragraph | report intervals only; TG-05 flag; open question 2 puts the call to the user | CI width on AUPRC exceeds the point estimate (already true: 0.274 [0.169, 0.479]) |
| Dropping 25 conflicted structures removes real signal | medium | medium | `merged_as_published` retains the comparison; the count is published | carbon prevalence shifts materially after the drop (it does not: 0.146 → 0.128) |
| The user intended the merged target all along | medium | medium — reframing, not rework | the variant mechanism supports it; it needs a name and a plate-prior comparator | open question 1 |
| Reviewers read the correction as the whole paper collapsing | medium | high | scope the finding: it concerns the *S. cerevisiae* transfer probe, and the *P. putida* headline is a separate table with its own audit still pending | — |
| The same merge exists in the *E. coli* and *P. putida* tables | **unknown — check immediately** | **high** | spec 027 extends `01_build_label_table.py`'s provenance recovery to both | `Data/ecoli/` supplementary files list plate sections |

## 9. Rollout
- Feature flag: n/a.
- Staged enablement: `carbon_only` becomes the default variant for every reported
  *S. cerevisiae* number once TG-06 passes.
- Monitor: audit exit code; `plate_prior` row present in every metrics table.
- Rollback trigger: TG-06 cannot be made to pass — meaning the variant still carries
  conflicts or off-scope rows, in which case no *S. cerevisiae* metric is reported at all.

## Not now (deferred, with the trigger to revive)

| Deferred | Why | Revive when |
|---|---|---|
| Multi-task D-MPNN over carbon / nitrogen / P-S heads | uses all 363 rows and is the scientifically interesting version; but 20 carbon positives remain the binding constraint and it adds an unvalidatable tuning surface this cycle | the carbon set exceeds ~60 positives, or a reviewer asks for it |
| `nitrogen_only` / `ps_only` targets | outside mission scope, though each has more positives (44, 65) than carbon | user answers open question 3 yes |
| Pooling *S. cerevisiae* with *P. putida* and *E. coli* into one organism-indicator model | would quadruple n, but organism is exactly the variable the structure-only model cannot see | roadmap F3.2 transfer evaluation is done and the bound is known |
