# Roadmap — substrate-gnn

> Status: draft · Last updated: 2026-09-08
> The **when**. Sizes are S (<1 day) / M (1–3 days) / L (>3 days, split at spec time).
> Anchor: **manuscript resubmission December 2026** (`USER`). Everything is sequenced backwards
> from the gating experiment, which is Phase 1.

## Current phase
**Phase P — *P. putida* three-method benchmark** (specs 029–032), opened 2026-10-11 by the user
as the manuscript's gating work. Phase S (*S. cerevisiae* audit) is complete as an audit and its
remaining tasks are close-out, not blockers — its one open question over the headline organism
(spec 027 TG-04) was **answered** on 2026-10-11; see ADR-016.

**Phase 0 — Reproducible foundation** remains open, but two of its premises are now **corrected**:

- ~~"the modelling code is not in this tree"~~ — **it is.** `pipeline/` holds the chemprop 1.7.1
  source, `hyperparameters.json`, the 10 trained checkpoints with their `args.json`, and the
  notebooks that built the splits and computed the metrics, for all three organisms.
  `[DERIVED: pipeline/biolog_data_V9_{saccromyces,ecoli}_09242025, pipeline/biolog_data_V10_trained_on_all_data, pipeline/putida]`
  This closes the roadmap's largest open sizing question and removes the "convert Phase 0 from
  ~1 week to ~3" risk noted under Sequencing notes.
- ~~"rdkit/chemprop/torch not installed"~~ — a working Python 3.12 environment has been built
  and the whole Saccharomyces pipeline runs in it. Versions are recorded in
  `sdd/specs/028-sacc-test-harness/validation.md` CK-07, ready to be pinned. chemprop 1.7.1
  does **not** support the system's Python 3.13, so the pinned interpreter is load-bearing.

Still true, and now the project's single largest risk: **there is no version control.** Eight
scripts, three label tables, nine split files and ten figures exist only in a Google Drive
folder with no history. `[DERIVED: git: no]`

## Phase S — Saccharomyces audit and correction *(unplanned; ran 2026-09-08)*
Goal: establish whether the *S. cerevisiae* result measures what it claims to, and scope the
correction across organisms.
Exit criterion: a provenance-carrying label table, leakage-controlled and confound-controlled
metrics with CIs, a verdict on the published number, and a measured answer to whether the same
defect affects the other two organisms.

> This phase was not in the original roadmap. It exists because re-parsing the raw
> supplementary workbook showed the *S. cerevisiae* target merges four Biolog plates measuring
> three different nutrient phenotypes, with prevalence running 0.135 to 0.698 — and a
> comparator given only the source plate, and no molecule at all, reaches AUROC 0.767
> [0.703, 0.823], which contains the published 0.753. See `analysis/sacc/VERDICT.md`.
>
> **The defect is organism-specific.** The same probe on *P. putida* (0.684 vs published 0.86)
> and *E. coli* (0.537 vs 0.75) does **not** explain their numbers. The headline result is not
> affected by this failure mode — though *P. putida*'s RB-TnSeq subset carries a 2×
> evidence-type prevalence gap that is still unchecked (FS.7).

| # | Feature | Size | Serves | Depends on | Spec | Status |
|---|---|---|---|---|---|---|
| FS.1 | Provenance-carrying label table from the raw workbook; (plate, well) key; attrition flow; declarative audit | M | M5 | — | `sdd/specs/021-sacc-label-provenance` | **done** (1 task blocked on user) |
| FS.2 | Target definition: carbon-only scope, contradictory labels dropped, plate-prior confound probe as a mandatory comparator | M | M1, M4, M5 | FS.1 | `sdd/specs/022-sacc-target-definition` | **core done**, gate open (TG-06) |
| FS.3 | Seeded, hashed, committed splits — random / scaffold / chemical-class — plus a per-fold leakage report | M | M1, M3 | FS.2 | `sdd/specs/023-sacc-splits-and-leakage` | **done** (2 tasks open) |
| FS.4 | Honest re-benchmark: 7 models × 3 splits × 3 variants on identical folds, feature-matched baseline, bootstrap CIs | L | M1, M2, M4 | FS.3 | `sdd/specs/024-sacc-honest-rebenchmark` | **run complete**, polish open |
| FS.5 | SMILES-resolution QC gate and versioned errata; 5.1% of structures are chemically mis-resolved | M | M5 | FS.1 | `sdd/specs/025-sacc-smiles-resolution-qc` | specified, **not built** |
| FS.6 | Ten script-generated figures, results table, verdict memo, manuscript change list | M | M2, M3 | FS.4 | `sdd/specs/026-sacc-figures-and-report` | **figures + reports done**, delivery open |
| FS.7 | Cross-organism label audit — is the defect specific to *S. cerevisiae*? | L | M2, M5 | FS.2 | `sdd/specs/027-cross-organism-label-audit` | **go/no-go answered**, exact work open |
| FS.8 | pytest harness, negative test per abort path, golden-metric regression, pinned environment | M | M3 | FS.4 | `sdd/specs/028-sacc-test-harness` | specified, **not built** |

### What Phase S changes elsewhere in this roadmap
- **F0.3 is no longer the critical path.** The modelling code exists; recovering it is
  re-packaging, not rewriting.
- **F1.1, F1.2, F1.4 have a working reference implementation** in `analysis/sacc/scripts/03_splits.py`
  and `04_benchmark_baselines.py` — split types, hashing, leakage reporting, pooled-OOF
  bootstrap CIs and the applicability-domain calculation are all built and can be generalised
  to *P. putida* rather than written fresh.
- **F2.1 is done for one organism.** `rdkit2d_gbm` is the feature-matched comparator.
- **F2.3/F2.6 generalise into FS.7**, which makes provenance recovery organism-generic.
- **F3.2 (transfer evaluation) now has its answer for *S. cerevisiae***: a weak signal
  (AUROC ≈ 0.74, CI lower bound above 0.5) that survives scaffold and class holdout but does
  not beat a Tanimoto 1-NN baseline. The "broadly applicable" claim is not supportable.
- **A new mandatory bar:** every reported metric ships beside a comparator that sees no
  molecular input. Added to `tech-stack.md` §7 via ADR-014.

## Phase P — *P. putida* three-method benchmark *(the manuscript's core; specs 029–032)*

> Opened 2026-10-11 (`USER`). This is the phase that produces the manuscript's results section.
> Scope decisions are ADR-015 … ADR-018.

**Goal.** Produce the three-way comparison the manuscript claims but does not yet contain:
Tanimoto/kNN, Morfeus+AutoML and chemprop D-MPNN, measured on **one** canonical dataset, on
**identical committed folds**, under repeated nested CV, each beside a no-molecular-input
comparator and a Biolog-only sensitivity row.

**Why it opens now.** ADR-015 established that the three published numbers were measured on
different datasets and are not comparable. ADR-016 answered the last open confound question on
the headline organism: the evidence-source prior reaches AUROC ≈0.70 (0.687–0.709 across
plausible boundaries; 0.7045 under an independent assignment) against the published 0.868 — real
signal survives the ≈0.17 gap, but 21.8% of rows come from a source that is positive by
construction.

| ID | Feature | Serves | Depends on | Size |
|---|---|---|---|---|
| **FP.0** | Canonical label table: provenance, dedup, conflict removal, splits (spec 029 TG-01…03, shared) | M5, M1 | ADR-015/016/017 | M |
| **FP.1** | **029** — Tanimoto/kNN baseline + chemical-space & dimensionality-reduction analysis | M1, M4 | FP.0 | M |
| **FP.2** | **030** — Morfeus 3D/electronic descriptors + AutoGluon, with feature-matched RDKit-2D and ECFP comparators | M4 | FP.0 | L |
| **FP.3** | **031** — chemprop D-MPNN, nested tuning, ensembling, calibration, uncertainty | M1, M2 | FP.0 | L |
| **FP.4** | **032** — head-to-head comparison, statistical tests, manuscript figures and tables | M1, M2, M4 | FP.1–3 | L |

**Exit criteria.** One results table holding all three families plus both comparators, every cell
with a bootstrap 95% CI and a named split; a figure set regenerated by script from committed
folds; and a verdict memo stating whether the manuscript's "GNNs outperform descriptor
approaches" claim survives, is weakened, or is withdrawn.

**Explicit non-outcome.** The ranking is an open empirical question. "The D-MPNN does not beat
the baselines at n≈233" is a publishable result and the specs are written to permit it
(mission principle 1).

## Phase 0 — Reproducible foundation
Goal: make it possible to run an experiment whose result can be believed and re-run.
Exit criterion: a cold clone + `uv sync` reproduces the **existing** random-split AUROC to ±0.01
via one command, with a run manifest recording git SHA, seeds and all package versions.

> This phase is plumbing, not science. It is here because Phase 1's result is worthless if it
> cannot be regenerated — reviewer finding C6. It can be compressed by dropping F0.5 (CI) to
> Phase 3, at the cost of catching regressions by hand.

| # | Feature | Size | Serves | Depends on | Spec | Status |
|---|---|---|---|---|---|---|
| F0.1 | `git init` + repo layout per `tech-stack.md` §9 + `.gitignore` + `REPRODUCE.md` stub | S | M3 | — | `sdd/specs/001-repo-foundation` | planned |
| F0.2 | Pinned `model` + `data` environments; resolve chemprop/AutoGluon/torch/rdkit/xtb versions; commit lockfiles; record resolved versions in `decisions.md` | M | M3, M6 | F0.1 | `sdd/specs/002-pinned-environments` | planned |
| F0.3 | Recover the modelling code into `src/substrate_gnn/` + `scripts/`; featurisers, training and metrics as importable, seeded, manifest-emitting modules | L | M3, M4 | F0.2 | `sdd/specs/003-pipeline-recovery` | planned |
| F0.4 | 20-compound integration fixture + golden-metric regression test + `pytest` harness | M | M3 | F0.3 | `sdd/specs/004-test-harness` | planned |
| F0.5 | GitHub Actions running the §"Pre-merge gate" sequence | S | M3 | F0.4 | `sdd/specs/005-ci` | planned |

## Phase 1 — Leakage-controlled re-benchmark *(the gating experiment)*
Goal: establish whether the headline result survives a split that forbids near-analogues from
straddling train and test.
Exit criterion: scaffold-split **and** chemical-class-held-out AUROC/AUPRC with bootstrap 95% CIs
for *P. putida*, reported beside the random-split numbers from the identical committed split
definitions — **and** the manuscript claim either upheld or rewritten to match the result.

> Reviewer's recommendation #1, scored as "potentially decisive for the whole paper". Its outcome
> determines the content of Phases 2–3, so it goes first and nothing waits on it.

| # | Feature | Size | Serves | Depends on | Spec | Status |
|---|---|---|---|---|---|---|
| F1.1 | Split module: random / Bemis-Murcko scaffold / chemical-class holdout; splits computed once, hashed, committed; leakage assertion (max cross-split Tanimoto reported per split) | M | M1 | F0.3 | `sdd/specs/006-splitting` | planned |
| F1.2 | Repeated-CV evaluation harness: 5×5 stratified, bootstrap 95% CIs (n=1,000), `metrics.json` per run, prevalence beside every AUPRC | M | M1, M4 | F1.1 | `sdd/specs/007-cv-harness` | planned |
| F1.3 | Re-benchmark chemprop D-MPNN + Tanimoto-kNN + Morfeus-AutoGluon across all three splits on the identical partitions | L | M1, M2 | F1.2 | `sdd/specs/008-rebenchmark` | planned |
| F1.4 | Applicability-domain report: per-compound max training Tanimoto, nearest neighbour, in/out-of-domain flag; performance stratified by domain | M | M1 | F1.3 | `sdd/specs/009-applicability-domain` | planned |
| F1.5 | Verdict memo: does the claim hold? Rewrite the abstract/results claim to whatever the CIs support | S | M2 | F1.4 | `sdd/specs/010-claim-reconciliation` | planned |

## Phase 2 — De-confound and validate
Goal: remove the two remaining "the number might mean something else" objections, and show the
uncertainty that was already computed.
Exit criterion: every model in every results table shares a feature budget and a tuning budget;
Biolog↔RB-TnSeq concordance is quantified with a stated OD₅₉₅ threshold and a sensitivity
analysis; CIs, calibration and the seed-scan distribution appear as figures.

| # | Feature | Size | Serves | Depends on | Spec | Status |
|---|---|---|---|---|---|---|
| F2.1 | Feature-matched baselines: AutoGluon on the same ~200 RDKit descriptors; ECFP + gradient boosting; equal, reported tuning budget | M | M4 | F1.2 | `sdd/specs/011-feature-matched-baselines` | planned |
| F2.2 | Feature-set ablation on the D-MPNN: graph only, graph + RDKit, RDKit only, Morfeus only — isolates architecture from feature budget | M | M4 | F2.1 | `sdd/specs/012-feature-ablation` | planned |
| F2.3 | Provenance-carrying label table per `tech-stack.md` §3; recover the exact 48 h OD₅₉₅ threshold from the raw plate-reader export; extend `audit.py` to the training table | L | M5 | F0.3 | `sdd/specs/013-label-table` | planned |
| F2.4 | Biolog↔RB-TnSeq concordance on overlapping compounds; threshold sensitivity sweep; source-indicator model or separate models if they disagree | M | M5 | F2.3 | `sdd/specs/014-label-concordance` | planned |
| F2.5 | Uncertainty & calibration reporting: bootstrap CIs into every table, reliability curve + ECE, 2,000-seed prediction-frequency figure, list of consistently misclassified compounds | M | M1, M4 | F1.2 | `sdd/specs/015-uncertainty-reporting` | planned |
| F2.6 | Reconcile the compound-count discrepancy: the training table has **261** rows, the manuscript says 265, the reviewer flagged 220 — publish an attrition flow (names in → resolved → featurised → modelled) | S | M5 | F2.3 | `sdd/specs/016-attrition-flow` | planned |

## Phase 3 — Publishable and depositable
Goal: close every readiness item the reviewer raised and make the paper reproducible by a stranger.
Exit criterion: all results figures generated by committed scripts from committed `metrics.json`;
generalization claims bounded by the organisms actually evaluated; a full reference list; Zenodo
DOI live; a stranger reproduces the headline number from `REPRODUCE.md`.

| # | Feature | Size | Serves | Depends on | Spec | Status |
|---|---|---|---|---|---|---|
| F3.1 | Figure pipeline: ROC/PR with CI bands, confusion matrix, per-chemical-class performance, calibration — all script-generated, greyscale-legible, colourblind-safe | M | M3 | F2.5 | `sdd/specs/017-figures` | planned |
| F3.2 | Organism-held-out transfer evaluation for *E. coli* and *S. cerevisiae*; bound the "broadly applicable" claim; add an explicit Limitations section on the structure-only ceiling | M | M2 | F1.3 | `sdd/specs/018-transfer-evaluation` | planned |
| F3.3 | Prior-art engagement: full reference list; discuss and if feasible benchmark against one genome-based predictor or a GEM/FBA baseline (*P. putida* iJN1463 / gapseq); fix the JACS 10.1021/jacs.4c04670 attribution | M | — (C1) | F1.5 | `sdd/specs/019-prior-art` | planned |
| F3.4 | Zenodo deposit: tagged commit, both lockfiles, raw inputs, label table, committed splits, run manifests, `REPRODUCE.md`; DOI into the manuscript | S | M6 | F3.1 | `sdd/specs/020-deposit` | planned |

## Sequencing notes
- **F1.1 before every other Phase 1 item.** Committed, hashed split definitions are what make
  models comparable; producing them after any model is trained invites the exact leakage the
  phase exists to rule out.
- **F0.3 is the schedule's critical path.** The modelling code is not in this tree; if it cannot
  be recovered from the author's local machine it must be rewritten, which converts Phase 0 from
  ~1 week to ~3 and puts December at risk. Confirm F0.3's inputs exist before starting Phase 0.
- **F1 does not wait for F2.3.** Phase 1 runs on the current `SMILES,ACTIVITY` table so the
  gating question is answered early; the provenance rebuild lands in Phase 2 and Phase 1 is
  re-run only if the threshold recovery changes any label.
- **F1.5 gates Phase 3's prose.** Do not write results text until the verdict memo exists — if
  0.86 collapses toward 0.71 the paper's framing changes, not just its numbers.
- **F2.1/F2.2 are cheap once F1.2 exists** and are the fastest way to convert reviewer C2 from a
  3 to a 2. Run them immediately after Phase 1.
- **F3.3 is the only item with no code dependency** and can be done in parallel with anything.

## Milestones
| Date | Milestone | Hard? |
|---|---|---|
| 2026-09-08 | **Phase S — Saccharomyces confound found, scoped and corrected** | Done |
| 2026-09-12 | **Phase S close-out — FS.2 TG-06 gate, FS.7 TG-04 evidence probe, FS.8 TG-02 negative tests, `git init`** | Yes — FS.7 TG-04 is the last confound question over the headline claim |
| 2026-09-19 | Phase 0 exit — existing result reproducible from a cold clone | No |
| 2026-10-15 | Phase 1 exit — leakage-controlled numbers + verdict memo (mission M1) | Yes — everything downstream depends on the verdict |
| 2026-11-15 | Phase 2 exit — de-confounded tables, validated labels, uncertainty shown (M4, M5) | No |
| 2026-12-05 | Phase 3 exit — figures, bounded claims, DOI, reproduction verified (M3, M6) | Yes |
| Dec 2026 | Manuscript resubmission | Yes (`USER`) |

## Not now (deferred)
| Feature | Why deferred | Revive when |
|---|---|---|
| Multi-organism prediction toolkit / packaged library for others | Mission non-goal this cycle; depth on *P. putida* beats breadth for the paper | The paper is accepted and a second user asks for it |
| Prospective wet-lab validation of root-exudate predictions | Weeks of bench time; the current claim does not require it, and it is worthless if Phase 1 invalidates the model | Phase 1 upholds the claim and a reviewer asks for prospective evidence |
| Genome-conditioned hybrid model (structure + transporter/enzyme features) | The obvious answer to the organism-blindness critique, and a whole second paper | After resubmission; it is the natural follow-up |
| `pm_mining` production scale-up (model-written extraction specs at corpus scale) | The pilot's six hand-written specs are the gold set; scaling is a separate deliverable | Labels become the binding constraint on model quality |
| Nitrogen / phosphorus / sulfur source prediction (PM3–PM8) | Carbon-only scope; the plate reference already covers PM1–PM10 so the data exists | A collaborator needs a non-carbon phenotype |
| Learned / pretrained molecular embeddings (ChemBERTa, MolFormer, foundation models) | At n≈260 the expected gain over D-MPNN + descriptors does not justify the added dependency and tuning surface | The dataset exceeds ~2,000 compounds |
| DataSAIL similarity-aware splitting | In-repo Bemis-Murcko + class holdout is likely sufficient and is one fewer dependency | The in-repo split proves inadequate in F1.1 |
| Web UI / hosted prediction service | Mission non-goal | Never, within this constitution |

## Open product questions
| Question | Blocks | Owner |
|---|---|---|
| ~~Does the modelling code still exist, or must F0.3 rewrite it?~~ **ANSWERED: it exists in `pipeline/`.** | ~~Phase 0 sizing~~ | closed 2026-09-08 |
| **Was the *S. cerevisiae* four-plate merge deliberate?** If the intended target was "usable as any nutrient source", that is legitimate but needs its own name, prevalence table and mandatory plate-prior comparator. | FS.2 approval; the manuscript's framing | user |
| Given 20 carbon positives, is *S. cerevisiae* reported as a **result** or as a **limitations / transfer-bound** subsection? | FS.6, and the manuscript structure | user |
| Is ~10 h CPU acceptable to reproduce the 10-seed D-MPNN ensemble? Without it the D-MPNN cannot be fairly ranked against the baselines. | FS.4 TG-07, and any model-ranking claim | user |
| Who adjudicates the 15 chemically mis-resolved structures? The only step in Phase S that cannot be automated. | FS.5 TG-05 | user |
| **`git init` now?** Everything in Phase S is unversioned. | FS.8, M3, M6 — and recovery from any overwrite | user |
| Is the raw 48 h OD₅₉₅ plate-reader export complete enough to recover the exact binarisation threshold? | F2.3, F2.4 | user |
| Target journal — does it require a specific data-availability format or a reporting checklist? | F3.4 | user |
| Authoritative compound count: 261 (the file), 265 (the manuscript), or 220 (the reviewer's reading of the test split)? | F2.6 | user |
| Should the Morfeus descriptor list in the methods be corrected to the 21 columns actually present (SASA / dispersion / frontier-orbital), or were Sterimol/buried-volume/Fukui descriptors computed elsewhere? | F3.3 | user |

## Changelog
- 2026-09-08 — created.
- 2026-09-08 — added **Phase S** (Saccharomyces audit and correction, specs 021–028) after the
  plate-merge confound was found. Corrected two stale premises in Current phase: the modelling
  code **is** in the tree (`pipeline/`), and a working modelling environment now exists. Closed
  the F0.3 sizing question. Added six open product questions arising from Phase S. See ADR-007
  through ADR-014.
