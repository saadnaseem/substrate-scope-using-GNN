# Decision log (ADR) — append only

Newest last. Never edit or delete an entry; supersede it with a new one that says so.

---

## ADR-001 — Standalone SDD tree in 11222026
- **Date:** 2026-11-22
- **Status:** accepted (user, 2026-11-22)
- **Context:** the GNN repo already has a constitution (`../../sdd/`) and a spec (030) covering
  MORFEUS + AutoGluon, framed as a comparator to a D-MPNN. This paper is descriptor-first.
- **Decision:** new `11222026/sdd/` with its own mission, tech stack, roadmap and specs.
- **Alternatives considered:** spec 034 under the GNN constitution — would inherit the D-MPNN
  framing and overlap spec 030.
- **Consequences:** independent scope and rules; upstream code and data reused by reference only.
- **Affects:** all of `sdd/`.

## ADR-002 — Combined label set only
- **Date:** 2026-11-22
- **Status:** accepted (user, 2026-11-22)
- **Context:** `dataset_combined.csv` (226 compounds: 146 Biolog, 60 fitness browser, 20 both;
  112 grow / 114 no-grow) vs `dataset_biolog_only.csv` (172; 52 / 120). Earlier work flagged the
  mix of evidence sources as a possible confound.
- **Decision:** use the combined set throughout; no Biolog-only analysis.
- **Alternatives considered:** Biolog-only primary; combined primary with Biolog-only sensitivity.
- **Consequences:** larger, balanced set. The source mix is disclosed as a limitation, and
  `evidence_group` is kept in the table for description (Fig 2b), never as a model feature.
- **Affects:** mission §8–9, roadmap F1, F3.

## ADR-003 — MORFEUS v2 multi-conformer descriptors
- **Date:** 2026-11-22
- **Status:** accepted (user, 2026-11-22)
- **Context:** two descriptor tables exist: the original 21 single-conformer neutral-species
  descriptors (`compound_features_morfeus.csv`) and v2 (medium-pH species, conformer ensemble,
  Boltzmann-weighted, with per-descriptor SD). All 226 labelled compounds have v2 descriptors.
- **Decision:** use v2; do not recompute.
- **Alternatives considered:** original set; both with v2 primary.
- **Consequences:** the conformer question is answerable (SI conformer sensitivity). Descriptors
  absent from v2 (e.g. Sterimol) are out of scope.
- **Affects:** mission §8–9, tech-stack §2–3, roadmap F1, F9.

## ADR-004 — Binary endpoint; panels without data dropped
- **Date:** 2026-11-22
- **Status:** accepted (user, 2026-11-22)
- **Context:** the label is grow / no-grow. No replicate, kinetic, plate-layout or prospective
  data exists for this compound set.
- **Decision:** use the binary-endpoint variants (ROC + PR, confusion matrix, calibration, MCC /
  balanced accuracy). Drop Fig 2c, SI growth curves, SI plate QC and Fig 6c; state them as
  limitations.
- **Alternatives considered:** locate raw kinetics; plan a prospective experiment.
- **Consequences:** no noise ceiling can be quoted; the paper reads as methodological.
- **Affects:** mission §9, roadmap Phase 2–4 and "Not now".

## ADR-005 — Every step traced in TRACE.md
- **Date:** 2026-11-22
- **Status:** accepted (user request, 2026-11-22)
- **Context:** the user asked for a trace of what goes in and what comes out at every step.
- **Decision:** `11222026/TRACE.md`, append-only; one entry per step with goal, inputs + hashes,
  command, outputs + hashes, notes.
- **Consequences:** every script must append its entry; the pre-merge gate checks it.
- **Affects:** tech-stack §9, all specs.

## ADR-006 — Reuse the substrate-gnn environment
- **Date:** 2026-11-22
- **Status:** proposed — needs user sign-off
- **Context:** `../../environment/` already pins Python 3.12.15, AutoGluon 1.6.4.dev0, rdkit,
  shap, scikit-learn, matplotlib.
- **Decision:** run everything in that environment; no new environment.
- **Alternatives considered:** a fresh environment for this paper.
- **Consequences:** zero setup cost; results tied to that lock file.
- **Affects:** tech-stack §1–2, §6.

## ADR-007 — Constitution approved; one whole-dataset analysis, no held-out test set
- **Date:** 2026-11-29
- **Status:** accepted (user, 2026-11-29: "Yes, I approve the F2 … use the whole dataset of
  BioLog and RBTN-Seq data. Don't split it, just do one whole analysis"; then "Approve F2")
- **Context:** the constitution (mission, tech-stack, roadmap) was drafted 2026-11-22 and awaited
  approval. The open F2 questions were the split definition, an untouched test set, and reuse of the
  upstream folds.
- **Decision:** constitution approved. All 226 combined compounds go into one analysis, with no
  Biolog-only analysis and no untouched test set. Performance comes from grouped 5×5 repeated
  cross-validation that reuses the upstream spec-029 folds. Random and leave-one-class-out folds are
  shown as comparisons. The no-molecule evidence-source prior is reported beside every result.
- **Alternatives considered:** a 20–25% untouched test set (rejected by the user); new folds for this
  paper (rejected to stay comparable with the GNN manuscript).
- **Consequences:** Fig 6b (held-out test-set performance) is dropped. Every performance number rests
  on out-of-fold predictions. Because the combined set is confounded by evidence source (Fitness
  Browser = positives only; prior AUROC 0.831 upstream), the prior must appear in every table.
- **Affects:** roadmap F2, F8 (6b dropped); mission open questions (test set resolved; split
  definition goes to spec 001 D-2).

## ADR-008 — Model comparison adds Chemprop; grouped split = Tanimoto clusters
- **Date:** 2026-11-29
- **Status:** accepted (user, 2026-11-29: "yes use defaults", answering the five decisions in the
  model-comparison plan)
- **Context:** the user asked for a box-plot comparison, in the style of Sci. Transl. Med.
  ads4699 Fig. 1, of SVM, random forest and AutoML on MORFEUS descriptors against Chemprop
  (graph only) and Chemprop + RDKit features, on a random and a structure-grouped split. The
  roadmap listed "GNN comparison" as not-now (it belonged to the GNN manuscript). The scaffold
  split is degenerate here (67% of compounds are acyclic and share one empty scaffold).
- **Decision:**
  1. Grouped split = Tanimoto-cluster folds (56 clusters). This answers spec 001 D-2, and spec 001
     is approved with it. Scaffold folds are not used.
  2. Chemprop (D-MPNN) enters this paper as a comparator. The existing upstream Chemprop runs are
     reused where they exist (graph + RDKit on both splits; graph only on random). Graph only on
     the Tanimoto split is run here, with the upstream harness and seeds, so all Chemprop cells
     share one protocol.
  3. AutoML on MORFEUS is re-run with explicit seeds on both splits. Each cell saves every
     portfolio model's outer-test predictions and the weighted-ensemble weights. The unseeded
     upstream cells (upstream ADR-040) are not used.
  4. Chemprop runs in the upstream `chemprop` env (chemprop 1.7.1, Python 3.11), a second
     environment beside `substrate-gnn` (ADR-006).
  5. The work is specified as spec 002-model-comparison before any run.
- **Alternatives considered:** scaffold split (degenerate); reusing the unseeded AutoML cells
  (not reproducible; no per-model outer scores); re-running all Chemprop cells (about 12 h for no
  change in protocol).
- **Consequences:** roadmap gains F12 (model comparison); "GNN comparison" leaves the not-now
  list. Every comparison figure carries the no-molecule evidence-source prior (ADR-007).
- **Affects:** roadmap, tech-stack §2, spec 001 D-2, spec 002.

## ADR-009 — No within-Biolog readout; ADR-007 kept
- **Date:** 2026-11-29
- **Status:** accepted (user, 2026-11-29: "No, keep ADR-007")
- **Context:** the round-2 reviewer computed a within-Biolog-only readout of the existing
  out-of-fold predictions, the only view in which the evidence-source prior carries no signal.
- **Decision:** the readout is not reported in the paper. The combined-set comparison is stated as
  unable to separate chemistry signal from the source. The values stay in TRACE T-011 as an
  execution record only.
- **Also decided (user: no preference, so the recommended default):** a permuted-label null that
  shuffles labels only within each evidence source, for SVM and RF; AutoML recorded as a reduction.
- **Affects:** spec 002 FR-019/FR-020, RESULTS §3.4, §4a.

## ADR-010 — Evidence-source baseline removed from the comparison figure and table
- **Date:** 2026-11-29
- **Status:** accepted (user, 2026-11-29: "remove No-molecule prior (evidence source only) from
  figure and table"). Partly supersedes ADR-007 ("the prior must appear in every table").
- **Context:** the user's view is that the prior's high AUROC (0.83) reflects how the labels were
  collected (all Fitness-Browser compounds are growers), not biology, and so does not belong in a
  model comparison.
- **Decision:** the evidence-source baseline is not shown in the model-comparison figure or the
  manuscript table. The analysis files (`pooled.csv`, `paired.csv`, `per_fold.csv`) keep it as an
  internal record. The majority-class baseline stays in the table.
- **Consequences (stated to the user before the decision):** the combined-set scores still contain
  whatever the source structure contributes; the rubric's D1 (no-molecule comparator in the same
  table) is no longer met for this deliverable; a reviewer who knows the dataset may ask for it.
  The Discussion keeps one limitation sentence on how the labels were collected.
- **Affects:** spec 002 FR-017, FR-018; RESULTS; manuscript text.

## ADR-011 — Cross-organism Chemprop + RDKit: S. cerevisiae and E. coli Nissle, two label views
- **Date:** 2026-11-29
- **Status:** accepted (user, 2026-11-29: "omit putida … only focus on yeast and ecoli"; "Both views")
- **Context:** the earlier cross-organism table (S. cerevisiae AUROC 0.75 / AUPRC 0.60; E. coli
  Nissle 0.75 / 0.78) came from single unseeded 80/20 Chemprop runs. The upstream audit (spec 027;
  analysis/sacc/VERDICT.md) marked the yeast result superseded: its label merges carbon, nitrogen and
  P/S plates, and a plate-only predictor matches it (0.767).
- **Decision:** re-evaluate Chemprop + RDKit 2D for both organisms with this paper's protocol:
  5×5 nested CV, random and Tanimoto-cluster splits, the spec-031 harness and seeds. Two views:
  *merged* (all plates of the published table) and *carbon* (carbon-source plates only). Rules:
  negative controls dropped; one row per structure; contradictory labels dropped. A no-molecule
  plate prior and a majority baseline are reported beside the merged view. P. putida is not re-run.
- **Data notes:** E. coli plate provenance recovered by aligning the activity table with Table S2
  of the Nissle 1917 vs K-12 paper. All 286 labels agree with Table S2. One structure was corrected
  (PM2 H11, 2,3-butanedione, had been resolved as butanone).
- **Affects:** spec 003; new manuscript table and SI.

## ADR-012 — Cross-organism: add the three MORFEUS models
- **Date:** 2026-11-29
- **Status:** accepted (user, 2026-11-29: "determine the morfeus descriptors of the yeast and ecoli
  … so we will have a comprehensive study of all the models and the data for ecoli and yeast")
- **Decision:** compute MORFEUS/xTB descriptors for the 427 unique yeast and E. coli structures with
  the unchanged spec-030 protocol, and run SVM, random forest and AutoML (spec-002 functions) on the
  spec-003 folds. Queued after the two Chemprop runs (one CPU-heavy job at a time).
- **Defaults chosen without asking (same as P. putida):** pH-7 species; xTB window 10 kcal/mol, cap
  50; P. putida checkpoints reused only for an identical species; descriptor failures recorded and
  left out of the MORFEUS models (never imputed).
- **Affects:** spec 003 FR-008…010 (out-of-scope line amended); Table 3; Figure S2; Methods.
