# Tech stack & standards — substrate-gnn

> Status: draft · Last updated: 2026-09-08
> The **how**. Entries marked `[DERIVED: …]` cite the file that proves them; `[ASSUMED: …]` is my
> default and is open to correction; `[TARGET]` is a state this document commits us to reaching
> that does not exist yet. This document is the authority for every `plan.md`; deviations need an
> ADR in `decisions.md`.

## 1. Language & runtime
- **Language:** Python. Two pinned interpreters, deliberately:
  - `data` env — **Python 3.13** for `pm_mining/`, `PM data/`, `biolog_pubs/`.
    `[DERIVED: python3 -V → 3.13.5; imports are stdlib + pandas/openpyxl/lxml only]`
  - `model` env — **Python 3.12** for everything under `src/substrate_gnn/`.
    `[ASSUMED: chemprop, AutoGluon and PyTorch wheel support lags the newest CPython; 3.12 is the
    newest version all four support together. Verify at env-build time and record the result in
    decisions.md.]`
- **Strictness:** `mypy --strict` on `src/`, advisory (non-blocking) on `scripts/` and legacy
  `pm_mining/`. `[TARGET]`
- **No notebooks in the dependency graph.** Notebooks may explore and may render final figures,
  but every number that reaches the manuscript is produced by a script in `src/` or `scripts/`.
  A notebook is never an input to another step. `[TARGET — enforces mission principle 5]`

## 2. Frameworks
- **Application shape:** CLI-invoked batch pipeline. No server, no UI, no scheduler.
- **Model:** `chemprop` (D-MPNN) as the primary architecture.
  `[DERIVED: manuscript §Model Architectures]` — **not currently installed** `[DERIVED: import check]`
- **Baselines:** `autogluon.tabular` (AutoML over LightGBM/XGBoost/CatBoost/RF/kNN/NN) and
  `scikit-learn` (gradient boosting on ECFP, Tanimoto-kNN). `[DERIVED: manuscript §Model Architectures]`
- **Cheminformatics:** `rdkit` (SMILES canonicalisation, Morgan/ECFP, ~200 2D descriptors,
  Bemis-Murcko scaffolds, SMARTS class annotation). **Not currently installed.**
- **3D / semiempirical:** `morfeus` 0.7.2 `[DERIVED: installed]` over RDKit ETKDG conformers
  optimised with GFN2-xTB (`xtb`). `[DERIVED: manuscript §Morfeus Molecular Descriptors]`
- **Splitting:** `deepchem`-style scaffold split implemented in-repo, or `DataSAIL` for
  similarity-aware splits. Prefer in-repo Bemis-Murcko + a stratified chemical-class split; add
  DataSAIL only if the in-repo split proves insufficient (dependency policy §6).
- **CLI:** `argparse`. `[DERIVED: pm_mining/scripts/*.py all use argparse — stay consistent]`

## 3. Data layer
- **No database.** Flat, diffable CSV on disk is the storage layer, with a documented star
  schema. `[DERIVED: PM data/README.md; pm_mining/out/*.csv]` Rationale: the artefacts must be
  reviewable in a diff and depositable as-is.
- **Controlled vocabulary:** `PM data/pm_plate_maps.csv` — 960 rows, PM1–PM10, one row per well.
  `(plate_id, well)` is the join key everywhere. **Never join on compound name** — the same
  compound appears on multiple plates and sources use inconsistent synonyms.
  `[DERIVED: PM data/README.md]`
- **Compound identity:** canonical RDKit SMILES + InChIKey. InChIKey is the deduplication key
  across sources; SMILES is the model input. `[DERIVED: activity_sacc.csv carries Resolved_InChIKey]`
- **The grain:** one row = one measured well, one paper/assay, one strain, with full provenance
  (`pm_mining/pmlib/schema.py` `FIELDS`). Every matrix and every training table is a **view** over
  that grain, regenerable without re-extraction. `[DERIVED: pm_mining/pmlib/schema.py docstring]`
- **Training table contract** `[TARGET]` — the current `activity_*.csv` files carry only
  `SMILES,ACTIVITY` (261 rows for putida) `[DERIVED]`, which cannot satisfy mission metric M5.
  Every future training table SHALL carry at minimum:
  `inchikey, smiles_canonical, compound_name, organism_id, activity, evidence_source
  (biolog|rbtnseq|literature), assay_metric, value_raw, threshold_applied, call_basis,
  plate_id, well, provenance_ref`.
- **Caching:** every external fetch (PubChem PUG REST, OPSIN, Europe PMC, BacDive) is cached to
  disk on first fetch and never re-fetched for content already held.
  `[DERIVED: pm_mining/pmlib/sources.py docstring]` Cache directories are `.gitignore`d;
  a manifest of what was fetched is committed.
- **Migrations:** none (no DB). Schema changes to a committed CSV require a new column plus an
  entry in `decisions.md`; destructive column removal requires an ADR.
- **Integrity audit:** `PM data/audit.py` is the model for this project — a script that exits 1
  on any structural violation, run after every edit including AI-made ones.
  `[DERIVED: PM data/audit.py docstring]` Extend it to cover the training table. `[TARGET]`

### 3b. Write isolation (ADR-021)
Phase P writes **only** under `analysis/putida/`. `Data/`, `GNN_manuscript `, `pipeline/`,
`PM data/`, `pm_mining/`, `biolog_pubs/`, `analysis/sacc/` and `compound_features_morfeus.csv`
are **read-only** to specs 029–032. A path guard in `analysis/putida/scripts/_common.py` raises
on any write outside the Phase P tree, and spec 029 carries a negative test for it. Regenerated
artefacts take new names; nothing is replaced in place.

## 4. Auth & authorization
**Not applicable.** No users, no sessions, no multi-tenancy — a local batch pipeline over public
data. Deleted rather than left empty (R22).

## 5. External services
| Service | Purpose | Failure posture |
|---|---|---|
| PubChem PUG REST | name → SMILES/CID resolution, structure validation | Cache-first. On failure, fall through to OPSIN, then queue for manual curation. Never silently drop a compound. `[DERIVED: manuscript §SMILES Conversion — 5–10% needed manual curation]` |
| OPSIN | systematic IUPAC name parsing | Secondary resolver; failures queue for manual curation |
| Fitness Browser (fit.genomics.lbl.gov) | RB-TnSeq fitness labels | Snapshot to disk with an access date; the snapshot, not the live site, is the citable input |
| Europe PMC | full text + supplementary for `pm_mining` | Cached; re-run must not re-hit `[DERIVED: pmlib/sources.py]` |
| BacDive | independent validation track A | Cached; disagreement is reported, not reconciled silently `[DERIVED: pm_mining/out/bacdive_agreement.csv]` |
| Zenodo | code + data deposit with DOI at submission | Manual, one-time, at submission |

**No LLM API is in the result path.** A model may write a `pm_mining` extraction spec (a
reviewable JSON document) or draft prose; it never produces a number that reaches a table without
a deterministic script regenerating it. `[DERIVED: pm_mining/README.md — "in production a model
writes the same spec"]`

## 6. Build & dependencies
- **Package manager:** `uv`, one lockfile per environment (`uv.lock`). Lockfiles are committed
  and are the reproducibility contract. `[TARGET]` `[ASSUMED: uv over conda; xtb may force a
  conda-forge env for the Morfeus path — if so, commit conda-lock output as the second lock and
  record it in decisions.md]`
- **Version pinning is total.** `chemprop`, `autogluon`, `morfeus`, `xtb`, `rdkit`, `torch`,
  `numpy`, `scikit-learn` — all pinned to exact versions, all printed into every run's manifest.
  Reviewer finding C6 was raised specifically because only RDKit was versioned.
  `[DERIVED: report.md §4.7]`
- **Build:** none (no compiled artefact). `uv sync` is the whole build.
- **Dependency policy:** a new dependency is allowed when it (a) replaces ≥50 lines we would
  otherwise write, (b) is actively maintained, and (c) has an OSI licence compatible with
  publication. Disqualifying: unmaintained >24 months, a heavy transitive tree pulled in for one
  function, or anything requiring a paid account. Adding a dependency to `src/` requires a line in
  `decisions.md`. Adding one that changes a reported number requires an ADR.
- **Run manifest.** Every pipeline invocation writes `runs/<run_id>/manifest.json` containing:
  git SHA, lockfile hash, all package versions, the RNG seed, the split definition hash, the input
  file hashes, and the exact argv. A result without a manifest is not a result. `[TARGET]`

## 7. Evaluation protocol standards *(project-specific; the authority for every NFR)*
These are hard bars, not preferences. They exist because the reviewer report identified their
absence as the paper's top two defects `[DERIVED: report.md §3.1, §3.2]`.

1. **Every reported metric names its split.** Split type (`random` | `scaffold` | `class_holdout`
   | `time` | `organism_holdout`), the seed, and the fold count appear in the table or caption.
   An unlabelled split is a defect.
2. **Scaffold or class-held-out is reported alongside random, always.** Never random alone.
3. **Splits are computed once, hashed, and committed** so every model sees the identical
   partition. Comparing two models on two different splits is prohibited.
4. **At n≈260, single-split point estimates are not evidence.** Use repeated stratified k-fold
   (≥5×5) or nested CV where hyperparameters are tuned; report mean ± bootstrap 95% CI
   (n=1,000 resamples). `[DERIVED: report.md §4.4]`
5. **Feature-budget parity.** Models compared in one table receive the same feature set, or the
   difference is stated in that table's caption. `[DERIVED: report.md §3.2 — the 200-vs-21 confound]`
6. **Equal tuning effort.** A baseline gets the same hyperparameter-search budget as the favoured
   model, and the budget is reported.
7. **Primary metrics:** AUROC **and** AUPRC (baseline = prevalence), plus MCC, F1, precision,
   recall. Prevalence is reported next to AUPRC in every table.
   `[DERIVED: manuscript §Evaluation Metrics]`
8. **Calibration is reported**, not assumed: reliability curve + ECE for the primary model.
9. **Uncertainty that is computed is shown.** Ensemble variance and the seed-scan prediction
   frequency distribution are figures, not internal artefacts.
10. **Applicability domain is reported** per prediction: max Tanimoto to training set, nearest
    training neighbour, and an in/out-of-domain flag.
11. **No test-set peeking.** Thresholds, feature selection and early stopping are chosen on
    validation folds only. The Tanimoto baseline's threshold in particular is fit on validation,
    never test. `[DERIVED: manuscript §Baseline — states validation-set optimisation; keep it]`
12. **Label heterogeneity is analysed, never hidden.** Where Biolog and RB-TnSeq both cover a
    compound, report concordance; if sources disagree materially, model them separately or add a
    source indicator and report the sensitivity. `[DERIVED: report.md §3.3]`
13. **Organism claims are bounded by organisms evaluated.** No "broadly applicable" without an
    organism-held-out evaluation. `[DERIVED: report.md §3.4]`
14. **A no-molecular-input comparator is mandatory whenever the data was assembled from more
    than one source.** If a dataset pools assays, Biolog plates, evidence types or publications,
    no metric may be reported for it without — on the identical folds — a comparator that
    consumes *only* the group identifier and no molecular features. If that comparator's 95% CI
    contains the structural model's point estimate, the result is reported as **confounded**.
    `[DERIVED: ADR-014 — a plate-prior comparator reached AUROC 0.767 (95% CI 0.703-0.823) on
    the S. cerevisiae table, containing the published 0.753 and exceeding the re-run D-MPNN on
    every split. The confound was invisible while the results table held only structural models.]`
15. **The target must be a function of the molecule.** A structure carrying more than one
    distinct label within the reported scope is excluded, and the exclusion count is published.
    Voting, averaging or `max`-ing a contradictory label is prohibited — it fabricates a value
    the assay never produced. `[DERIVED: ADR-008]`
16. **Leakage is measured, not asserted.** Every split reports, per fold, the fraction of
    held-out compounds whose maximum Tanimoto similarity to the training set is >= 0.999 and
    >= 0.7, plus the median. "Scaffold split" without that table is an unsupported claim.
    `[DERIVED: the published 80/20 partition placed an identical structure in training for 37%
    of its test set]`
17. **Every split is seeded and the seed is recorded.** A partition produced by an unseeded
    shuffle cannot be regenerated and therefore cannot support a reported number.
    `[DERIVED: data_analysis_V2.ipynb cells 7-8 — df.sample() with no random_state]`

## 8. Testing strategy
- **Framework:** `pytest`. `[TARGET — no tests exist in the repo today]`
- **Layers:**
  - *unit* — featurisers, resolvers, split functions, threshold logic. Deterministic, no network.
  - *integration* — a 20-compound fixture running end-to-end from labels to metrics in <60 s.
  - *audit* — structural integrity of committed CSVs (`audit.py` pattern), exit 1 on violation.
  - *regression* — golden metric file: the integration fixture's metrics are asserted to ±0.001,
    so a refactor that silently changes a number fails.
- **Coverage bar:** ≥80% on `src/substrate_gnn/`; no bar on `scripts/` or notebooks.
- **Always requires a test:** any featuriser, any split function, any label-thresholding rule,
  any metric computation, and every bug fix (the test reproduces the bug first).
- **Network is banned in tests.** External calls are replayed from committed cache fixtures.
- **Determinism:** every test seeds explicitly; a test that passes only on some seeds is a bug in
  the test.
- **Run:** `uv run pytest -q` · audit: `python3 "PM data/audit.py"`

## 9. Code conventions
- **Directory layout** `[TARGET]`:
  ```
  src/substrate_gnn/     # importable library: featurise, split, models, metrics, domain
  scripts/               # numbered, single-purpose CLI entry points (NN_verb_noun.py)
  configs/               # declarative YAML: one file per experiment, committed
  data/raw/              # immutable inputs, read-only, never edited in place
  data/interim/          # generated, gitignored, regenerable
  data/processed/        # committed training tables + committed split definitions
  runs/                  # per-run manifests, metrics, predictions (gitignored except manifests)
  figures/               # generated by scripts, never hand-edited
  sdd/                   # this constitution and every feature spec
  pm_mining/  "PM data"/  biolog_pubs/   # existing upstream label providers, unchanged
  ```
- **Numbered scripts.** Entry points are `NN_verb_noun.py` and are runnable in numeric order to
  reproduce everything. `[DERIVED: pm_mining/scripts/00…06 — keep the convention]`
- **Naming:** `snake_case` functions and files; `UPPER_SNAKE` module constants; column names
  `snake_case` in every generated CSV.
- **Module docstring first.** Every module opens with a docstring stating *why the module exists
  and what architectural decision it encodes*, not what the functions are.
  `[DERIVED: pm_mining/pmlib/*.py — the existing standard, and a good one; match it]`
- **Module boundaries:** `src/` never imports from `scripts/`; `scripts/` orchestrates only.
  Nothing imports a notebook.
- **The seam rule.** Semantic judgements go into declarative committed data (a JSON/YAML spec or
  config), never into code branches. Code stays mechanical and deterministic, so a judgement can
  be diffed and reviewed on its own. `[DERIVED: pm_mining/README.md §How extraction works]`
- **Error handling:** fail loudly and early on a bad input. A compound that cannot be resolved,
  a well that does not exist on a plate, or a symbol with no rule is written to a rejects file
  with a reason — never dropped silently, never defaulted.
  `[DERIVED: pmlib/schema.py — "the cheap half of QC"]`
- **Configuration:** all experiment parameters in a committed YAML under `configs/`. No magic
  numbers in code, no parameters passed only on a command line that nobody records.
- **Secrets:** none required (all sources are public, unauthenticated). If an API key ever
  becomes necessary it goes in `.env`, is `.gitignore`d, and is never printed.
- **Randomness:** one `--seed` flag per entry point, threaded to Python/NumPy/PyTorch, recorded
  in the run manifest. No unseeded `random`, no bare `np.random`.
- **Format / lint:** `uv run ruff format .` · `uv run ruff check .` · `uv run mypy src`

## 10. Data & scientific-integrity bar *(replaces the template's security bar)*
- **Inputs under `data/raw/` are immutable.** They are never edited in place; a correction is a
  new file plus an errata row explaining it. `[DERIVED: PM data/pm_errata.csv — 60 rows, each
  normalisation recorded with its reason]`
- **Stereochemistry is load-bearing.** `D-Serine` must never match `L-Serine`. Strict matching
  first; any relaxed match is tagged for human review, never accepted silently.
  `[DERIVED: pm_mining/README.md §Guards]`
- **Plate-family evidence required.** Gen III / EcoPlate / FF / MT2 / PM-M share substrates with
  PM1/PM2; a compound is only assigned a PM well given positive evidence of a PM1–PM8 plate.
  `[DERIVED: pm_mining/README.md §Guards]`
- **No hand-edited derived files.** Anything downstream of `data/raw/` is script-generated. A
  hand edit is a defect that must be replaced by code.
- **No result without provenance.** Every number in the manuscript traces to a `runs/<run_id>/`
  manifest, and every label traces to an assay + threshold.
- **Negative results are reported.** An experiment that weakens the paper's claim is written up;
  the claim moves, not the evidence.
- **Dependency scanning:** `uv run pip-audit` before deposit; a known-vulnerable pin is fixed or
  its risk noted.

## 11. Accessibility & i18n
**Not applicable** — no user interface, English-only research artefacts. Two adjacent bars are
kept instead: (a) every generated figure must be legible in greyscale and use a
colourblind-safe palette; (b) every committed CSV must be readable by a human in a text editor
(UTF-8, no BOM — note `activity_putida.csv` currently has one `[DERIVED]`).

## 12. Observability
- **Log format:** stdlib `logging`, one line per record, `LEVEL | module | message`, to stderr;
  a full copy to `runs/<run_id>/run.log`. `[DERIVED: pm_mining/out/*.log — the existing pattern]`
- **Every entry point must emit:** run id, git SHA, seed, resolved input paths + hashes, package
  versions, elapsed time, and counts of `processed / rejected / skipped` with reasons.
- **Rejects are first-class output:** `runs/<run_id>/rejects.csv` with a reason column. A run that
  silently processes fewer rows than its input is a defect.
- **Metrics artefact:** `runs/<run_id>/metrics.json` — every metric with its CI, the split id, and
  the fold breakdown. Manuscript tables are generated from these files, never typed by hand.

## 13. Performance budgets
| Surface | Budget | Measured by |
|---|---|---|
| Unit + integration test suite | < 120 s total | `uv run pytest --durations=10` |
| Featurisation, full library (n≈260, RDKit 2D) | < 2 min, CPU | wall clock in run manifest |
| Morfeus + GFN2-xTB conformer pipeline (n≈260) | < 4 h, CPU, checkpointed per compound and resumable | wall clock; resume verified by killing and restarting |
| One 5×5 repeated-CV chemprop evaluation | < 90 min, CPU | wall clock in run manifest |
| Full reproduction, cold clone → all manuscript metrics | < 12 h unattended, single command | timed reproduction run (mission metric M3) |
| Prediction on a new compound list (n≤1,000), trained model in hand | < 5 min | wall clock |

The 2,000-seed robustness scan is exempt and runs as a separate, explicitly long job; its output
is committed so it need not be re-run to reproduce the paper.

## 14. Environments & delivery
- **Local:** `uv sync` in the `model` env; `uv sync --project data-env` for the mining tools.
- **CI:** GitHub Actions `[TARGET]`, on every push: `ruff format --check` → `ruff check` →
  `mypy src` → `pytest -q` → `python3 "PM data/audit.py"` → the 20-compound integration fixture
  with golden-metric assertions. Long training jobs never run in CI.
- **"Staging / production":** none. The delivery target is a **Zenodo deposit** at submission
  containing: source at a tagged commit, both lockfiles, `data/raw/` inputs, the committed
  training table, the committed split definitions, all `runs/*/manifest.json` + `metrics.json`
  for reported results, and a `REPRODUCE.md` with the one command.
- **Rollback:** git tags per manuscript version (`v1-submission`, `v2-revision`). A retracted
  number is corrected by a new tag plus a `decisions.md` entry — never by rewriting history.
- **Version control:** `git init` at the project root is a prerequisite for all of the above and
  does not exist yet. See `decisions.md` D-002.

## Pre-merge gate (the exact command sequence)
```bash
uv run ruff format . && uv run ruff check . && uv run mypy src && uv run pytest -q && python3 "PM data/audit.py"
```

## Assumptions
- `[ASSUMED]` `uv` for dependency management; a conda-forge env may be required for `xtb` and
  would then be the second committed lockfile.
- `[ASSUMED]` Python 3.12 for the modelling env — verify chemprop/AutoGluon/torch wheel support
  at build time and record the actual resolved versions in `decisions.md`.
- `[ASSUMED]` GitHub as the remote and GitHub Actions as CI, consistent with the existing
  `github.com/saadnaseem/IUPAC_to_SMILES` pipeline `[DERIVED: manuscript §Code Availability]`.
- `[ASSUMED]` CPU-only budgets in §13. Revise via ADR if a GPU is available.
- `[ASSUMED]` `ruff` + `mypy` as the toolchain; no linter config exists in the repo today.

## Changelog
- 2026-09-08 — added §7 bars **14-17** (mandatory no-molecular-input comparator; target must be
  a function of the molecule; leakage measured not asserted; splits seeded and recorded) after
  the Phase S Saccharomyces audit. See ADR-008, ADR-014, and `analysis/sacc/VERDICT.md`.
- 2026-09-08 — created.
