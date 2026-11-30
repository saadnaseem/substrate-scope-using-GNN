# Tech stack & standards — pm-curate

> Status: approved · Approved by: curator (2026-09-08) · Last updated: 2026-09-08
> The **how**. Entries marked `[DERIVED]` cite the file that proves them. This document is the
> authority for every `plan.md`; deviations need an ADR in `decisions.md`.
> Scope: `biolog_pubs/` only.

## 1. Language & runtime
- **Language / version:** Python 3.13.5 `[DERIVED: python3 -V]`
- **Strictness:** no type checker in use. Convention instead: every function that writes a data
  row goes through the schema validator, and every script exits non-zero on a failed assertion.
  `[DERIVED: ../pm_mining/pmlib/schema.py; ../PM data/audit.py]`
- **Runtime / platform:** macOS (Darwin 23.2), single machine, no container.
- **Not a git repository** `[DERIVED: repo check]` — see § 13 for what stands in for version control.

## 2. Frameworks
- **Application:** none. Numbered CLI scripts run in order, each idempotent and cache-backed.
  `[DERIVED: ../pm_mining/README.md § Run order]`
- **UI:** none. The deliverable is an `.xlsx` file.
- **API:** none — no service is exposed.
- **Background jobs / scheduling:** none. Runs are manual and re-runnable.

## 3. Data layer
- **Database:** none, deliberately. CSV on disk is the store; `(plate_id, well)` is the key.
  `[DERIVED: ../PM data/README.md § Data model]`
- **Query layer:** `csv` from the stdlib for pipeline code; `pandas` 2.x is allowed for
  analysis, reshaping and the wide matrix only. `[DERIVED: pandas importable; ../PM data/pm.py]`
- **Excel writer:** `openpyxl` 3.1.5 `[DERIVED: import check]`. `xlsxwriter` is **not** installed
  and must not be introduced without an ADR.
- **Migrations:** none. Schema change = new column appended to `FIELDS`, regenerate, re-audit.
  Columns are never renamed or reordered destructively; retired columns are kept and left empty.
- **Caching:** `pm_mining/cache/` — 3.1 GB across `xml/`, `supp/`, `extracted/`, `bacdive/`.
  A cached empty file is a *recorded miss*, not a cache failure. `[DERIVED: ../pm_mining/pmlib/sources.py:62-88]`
- **File encoding:** all CSVs are UTF-8 **with** BOM (`utf-8-sig`) so Excel opens them without
  mangling `β γ α`. Read them with `encoding='utf-8-sig'` or the first header becomes `﻿title`.
  `[DERIVED: biolog_pubs/build_csv.py; assign_pub_ids.py]`

## 4. Auth & authorization
- **Authentication:** none required. Europe PMC and KEGG are used unauthenticated.
- **Authorization model:** n/a — single-user local files.
- **Session / token handling:** n/a. No credential is ever stored in this tree.

## 5. External services
| Service | Purpose | Failure posture |
|---|---|---|
| Europe PMC REST | OA full-text JATS XML, supplementary zips, corpus resolution | Cache first. Transient error ⇒ do **not** cache, retry next run. A genuine "no OA text" answer **is** cached as an empty file `[DERIVED: ../pm_mining/pmlib/sources.py:55-88]` |
| KEGG | compound name → `kegg_id` | Offline TSV snapshot already on disk `[DERIVED: ../pm_mining/data/kegg_compound_names.tsv]`; never a live dependency of a run |
| BacDive | independent cross-check of calls (track A) | Local JSON exports `bd.json` / `bd1.json`; validation-only, never a label source |

Fetching uses `curl` via `subprocess` with a minimum inter-request interval, not `requests`
`[DERIVED: ../pm_mining/pmlib/sources.py:25-32]`. Keep it that way — it is what the cache
semantics are written against.

## 6. Build & dependencies
- **Package manager:** system `python3`, no virtualenv. `requirements.txt` pins the three
  runtime dependencies (`pandas`, `openpyxl`, `pytest`) `[DERIVED: requirements.txt]`. `lxml` is
  *not* pinned — it turned out to be unused in this tree; only `pm_mining` needs it.
- **Build command:** `python3 scripts/00_run_all.py` runs every stage in order and stops at the
  first failure `[DERIVED: scripts/00_run_all.py]`. Individual stages are still runnable alone.
- **Dependency policy:** stdlib first. `pandas`, `openpyxl`, `lxml` are already blessed. Anything
  new needs an ADR naming what it buys and what it costs — specifically **`pdfplumber`,
  `camelot`, `tabula` and `rdkit` are not installed** and belong to deferred tracks, not Phase 1.

## 7. Testing strategy
- **Frameworks:** `pytest` 9.0.2 `[DERIVED: import check]`, plus the existing assertion-audit
  pattern (`audit.py`: 71 structural assertions, exits 1 on failure)
  `[DERIVED: ../PM data/audit.py; ../PM data/README.md § Verification]`.
- **Layers:**
  - *unit* — pytest over `pmlib`: well canonicalisation, compound resolution tiers, call-rule
    application, `value ± sd` parsing.
  - *structural audit* — `audit.py`-style assertions over the emitted CSVs and the workbook:
    grid completeness, key uniqueness, referential integrity, no orphan `pub_id`.
  - *regression / gold* — re-extract the 6 hand-written pilot specs and diff calls against
    `pm_mining/out/observations_pilot.csv`. `[DERIVED: ../pm_mining/README.md § How extraction works]`
- **Coverage bar:** no line-coverage target. Instead, **every guard listed in
  `pm_mining/README.md § Guards that exist because they were needed` must have a unit test that
  fails when the guard is removed** — those five guards exist because real papers broke without them.
- **Always requires a test:** any new `call_rule`, any change to compound resolution, any new
  column that another sheet joins on, and every audit fault class must be fault-injection tested
  (the existing audit was validated by injecting 5 faults and confirming each was caught).
- **Run tests:** `python3 -m pytest -q && python3 audit.py`
- **Current state** `[DERIVED: 2026-09-08 run, after spec 002]`: 125 unit tests, 43 audit
  assertions at 0 FAIL / 4 WARN, gold regression 100 %.
- **Determinism is a testable property, not a nice-to-have.** Generated artifacts must be
  byte-identical over unchanged inputs, so any wall-clock value belongs outside them
  (`out/BUILD.txt`, not a workbook cell). `pmcurate/workbook.py` pins zip entry timestamps and
  document dates for exactly this reason.
- **A guard's test must fail when the guard is removed**, and an abort path must be exercised,
  not inferred. Phase 1 exit found two checks asserting the happy path only (CK-28, CK-31).

## 8. Code conventions
- **Directory layout** — as built `[DERIVED: the tree itself]`:
  ```
  biolog_pubs/
    sdd/                      this constitution + specs
    scripts/NN_*.py           numbered, idempotent; 00_run_all.py drives them
    pmcurate/                 paths, plates, calls, strains, schema, workbook
    data/readout_classes.json per-table readout declarations -- the semantic seam
    data/strain_review.csv    reviewed strain designations -- the other semantic seam
    data/pm_errata_*.csv      corrections to the vendor PDF, with reasons
    data/gold_calls.csv       frozen regression baseline
    out/                      generated CSVs + pm_curated.xlsx + BUILD.txt
    tests/                    pytest, incl. audit fault injection
    audit.py                  structural assertions, exits 1 on FAIL
  ```
  Phase 2 adds `pmcurate/sources.py` and `pmcurate/tables.py` (extraction) and
  `specs_tables/*.json` (per-table extraction specs). No `cache/` of its own — ADR-008 points
  at `../pm_mining/cache/`.
- **Naming:** `snake_case` everywhere; `plate_id` not `plate`; wells always zero-padded `A01`.
- **Module boundaries:** semantic judgement → JSON spec; mechanics → library code; orchestration
  → numbered script. A script never contains a chemistry or biology judgement.
- **Error handling:** a paper that fails extraction is *recorded with a reason code* and the run
  continues; a violated invariant (bad well, unknown plate, duplicate key) aborts the run.
  Never swallow an exception into a default call value.
- **Logging:** append to `out/*_run.log`, one line per paper with `pub_id`, outcome, reason.
  `[DERIVED: ../pm_mining/out/inventory_run.log]`
- **Configuration & secrets:** no secrets exist. Paths and thresholds are module constants, not
  environment variables.
- **Format / lint:** none configured. `[ASSUMED: not worth adding for a single-user tree; the
  audit script is the enforced check.]`

## 9. Security bar
- **Input validation:** every emitted row passes `schema.validate` before it is written —
  well exists on that plate, compound is in that well, `call` is in the allowed set.
- **Secret handling:** n/a, none present. If an API key ever becomes necessary it goes in the
  environment, never in this tree.
- **Never logged:** nothing sensitive exists here; publisher full text is cached locally but
  **never redistributed** — `cache/` is not part of any deliverable.
- **Legal posture:** open-access and author-deposited content only. No paywall circumvention and
  no bulk publisher-HTML scraping — this is a hard bar, not a preference.
- **Dependency scanning:** none. Mitigated by the near-stdlib dependency set.

## 10. Accessibility & i18n
- **Standard:** n/a — no UI. The one accessibility-adjacent requirement is that the workbook must
  be readable without colour: every call is a **word** (`growth` / `no_growth` /
  `no_color_change` / `weak`), and any conditional fill is redundant with that text.
- **Localization:** none. English, with chemical names carrying their original diacritics.

## 11. Observability
- **Log format:** plain text, one line per unit of work, prefixed with `pub_id`.
- **Metrics:** each script prints a counted summary (papers in / extracted / skipped by reason)
  and those counts land in the `coverage_qc` sheet. `[DERIVED: ../pm_mining/README.md § Output]`
- **Error reporting:** `traceback` printed, paper reason-coded, run continues.
  `[DERIVED: traceback imported in ../pm_mining/scripts/*]`
- **Every new script must emit:** rows in, rows out, rows skipped with a reason breakdown, and
  wall-clock. A script that prints only "done" is not acceptable.

## 12. Performance budgets
| Surface | Budget | Measured by |
|---|---|---|
| Full pipeline re-run, warm cache | ≤ 15 min | `time` on the run-order sequence |
| Workbook build from existing CSVs | ≤ 60 s | `time` on the workbook script |
| `audit.py` | ≤ 20 s | `time` |
| External requests on a warm-cache re-run | 0 | request counter in the run log |
| `.xlsx` size | ≤ 50 MB, opens in Excel and Google Sheets | file size + a manual open |

Cold-cache extraction is explicitly **unbudgeted** — it is network-bound and run rarely.

## 13. Environments & delivery
- **Local:** the only environment. `python3 scripts/NN_*.py`.
- **CI:** none. The pre-merge gate below is run by hand and its real output is pasted into
  `validation.md`.
- **Staging / production:** n/a. "Release" means: regenerate `out/`, re-run the audit green, and
  bump the workbook's `Last updated` cell.
- **Version control:** this is a Google Drive folder, not a git repo. Standing in for it:
  (a) every output is regenerable from a script plus `cache/`, so outputs are disposable;
  (b) `sdd/product/decisions.md` is append-only and records every semantic change;
  (c) no generated file is ever hand-edited — corrections go into an errata CSV or a JSON spec.
  `[DERIVED: ../PM data/pm_errata.csv — the established pattern]`
- **Rollback:** delete `out/`, re-run. If a *spec* was wrong, fix the JSON and re-run; the cache
  makes this free.

## Pre-merge gate (the exact command sequence)
```bash
python3 -m pytest -q && python3 audit.py && python3 scripts/90_build_workbook.py --check
```

## Assumptions
- [ASSUMED: no formatter or linter is worth configuring for a single-user tree. The constraint
  tests in `tests/test_constraints.py` cover what a linter would have caught that matters here:
  dependency allowlist, encoding discipline, no network, no debug leftovers.]
- [ASSUMED: the 3.1 GB `pm_mining/cache/` is reused in place rather than duplicated (ADR-008).]

Resolved since drafting:
- `requirements.txt` now exists, so the no-lockfile assumption is retired.
- `pandas` was assumed necessary for the wide matrix; **it was not used** — the matrix is built
  with stdlib `csv`. It stays on the allowlist but the tree is currently pure stdlib +
  `openpyxl`, which is a stronger position than planned. `[DERIVED: tests/test_constraints.py]`

## Changelog
- 2026-09-08 — spec 002: `data/strain_review.csv` added to the layout as the second semantic seam;
  test and assertion counts refreshed.
- 2026-09-08 — created. Stack derived from `../pm_mining/` and `../PM data/`; no new
  dependencies proposed beyond the already-installed `pandas` / `openpyxl` / `lxml`.
- 2026-09-08 — updated after Phase 1 shipped: real directory layout, `00_run_all.py` as the
  build command, `requirements.txt` pinned, determinism and abort-path-testing raised to
  standing rules, and the `pandas` assumption recorded as unused.
