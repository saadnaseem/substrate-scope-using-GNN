# Mission — substrate-gnn

> Status: draft · Last updated: 2026-09-08
> The **why**. Amend by appending to `sdd/product/decisions.md`, never by silent rewrite.

## 1. Pitch
A reproducible pipeline that predicts, from molecular structure alone, whether a named microbial
chassis can use a compound as a sole carbon source — so that hydrolysate and root-exudate
compounds which cannot be bought or plated can still be triaged before anyone runs an experiment.

## 2. Problem
- **Pain.** Deciding whether a chassis organism will consume the compounds in a biomass
  hydrolysate or waste stream currently requires physically testing each compound.
- **Who has it.** Metabolic engineers and bioprocess developers choosing a chassis/feedstock
  pairing; rhizosphere researchers picking root-exudate substrates. `[DERIVED: GNN_manuscript /June2026/GNN manuscript.md — Introduction]`
- **Current workaround.** Biolog Phenotype MicroArray plates (PM1 + PM2A ⇒ 190 unique carbon
  tests) plus RB-TnSeq fitness data, and genome-scale models with FBA.
- **Why that's inadequate.** PM assays are low-throughput and labour-intensive, and — decisively
  — **cannot test a compound that is not commercially available**, which is exactly the case for
  most deconstruction products. GEM/FBA needs the reaction to already be in the model.

## 3. Target users
### Metabolic engineer / bioprocess developer — primary
- Role / context: choosing a chassis or feedstock; holds a list of hydrolysate compounds, many
  unpurchasable, and needs a ranked shortlist worth the bench time.
- Technical level: comfortable with Python and a CSV; not an ML engineer.
- What they care about: a calibrated probability with an honest uncertainty, and knowing when the
  compound is outside the model's applicability domain.
- What they will not tolerate: a confident prediction on a molecule unlike anything in training.

### Reviewer / reproducer — secondary
- Role / context: peer reviewer or a lab reproducing the paper from the deposit.
- What they care about: that the reported number can be regenerated from a cold clone with one
  command, and that the split and label provenance are inspectable.
- What they will not tolerate: "available upon publication", unpinned versions, undisclosed splits.

## 4. Jobs to be done (ranked)
1. As an engineer, I need a utilization probability for a compound I can only describe as a
   SMILES string, so that I can decide whether to source or synthesise it.
2. As an engineer, I need to know when a compound falls outside the training chemistry, so that
   I do not act on an extrapolation.
3. As the author, I need every reported metric to be regenerable from committed code, pinned
   deps and a versioned label table, so that the manuscript survives review.
4. As the author, I need an evaluation that cannot be explained by train/test analogue leakage,
   so that "GNNs beat descriptors" is a defensible claim rather than an artefact.
5. As a reviewer, I need each binary label traceable to the assay and threshold that produced it,
   so that a heterogeneous Biolog + RB-TnSeq merge is auditable.

## 5. Differentiators
- **Better at:** triaging compounds that do not exist in any catalogue, because the model needs
  only a structure — no plate, no purified compound, no curated reaction in a GEM.
- **Better at:** honest small-data evaluation — scaffold-held-out splits, feature-matched
  baselines, and calibration reported as first-class results rather than appendix material.
- **Deliberately worse at:** mechanism. The model says *whether*, never *by which transporter or
  which enzyme*, because it never sees the genome.
- **Deliberately worse at:** breadth of organisms. Depth on *P. putida* KT2440 first; *E. coli*
  and *S. cerevisiae* are transfer probes, not supported targets.
- **Closest alternatives:** genome-based carbon-utilization classifiers (Yu/Li 2023, the
  DOE/Arkin Fitness-Browser ML effort), GEM/FBA (gapseq, *P. putida* iJN1463), and
  structure+sequence enzyme-specificity models (ESP / SPOT / EZSpecificity). Each needs a genome
  or a sequence; this needs a structure. `[DERIVED: proposal_review_20260615_110104/report.md §3.6]`

## 6. Success metrics
| Metric | Target | By when | How measured |
|---|---|---|---|
| M1 Leakage-controlled result exists | Scaffold/class-held-out AUROC + AUPRC with bootstrap 95% CI reported beside the random-split number for *P. putida* | 2026-10-15 | `validation.md` of the re-benchmark spec; both rows present in the results table |
| M2 Headline claim survives or is corrected | Scaffold-split D-MPNN CI lower bound exceeds the Tanimoto-kNN point estimate (0.71) — **or** the manuscript claim is rewritten to match | 2026-10-31 | CI comparison in the re-benchmark report; manuscript diff |
| M3 Cold-clone reproducibility | A fresh clone + pinned env regenerates every reported metric to ±0.01 with one command | 2026-11-30 | Reproduction run logged in CI or a pasted transcript |
| M4 Comparison is confound-free | Every model compared consumes the same feature budget, or the difference is stated in the table caption | 2026-11-15 | Results table review against `tech-stack.md` §7 |
| M5 Label auditability | 100% of activity rows carry source, assay, threshold and provenance columns | 2026-11-15 | `audit.py`-style integrity check exits 0 |
| M6 Deposit | Code + label table + splits deposited with a DOI, all versions pinned | Submission | Zenodo DOI resolves; `environment.lock` committed |

**Phase S progress against these metrics (2026-09-08).** For *S. cerevisiae* only:
**M1 satisfied** — scaffold- and class-held-out AUROC/AUPRC with bootstrap 95% CIs are reported
beside the random-split numbers, from identical committed split definitions
(`analysis/sacc/out/metrics_all_models.csv`). **M2 satisfied for this organism** — the claim was
tested and **corrected**; see `analysis/sacc/VERDICT.md`. **M4 satisfied for this organism** —
every model consumes the identical folds, and `rdkit2d_gbm` is feature-matched to the D-MPNN.
**M5 partially** — 100% provenance completeness on the label table, but the 5.1% SMILES
resolution error rate is unresolved. **M3 and M6 unchanged** — still blocked on version control.

Metrics are stated as **reporting obligations**, not as performance targets to be hit. A
scaffold-split AUROC of 0.72 honestly reported and bounded satisfies M1; 0.90 from an unlabelled
random split does not.

## 7. Product principles (tie-breakers)
1. **Honest evaluation over a favourable number.** When a split, metric or CI makes the result
   look worse, it is reported anyway and the claim is rewritten to match.
2. **Provenance beats convenience.** Every label carries its source, assay and threshold. A row
   that cannot say where it came from does not enter the training table.
3. **Spec at the seam.** Semantic judgements (which column is which strain, what a symbol means,
   what threshold applies) live in versioned declarative specs; code stays mechanical and
   deterministic. `[DERIVED: pm_mining/pmlib/extract.py — the project's existing architecture]`
4. **Baselines get equal effort.** A comparator is tuned, feature-matched and given the same
   compute as the favoured model, or the comparison is not reported.
5. **Reproducible from cold.** No result exists until a fresh clone with pinned deps can
   regenerate it. Hand-edited intermediate files are a defect.
6. **Claims bounded by the applicability domain.** Every prediction ships with an uncertainty and
   a domain flag; every organism claim is bounded by the organisms actually evaluated.
7. **Small data demands discipline.** At n≈260, prefer repeated/nested CV, ensembles and interval
   estimates over single-split point estimates.

## 7b. The quality rubric (ADR-019)
Every experiment, analysis and figure is scored 1–5 on **validity, rigour, reproducibility,
honesty and communication**; the score is the **minimum** across dimensions. Below 4 on any
dimension, the deliverable is re-run under a changed method rather than re-presented. Full
definition: `sdd/standards/rubric.md`. Nothing enters the manuscript below 4 except a shortfall
declared irreducible after three loops and published as a named limitation.

## 8. Constraints
- **Timeline:** manuscript resubmission targeted **December 2026** (`USER`). The
  leakage-controlled re-benchmark is the gating experiment and must land first.
- **Team / capacity:** one researcher (<EMAIL>) plus advisor review. `[ASSUMED]`
- **Budget:** no paid compute assumed; must run on a laptop or a lab workstation, CPU-only if
  necessary. `[ASSUMED — n≈260 makes this realistic; revise via ADR if a GPU becomes available]`
- **Compliance / policy:** LBNL affiliation; publication requires code + data deposit with a DOI
  (`USER`). No human-subject or restricted data involved.
- **Platform / environment:** macOS (Darwin 23.2.0), Python 3.13.5 `[DERIVED: python3 -V]`.
  Project currently lives in a Google Drive folder and is **not** under version control
  `[DERIVED: git: no]` — see `decisions.md` D-002.

## 9. Non-goals (mandatory)
- **Not a mechanistic model.** No transporter, enzyme, or pathway attribution; no reaction
  prediction. Structure-only, by construction.
- **Not a genome-scale metabolic model** and not a replacement for FBA. GEMs are comparators, not
  components.
- **Not a general multi-organism toolkit** in this cycle. *E. coli* and *S. cerevisiae* are
  transfer evaluations that bound the generalization claim; they are not supported targets.
- **Not nitrogen / phosphorus / sulfur source prediction.** Carbon sources only (PM1/PM2A),
  even though `PM data/` covers PM1–PM10.
- **Not a hosted service, web app or GUI.** CLI + notebooks + CSV in, CSV out.
- **Not a wet-lab data-capture system.** Plate-reader output is an input, not a managed asset.
- **Not a literature-mining product.** `pm_mining/` and `PM data/` are upstream label providers
  under this constitution, not user-facing deliverables. `[DERIVED: pm_mining/README.md]`
- **Not a chemical-property predictor.** logP, solubility and ADMET are features, never targets.

## 10. Glossary
| Term | Means |
|---|---|
| **activity / utilization** | The binary target: 1 = organism grows on the compound as sole carbon source, 0 = does not. `[DERIVED: Data/Data with SMILES/activity_putida.csv column ACTIVITY]` |
| **Biolog PM** | Biolog Phenotype MicroArray. PM1 (cat. 12111) + PM2A (cat. 12112) = 190 unique carbon tests, read as tetrazolium-violet reduction at OD₅₉₅. |
| **RB-TnSeq** | Randomly barcoded transposon-insertion sequencing; gene-level fitness across growth conditions (Fitness Browser, fit.genomics.lbl.gov). A *second, different* evidence type for the same label. |
| **D-MPNN** | Directed Message Passing Neural Network — the chemprop architecture; messages pass on directed bonds, excluding the reverse direction. |
| **descriptor set** | A fixed vector of computed molecular properties. Two are in play: **Morfeus** (21 3D steric/electronic) and **RDKit 2D** (~200). |
| **Morgan / ECFP** | Circular fingerprint (radius 2, 2048 bits) used for Tanimoto similarity. |
| **Tanimoto-kNN baseline** | The similarity floor: classify by maximum Tanimoto similarity to training actives. |
| **random split** | Compounds assigned to train/test at random. Optimistic when the library is chemically autocorrelated. |
| **scaffold split** | Train/test partitioned by Bemis-Murcko scaffold (or chemical class) so near-analogues cannot straddle the split. The leakage control. |
| **leakage** | A near-analogue of a test compound appearing in training, inflating the metric. |
| **applicability domain** | The chemical region where the model's error is characterised; outside it, predictions are extrapolation. |
| **AUPRC** | Area under the precision-recall curve. Baseline = class prevalence, so it is the informative metric under imbalance. |
| **ECE / calibration** | Expected calibration error — whether a predicted 0.8 is right 80% of the time. |
| **spec (pm_mining sense)** | A per-table JSON document holding the semantic judgements of an extraction, kept separate from mechanical code. Distinct from an SDD spec under `sdd/specs/`. |
| **(plate, well)** | The join key for all phenotype data. **Never join on compound name.** `[DERIVED: PM data/README.md]` |
| **observation** | One measured well, one paper, one strain — the grain of `pm_mining/out/observations_pilot.csv`. The microbe × compound matrix is a *view* over it. |

## Assumptions
- `[ASSUMED]` Solo researcher plus advisor; no dedicated engineering support.
- `[ASSUMED]` CPU-only, laptop-scale compute is sufficient at n≈260.
- `[ASSUMED]` *P. putida* KT2440 remains the primary organism; other organisms stay transfer probes.
- `[ASSUMED]` The manuscript targets a peer-reviewed journal; venue not yet fixed (see Open questions).
- `[ASSUMED]` The 48 h OD₅₉₅ binarisation threshold is recoverable from the raw plate-reader
  export at `GNN_manuscript /raw data_manuscript/biolog and fitness activity data in putida.xlsx`.
  If it is not, the label table must be rebuilt — this is the single largest schedule risk.

## Open questions
| Question | Owner | Needed by |
|---|---|---|
| Target journal / venue, and does it impose a data-availability format? | user | 2026-11-01 |
| **Was the *S. cerevisiae* four-plate merge deliberate?** The reported column pools PM1 + PM2A (carbon), PM3B (nitrogen) and PM4A (phosphorus/sulfur); manuscript Table 3's "n 363, average activity 0.37" matches that merge exactly. If the intended target was "usable as any nutrient source" that is legitimate — but it needs its own name, its own prevalence table, and a mandatory plate-prior comparator. `[DERIVED: analysis/sacc/out/labels_sacc.csv; VERDICT.md]` | user | **blocks spec 022** |
| Given only 20 carbon-source positives, is *S. cerevisiae* reported as a **result** or as a **limitations / transfer-bound** subsection? | user | 2026-10-01 |
| Is ~10 h CPU acceptable to reproduce the 10-seed D-MPNN ensemble? Without it the D-MPNN cannot be fairly ranked against the baselines — at one seed per fold it swings 0.571–0.769 across split types. `[DERIVED: ADR-010]` | user | blocks any model-ranking claim |
| Who adjudicates the 15 chemically mis-resolved structures (L-leucine ≡ L-valine, D-galactose ≡ L-glucose, three pentitols collapsed)? The only Phase S step that cannot be automated. `[DERIVED: audit_resolver_errors.csv]` | user | blocks `carbon_only_strict` |
| **`git init` now?** Eight scripts, three label tables, nine split files and ten figures exist only in a Google Drive folder with no history. | user | **immediately** |
| *P. putida* compound count — now **five** non-agreeing values: 220 (Table 3), 261 (file rows), 233 (unique canonical structures), 272 (named rows in the raw workbook), 265 (earlier text). Which is authoritative? `[DERIVED: cross_organism_verdict.csv; spec 027 TG-05]` | user | 2026-10-15 |
| `compound_features_morfeus.csv` holds 21 descriptors, but they are SASA / dispersion / frontier-orbital columns — **no Sterimol, buried volume, cone angle or Fukui**, which the methods section claims. Which is correct? `[DERIVED: header of compound_features_morfeus.csv]` | user | 2026-10-15 |
| Is a GPU available? Determines whether the 2,000-seed robustness scan is re-runnable. | user | 2026-10-31 |

## Changelog
- 2026-09-08 — created.
- 2026-10-11 — **Phase P opened** (`USER`). Added §7b, the quality rubric (ADR-019). Scope
  decisions ADR-015…ADR-018: `activity_putida.csv` is canonical; the combined table is primary
  with the evidence-source prior as a standing comparator and a Biolog-only sensitivity row;
  dedup on canonical isomeric SMILES with stereochemistry retained; three model families under
  one protocol. Spec 027 TG-04 — the last open confound question on the headline organism — is
  answered: source-prior AUROC 0.7014 against the published 0.868.
