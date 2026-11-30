# Plan — 003-corpus-routing-refresh

> Status: approved · Approved by: curator (2026-09-08) · Last updated: 2026-09-08
> The **how & in what order**. Every task group cites requirement IDs (R15).

## 1. Approach
Split the work along the line that matters for testing: a **pure** route-derivation function that
takes one paper's Europe PMC facts and returns `(route, route_reason)`, and a **networked** cached
search client that is the only module in this tree allowed to make a request. The builder script
is orchestration over the two. Coverage then stops reading `pm_mining`'s manifest and reads
`out/corpus_routing.csv` on `pub_id`.

- **Rationale:** the routing rule is the thing ADR-015 is about, and it becomes unit-testable
  against a table of fact-combinations — including the 89-paper case — without a network or a
  cache. The fetch semantics (throttle, transient-vs-recorded-miss) are then a separate concern
  with their own tests.
- **Rejected alternative:** one script that queries and routes inline, mirroring
  `01_resolve_corpus.py`. That is what let the `inEPMC`-vs-`isOpenAccess` confusion hide for a
  whole phase: with routing inline, no test can state the rule.
- **Rejected alternative:** importing `pm_mining.pmlib.sources`. Tech-stack § 8 keeps the trees
  separate and crossing data as files; the cache is shared (ADR-008), the code is not.

## 2. Constitution compliance
- Conforms on language, stdlib-first dependencies (`curl` via `subprocess` per tech-stack § 5),
  CSV + `utf-8-sig`, logging, and the testing strategy.
- **Networking deviation:** `tests/test_constraints.py` currently forbids `curl`, `urllib` and
  `://` anywhere in shipping code — a Phase 1 bar. It is **narrowed, not deleted**: only
  `pmcurate/sources.py` may fetch, and the test asserts that every other file still cannot. The
  new statement is stronger than the old one, and it is what ADR-015 authorises.
- **Cache deviation:** this tree writes into `../pm_mining/cache/` for the first time
  (`epmc_search/`). Authorised by ADR-015; ADR-008 contemplated reading only.
- **Deviation, R17:** `requirements.md` is ~1,550 words against the ~1,200 bar. The split into
  routing + refresh was offered at the gate and declined; the overage is 18 EARS lines.

## 3. Files to touch
| Action | Path | Reason |
|---|---|---|
| create | `pmcurate/sources.py` | the only networked module: cached EPMC search, throttle, request counter |
| create | `pmcurate/routing.py` | the pure route-derivation rule and its closed vocabulary |
| create | `scripts/05_build_routing.py` | TG-03/TG-04 — routing table, review queue, refresh |
| create | `tests/test_routing.py` | the rule, including the 89-paper and 101-paper cases |
| create | `tests/test_sources.py` | cache semantics: warm re-run silent, transient uncached |
| modify | `pmcurate/paths.py` | `CACHE`, `EPMC_SEARCH_CACHE`, `CORPUS_ROUTING`, `OA_REVIEW_QUEUE` |
| modify | `scripts/40_build_coverage.py` | join routing on `pub_id`; reason from route; new codes; unreachable-code guard |
| modify | `scripts/00_run_all.py` | routing stage runs before coverage |
| modify | `audit.py` | section 7 — routing integrity and the OA bar |
| modify | `tests/test_constraints.py` | narrow the network bar to `sources.py` only |
| modify | `tests/test_outputs.py` | routing/coverage agreement over the real outputs |
| modify | `sdd/product/roadmap.md` | Phase 2 exit denominator (ADR-015), 2.1 status |
| modify | `sdd/product/mission.md` | § 6 coverage metric wording |
| modify | `README.md` | what routing is, and that 89 papers await review |

## 4. Data & contract changes
- **New artifacts:** `out/corpus_routing.csv` (1,078 rows, keyed `pub_id`) and
  `out/oa_review_queue.csv`. No existing column is renamed or removed.
- **`coverage_qc` delta:** `reason_code` gains `oa_review_needed` and `no_identifier`; `track` is
  superseded by `route` but kept and populated from routing so no consumer breaks mid-phase.
- **Migration:** none. Both files are generated; `rm -rf out/` plus a re-run is the rollback.
- **Backwards compatibility:** `coverage_qc` keeps its 12 columns and its 1,078 rows; the reason
  distribution changes by design, and TG-05 records the before/after table.
- **Cache:** `../pm_mining/cache/epmc_search/<sha1(query)>.json`. A cached `{}` is a recorded
  "no match", the same convention as an empty XML file upstream.

## 5. Task groups
Order: fetch client → rule → builder → refresh → coverage → checks → rebuild.

### TG-01 — Cached Europe PMC search client   [size: M]   [satisfies: FR-010, FR-011, FR-012, NFR-001, CON-002, CON-003]
- **Objective:** one module that can query Europe PMC, caches every answer, and counts requests.
- **Inputs:** `pm_mining/pmlib/sources.py:20-60` (throttle, `_curl`, `TRANSIENT_MARKERS`);
  tech-stack § 5.
- **Outputs:** `pmcurate/sources.py`, `paths.CACHE`/`EPMC_SEARCH_CACHE`, `tests/test_sources.py`,
  narrowed `tests/test_constraints.py`.
- **Acceptance:** a cached query issues no request (`REQUESTS` stays 0); a transient body is not
  written to the cache; a genuine no-match is; `test_constraints` still forbids fetching in every
  file except `sources.py`.
- **Verify:** `python3 -m pytest tests/test_sources.py tests/test_constraints.py -q`
- **Depends on:** —
- [x] complete

### TG-02 — The route rule   [size: S]   [satisfies: FR-004, FR-005, FR-006, FR-007, FR-013]
- **Objective:** `derive_route(facts) -> (route, reason)`, pure and total.
- **Inputs:** ADR-015; the measured fact-combinations in `notes/qa.md`.
- **Outputs:** `pmcurate/routing.py`, `tests/test_routing.py`.
- **Acceptance:** `inEPMC=Y, isOpenAccess=N` → `oa_review_needed`; `Y/Y` → `oa_fulltext`;
  `N/anything` → `no_oa_fulltext`; no match + identifier → `unmatched_resolvable`; no identifier →
  `no_identifier`; an unknown combination raises rather than defaulting.
- **Verify:** `python3 -m pytest tests/test_routing.py -q`
- **Depends on:** TG-01
- [x] complete

### TG-03 — Routing table and review queue   [size: M]   [satisfies: FR-001, FR-002, FR-003, FR-008, CON-004, CON-005, NFR-002]
- **Objective:** publish routing for all 1,078 from the manifest alone, plus the 89-row queue.
- **Inputs:** `pub_ids.csv`, `paths.CORPUS_MANIFEST`, TG-02's rule.
- **Outputs:** `scripts/05_build_routing.py`, `out/corpus_routing.csv`,
  `out/oa_review_queue.csv`.
- **Acceptance:** 1,078 rows, one per `pub_id`, sorted; row-count mismatch aborts; the queue holds
  the 89; per-route counts printed with the `oa_fulltext` total; two runs byte-identical.
- **Verify:** `python3 scripts/05_build_routing.py --no-refresh` twice + `shasum -a 256`
- **Depends on:** TG-02
- [x] complete

### TG-04 — The refresh of the unmatched   [size: M]   [satisfies: FR-009, FR-014, NFR-003]
- **Objective:** re-query the 235, re-route what resolves, record the provenance.
- **Inputs:** TG-01's client; the 134 DOI-bearing unmatched rows.
- **Outputs:** refresh path in `05_build_routing.py`, `route_source` populated, cached responses.
- **Acceptance:** every identifier-bearing unmatched paper is queried once; the 101 without an
  identifier are never queried; a warm re-run reports 0 requests; cold run ≤ 5 min.
- **Verify:** `time python3 scripts/05_build_routing.py` then re-run and check the counter
- **Depends on:** TG-03
- [x] complete

### TG-05 — Coverage reads routing   [size: M]   [satisfies: FR-015, FR-016, FR-017, FR-018, FR-019, CON-007]
> **Amended during the group:** FR-018 as written would have forced deleting the six reason codes
> roadmap 2.4 needs, so it split into FR-018 (declared-live codes must be reachable) and FR-019
> (unemitted codes are reserved, naming their feature). The vocabulary declarations moved from the
> script into `pmcurate/routing.py`, so the audit and the tests read one object instead of three
> copies — the first version had a test that executed the builder script as a side effect.
- **Objective:** `reason_code` derives from `route`, on a `pub_id` join, with no dead branches.
- **Inputs:** `scripts/40_build_coverage.py`; the route→reason mapping.
- **Outputs:** rewired builder, widened `REASON_CODES`, unreachable-code guard, before/after
  reason distribution in the run log.
- **Acceptance:** `coverage_qc` still has 1,078 rows; every emitted code is reachable from a route;
  an unreachable code in the vocabulary aborts the run.
- **Verify:** `python3 scripts/40_build_coverage.py`
- **Depends on:** TG-04
- [x] complete

### TG-06 — Audit section 7 and the constitution amendment   [size: M]   [satisfies: FR-002, FR-005, FR-006, CON-005, CON-006, CON-007]
> **Amended during the group:** CON-005's "joined on nowhere" was unimplementable — the manifest
> has no `pub_id`, so the vendor id must be translated somewhere. It now requires the translation
> to happen exactly once, in the routing builder, enforced by
> `test_CON_005_only_the_routing_builder_reads_the_vendor_manifest`.
- **Objective:** the OA bar is enforced on every build, and the roadmap says the true denominator.
- **Inputs:** `audit.py`; `roadmap.md` Phase 2 exit criteria; ADR-015.
- **Outputs:** checks 7.1–7.4 (one row per pub, closed route vocabulary, no `oa_fulltext` without
  `isOpenAccess=Y`, routing↔coverage agreement), fault-injection tests, amended roadmap and
  mission, README note.
- **Acceptance:** `audit.py` exits 0 on the rebuilt tree; injecting an `oa_fulltext` row whose
  `is_open_access` is `N` makes it exit 1; the roadmap's "383" is gone.
- **Verify:** `python3 audit.py && python3 -m pytest tests/test_audit.py -q`
- **Depends on:** TG-05
- [x] complete

### TG-07 — Full rebuild and results   [size: S]   [satisfies: NFR-001, NFR-002, CON-007]
- **Objective:** the whole pipeline green, with the real numbers written into `validation.md`.
- **Inputs:** `scripts/00_run_all.py`.
- **Outputs:** regenerated `out/`, filled traceability verdicts, roadmap 2.1 → done.
- **Acceptance:** every stage green; gold regression still 100 %; audit 0 FAIL.
- **Verify:** `python3 scripts/00_run_all.py`
- **Depends on:** TG-06
- [x] complete

## 6. Coverage check
| Requirement | Task group(s) |
|---|---|
| FR-001, FR-002, FR-003, FR-008 | TG-03 (FR-002 also TG-06) |
| FR-004, FR-005, FR-006, FR-007, FR-013 | TG-02 (FR-005/FR-006 also TG-06) |
| FR-009, FR-014 | TG-04 |
| FR-010, FR-011, FR-012 | TG-01 |
| FR-015, FR-016, FR-017, FR-018 | TG-05 |
| NFR-001 | TG-01, TG-04, TG-07 |
| NFR-002 | TG-03, TG-07 |
| NFR-003 | TG-04 |
| CON-001 | TG-02 (the rule), TG-06 (the audit check that enforces it) |
| CON-002, CON-003 | TG-01 |
| CON-004, CON-005 | TG-03 |
| CON-006 | TG-06 |
| CON-007 | TG-05, TG-06, TG-07 |

Orphan requirements: none · Orphan task groups: none

## 7. Parallelization
TG-01 and TG-02 are independent (one is I/O, one is pure). Everything after is sequential.

## 8. Risks
| Risk | Likelihood | Impact | Mitigation | Early signal |
|---|---|---|---|---|
| The refresh resolves papers into `oa_fulltext` and silently widens the fetch set | medium | high | Every refresh-derived row carries `route_source=epmc_refresh`; the run log prints the delta per route, and audit 7.3 re-checks the OA flag on every `oa_fulltext` row | `oa_fulltext` count moves without a printed delta |
| Europe PMC rate-limits or 503s mid-refresh, leaving a half-refreshed table | medium | medium | Transient bodies are never cached, so the next run retries exactly those; routing stays valid because an unresolved paper keeps `unmatched_resolvable` | request errors in the run log |
| Narrowing the network constraint test opens the door wider than intended | low | high | The test inverts: `sources.py` is the single allowlisted file, every other file is asserted clean, and the allowlist is one literal | any second file appears in the allowlist |
| Coverage's reason distribution changes so much that the workbook looks broken | high | low | Expected and intended: the before/after table is printed and recorded in `validation.md` § 8 | `not_yet_processed` falls sharply — by design |
| `pm_mining`'s manifest is regenerated later with different tracks | low | medium | This tree no longer reads `track`; it re-derives from `in_epmc`/`is_open_access`, and keeps `biolog_record_id` as a column only | manifest mtime changes |

## 9. Rollout
- Feature flag: `--no-refresh` on the builder, for an offline or deterministic run.
- Monitor: the per-route counts and the request counter in the run log.
- Rollback trigger: audit non-zero, or `coverage_qc` off 1,078 → `rm -rf out/`, re-run with
  `--no-refresh`, investigate.
