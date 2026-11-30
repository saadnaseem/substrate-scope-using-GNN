# Plan — 002-strain-resolution-safety

> Status: approved · Approved by: curator (2026-09-08) · Last updated: 2026-09-08
> The **how & in what order**. Every task group cites requirement IDs (R15).

## 1. Approach
Keep `pmcurate/strains.py`'s ordered-rule shape and change two things: the fall-through returns
`unreviewed` instead of `wild_type`, and a hand-maintained registry is consulted ahead of the
rules. `resolve()` gains a `registry` parameter, loaded once per run by its single call site.
The queue is an aggregation written by the migration script, not a side effect of the resolver —
so the resolver stays a pure function and is unit-testable without files.

- **Rationale:** the registry is the same "semantic judgement in a reviewable, versioned file"
  seam as `data/readout_classes.json` (ADR-010), and this tree has no other correction mechanism
  (tech-stack § 13). Reusing that shape means the curator learns nothing new.
- **Rejected alternative:** a `reviewed` boolean column inside `out/observations.csv`. It would put
  a human judgement in a generated file, which CON-003 forbids, and it would be lost on
  `rm -rf out/`.
- **Rejected alternative:** resolving strain identity against an external register (BacDive,
  StrainInfo). Out of scope by CON-007 and mission § 9, and it answers a different question —
  whether the string is a *known* strain, not whether a human has judged its role.

## 2. Constitution compliance
- Conforms on language (3.13, stdlib `csv`), data layer (CSV, `utf-8-sig`), directory layout,
  logging (per-stage counts), testing (pytest + assertion audit + gold regression), and § 12's
  budgets.
- **Vocabulary deviation:** ADR-009 fixed `strain_role` at four values; this feature adds a fifth.
  Authorised by **ADR-014**, appended before implementation, which also names the `mission.md`
  § 6 / § 10 edits that TG-01 carries out (CON-006).
- **Deviation, R17:** `requirements.md` is ~1,550 words against the ~1,200 bar. Recorded rather
  than resolved by splitting: the only clean split would move the audit enforcement
  (FR-017…FR-021) into its own spec, shipping a mechanism whose guarantee nothing checks. The
  overage is 21 EARS lines, not prose.
- No new dependency, so no dependency ADR.

## 3. Files to touch
| Action | Path | Reason |
|---|---|---|
| modify | `pmcurate/strains.py` | fifth role, marker rules, registry lookup, `resolve` signature |
| modify | `pmcurate/paths.py` | `STRAIN_REVIEW`, `STRAIN_REVIEW_QUEUE` |
| modify | `pmcurate/schema.py` | docstring only — validation reads `STRAIN_ROLES`, so it widens itself |
| modify | `scripts/20_migrate_observations.py` | load the registry, aggregate and write the queue, count `unreviewed` |
| modify | `audit.py` | checks 2.5 (FAIL) and W5–W7 (WARN) |
| modify | `tests/test_strains.py` | replace the test that asserts the defect; add the ADR-012 fixture |
| modify | `tests/test_outputs.py` | queue shape and backing over the real output |
| modify | `tests/test_audit.py` | fault-inject the new FAIL check |
| modify | `README.md` | the five role values and what `unreviewed` means to a reader |
| modify | `sdd/product/mission.md` | § 6 metric wording, § 10 glossary (CON-006) |
| modify | `sdd/product/roadmap.md` | feature 2.0 status, changelog |
| create | `data/strain_review.csv` | the review record, seeded with the 25 Phase 1 designations |
| create | `tests/test_strain_review.py` | registry guards, one negative test each |
| generated | `out/strain_review_queue.csv` | FR-014; header-only when nothing is unreviewed |

## 4. Data & contract changes
- **Vocabulary delta:** `STRAIN_ROLES` gains `unreviewed`. No column added, none renamed, so the
  workbook's five sheets and every existing join are unchanged.
- **Signature delta:** `strains.resolve(verbatim, organism)` → `resolve(verbatim, organism,
  registry=None)`. `registry=None` behaves as an empty registry, so every existing unit test keeps
  compiling and the rules are testable in isolation.
- **Migration:** none. `out/` is regenerated from the pilot CSV; no stored data is mutated.
- **Backwards compatibility:** with the 25 designations seeded, every `strain_id` and every
  `strain_role` in `out/observations.csv` is expected to be unchanged — that is CK-11's assertion,
  not an assumption.
- **Rollback:** `rm -rf out/ && python3 scripts/00_run_all.py`. Reverting the feature means
  reverting `strains.py`; `data/strain_review.csv` is inert without it.

## 5. Task groups
Order: contract → resolver → registry → wiring → checks → rebuild.

### TG-01 — Fifth role and the constitution amendment   [size: S]   [satisfies: FR-005, CON-006]
- **Objective:** `unreviewed` exists in the vocabulary and in the documents that define it.
- **Inputs:** ADR-014; `pmcurate/strains.py`; `mission.md` § 6, § 10; `README.md` § roles.
- **Outputs:** `strains.UNREVIEWED`, 5-tuple `STRAIN_ROLES`, updated
  `test_FR_011_strain_role_vocabulary`, `mission.md`, `README.md`.
- **Acceptance:** `STRAIN_ROLES` has five members; `mission.md` § 10 and `README.md` name all
  five; `schema.validate_row` accepts an `unreviewed` row and still rejects `knockout`.
- **Verify:** `python3 -m pytest tests/test_strains.py tests/test_schema.py -q`
- **Depends on:** —
- [x] complete

### TG-02 — `wild_type` becomes earned   [size: M]   [satisfies: FR-001, FR-002, FR-003, FR-004, FR-006, NFR-003]
- **Objective:** the fall-through returns `unreviewed`; explicit markers and unambiguous mutant
  notations are positive determinations.
- **Inputs:** `pmcurate/strains.py`; ADR-012's seven designations; `tests/test_strains.py`.
- **Outputs:** rewritten `classify_role`, new marker/notation patterns, replaced
  `test_FR_011_wild_type_default`, an ADR-012 seven-case fixture, `strain_id` stability tests.
- **Acceptance:** none of ADR-012's seven returns `wild_type`; five of them return `mutant`;
  `strain 168 trpC2` and `MG1655 evolved clone 7` return `unreviewed`; `CFBP2957 WT` returns
  `wild_type` with `strain_id` `CFBP2957`; a bare `H37Rv` returns `unreviewed`.
- **Verify:** `python3 -m pytest tests/test_strains.py -q`
- **Depends on:** TG-01
- [x] complete

### TG-03 — The review registry and its guards   [size: M]   [satisfies: FR-007, FR-009, FR-010, FR-011, FR-012, FR-013, CON-001, CON-002, NFR-003]
> **Measured during the group:** 24 keyed designations, not 25 — the 25th distinct row is the
> *M. bovis* blank, which is rule-determined `unspecified` and unkeyable. FR-009 amended.
- **Objective:** a seeded, validated registry file and a loader that aborts rather than tolerating
  a half-filled review.
- **Inputs:** the 25 designations measured from `out/observations.csv`; `data/readout_classes.json`
  as the precedent; `pmcurate/paths.py`.
- **Outputs:** `data/strain_review.csv` (25 rows), `paths.STRAIN_REVIEW`,
  `strains.load_review_registry`, `tests/test_strain_review.py`.
- **Acceptance:** the 25 rows load; each of the four malformed cases (missing file, missing
  `reason`/`reviewed_by`/`reviewed_on`, bad role, duplicate key) raises, and each has its own test.
- **Verify:** `python3 -m pytest tests/test_strain_review.py -q`
- **Depends on:** TG-02
- [x] complete

### TG-04 — Wiring and the review queue   [size: M]   [satisfies: FR-008, FR-014, FR-015, FR-016, FR-021, NFR-001, CON-003, CON-004]
- **Objective:** the migration consults the registry and publishes the queue deterministically.
- **Inputs:** `scripts/20_migrate_observations.py:89`; TG-03's loader.
- **Outputs:** `resolve(..., registry)` applied at the call site, queue aggregation and writer,
  per-role counts in the run log, `out/strain_review_queue.csv`.
- **Acceptance:** the run prints a `strain_role` breakdown; the queue is header-only on seeded
  input; two consecutive runs give the same SHA-256; blank `strain_id` count stays 0.
- **Verify:** `python3 scripts/20_migrate_observations.py` twice, `shasum -a 256` on the queue
- **Depends on:** TG-03
- [x] complete

### TG-05 — Standing audit checks   [size: M]   [satisfies: FR-017, FR-018, FR-019, FR-020, NFR-002, NFR-003]
- **Objective:** the guarantee is enforced on every build, and each new check has been seen to
  fail.
- **Inputs:** `audit.py` checks 2.4 / 5.4 and the `check()`/`warn()` helpers;
  `tests/test_audit.py`'s injection pattern.
- **Outputs:** check 2.5 (unbacked `wild_type` → FAIL), W5 (queue non-empty), W6 (stale entry),
  W7 (case-only near-miss), an override count in the audit output, fault-injection tests.
- **Acceptance:** `audit.py` exits 0 on the rebuilt tree; injecting an unbacked `wild_type` row
  makes it exit 1; `time` shows ≤ 20 s.
- **Verify:** `python3 audit.py && python3 -m pytest tests/test_audit.py -q`
- **Depends on:** TG-04
- [x] complete

### TG-06 — Full rebuild, regression and status   [size: S]   [satisfies: CON-005, NFR-001, NFR-002]
- **Objective:** the whole pipeline is green, no call changed, and the documents say what shipped.
- **Inputs:** `scripts/00_run_all.py`; `scripts/91_gold_regression.py`; `roadmap.md`.
- **Outputs:** regenerated `out/`, `validation.md` verdicts filled with real output, roadmap 2.0
  marked done, mission metric updated.
- **Acceptance:** every stage of `00_run_all.py` green; gold regression 100 %; audit 0 FAIL.
- **Verify:** `python3 scripts/00_run_all.py`
- **Depends on:** TG-05
- [x] complete

## 6. Coverage check
| Requirement | Task group(s) |
|---|---|
| FR-001, FR-002, FR-003, FR-004, FR-006 | TG-02 |
| FR-005 | TG-01 |
| FR-007, FR-009, FR-010, FR-011, FR-012, FR-013 | TG-03 |
| FR-008, FR-014, FR-015, FR-016, FR-021 | TG-04 |
| FR-017, FR-018, FR-019, FR-020 | TG-05 |
| NFR-001 | TG-04, TG-06 |
| NFR-002 | TG-05, TG-06 |
| NFR-003 | TG-02, TG-03, TG-05 |
| CON-001, CON-002 | TG-03 |
| CON-003, CON-004 | TG-04 |
| CON-005 | TG-06 |
| CON-006 | TG-01 |
| CON-007 | TG-01…TG-06 (no HTTP client imported; `tests/test_constraints.py` already asserts it) |

Orphan requirements: none · Orphan task groups: none

## 7. Parallelization
Strictly sequential: TG-01 → TG-02 → TG-03 → TG-04 → TG-05 → TG-06. Each group changes the
contract the next one reads; there is nothing worth running in parallel in a six-file feature.

## 8. Risks
| Risk | Likelihood | Impact | Mitigation | Early signal |
|---|---|---|---|---|
| A seeded registry row's key does not match the verbatim string in the pilot, so a designation lands in the queue anyway | medium | low | Generate the seed file *from* `out/observations.csv` rather than typing it, then assert an empty queue | queue is non-empty after TG-04 |
| The new gene-minus pattern over-matches a hyphenated strain name (`N11-1515`, `ST221_31B`) and calls a wild type a mutant | medium | high | Require a lowercase gene-like token immediately before the trailing hyphen, and pin every one of today's 25 designations in a test | `strain_role` counts move off 436/108/1518/33 in TG-04 |
| Widening the vocabulary breaks a downstream consumer that assumes four values | low | medium | The matrix carries `strain_role` through as a value, never branches on it; `grep` confirmed the only branch points are audit 2.4 and `schema.validate_row`, both vocabulary-driven | audit 2.4 FAILs |
| The audit's backing check re-implements the resolver and drifts from it | medium | medium | The check calls `strains.classify_role` and the registry loader — it re-derives, never re-encodes | a `wild_type` row FAILs the audit while the migration ran clean |

## 9. Rollout
- Feature flag: none. `registry=None` is the degenerate path, not a flag.
- Monitor: the `strain_role` breakdown in the run log, and the queue row count.
- Rollback trigger: gold regression below 100 %, or any `strain_id` changing → revert
  `strains.py`, `rm -rf out/`, re-run.
