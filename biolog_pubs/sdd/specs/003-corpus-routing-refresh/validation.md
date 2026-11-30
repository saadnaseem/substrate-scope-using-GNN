# Validation — 003-corpus-routing-refresh

> Status: complete · Last updated: 2026-09-08
> Every FR/NFR/CON has ≥ 1 check (R15). Verdicts are filled from real output (R21).

## 1. Definition of done
- `out/corpus_routing.csv` holds one row per `pub_id`, every route from the closed vocabulary, and
  no `oa_fulltext` row whose Europe PMC OA flag is not `Y`.
- The 89 held-but-not-OA papers are in `out/oa_review_queue.csv` and in no fetchable route.
- The identifier-bearing unmatched papers have each been queried once and cached; a warm re-run
  makes 0 requests; the 101 without an identifier were never queried.
- `coverage_qc` still totals 1,078, with every reason code reachable from a route.
- `audit.py` exits 0, gold regression still 100 %, and the roadmap's "383 PMC papers" is replaced
  by the measured `oa_fulltext` count.

## 2. Traceability matrix
| ID | Requirement (short) | Task group | Check | Type | Verdict |
|---|---|---|---|---|---|
| FR-001 | one routing row per `pub_id` | TG-03 | CK-01 | automated | ✅ |
| FR-002 | abort on a row-count mismatch | TG-03, TG-06 | CK-02 | automated | ✅ |
| FR-003 | routing columns | TG-03 | CK-01 | automated | ✅ |
| FR-004 | exactly one route from the vocabulary | TG-02 | CK-03 | automated | ✅ |
| FR-005 | abort on an unknown route | TG-02, TG-06 | CK-04 | automated | ✅ |
| FR-006 | `oa_fulltext` needs `inEPMC=Y` **and** `isOpenAccess=Y` | TG-02, TG-06 | CK-05, CK-12 | automated | ✅ |
| FR-007 | held-but-not-OA → `oa_review_needed` + queue | TG-02, TG-03 | CK-06 | automated | ✅ |
| FR-008 | per-route counts and the OA total printed | TG-03 | CK-07 | manual | ✅ |
| FR-009 | one query per identifier-bearing unmatched paper | TG-04 | CK-08 | manual | ✅ |
| FR-010 | every response cached | TG-01 | CK-09 | automated | ✅ |
| FR-011 | cached query issues no request | TG-01 | CK-09 | automated | ✅ |
| FR-012 | transient bodies uncached | TG-01 | CK-10 | automated | ✅ |
| FR-013 | no identifier → no request | TG-02, TG-04 | CK-11 | automated | ✅ |
| FR-014 | `route_source` records manifest vs refresh | TG-04 | CK-08 | automated | ✅ |
| FR-015 | coverage joins on `pub_id` | TG-05 | CK-13 | automated | ✅ |
| FR-016 | `reason_code` derived from `route` | TG-05 | CK-13 | automated | ✅ |
| FR-017 | vocabulary gains two codes | TG-05 | CK-13 | automated | ✅ |
| FR-018 | abort on an unreachable *declared* code | TG-05 | CK-14 | automated | ✅ |
| FR-019 | unemitted codes marked reserved with their feature | TG-05 | CK-14 | automated | ✅ |
| NFR-001 | 0 requests on a warm re-run | TG-01, TG-04, TG-07 | CK-09, CK-15 | manual | ✅ |
| NFR-002 | routing + coverage byte-identical | TG-03, TG-07 | CK-16 | automated | ✅ |
| NFR-003 | cold refresh ≤ 5 min | TG-04 | CK-17 | manual | ✅ |
| CON-001 | only `oa_fulltext` is ever fetchable | TG-02, TG-06 | CK-12 | automated | ✅ |
| CON-002 | no new dependency | TG-01 | CK-18 | automated | ✅ |
| CON-003 | cache under `../pm_mining/cache/` | TG-01 | CK-19 | automated | ✅ |
| CON-004 | `utf-8-sig` everywhere | TG-03 | CK-18 | automated | ✅ |
| CON-005 | vendor id translated once, in the builder | TG-03, TG-06 | CK-20 | automated | ✅ |
| CON-006 | ADR-015 + roadmap amended | TG-06 | CK-21 | manual | ✅ |
| CON-007 | `coverage_qc` still 1,078 rows | TG-05…TG-07 | CK-22 | automated | ✅ |

## 3. Automated checks
| Check | Covers | Command | Expected |
|---|---|---|---|
| CK-01 | FR-001, FR-003 | `pytest tests/test_outputs.py -k routing -q` | 1,078 rows, unique `pub_id`, the 11 named columns |
| CK-02 | FR-002 | `pytest tests/test_routing.py -k rowcount -q` | a short corpus aborts |
| CK-03 | FR-004 | `pytest tests/test_routing.py -k vocabulary -q` | every fact-combination yields one known route |
| CK-04 | FR-005 | `pytest tests/test_routing.py -k unknown -q` | an unroutable fact set raises |
| CK-05 | FR-006 | `pytest tests/test_routing.py -k oa_requires -q` | `Y/N` never returns `oa_fulltext` |
| CK-06 | FR-007 | `pytest tests/test_outputs.py -k review_queue -q` | queue rows = routing rows routed `oa_review_needed` |
| CK-08 | FR-009, FR-014 | run log + `pytest tests/test_outputs.py -k route_source -q` | `route_source` ∈ {manifest, epmc_refresh}; refresh rows counted |
| CK-09 | FR-010, FR-011, NFR-001 | `pytest tests/test_sources.py -k cache -q` | second call for one query leaves `REQUESTS` unchanged |
| CK-10 | FR-012 | `pytest tests/test_sources.py -k transient -q` | a 503/HTML/empty body writes no cache file |
| CK-11 | FR-013 | `pytest tests/test_routing.py -k no_identifier -q` | routed without a query |
| CK-12 | FR-006, CON-001 | `pytest tests/test_audit.py -k oa_bar -q` | injecting `oa_fulltext` + `is_open_access=N` → audit exit 1 |
| CK-13 | FR-015, FR-016, FR-017 | `pytest tests/test_outputs.py -k reason -q` | every coverage row's code matches its route's mapping |
| CK-14 | FR-018, FR-019 | `pytest tests/test_outputs.py -k reason_vocabulary -q` | every declared-emitted code is reachable; every reserved code names its feature |
| CK-16 | NFR-002 | two runs + `shasum -a 256` on both files | identical digests |
| CK-18 | CON-002, CON-004 | `pytest tests/test_constraints.py -q` | allowlist holds; BOM on both new CSVs; only `sources.py` may fetch |
| CK-19 | CON-003 | `pytest tests/test_sources.py -k cache_location -q` | cache path is under `pm_mining/cache/epmc_search` |
| CK-20 | CON-005 | `pytest tests/test_constraints.py -k manifest -q` | only `05_build_routing.py` reads the manifest |
| CK-22 | CON-007 | `pytest tests/test_outputs.py -q` + `audit.py` 4.1 | 1,078 coverage rows |

## 4. Manual verification script
1. `python3 scripts/05_build_routing.py --no-refresh` — per-route counts print, `oa_fulltext`
   total named, `requests: 0` (CK-07).
2. `python3 scripts/05_build_routing.py` — the refresh runs; the log names how many papers were
   queried and how many re-routed (CK-08).
3. Re-run step 2 — `requests: 0` from cache (CK-15, NFR-001).
4. `head -3 out/oa_review_queue.csv` — the queue names journal, year and license so a human can
   judge (CK-06).
5. `python3 audit.py` — 0 FAIL; section 7 checks present.
6. `time python3 scripts/05_build_routing.py` on a cold cache — under 5 minutes (CK-17).

## 5. Non-functional verification
- **NFR-001** — the request counter printed by the builder, 0 on a warm re-run.
- **NFR-002** — `shasum -a 256 out/corpus_routing.csv out/coverage_qc.csv` across two runs.
- **NFR-003** — `time` on the cold refresh, against the 0.34 s interval and ≤ 235 papers.

## 6. Regression protection
| Existing behaviour | Check |
|---|---|
| `coverage_qc` holds exactly one row per publication | audit 4.1, CK-22 |
| `extracted` agrees with which papers have observations | audit 4.4 |
| Observations, matrix and calls untouched | gold regression, audit 3.x |
| Workbook still builds five sheets | `90_build_workbook.py` in `00_run_all` |
| No shipping file other than `sources.py` fetches anything | CK-18 |

## 7. Edge-case checks
| Failure mode | Check |
|---|---|
| Transient EPMC error | CK-10 |
| Held but not OA (the 89) | CK-05, CK-06, CK-12 |
| No identifier (the 101) | CK-11 |
| Row-count mismatch / unknown route / unreachable code | CK-02, CK-04, CK-14 |
| Multi-record query response | `pytest tests/test_sources.py -k multi -q` |

## 8. Results
Real output from the run of 2026-09-08.

**Pipeline, end to end** — `python3 scripts/00_run_all.py`:
```
157 passed in 2.95s                (was 125 before this spec)
routing: 468 fetchable (oa_fulltext), 89 awaiting OA review, 134 unmatched
audit: 52 checks, 0 FAIL, 6 WARN   (was 43 checks)
gold regression: PASS
all stages green in 4.9s
```
Two of the six WARNs are new and intended: **W8** names the 89 papers awaiting open-access review,
**W9** the 134 that carry an identifier Europe PMC returns no record for. Both are honest gaps,
not defects, so they warn rather than fail.

**CK-07 / FR-008 — the routing table** (`05_build_routing.py`):
```
  routes          :
      oa_fulltext             468  (43.4%)
      oa_review_needed         89  (8.3%)
      no_oa_fulltext          286  (26.5%)
      unmatched_resolvable    134  (12.4%)
      no_identifier           101  (9.4%)
  FETCHABLE (oa_fulltext): 468  <- the Phase 2 denominator (ADR-015)
  awaiting OA review: 89  -> out/oa_review_queue.csv
```
468 + 89 + 286 + 134 + 101 = 1,078. **468 is the number that replaces the roadmap's "383".**

**CK-08 / FR-009, FR-014 — the refresh.** Cold run: **134 papers queried, 134 requests, 0
re-routed**, 144 s. Every one of the 134 DOI-bearing unmatched papers is genuinely absent from
Europe PMC — the original resolver did not lose them to batch failures. That conclusion was
control-tested before being believed: a DOI the manifest *had* matched was put through the same
`find_record` path and returned its record with `inEPMC=Y isOpenAccess=Y`, so the query shape is
sound and the 134 zeros are real. `route_source` is `manifest` for all 1,078 rows as a result.

**CK-09 / CK-15 / NFR-001 — warm re-run:**
```
  papers queried  : 134
  requests made   : 0
  elapsed         : 0.03s
```

**CK-16 / NFR-002 — determinism.** Identical digests across two consecutive runs:
```
178a8074…31d45  out/corpus_routing.csv
b46c5327…761a2  out/coverage_qc.csv
015f046f…93b0e  out/oa_review_queue.csv
```

**CK-13 / FR-016 — coverage before and after.** Still 1,078 rows; the distribution is what
changed, by design:

| reason_code | before | after |
|---|---|---|
| `not_yet_processed` | 551 | 462 |
| `no_oa_fulltext` | 521 | 420 |
| `no_identifier` | — | 101 |
| `oa_review_needed` | — | 89 |
| `extracted` | 6 | 6 |

`not_yet_processed` previously covered three unrelated situations through three branches that all
returned the same code — a paper Europe PMC had never heard of looked identical to one queued for
extraction. It now means only "OA text held, not yet read": 468 − 6 extracted = 462.

**CK-12 / FR-006, CON-001 — the OA bar under fault injection.** Flipping one `oa_review_needed`
row to `oa_fulltext` while its `is_open_access` stays `N` makes `audit.py` exit 1 (audit 7.5).
Four more injections are covered: unknown route, routing row loss, a `reason_code` drifting from
its route, and a desynced review queue.

**NFR-003** — cold refresh 144 s for 134 papers at the 0.34 s interval, against a 5-minute budget.

**§ 9 out-of-scope confirmation** — `sources.py` exposes no full-text function and the cache grew
only under `epmc_search/` (135 files: the 134 queries plus the control); `test_inputs_are_never_mutated`
confirms `pm_mining/out/corpus_manifest.csv` is untouched; gold regression still 100 %, so no call
moved; `pub_ids.csv` unchanged.

**Three specification amendments were made during implementation**, each written into
`requirements.md` before the code that needed it:
1. **FR-018 → FR-018 + FR-019.** The original would have forced deleting six reason codes that
   roadmap 2.4 needs; they are now *reserved*, each naming its future feature.
2. **CON-005.** "`biolog_record_id` joined on nowhere" was unimplementable, since the manifest has
   no `pub_id`. It now requires the translation to happen exactly once, in the routing builder,
   which `test_CON_005_only_the_routing_builder_reads_the_vendor_manifest` enforces.
3. **The network bar was narrowed, not dropped.** `tests/test_constraints.py` still forbids
   `curl`, `urllib` and `://` in every shipping file except the single allowlisted
   `pmcurate/sources.py`, and `test_the_fetch_allowlist_is_one_file` guards the allowlist itself.

## 9. Out-of-scope confirmation
- No full text, supplementary file or PDF fetched: the cache gains entries only under
  `epmc_search/`, and `sources.py` exposes no full-text function.
- `out/observations.csv` byte-identical; gold regression unchanged.
- `pm_mining/out/corpus_manifest.csv` unmodified (`test_inputs_are_never_mutated`).
- No `pub_id` reassigned: `pub_ids.csv` untouched.

## 10. Sign-off
⧗ Awaiting the curator. Evidence to see: the `00_run_all.py` transcript, the per-route counts with the OA denominator,
a warm re-run at 0 requests, and the before/after reason-code distribution.
