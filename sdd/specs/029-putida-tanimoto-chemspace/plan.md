# Plan — 029-putida-tanimoto-chemspace

> Status: draft · Last updated: 2026-10-11
> Gate order: requirements → **plan** → validation → implement.

## 1. Approach

Generalise the *S. cerevisiae* machinery in `analysis/sacc/scripts/` to *P. putida* rather than
writing it fresh. Phase S already produced a working implementation of label-table construction,
seeded splitting, per-fold leakage measurement, feature-matched baselines and script-generated
figures; four of Phase P's task groups are ports, not inventions.

The work runs in two stages:

- **Stage 1 (TG-01…TG-03) — the foundation.** Canonical label table, stereochemistry audit,
  committed folds. Specs 030, 031 and 032 are blocked until this stage's manifest is hashed and
  written. This stage is deliberately separated so that no modelling begins against a moving
  dataset.
- **Stage 2 (TG-04…TG-08) — the similarity floor and chemical space.** The baseline panel, the
  applicability-domain analysis, the embeddings with their quantitative companions, and the
  honesty controls.

**Rationale for this ordering.** The single largest risk to Phase P is that three model families
are run against three slightly different datasets — which is exactly what produced the current
non-comparable results table (ADR-015). Freezing and hashing the dataset before any model runs is
what prevents a repeat.

### Rejected alternatives

- **Run the baseline first and build the canonical table later.** Fastest to a number, and it
  reproduces the original defect: the baseline would be measured on a dataset the other models do
  not share.
- **Adopt `pipeline/putida/tanimoto/` results as the baseline row.** They were computed on
  `compound.csv`, which disagrees with the canonical file on 7 labels and holds 244 differently
  resolved rows (ADR-015). Reusing them would silently reintroduce the dataset mismatch.
- **Write a fresh splitting implementation.** `analysis/sacc/scripts/03_splits.py` already emits
  seeded, hashed, committed random/scaffold/class splits with a leakage report. Porting is
  cheaper and keeps the two organisms methodologically identical.
- **Use UMAP as the main-text chemical-space figure.** The field expects it, but at n=233 its
  advantages are not realised — the closest size-matched study (n=275) found exactly that — and
  it optimises for apparent cluster separation, which is the one property the figure is being
  used to argue about. PCA/MDS leads; UMAP goes to the SI with its sweep and its metrics.
- **Test class separation on the embedding.** It would test the algorithm, not the chemistry.
  PERMANOVA runs on the full-space Tanimoto matrix (FR-036c).
- **Skip the fingerprint panel and use ECFP4 alone.** ECFP4 is the field default but is documented
  to degrade on small polar metabolites, which is this dataset's entire chemotype. Reporting one
  fingerprint would understate the floor and make the GNN look better by comparison — the opposite
  of mission principle 4.
- **Drop UMAP entirely.** Defensible, and the brief's advice points that way, but reviewers expect
  a chemical-space figure. The chosen compromise: PCA primary, UMAP in the SI with a parameter
  sweep and quantitative companions (FR-034…FR-038).

## 2. Files to touch

**New, all under `analysis/putida/`:**

| Path | Purpose |
|---|---|
| `scripts/01_build_label_table.py` | TG-01 — canonical table, provenance, dedup, attrition |
| `scripts/02_audit_labels.py` | TG-02 — stereo audit, conflicts, stereo-blind ceiling |
| `scripts/03_splits.py` | TG-03 — seeded splits + leakage report |
| `scripts/04_fingerprints.py` | TG-04 — the fingerprint panel + collision control |
| `scripts/05_baselines.py` | TG-05 — kNN panel, trivial baselines, source prior |
| `scripts/06_applicability_domain.py` | TG-06 — AD metrics and binned performance |
| `scripts/07_chemical_space.py` | TG-07 — PCA, UMAP sweep, embedding quality |
| `scripts/08_null_controls.py` | TG-08 — permutation nulls and scrambled controls |
| `scripts/09_figures.py` | TG-09 — figures + manifest |
| `scripts/_common.py` | shared IO, hashing, manifest helpers |

**Read-only, never modified:** `Data/Data with SMILES/activity_putida.csv`,
`GNN_manuscript /raw data_manuscript/biolog and fitness activity data in putida.xlsx`,
`pipeline/putida/tanimoto/compound.csv`.

**Ported from:** `analysis/sacc/scripts/{01,02,03,04,06}*.py`.

## 3. Task groups

### TG-01 — canonical label table *(blocks all of Phase P)*
- **Objective.** Emit `labels_putida.csv` plus the two modelling variants, with provenance,
  deduplication, conflict removal and a published attrition flow.
- **Inputs.** `activity_putida.csv`; the raw workbook; `compound.csv` (names only).
- **Outputs.** `out/labels_putida.csv`, `out/dataset_{combined,biolog_only}.csv`,
  `out/attrition_putida.csv`, `out/audit_label_conflicts.csv`, `out/manifest_01.json`.
- **Acceptance.** Evidence source recovered for 261/261 rows; 0 contradictory structures in either
  emitted variant; attrition accounts for every row from 261 to the final count; two consecutive
  runs produce identical hashes.
- **Satisfies.** FR-001 … FR-012, NFR-001, NFR-002, NFR-003.
- **Done 2026-10-11 (TG-01a).** The boundary question that gated this task is resolved: the
  last Biolog row is 179, established by cross-checking compound names against the PM1/PM2A
  catalogue, and the conclusion is robust to the choice (AUROC 0.687–0.709 across boundaries
  178–185; 0.7045 by an independent name-based assignment). TG-01 consumes that result rather
  than re-deriving it; `00_verify_dataset_facts.py` is its regression test.

### TG-02 — stereochemistry audit and the error floor
- **Objective.** Publish every stereo-conflicting group and compute the ceiling any stereo-blind
  representation can reach.
- **Outputs.** `out/audit_stereo_groups.csv`, `out/stereo_blind_ceiling.json`,
  `out/activity_cliffs.csv`.
- **Acceptance.** All 13 conflicting groups listed with names; the ceiling is derived from
  published counts and is reproducible by hand from the artefact.
- **Satisfies.** FR-013 … FR-016, FR-015.

### TG-03 — splits and leakage *(blocks 030, 031, 032)*
- **Objective.** Seeded, hashed, committed repeated 5×5 stratified folds for **four** split types
  (`random` primary, `scaffold` with caveat, `class_holdout`, `tanimoto_cluster` as the leakage
  stress test) × two variants, with a per-fold leakage report.
- **Outputs.** `out/splits_{variant}_{type}.csv`, `out/splits_manifest.json`,
  `out/leakage_report.csv`.
- **Acceptance.** Every `structure_key_flat` group lies wholly within one fold; the scaffold split
  reports the acyclic fraction and carries the ring/no-ring caveat in the artefact; the leakage
  report gives ≥0.999 and ≥0.7 fractions and the median per fold; re-running reproduces hashes.
- **Satisfies.** FR-017, FR-017a, FR-017b, FR-018 … FR-022, NFR-004.

### TG-04 — fingerprint panel and collision control
- **Objective.** Compute the eight-fingerprint panel in count form, both chirality settings, with
  an unfolded sparse cross-check.
- **Outputs.** `out/fingerprints.npz`, `out/fingerprint_stats.csv`.
- **Acceptance.** Folded and unfolded Tanimoto agree to within a published tolerance, or the
  disagreement is reported; median on-bit count published per fingerprint with the low-resolution
  statement triggered automatically below 15.
- **Satisfies.** FR-023 … FR-026, FR-016.

### TG-05 — the similarity baseline
- **Objective.** kNN across the panel with k tuned inside the CV loop, plus the trivial baselines
  and the evidence-source prior.
- **Outputs.** `out/metrics_baselines.csv`, `out/oof_baselines.csv`.
- **Acceptance.** Every panel member reported, not only the best; k chosen on inner folds only;
  out-of-fold predictions emitted per compound; every metric carries a bootstrap CI and names its
  split, seed and fold count.
- **Satisfies.** FR-027 … FR-030, FR-040, FR-044.

### TG-06 — applicability domain
- **Objective.** Two AD axes and performance binned by similarity to training.
- **Outputs.** `out/ad_report.csv`, `out/stratified_by_similarity.csv`.
- **Acceptance.** Max-Tanimoto, 3-NN mean similarity and a PCA-leverage metric all present; the
  fingerprint is named in every AD claim.
- **Satisfies.** FR-031 … FR-033.

### TG-07 — chemical space, embedding quality, and the separation test
- **Objective.** PCA/classical-MDS as the main-text embedding; UMAP sweep in the SI; the full
  quality-metric panel for **every** embedding including PCA; and the class-separation test run
  in full Tanimoto space.
- **Outputs.** `out/pca_coords.npy`, `out/mds_coords.npy`, `out/umap_sweep/`,
  `out/embedding_quality.csv`, `out/separation_test.json`.
- **Acceptance.** Quality panel as mean ± SD over 5 seeds (trustworthiness, continuity,
  neighbourhood preservation, kNN label preservation, random-triplet accuracy, distance Spearman,
  Kruskal stress); PERMANOVA + PERMDISP on the full-space distance matrix with group sizes and
  the balance statement; the FR-038 promotion rule applied mechanically.
- **Three traps this task exists to avoid**, each found in the research pass and each silent:
  1. `metric="jaccard"` in umap-learn **binarises count fingerprints**, throwing away the counts
     FR-024 requires. Compute MinMax Tanimoto and pass `metric="precomputed"`.
  2. `init="pca"` is **incompatible** with `metric="precomputed"`, so the informative
     initialisation must be supplied as an MDS coordinate array.
  3. scikit-learn ships trustworthiness but **not continuity**, so reporting only what the
     library provides silently halves the local-quality panel.
- **Satisfies.** FR-034 … FR-039a.

### TG-08 — null controls
- **Objective.** The three honesty controls.
- **Outputs.** `out/permutation_null.csv`, `out/within_class_null.csv`,
  `out/scrambled_control.csv`.
- **Acceptance.** ≥1,000 label shuffles with the whole pipeline inside each; the within-class
  feature permutation also run; the scrambled-SMILES control scores at chance, **and the harness
  aborts if it does not** — a scrambled control that performs is evidence of a leak.
- **Satisfies.** FR-041 … FR-043, NFR-006.

### TG-09 — figures and citation verification
- **Objective.** Script-generated figures with an input-hash manifest, and a verified citation list.
- **Outputs.** `figures/*.{png,pdf}`, `figures/figure_manifest.json`,
  `out/citation_check.csv`.
- **Acceptance.** Every figure regenerates from committed artefacts; every embedding legend
  carries the required caveat; every citation from the research brief resolves to a primary
  record, and unverifiable ones are removed.
- **Satisfies.** FR-037, FR-045, NFR-008.

## 4. Sequencing

```
TG-01 ──► TG-02 ──┐
   └────► TG-03 ──┴──► TG-04 ──► TG-05 ──► TG-06 ──┐
                                   └────► TG-07 ───┼──► TG-09
                                   └────► TG-08 ───┘
```

TG-01 and TG-03 together are the gate for specs 030 and 031; they should ship before Stage 2
starts, so the modelling specs can proceed in parallel with the baseline work.

## 5. Coverage matrix

| Task group | Requirement IDs |
|---|---|
| TG-01 | FR-001…FR-012, NFR-001, NFR-002, NFR-003 |
| TG-02 | FR-013…FR-016 |
| TG-03 | FR-017, FR-017a, FR-017b, FR-018…FR-022, NFR-004 |
| TG-04 | FR-023…FR-026, FR-016 |
| TG-05 | FR-027…FR-030, FR-040, FR-044, NFR-005 |
| TG-06 | FR-031…FR-033 |
| TG-07 | FR-034…FR-038c, FR-039a |
| TG-08 | FR-041…FR-043, NFR-006 |
| TG-09 | FR-037, FR-045, NFR-008 |

Every FR-001…FR-045 and NFR-001…NFR-008 appears at least once. No task group exists without a
requirement ID.

## 6. Risks

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| ~~The block boundary is wrong, so the evidence-source split is wrong~~ **RETIRED 2026-10-11** | — | — | Resolved by TG-01a: boundary 180 from the PM catalogue, conclusion robust across 178–185 and under an independent assignment. Locked by 26 tests. |
| After conflict removal the dataset is too small for 5×5 CV to discriminate models | Medium | High | Report wide CIs honestly; the inability to discriminate is itself the finding (mission principle 1) |
| The scaffold split degenerates into ring/no-ring with one class dominating a fold | High — 65% acyclic | Medium | FR-019 forces the caveat into the artefact; the class-holdout split is the substantive leakage control |
| The fingerprint panel produces near-empty vectors for the smallest polyols | High | Medium | FR-016's on-bit reporting makes it visible; edge-case rule defines Tanimoto for empty pairs |
| Research-brief citations do not resolve | Medium | Medium — would damage the manuscript | TG-09 verifies every citation; FR-045 removes unverifiable ones |
| Google Drive sync corrupts or duplicates an artefact mid-run | Low | High — no version control | Manifest hashes detect it; escalate `git init` (ADR-002) |
| The baseline matches the D-MPNN and the manuscript's claim collapses | **Medium-high** — the literature expects it below ~1,024 compounds | High for the narrative, zero for this spec | The specs are written so this is a publishable result; spec 032 FR-021 handles the rewrite |

## 7. Pre-registration note

Spec 032 FR-017 requires the primary comparison to be pre-registered before results are seen.
Spec 029's outputs feed that comparison, so **TG-05 must not be used to choose which fingerprint
or which k becomes "the baseline" in the headline claim after seeing spec 031's numbers.** The
baseline for the headline comparison is fixed as *the best panel member by inner-fold validation
performance*, selected without reference to any other spec's results.
