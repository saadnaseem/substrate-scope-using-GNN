# Plan — 025-sacc-smiles-resolution-qc

> Status: draft · Last updated: 2026-09-08

## 1. Approach
A single QC script runs four deterministic structural checks over any organism's label table
and emits a per-row work list. Corrections live in a checked-in `errata_<organism>.csv` that
the build script applies as a layer on top of the resolver output; the QC script re-runs after
the errata and gates on a 2% structure-level error rate. No network call happens at build time.

- **Rationale.** The error is in a semantic judgement (which structure is this name?), so it
  belongs in a versioned declarative file, exactly as `pm_mining` puts semantic judgements in
  per-table JSON specs and keeps code mechanical. The script's job is to find the errors, not
  to guess the fixes.
- **Rejected alternative — re-prompt an LLM for the failures.** Forbidden by CON-001: the
  errors are all at self-reported confidence 0.9, so the resolver has no signal that would let
  it correct itself, and a second LLM pass would produce unauditable churn.
- **Rejected alternative — a live PubChem lookup in the build.** Breaks NFR-005 determinism
  and makes a cold reproduction depend on an external service's availability.

## 2. Constitution compliance
- Conforms to mission P2/P3, `tech-stack.md` §3 (provenance columns), ADR-006 (flat CSV).
- Deviation: **none.** ADR-011 records the errata-layer design.

## 3. Files to touch

| Action | Path | Reason |
|---|---|---|
| create | `analysis/sacc/scripts/07_resolution_qc.py` | FR-001…FR-005, FR-009…FR-011 |
| create | `analysis/sacc/errata_sacc.csv` | FR-006 |
| create | `analysis/sacc/errata_ecoli.csv`, `errata_putida.csv` | FR-010 |
| create | `analysis/sacc/out/resolution_qc_<organism>.csv`, `resolution_qc_summary.json` | reports |
| modify | `analysis/sacc/scripts/01_build_label_table.py` | FR-007, FR-008 |
| modify | `analysis/sacc/scripts/02_audit_labels.py` | tighten A2 to consume the QC verdict |
| modify | `sdd/product/decisions.md` | ADR-011 |

## 4. Data & contract changes
- **Schema delta:** `labels_*.csv` gains `smiles_corrected` (bool) and `errata_reason` (str).
- **Migration plan:** the errata layer is additive; an empty errata file reproduces today's
  behaviour exactly, so the change is safe to land before any correction is adjudicated.
- **Backwards compatibility:** `Data/Data with SMILES/*` is never modified (CON-003).
- **Rollback plan:** delete the errata files; the build falls back to raw resolver output.

## 5. Task groups

### TG-01 — the four structural checks   [size: M]   [satisfies: FR-001, FR-002, FR-003, FR-004, FR-011]
- **Objective:** shared-structure, InChIKey-skeleton, formula and stereo-loss checks over a
  label table, emitting a per-row work list.
- **Inputs:** `labels_sacc.csv`; requirements §7.
- **Outputs:** `07_resolution_qc.py`, `resolution_qc_sacc.csv`.
- **Acceptance:** the 15 already-known shared structures appear, each with its flag and
  contributing names.
- **Verify:** `python analysis/sacc/scripts/07_resolution_qc.py --organism sacc`
- **Depends on:** 021 TG-02
- [ ] complete — **not started.** The shared-structure check alone already exists inside
  `02_audit_labels.py` (check A2) and produced the 15-row work list; TG-01 generalises it and
  adds the other three checks.

### TG-02 — errata layer in the build   [size: S]   [satisfies: FR-006, FR-007, FR-008]
- **Objective:** apply `errata_<organism>.csv` after the resolver output; record which rows
  changed; abort on a stale or unparseable entry.
- **Inputs:** `01_build_label_table.py`; the errata schema in requirements §7.
- **Outputs:** two new columns; the abort paths.
- **Acceptance:** an empty errata file leaves the label table byte-identical.
- **Verify:** run with an empty errata, diff `manifest_01.json` digests against the current run.
- **Depends on:** TG-01
- [ ] complete — **not started**

### TG-03 — confidence-vs-error measurement   [size: S]   [satisfies: FR-005]
- **Objective:** report the resolver's `Confidence` distribution against the observed flag rate.
- **Acceptance:** a two-column table in `resolution_qc_summary.json`.
- **Verify:** the summary contains it.
- **Depends on:** TG-01
- [ ] complete — **not started.** Expected finding, from the errors already seen: every one is
  at confidence 0.9, so the field is uninformative and should not be used as a filter.

### TG-04 — extend to *E. coli* and *P. putida*   [size: S]   [satisfies: FR-010]
- **Objective:** `--organism ecoli|putida|all`.
- **Inputs:** `Data/Data with SMILES/activity_ecoli.xlsx`, `activity_putida.csv`.
- **Acceptance:** a work list for each; the *P. putida* table has no `Compound` column, so
  FR-001 degrades to duplicate-structure detection there and that limitation is printed.
- **Verify:** `python analysis/sacc/scripts/07_resolution_qc.py --organism all`
- **Depends on:** TG-01
- [ ] complete — **not started.** Preliminary probe already run: *E. coli* has 28
  contradictory-label structures of 211 and 21 structures shared by more than one name;
  *P. putida* has 7 contradictory of 233.

### TG-05 — adjudicate the flagged structures   [size: L]   [satisfies: FR-006, NFR-001, NFR-003]
- **Objective:** a human resolves each flagged row against PubChem/ChEBI and fills the errata.
- **Acceptance:** structure-level error rate ≤ 2%; every correction has a resolving source URL.
- **Depends on:** TG-01, TG-04, **and a decision on who adjudicates** (requirements §14 Q1)
- [ ] complete — **blocked on user input. This is the only step in Phase S that cannot be
  automated, and it gates the `carbon_only_strict` headline.**

### TG-06 — gate on the error rate   [size: S]   [satisfies: FR-009]
- **Objective:** non-zero exit above 2%; wire into the pre-merge gate.
- **Depends on:** TG-01, TG-05
- [ ] complete — **not started**

## 6. Coverage check

| Requirement | Task group(s) |
|---|---|
| FR-001…FR-004, FR-011 | TG-01 |
| FR-005 | TG-03 |
| FR-006 | TG-02, TG-05 |
| FR-007, FR-008 | TG-02 |
| FR-009 | TG-06 |
| FR-010 | TG-04 |
| NFR-001, NFR-003 | TG-05 |
| NFR-002 | TG-01 |
| NFR-004 | TG-01, TG-04 |
| NFR-005 | TG-02 |
| CON-001…004 | TG-02, TG-05 |
| CON-002 | TG-02 |

Orphan requirements: none · Orphan task groups: none

## 7. Parallelization
- Independent: TG-03, TG-04 once TG-01 lands.
- Strictly sequential: TG-01 → TG-02 → TG-05 → TG-06.
- TG-05 is the schedule's long pole and is human-bound, so start TG-01/TG-04 immediately to
  put the full work list in front of the adjudicator as early as possible.

## 8. Risks

| Risk | Likelihood | Impact | Mitigation | Early signal |
|---|---|---|---|---|
| Adjudication is slower than the December deadline allows | **high** | high | `carbon_only_strict` already excludes the flagged structures, so a headline can be reported without adjudication — at the cost of dropping to 18 positives | the work list exceeds ~40 rows across organisms |
| A "correction" breaks a legitimate salt/anomer form | medium | medium | CON-004; every suppression needs an explicit errata entry with a reason, so nothing is silently normalised | a flag is suppressed with reason `confirmed correct` and no source |
| The *E. coli* error rate is worse than *S. cerevisiae*'s | medium | medium | TG-04 measures it before any *E. coli* number is reported | 28 contradictions already observed |
| The *P. putida* table lacks compound names, so FR-001 cannot run | **certain** | medium | recover names by re-deriving `activity_putida.csv` from `GNN_manuscript /raw data_manuscript/biolog and fitness activity data in putida.xlsx`, which is spec 027 TG-01 | the file has only `SMILES,ACTIVITY` |
| Fixing structures changes the splits and therefore every metric | certain | medium | 023's splits are cheap to regenerate; the digest manifest makes the change visible rather than silent | split digests change |

## 9. Rollout
- Feature flag: n/a. An empty errata file is a no-op, so TG-02 can land before TG-05.
- Staged enablement: `carbon_only_strict` is the variant that already honours the flags;
  once TG-05 completes, `carbon_only` and `carbon_only_strict` should converge.
- Monitor: `07_resolution_qc.py` exit code in the pre-merge gate.
- Rollback trigger: an errata entry is shown to be wrong — revert that row, do not revert the
  layer.
