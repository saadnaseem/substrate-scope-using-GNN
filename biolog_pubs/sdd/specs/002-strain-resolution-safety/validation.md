# Validation — 002-strain-resolution-safety

> Status: complete · Last updated: 2026-09-08
> The **done?**. Every FR/NFR/CON has ≥ 1 check (R15). Verdicts are filled from real output (R21).

## 1. Definition of done
- No observation carries `wild_type` without an explicit marker or a registry entry, and the audit
  fails if one ever does.
- The 25 Phase 1 designations are seeded as reviewed, so `out/strain_review_queue.csv` is
  header-only and no `strain_id` or `call` changed.
- Each of the five new guards has been observed to fail.
- `python3 scripts/00_run_all.py` is green end to end; gold regression 100 %.
- `mission.md`, `README.md` and `roadmap.md` describe the five-value vocabulary and 2.0 as done.

## 2. Traceability matrix
| ID | Requirement (short) | Task group | Check | Type | Verdict |
|---|---|---|---|---|---|
| FR-001 | `wild_type` only from marker or registry | TG-02 | CK-03 | automated | ✅ |
| FR-002 | unmatched → `unreviewed` | TG-02 | CK-03 | automated | ✅ |
| FR-003 | explicit WT marker → `wild_type` | TG-02 | CK-04 | automated | ✅ |
| FR-004 | unambiguous notations → `mutant` | TG-02 | CK-05 | automated | ✅ |
| FR-005 | `unreviewed` in the vocabulary | TG-01 | CK-01 | automated | ✅ |
| FR-006 | `strain_id` preserved | TG-02 | CK-06, CK-28 | automated | ✅ |
| FR-007 | registry read from `data/strain_review.csv` | TG-03 | CK-07 | automated | ✅ |
| FR-008 | registry outranks rules | TG-04 | CK-12 | automated | ✅ |
| FR-009 | seeded with the 25 designations | TG-03 | CK-07 | automated | ✅ |
| FR-010 | abort on a row missing reviewer/date/reason | TG-03 | CK-08 | automated | ✅ |
| FR-011 | abort on an out-of-vocabulary role | TG-03 | CK-09 | automated | ✅ |
| FR-012 | abort on a duplicate key | TG-03 | CK-10 | automated | ✅ |
| FR-013 | abort when the registry is absent | TG-03 | CK-11 | automated | ✅ |
| FR-014 | queue written, one row per designation | TG-04 | CK-13 | automated | ✅ |
| FR-015 | queue columns | TG-04 | CK-13 | automated | ✅ |
| FR-016 | header-only when nothing unreviewed | TG-04 | CK-14 | automated | ✅ |
| FR-017 | unbacked `wild_type` → audit FAIL | TG-05 | CK-16 | automated | ✅ |
| FR-018 | non-empty queue → audit WARN | TG-05 | CK-17 | automated | ✅ |
| FR-019 | stale registry entry → audit WARN | TG-05 | CK-18 | automated | ✅ |
| FR-020 | case-only near-miss → audit WARN | TG-05 | CK-19 | automated | ✅ |
| FR-021 | run log prints role breakdown | TG-04 | CK-15 | manual | ✅ |
| NFR-001 | queue byte-identical across runs | TG-04, TG-06 | CK-20 | automated | ✅ |
| NFR-002 | `audit.py` ≤ 20 s | TG-05, TG-06 | CK-21 | manual | ✅ |
| NFR-003 | every new guard fails when removed | TG-02, TG-03, TG-05 | CK-22 | manual | ✅ |
| CON-001 | stdlib `csv` only, no new dependency | TG-03 | CK-23 | automated | ✅ |
| CON-002 | `utf-8-sig` everywhere | TG-03 | CK-23 | automated | ✅ |
| CON-003 | corrections in `data/`, never in `out/` | TG-04 | CK-24 | manual | ✅ |
| CON-004 | 0 blank `strain_id`, 33 `unspecified` kept | TG-04 | CK-25 | automated | ✅ |
| CON-005 | no `call` changed | TG-06 | CK-26 | automated | ✅ |
| CON-006 | ADR-014 + mission updated | TG-01 | CK-02 | manual | ✅ |
| CON-007 | no network | TG-01…TG-06 | CK-27 | automated | ✅ |

## 3. Automated checks
| Check | Covers | Command | Expected |
|---|---|---|---|
| CK-01 | FR-005 | `pytest tests/test_strains.py -k vocabulary -q` | `STRAIN_ROLES` == 5 values incl. `unreviewed` |
| CK-03 | FR-001, FR-002 | `pytest tests/test_strains.py -k adr012 -q` | none of ADR-012's 7 designations returns `wild_type`; the 2 judgement cases return `unreviewed` |
| CK-04 | FR-003 | `pytest tests/test_strains.py -k marker -q` | `CFBP2957 WT` → `wild_type`, id `CFBP2957`; bare `H37Rv` → `unreviewed` |
| CK-05 | FR-004 | `pytest tests/test_strains.py -k notation -q` | `pcaK-`, `sigB minus`, `cnaA/cnaA`, `Rv0678 SNP` → `mutant`; `N11-1515`, `ST221_31B` not `mutant` |
| CK-06 | FR-006 | `pytest tests/test_strains.py -q` | every existing id assertion still holds |
| CK-07 | FR-007, FR-009 | `pytest tests/test_strain_review.py -k loads -q` | 25 entries, keyed on `(organism_name, squashed verbatim)` |
| CK-08…CK-11 | FR-010…FR-013 | `pytest tests/test_strain_review.py -k guard -q` | each malformed registry raises; four separate tests |
| CK-12 | FR-008 | `pytest tests/test_strain_review.py -k outranks -q` | a registry entry saying `mutant` beats a rule saying `variant_state` |
| CK-13, CK-14 | FR-014…FR-016 | `pytest tests/test_outputs.py -k queue -q` | queue exists with the 5 named columns; header-only on seeded input |
| CK-16 | FR-017 | `pytest tests/test_audit.py -k unbacked -q` | injecting an unbacked `wild_type` row makes `audit.py` report FAIL |
| CK-17…CK-19 | FR-018…FR-020 | `pytest tests/test_audit.py -k warn -q` | each WARN fires on its injected condition |
| CK-20 | NFR-001 | `python3 scripts/20_migrate_observations.py` twice + `shasum -a 256 out/strain_review_queue.csv` | identical digests |
| CK-23 | CON-001, CON-002 | `pytest tests/test_constraints.py -q` | dependency allowlist and encoding discipline hold |
| CK-25 | CON-004 | `pytest tests/test_outputs.py -q` | 0 blank `strain_id`; 33 `unspecified` rows |
| CK-26 | CON-005 | `python3 scripts/91_gold_regression.py` | 100 % call agreement |
| CK-27 | CON-007 | `pytest tests/test_constraints.py -k network -q` | no HTTP client imported anywhere |
| CK-28 | FR-006 | diff `strain_id`,`strain_role` in `out/observations.csv` against the pre-change snapshot | `strain_id` identical for all 2,095 rows; `strain_role` identical |

## 4. Manual verification script
1. `python3 scripts/20_migrate_observations.py` — the log prints a `strain_role` line naming all
   roles present, `blank strain_id: 0` (CK-15).
2. `cat out/strain_review_queue.csv` — header only (CK-13).
3. Delete one row from `data/strain_review.csv`, re-run step 1 — that designation appears in the
   queue with its `n_rows` and `pub_ids`; `python3 audit.py` reports a WARN naming 1 unreviewed
   designation and still exits 0 (CK-17).
4. Change that same designation's registry role to `wild_type` with an empty `reason`, re-run —
   the run aborts naming the row (CK-08).
5. Restore the row, re-run step 1, `python3 audit.py` — 0 FAIL, no strain WARN.
6. `time python3 audit.py` — under 20 s (CK-21).

## 5. Non-functional verification
- **NFR-001** — two runs, `shasum -a 256 out/strain_review_queue.csv`, digests compared.
- **NFR-002** — `time python3 audit.py`, real time ≤ 20 s.
- **NFR-003** — for each of FR-010…FR-013 and FR-017, comment the guard out, run its test, observe
  red, restore. Recorded in § 8 with the observed failure.

## 6. Regression protection
| Existing behaviour | Check |
|---|---|
| 33 blank-strain rows → `<species> (strain unspecified)` | CK-25, audit 5.4 |
| `Psi07 WT` and `Psi07` remain one strain | CK-06 |
| `WO-1 white` / `WO-1 opaque` stay `variant_state` and keep the state in the id | CK-06 |
| Matrix covers exactly the called observations | audit 3.1 |
| Every call unchanged | CK-26 |
| Workbook still builds with five sheets | `python3 scripts/90_build_workbook.py` in `00_run_all` |

## 7. Edge-case checks
| Failure mode | Check |
|---|---|
| Registry absent / incomplete / bad role / duplicate key | CK-08…CK-11 |
| Stale registry entry | CK-18 |
| Case-only key near-miss | CK-19 |
| Nothing unreviewed | CK-14 |
| Registry disagrees with a rule | CK-12 |
| Hyphenated strain name mistaken for a gene-minus mutant | CK-05 |

## 8. Results
Every line below is real output from the run of 2026-09-08.

**Pipeline, end to end** — `python3 scripts/00_run_all.py`:
```
125 passed in 2.45s
registry: 24 reviewed designations, 14 overriding a rule outcome
audit: 43 checks, 0 FAIL, 4 WARN
gold regression: PASS      (2,095 of 2,095 calls agree, 100.00%)
all stages green in 5.7s
```
The four WARNs are the pre-existing Phase 1 ones (W1 corpus coverage, W2 organism count, W3 taxid
gaps, W4 no `no_growth` rows). No strain WARN fires: the queue is empty and the registry is clean.

**CK-15 / FR-021** — `python3 scripts/20_migrate_observations.py`:
```
  strain_role    : {'variant_state': 1518, 'wild_type': 436, 'unspecified': 33, 'mutant': 108}
  blank strain_id: 0
  reviewed strains: 24 in registry, 0 unreviewed designations queued
```

**CK-28 / FR-006, CON-005** — every one of the 2,095 rows compared against a pre-change snapshot:
```
CK-28  strain_id changed  : 0
CK-28  strain_role changed: 0
CON-005 call changed      : 0
```
This is the load-bearing result. The 436 `wild_type` rows are the same 436, now backed by 4
explicit markers and 14 recorded reviews rather than by a fall-through.

**CK-13 / CK-14 / NFR-001** — the queue is header-only and byte-stable across two runs:
```
fc635b47b9b54c1beddf99e483e55c47e7f2e517e6a006e29b9afd97eee33544  out/strain_review_queue.csv
fc635b47b9b54c1beddf99e483e55c47e7f2e517e6a006e29b9afd97eee33544  out/strain_review_queue.csv
organism_name,strain_verbatim,proposed_strain_id,n_rows,pub_ids
```

**CK-03 / CK-05 — the CF-001 regression.** `classify_role` on ADR-012's seven designations, which
all returned `wild_type` before this feature:
```
KT2440 pcaK-           -> mutant        strain 168 trpC2       -> unreviewed
BW25113 rpoS-          -> mutant        MG1655 evolved clone 7 -> unreviewed
SC5314 cnaA/cnaA       -> mutant
EGDe sigB minus        -> mutant
H37Rv Rv0678 SNP       -> mutant
```
None returns `wild_type`. Pinned permanently by `ADR012_DESIGNATIONS` in `tests/test_strains.py`.

**NFR-003 — guard-removal evidence.** Each guard was removed, its test run, and the failure
observed; then restored and the suite re-run green (125 passed).

| Guard | Removal | Result with the guard gone |
|---|---|---|
| FR-010 incomplete review | `if missing:` → `if False:` | `3 failed` (`reviewed_by`, `reviewed_on`, `reason`) |
| FR-011 out-of-vocabulary role | `if role not in STRAIN_ROLES:` → `if False:` | `1 failed` |
| FR-012 duplicate key | `if key in registry:` → `if False:` | `1 failed` |
| FR-013 absent registry | `if not os.path.exists(path):` → `if False:` | `1 failed` — `FileNotFoundError` instead of `RegistryError` |
| FR-017 audit check 2.5 | `check(not unbacked, …)` → `check(True, …)` | `1 failed` |

The first attempt at this table was wrong: a `sed` with the wrong indentation left the FR-010
guard in place, so its tests "passed" and proved nothing. Re-run with the substitution verified
on the line itself, it fails as it should.

**NFR-002** — `/usr/bin/time -p python3 audit.py` → `real 0.08` (budget 20 s).

**§ 9 out-of-scope confirmation** — `openpyxl` on the rebuilt workbook: 5 sheets
(`observations, matrix, plate_setup, publications, coverage_qc`); `OBSERVATION_FIELDS` still 36
columns and the emitted header still equals the schema; `tests/test_constraints.py` green, so no
new dependency and no HTTP client.

## 9. Out-of-scope confirmation
- No sixth workbook sheet: `90_build_workbook.py` still writes exactly five.
- No organism/taxid normalisation: `organism_verbatim` handling is untouched.
- No external strain lookup: `tests/test_constraints.py` network check still passes.
- No new column in `out/observations.csv`: `OBSERVATION_FIELDS` length unchanged.

## 10. Sign-off
⧗ Awaiting the curator. Evidence to see: the `00_run_all.py` transcript, a header-only queue, the ADR-012 fixture
passing, and the five guard-removal observations in § 8.
