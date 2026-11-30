# To-do — 029-putida-tanimoto-chemspace

> Status **specified, not built** · Last updated 2026-10-11
> Task-group detail lives in `plan.md`; evidence lives in `validation.md`.

## Stage 1 — the foundation (blocks 030, 031, 032)

- [x] **TG-01a** — confirm the Biolog/Fitness-Browser boundary — **DONE 2026-10-11**
      - The boundary is row 180 (last Biolog row 179), not 182: cross-checked against the
        PM1/PM2A catalogue in `PM data/pm_plate_maps.csv`. The conclusion is robust — the
        source-prior AUROC moves only 0.687-0.709 across boundaries 178-185, an independent
        name-based assignment gives 0.7045, and boundaries below 178 are ruled out because they
        put known Biolog negatives in the Fitness block. See
        `analysis/putida/scripts/00_verify_dataset_facts.py` and 26 passing tests.
- [ ] **TG-01** — canonical label table, provenance, dedup, attrition
      - BLOCKS ALL OF PHASE P. The provenance join is now evidence-based (TG-01a); this task
        emits the table, the two variants and the attrition flow.
- [ ] **TG-02** — stereochemistry audit; the stereo-blind Bayes-optimal ceiling
      - 13 conflicting stereo groups. Determines whether a stereo-blind model's score is read
        against 1.0 or against its real ceiling.
- [ ] **TG-03** — seeded, hashed, committed splits + per-fold leakage report
      - BLOCKS 030 and 031. Ship with TG-01 so the modelling specs can start.

## Stage 2 — the similarity floor and chemical space

- [ ] **TG-04** — fingerprint panel (8 fingerprints × 2 chirality settings, counts) + collision control
- [ ] **TG-05** — kNN baseline panel, trivial baselines, evidence-source prior
      - The bar the D-MPNN must clear. Literature expects it to be competitive below ~1,024 compounds.
- [ ] **TG-06** — applicability domain, two axes, performance binned by similarity to training
- [ ] **TG-07** — PCA/MDS primary, UMAP sweep in SI, full quality panel, PERMANOVA in full space
      - Three silent traps, all verified against library source: umap-learn's `jaccard`
        BINARISES count fingerprints; `init="pca"` is incompatible with `metric="precomputed"`;
        sklearn has trustworthiness but NO continuity. See
        `sdd/research/brief_dimensionality_reduction.md`.
      - glass-box-umap: SI attribution panel only — it exposes no quality metric.
      - scRNA-DR2020: do NOT vendor (no licence, dead APIs). Reimplement its metrics.
- [ ] **TG-08** — null controls: label permutation, within-class permutation, scrambled SMILES
      - The scrambled control ABORTS the harness if it performs above chance.
- [ ] **TG-09** — figures with input-hash manifest; verify every research-brief citation

## Blocked on the user

- The 7 inter-file label conflicts (5 of 7 are amino acids — suggests a systematic cause).
  Reported, not blocking: the canonical file governs.
- Are the 13 stereo conflicts real D/L discrimination or resolution errors? Changes whether
  TG-02's ceiling is a biological finding or a data defect.
- 5×5 or 10×5 repeated CV. 10×5 is the literature's recommendation and doubles runtime.
