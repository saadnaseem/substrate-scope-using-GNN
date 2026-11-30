# Phase B interview — 003-corpus-routing-refresh (2026-09-08)

Round 1, four questions, all answered with the recommended default. Full rationale in ADR-015.

1. **The 89 papers EPMC holds but flags `isOpenAccess=N`** → *route on OA, queue the 89 for
   review.* Rejected: OA-or-any-CC-license; keep `inEPMC` and check at fetch time; treat all
   PMC-deposited as author-deposited.
2. **Phase 2's "383 PMC papers"** → *publish the measured number and amend the roadmap.*
   Rejected: fix it to 468 now; leave it at 383 as approximate.
3. **Network scope** → *re-query only the 235 unmatched rows.* Rejected: offline only; re-query
   all 1,078.
4. **Artifact shape** → *new `out/corpus_routing.csv` with its own script.* Rejected: re-key
   inside `40_build_coverage.py`; copy the manifest into `data/`.

## Measured during shaping (all from the 1,078-row manifest, built 2026-08-25)

| Finding | Number |
|---|---|
| `biolog_record_id` join to `pub_ids.csv` | 1,078 / 1,078 — clean, so 2.1's stated motivation was stale |
| track B/B+C but `isOpenAccess=N` | **89** |
| track B/B+C with a blank license | 91 |
| `inEPMC=Y` | 557 (B+C 422, B 135) |
| `isOpenAccess=Y` | 468 — of which 461 also carry a PMCID |
| manifest PMCID vs `pub_ids.pmc_id` | 559 vs 383; the manifest supplies 176 the corpus file lacks |
| EPMC never matched | 235 — 134 with a DOI, 0 with a PubMed id, **101 with neither** |
| unmatched by decade | 2000s 2 · 2010s 55 · 2020s 178 |
| coverage reason codes in use | 3 of 9 (`not_yet_processed` 551, `no_oa_fulltext` 521, `extracted` 6) |
| `40_build_coverage.py` branches returning `not_yet_processed` | 3 of 5 — two are dead |

The 101 identifier-less records were never queried at all: `01_resolve_corpus.py:31-35` builds its
query list with `if r["doi"] … elif r["pubmed_id"]`, so a record with neither is silently skipped.
