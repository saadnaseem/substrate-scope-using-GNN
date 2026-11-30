# Requirements — 003-corpus-routing-refresh

> Status: approved · Approved by: curator (2026-09-08) · Last updated: 2026-09-08
> The **what & why**. Behaviour and constraints only — no implementation choices (R11).
> Shaping rationale and the routing rule live in **ADR-015**, not here.

## 1. Summary
The routing table every later Phase 2 feature reads is `pm_mining/out/corpus_manifest.csv`, and it
decides a paper's track from `inEPMC` — whether Europe PMC *holds* the text — not from whether the
text is open access. 89 papers are therefore routed into the full-text tracks while Europe PMC
flags them `isOpenAccess=N`, and 91 track-B/B+C rows carry no license at all. That is the one bar
this project treats as absolute (tech-stack § 9, ADR-004). This feature republishes routing as
`out/corpus_routing.csv`, keyed on `pub_id`, with the route derived from open-access status; sends
the 89 to a review queue instead of a fetch queue; re-queries the 235 papers Europe PMC never
matched; and replaces Phase 2's fictional "383 PMC papers" with the measured number.

## 2. Mission & roadmap link
- Serves metric **papers with a resolved outcome = 1078/1078**, principle **P5 honest coverage**
  and **P6 cache every fetch**; protects the legal posture in tech-stack § 9.
- Roadmap **Phase 2, feature 2.1**. Blocks 2.2 (inventory) and therefore 2.3/2.4.

## 3. User stories

### US-001 — nothing paywalled is ever queued for reading
As a `curator` I want routing to name only text this project may legitimately read, so that no
later feature makes that judgement mid-fetch. Acceptance: FR-006, FR-007, CON-001.

### US-002 — the corpus is resolved as far as it can be
As a `curator` I want the unmatched papers re-queried once and the unqueryable ones named as such,
so that 1078/1078 means something. Acceptance: FR-009, FR-012, FR-013.

### US-003 — routing is this tree's own artifact
As a `maintainer` I want routing keyed on `pub_id`, so that a change to the vendor's record ids
cannot silently re-point every downstream join. Acceptance: FR-001, CON-005.

## 4. Functional requirements

**The routing table**
- FR-001 — THE routing builder SHALL write `out/corpus_routing.csv` with exactly one row per
  `pub_id` in `pub_ids.csv`.
- FR-002 — IF the routing row count differs from the corpus row count THEN THE routing builder
  SHALL abort naming both counts.
- FR-003 — THE routing row SHALL carry `pub_id`, `biolog_record_id`, `doi`, `pmcid`, `in_epmc`,
  `is_open_access`, `license`, `has_suppl`, `route`, `route_reason` and `route_source`.
- FR-004 — THE routing builder SHALL assign each paper exactly one `route` from
  `oa_fulltext`, `oa_review_needed`, `no_oa_fulltext`, `unmatched_resolvable`, `no_identifier`.
- FR-005 — IF a computed route falls outside that vocabulary THEN THE routing builder SHALL abort.
- FR-006 — THE routing builder SHALL assign `oa_fulltext` only where Europe PMC reports both
  `inEPMC=Y` and `isOpenAccess=Y`.
- FR-007 — IF Europe PMC holds full text but does not report it open access THEN THE routing
  builder SHALL assign `oa_review_needed` and write the paper to `out/oa_review_queue.csv`.
- FR-008 — THE routing builder SHALL print a count per route and the `oa_fulltext` total.

**The refresh**
- FR-009 — WHEN the refresh runs THE resolver SHALL issue one Europe PMC query per unmatched paper
  that carries a DOI or a PubMed id.
- FR-010 — THE resolver SHALL cache every query response and read that cache on re-run.
- FR-011 — WHILE a cached response exists for a query THE resolver SHALL issue no request for it.
- FR-012 — IF a response is empty, HTML, or a 5xx body THEN THE resolver SHALL leave it uncached.
- FR-013 — IF a paper carries neither a DOI nor a PubMed id THEN THE resolver SHALL assign
  `no_identifier` without issuing a request.
- FR-014 — WHERE a refreshed query resolves a paper THE routing row SHALL record `route_source`
  as `epmc_refresh`, and otherwise as `manifest`.

**Coverage**
- FR-015 — THE coverage builder SHALL join routing on `pub_id`.
- FR-016 — THE coverage builder SHALL derive each non-extracted paper's `reason_code` from its
  `route`.
- FR-017 — THE reason-code vocabulary SHALL gain `oa_review_needed` and `no_identifier`.
- FR-018 — IF a reason code is declared as emitted by the coverage builder but is unreachable from
  any route THEN THE coverage builder SHALL abort naming it.
- FR-019 — THE reason-code vocabulary SHALL mark every code it does not yet emit as reserved,
  naming the feature that will emit it, so an aspirational code cannot masquerade as a live one.
  (FR-018/FR-019 amended during TG-05: the original single requirement would have forced deleting
  six codes — `no_pm_data_in_text`, `out_of_scope_plate`, `plate_family_not_pm`, `figure_only`,
  `low_data_density`, `extraction_failed` — that roadmap 2.4 needs. Reserving them names the same
  defect without discarding known-future vocabulary.)

## 5. Non-functional requirements
- NFR-001 — A warm-cache re-run SHALL issue 0 external requests; measured by a request counter
  printed in the run log.
- NFR-002 — Two consecutive warm-cache runs SHALL produce byte-identical `out/corpus_routing.csv`
  and `out/coverage_qc.csv`; measured by SHA-256.
- NFR-003 — A cold refresh of the ≤235 unmatched papers SHALL complete in ≤ 5 minutes at the
  established ≥ 0.34 s inter-request interval; measured by `time`.

## 6. Constraints
- CON-001 — Only a paper routed `oa_fulltext` may ever be fetched by any later feature. No
  paywalled or unclear-license text is fetched here or queued for fetching.
- CON-002 — No new dependency: `curl` via `subprocess` (tech-stack § 5) and stdlib `csv` / `json`.
- CON-003 — Cached responses live under `../pm_mining/cache/` per ADR-008; this tree gets no
  `cache/` of its own.
- CON-004 — Every CSV read and written `utf-8-sig`.
- CON-005 — `pub_id` is the only cross-tree join key downstream. The vendor's `biolog_record_id`
  is translated to `pub_id` exactly once, in the routing builder — the manifest has no other key —
  and no other shipping file may read `paths.CORPUS_MANIFEST` or join on that id. (Amended during
  TG-06: "joined on nowhere" was unimplementable, since the translation has to happen somewhere.)
- CON-006 — Rewriting Phase 2's exit criterion and ADR-004's operative definition of "readable"
  requires ADR-015 (R11).
- CON-007 — `out/coverage_qc.csv` SHALL still hold exactly one row per publication, 1,078 today.

## 7. Interfaces & data

`out/corpus_routing.csv` — generated, sorted by `pub_id`:
```
pub_id,biolog_record_id,doi,pmcid,in_epmc,is_open_access,license,has_suppl,route,route_reason,route_source
BPM0001,5151306,10.1073/pnas.091094198,PMC33172,Y,Y,cc by,Y,oa_fulltext,"EPMC holds OA full text",manifest
```

`out/oa_review_queue.csv` — the papers a human must judge before any fetch:
```
pub_id,doi,pmcid,journal,year,license,note
```

`pmcurate/sources.py`:
```python
CACHE = "../pm_mining/cache"                 # ADR-008, never duplicated
search_cached(query) -> dict | None          # None = transient, not cached (FR-012)
REQUESTS = [0]                               # the counter NFR-001 asserts
```
No timestamp is written into any generated file: wall-clock belongs in `out/BUILD.txt`
(tech-stack § 7), and NFR-002 is unverifiable otherwise.

## 8. States & flows
1. Load `pub_ids.csv` and the manifest; key both on `pub_id`.
2. For each paper: matched and OA → `oa_fulltext`; matched, held, not OA → `oa_review_needed`;
   matched, not held → `no_oa_fulltext`; unmatched with an identifier → refresh; unmatched with
   none → `no_identifier`.
3. Refresh each `unmatched_resolvable` paper once, from cache where present; a hit re-routes it by
   step 2's rules with `route_source=epmc_refresh`, a miss leaves it `unmatched_resolvable`.
4. Write routing, the review queue, and the per-route counts.
5. Coverage joins routing on `pub_id` and maps route → `reason_code`, still totalling 1,078.

## 9. Edge cases & failure modes
- Transient Europe PMC error → uncached and retried next run (FR-012); a genuine "no match" **is**
  cached, so a warm re-run stays at 0 requests.
- A PMCID with no OA flag → `oa_review_needed`, never `oa_fulltext` (the 89). No identifier at all
  → `no_identifier`, no request (the 101).
- Bad row count, unknown route, or an unreachable reason code → abort (FR-002, FR-005, FR-018).
- A refreshed query returning several records → the record matching the queried identifier wins;
  IF none matches exactly THEN THE resolver SHALL treat the query as unmatched.

## 10. Reuse
- `pm_mining/pmlib/sources.py` — the `_curl` + throttle + `TRANSIENT_MARKERS` semantics and the
  "cached empty file is a recorded miss" rule; mirrored in `pmcurate/sources.py`, not imported,
  per the tree boundary in tech-stack § 8.
- `pm_mining/scripts/01_resolve_corpus.py:60-88` — the track logic this feature supersedes.
- `scripts/40_build_coverage.py` — the `REASON_CODES` vocabulary and the 1,078-row guarantee.
- `pmcurate/paths.py` and `pmcurate/plates.write_csv` — path constants, the `utf-8-sig` writer.
- `tests/test_constraints.py` — the no-network and dependency checks, to be narrowed to permit
  `curl` in `pmcurate/sources.py` alone.

## 11. Out of scope
- No full text, supplementary file or PDF is fetched — that is 2.2. Search metadata only.
- No extraction; no change to `out/observations.csv` or to any call.
- No re-assignment of `pub_id`s (ADR-006 stands); no edit to `pm_mining/`'s own manifest.
- No human review of the 89 — the queue is produced, not worked.
- No PDF/vision track for the 521 papers with no OA full text (deferred).
- No BacDive or KEGG traffic.

## 12. Decisions
Four decisions were taken by the curator at this spec's interview and are recorded with their
rejected alternatives in **ADR-015**: route on open-access status and queue the 89 for review;
publish the measured `oa_fulltext` denominator and amend the roadmap; re-query only the 235
unmatched papers; and publish routing as its own `pub_id`-keyed artifact.

## 13. Assumptions
- [ASSUMED: Europe PMC's `isOpenAccess` flag is authoritative enough to route on. It is the
  publisher-declared status, and the alternative — inferring from `license` — is blank on 91 of
  the papers in question.]
- [ASSUMED: cached search responses may be written to a new `epmc_search/` subdirectory of
  `../pm_mining/cache/`. ADR-008 says reuse that cache in place rather than duplicating it, and
  this is the first time this tree writes into it.]
- [ASSUMED: the 89 `oa_review_needed` papers include NIH-style author manuscripts that mission § 8
  would permit; the queue exists so a human can promote those individually rather than having the
  rule guess.]

## 14. Open questions
| Question | Owner | Needed by |
|---|---|---|
| Once the 89 are reviewed, does a promotion belong in a versioned file like `data/strain_review.csv`, or in the routing rule itself? | curator | 2.2 |
| Do the 101 identifier-less records deserve a title-based Europe PMC query, or is that too error-prone to trust? | curator | 2.2 |

## 15. Changelog
- 2026-09-08 — created.
- 2026-09-08 — FR-018 split into FR-018/FR-019 during TG-05: unreachable-code abort applies to
  codes declared emitted; the six codes roadmap 2.4 needs are marked reserved instead of deleted.
- 2026-09-08 — approved by the curator, who kept it as one spec (the routing/refresh split was
  offered and declined) and authorised running through to implementation in one session.
