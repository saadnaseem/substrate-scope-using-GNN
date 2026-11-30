# Requirements — 029-putida-tanimoto-chemspace

> Status: draft · Approved by: — · Last updated: 2026-10-11
> **Owns FP.0**, the shared foundation. Specs 030, 031 and 032 consume this spec's label table
> and folds and MUST NOT re-derive them.

## 1. Summary
Build the canonical *P. putida* label table from `activity_putida.csv` (ADR-015) with recovered
evidence provenance, deduplication and conflict removal (ADR-016, ADR-017); compute the seeded,
hashed, committed splits every model in Phase P will share; then establish the **similarity
floor** — the performance obtainable from nearest-neighbour lookup alone — and characterise the
chemical space the dataset occupies.

The similarity floor is the bar the D-MPNN must clear for the manuscript's thesis to hold
(ADR-020). It is specified carefully for that reason: a floor that is undertuned or measured on a
different dataset — as the published one was — makes the GNN's margin unfalsifiable, and a
reviewer who re-runs it properly ends the paper. The literature warns the floor may be
competitive here, since chemprop is reported to lose to an ECFP4 baseline below ≈1,024 training
compounds and this dataset has ≈233. Establishing exactly where that floor sits is what makes a
margin above it meaningful.

## 2. Mission & roadmap link
- Serves **M1** (leakage-controlled result), **M4** (confound-free comparison), **M5** (label
  auditability); mission principle 4 (baselines get equal effort), principle 7 (small data
  demands discipline).
- Roadmap **Phase P, FP.0 + FP.1**.
- Depends on: ADR-015/016/017; the resolution QC approach of spec 025; the splitting approach of
  spec 023, which is generalised here rather than rewritten.
- **Blocks: 030, 031, 032 — and therefore every *P. putida* number in the manuscript.**

## 3. User stories

### US-001 — one dataset, one set of folds
As the `author` I need every model in the comparison to consume the identical label table and the
identical committed folds, so that a difference between two models is a property of the models
and not of their datasets.
Acceptance:
- THE label table and the splits SHALL be written once, hashed, and committed.
- WHEN any spec in Phase P trains a model THE model SHALL read those committed artefacts.
- IF a model's fold assignment differs from the committed manifest THEN THE harness SHALL abort.

### US-002 — the similarity floor is known before the GNN is believed
As a `reviewer` I need to know what a nearest-neighbour lookup achieves on the same folds, so
that I can judge whether the learned representation contributes anything.
Acceptance:
- THE similarity baseline SHALL be reported on the identical folds as every other model.
- THE baseline SHALL be tuned with the same budget as the favoured model (`tech-stack.md` §7.6).

### US-003 — the stereo-blind error floor is quantified, not inherited
As the `author` I need to know how much of the error is forced by the representation, so that I
do not report a model ceiling as a biology result.
Acceptance:
- THE spec SHALL report the Bayes-optimal performance achievable by any stereochemistry-blind
  representation on this dataset.

### US-004 — the chemical-space figure does not overclaim
As a `reviewer` I need any 2D embedding to carry a quantitative companion, so that apparent
clusters are not read as biology.
Acceptance:
- IF an embedding figure is published THEN it SHALL ship with trustworthiness/continuity, k-NN
  label preservation, and a label-permutation test.

## 4. Functional requirements

### Group A — the canonical label table (FP.0)

| ID | Requirement | Priority |
|---|---|---|
| FR-001 | THE build script SHALL read `Data/Data with SMILES/activity_putida.csv` as the sole label authority (ADR-015) and SHALL NOT read `compound.csv` for labels. | must |
| FR-002 | THE build script SHALL recover `evidence_source ∈ {biolog, fitness_browser}` for every row by joining to `GNN_manuscript /raw data_manuscript/biolog and fitness activity data in putida.xlsx` on canonical SMILES, and SHALL abort if coverage is below 100% (currently 261/261). | must |
| FR-003 | THE build script SHALL recover `compound_name` from the same workbook, and from `pipeline/putida/tanimoto/compound.csv` where the workbook lacks one, recording which source supplied each name. | must |
| FR-004 | THE build script SHALL canonicalise every SMILES with RDKit and emit `smiles_canonical` (isomeric) and `inchikey`; a SMILES that fails to parse SHALL abort the build, not be dropped silently. | must |
| FR-005 | THE build script SHALL emit `structure_key_flat` — the stereochemistry-stripped canonical SMILES — as the grouping key for splitting (ADR-009, ADR-017). | must |
| FR-006 | WHERE two or more rows share a `smiles_canonical` and carry different `ACTIVITY` values THE build script SHALL drop the whole group, never vote, and SHALL publish the dropped count and the structures (ADR-008, `tech-stack.md` §7.15). | must |
| FR-007 | WHERE two or more rows share a `smiles_canonical` and agree on `ACTIVITY` THE build script SHALL retain one row and record the collapsed count. | must |
| FR-008 | THE build script SHALL publish an attrition flow from 261 raw rows to the final modelling count, with a named reason and a row count for every step. | must |
| FR-009 | THE build script SHALL emit a `biolog_only` variant (`evidence_source == biolog`) alongside the `combined` variant, both from one code path (ADR-016). | must |
| FR-010 | THE label table SHALL carry, per row: `inchikey, smiles_canonical, structure_key_flat, compound_name, activity, evidence_source, variant_membership, name_source, provenance_ref`. | must |
| FR-011 | THE build script SHALL report, and SHALL NOT silently reconcile, the 7 structures whose label differs between `activity_putida.csv` and `compound.csv`. | must |
| FR-012 | THE build script SHALL emit a content hash of every artefact into a manifest, and SHALL be deterministic — two runs produce byte-identical output. | must |

### Group B — stereochemistry audit

| ID | Requirement | Priority |
|---|---|---|
| FR-013 | THE audit SHALL group rows by `structure_key_flat` and publish every group whose members' labels disagree (currently 13 groups), with compound names. | must |
| FR-014 | THE audit SHALL compute and report the **Bayes-optimal AUROC, AUPRC and accuracy attainable by any stereochemistry-blind representation**, derived from the conflicting-group counts. | must |
| FR-015 | THE audit SHALL designate stereo-only pairs carrying opposite labels as **activity cliffs** and SHALL report every model's performance on that subset separately. | must |
| FR-016 | THE audit SHALL report the per-fingerprint median on-bit count; IF the median is below 15 THEN THE report SHALL state that Tanimoto similarity is low-resolution on this chemotype. | must |

### Group C — splits and leakage (FP.0)

| ID | Requirement | Priority |
|---|---|---|
| FR-017 | THE split builder SHALL emit `random`, `scaffold`, `class_holdout` and **`tanimoto_cluster`** partitions as repeated stratified 5×5 cross-validation, every one seeded with a recorded seed (`tech-stack.md` §7.4, §7.17). | must |
| FR-017a | THE **`random` stratified** split SHALL be the **primary** split for every Phase P headline metric, because Bemis-Murcko scaffolds are degenerate on this chemotype (~65% acyclic). `scaffold` is reported alongside as `tech-stack.md` §7.2 requires, carrying the FR-019 caveat. | must |
| FR-017b | THE **`tanimoto_cluster`** split (agglomerative clustering on the Tanimoto distance matrix, held out by cluster) SHALL be the substantive leakage stress test, since it partitions this chemotype meaningfully where Murcko scaffolds do not. | must |
| FR-018 | THE split builder SHALL assign all rows sharing a `structure_key_flat` to the same fold, so stereoisomers cannot straddle a split. | must |
| FR-019 | THE scaffold split SHALL report the acyclic fraction (≈65%) and, WHERE all acyclic compounds fall in one partition, SHALL state in the artefact that the split is effectively ring vs. no-ring and is not evidence of scaffold generalization. | must |
| FR-020 | THE split builder SHALL emit, per fold, the fraction of held-out compounds whose maximum Tanimoto to that fold's training set is ≥ 0.999 and ≥ 0.7, plus the median (`tech-stack.md` §7.16). | must |
| FR-021 | THE split manifest SHALL be hashed and committed, and SHALL be the only split source for specs 030–032 (`tech-stack.md` §7.3). | must |
| FR-022 | THE split builder SHALL emit splits for both the `combined` and `biolog_only` variants. | must |

### Group D — the similarity baseline (FP.1)

| ID | Requirement | Priority |
|---|---|---|
| FR-023 | THE baseline SHALL evaluate a pre-registered fingerprint panel: Morgan/ECFP4 (r=2), ECFP6 (r=3), FCFP4, RDKit path, Atom-Pair, Topological Torsion, Avalon and MACCS(166) — and SHALL report **all** of them, not only the best. | must |
| FR-024 | THE baseline SHALL use **count** fingerprints with `fpSize=2048`, and SHALL additionally compute unfolded sparse count fingerprints and report that Tanimoto values are unchanged, as a bit-collision control. | must |
| FR-025 | THE baseline SHALL compute every fingerprint **both** with `includeChirality=False` and `includeChirality=True` and SHALL report both (ADR-017). | must |
| FR-026 | THE baseline SHALL use the Tanimoto/Jaccard coefficient, and MinMax (generalised Tanimoto) for count vectors. | must |
| FR-027 | THE kNN baseline SHALL tune k ∈ {1,3,5,7} **inside** the CV loop only, never on held-out data (`tech-stack.md` §7.11). | must |
| FR-028 | THE baseline SHALL score by similarity-weighted fraction of positive neighbours, emitting a continuous score so AUROC is defined. | must |
| FR-029 | THE baseline SHALL additionally report a majority-class baseline, a 1-NN label-copy baseline, and the **evidence-source prior** comparator required by ADR-016. | must |
| FR-030 | THE baseline SHALL emit per-compound out-of-fold predictions to a committed CSV for spec 032's paired statistics. | must |

### Group E — applicability domain and chemical space

| ID | Requirement | Priority |
|---|---|---|
| FR-031 | THE analysis SHALL report max-Tanimoto-to-training per held-out compound, and SHALL plot held-out performance binned by it. | must |
| FR-032 | THE analysis SHALL report a second applicability-domain axis — mean similarity to the 3 nearest training compounds and a PCA-leverage metric — because max-Tanimoto alone is documented as insufficient. | must |
| FR-033 | THE analysis SHALL state the fingerprint used for every applicability-domain claim, since the conclusions are fingerprint-dependent. | must |
| FR-034 | THE chemical-space analysis SHALL report **PCA (or classical MDS on the MinMax-Tanimoto distance matrix) as the primary, main-text embedding**, with percent variance explained. Every neighbour-graph embedding (UMAP, t-SNE) is **supplementary**. At n=233 the published advantages of neighbour embeddings are not realised — the closest size-matched study (n=275) found exactly that. | must |
| FR-035 | IF UMAP or t-SNE is published THEN it SHALL fix and record `random_state`, and SHALL ship a parameter sweep (`n_neighbors ∈ {5,10,15,30,50}` × `min_dist ∈ {0.0,0.1,0.5}`) in the SI, with the main-text panel identified as one cell of that grid. | must |
| FR-035a | THE embedding SHALL NOT pass count fingerprints to `metric="jaccard"`. umap-learn's jaccard (and dice, russelrao, kulsinski) **silently binarises** the input (`umap/distances.py`, `x_true = x[i] != 0`), discarding the counts FR-024 requires. THE pipeline SHALL instead compute a **MinMax (generalised) Tanimoto** distance matrix itself and pass it as `metric="precomputed"`. | must |
| FR-035b | EVERY embedding SHALL use an **informative initialisation**: classical MDS coordinates on the MinMax-Tanimoto matrix passed as the `init=` **array**. `init="pca"` is incompatible with `metric="precomputed"` in both scikit-learn and umap-learn, so the two requirements cannot be met by the obvious route. Initialisation is not cosmetic — UMAP's claimed global-structure advantage over t-SNE is attributable entirely to it. | must |
| FR-035c | WHERE t-SNE is reported THE spec SHALL state the arithmetic rather than inherit a recipe: the published perplexity heuristic (n/100) gives **2.3** at this sample size and the published learning rate (n/12) gives **19.4**, below the same authors' own floor of 200, while scikit-learn's `"auto"` gives 50. A recipe tuned on n≈10⁵ does not transfer to n=233. | must |
| FR-036 | EVERY embedding figure — **including PCA** — SHALL ship with a quality-metric panel reported as **mean ± SD over 5 seeds**: (a) trustworthiness **and continuity** at k ∈ {5,10,20,50}; (b) k=5 neighbourhood preservation; (c) kNN label preservation in the embedding versus in full fingerprint space; (d) random-triplet accuracy; (e) distance Spearman correlation with a Shepard diagram in the SI; (f) Kruskal stress-1; (g) **chance-corrected LCMC**. | must |
| FR-036f | THE LCMC SHALL be the **chance-corrected** form `M_K' − K'/(N−1)`, where the `K'/(N−1)` baseline is the hypergeometric expectation of neighbour-set overlap under no association. Reporting raw neighbour overlap without the correction overstates quality at every K', and the overstatement grows with K'. | must |
| FR-036g | THE neighbourhood size SHALL NOT be a single arbitrary choice. THE spec SHALL plot the LCMC trace `K' ↦ M^adj_K'` per embedding and select the method that **dominates uniformly over a range of K'**, reporting the range. A method that wins only at one K' SHALL NOT be reported as the better embedding. | must |
| FR-036h | THE spec SHALL emit **pointwise LCMC per compound** and SHALL colour the main-text chemical-space figure by it, so local failures of the embedding are visible on the figure itself rather than averaged into one scalar. This is the diagnostic the metric's authors intended, and it directly serves FR-037's caveat by showing *where* the projection is untrustworthy. | should |
| FR-036a | THE spec SHALL note that scikit-learn provides trustworthiness but **no continuity** function and requires k < n/2 (=116 here); continuity SHALL be implemented or taken from a library that provides it, and the source recorded. | must |
| FR-036b | KNC (k-nearest-class preservation) SHALL NOT be reported: with two classes it reduces to k=1 and carries no information. THE artefact SHALL state that it was considered and why it was dropped, so its absence is not read as an omission. | must |
| FR-036c | THE separation test SHALL be computed on the **full-space Tanimoto distance matrix, never on the embedding**. Neighbour embeddings optimise for apparent cluster separation, so a test on their output tests the algorithm rather than the chemistry. | must |
| FR-036d | THE primary separation test SHALL be **PERMANOVA** (9,999 permutations, seed recorded) with pseudo-F, R² and p, accompanied by **PERMDISP** to separate a location effect from a dispersion effect. THE artefact SHALL report the exact group sizes and state that the design is close to balanced (≈50% positive) — because PERMANOVA is largely unaffected by heterogeneous dispersion in balanced designs, while in unbalanced designs every such test misbehaves. ANOSIM MAY be reported only as an omnibus sensitivity check, flagged as the most dispersion-sensitive of the three. | must |
| FR-036e | THE spec SHALL additionally report kNN accuracy and silhouette width **in full Tanimoto space**, each against a ≥1,000-shuffle label-permutation null with the whole pipeline re-run inside each shuffle. The null is mandatory for silhouette, which has no meaningful absolute scale at this sample size. kNN accuracy computed *in the embedding* MAY be reported only as a descriptive diagnostic of the figure. | should |
| FR-036e1 | NO embedding-quality metric SHALL be reported as a **z-score or p-value against a random-overlap null**. That null is a straw man — even weak structure rejects it, so the resulting significance is extreme regardless of whether the embedding is good, and it says nothing about whether the separation is meaningful. Chance-correct the metric (FR-036f) and report the effect size instead. This is the same failure mode as significance-testing an embedding (FR-036c), and it is distinct from the **label**-permutation nulls of FR-036e and FR-041, which test a hypothesis that real data can fail. | must |
| FR-037 | EVERY embedding figure legend SHALL state that inter-cluster distances, cluster sizes and apparent densities are not quantitatively meaningful, with a verified citation, and SHALL note that the contrary position is contested so both sides are cited. | must |
| FR-037a | THE manuscript SHALL state, in one sentence, that the **selective-inference critique does not apply here**: the growth/no-growth label is an independent experimental measurement, not a cluster assignment derived from the same data. This pre-empts the standard objection and distinguishes this work from the single-cell literature the critique targets. | must |
| FR-038 | WHERE PCA's quality-metric panel is within 0.02 of UMAP's THE manuscript SHALL show PCA in the main text and move UMAP to the SI. | must |
| FR-038a | PCA components SHALL NOT be used as model input features without a reported comparison against the raw features, and any dimensionality reduction used in a modelling path SHALL be fitted **inside the training fold only**. Direct evidence on fingerprint data argues against PCs-as-inputs. | must |
| FR-038b | `glass-box-umap` MAY be used for an SI attribution panel only. It is parametric UMAP whose encoder is homogeneous of order 1, so feature contributions sum exactly to the embedding — but it **exposes no embedding-quality metric**, so it does not satisfy FR-036, and its default encoder has ~3×10⁵ parameters for 233 molecules. It SHALL NOT be the main-text figure, and its licence (MIT) and version SHALL be recorded if used. | should |
| FR-038c | THE `scRNA-DR2020` benchmark repository SHALL NOT be installed or vendored: it carries **no licence**, is unmaintained since 2023, and uses APIs removed from current NumPy/SciPy. Its **metric definitions** SHALL be reimplemented from the published paper, which is cited. | must |
| FR-039 | THE analysis SHALL annotate chemical class by SMARTS and report class-wise prevalence and class-wise baseline performance. | must |
| FR-039a | THE class annotation SHALL additionally emit a coarse **ring-containing versus acyclic** grouping, with n and prevalence per group, as the subgroup key specs 031 and 032 use to locate where a representation-learning advantage arises (ADR-020). The finer SMARTS classes are reported but are too small individually (≈4 aromatics) to support a CI. | must |

### Group F — statistics and honesty controls

| ID | Requirement | Priority |
|---|---|---|
| FR-040 | THE baseline SHALL report AUROC, AUPRC (with prevalence beside it), MCC, F1, precision, recall, and balanced accuracy, each with a bootstrap 95% CI (B ≥ 2,000, seed recorded) (`tech-stack.md` §7.7). | must |
| FR-041 | THE spec SHALL run a label-permutation null (≥ 1,000 shuffles) with the **whole CV pipeline re-run inside each shuffle**, and SHALL report the null AUROC distribution. | must |
| FR-042 | THE spec SHALL additionally run a within-class feature-permutation control, because a plain label permutation yields small p-values even for weak class structure. | must |
| FR-043 | THE spec SHALL run a scrambled-SMILES / random-fingerprint negative control and SHALL report that it scores at chance; IF it does not THEN THE harness SHALL abort as evidence of a leak. | must |
| FR-044 | EVERY metric SHALL name its split type, seed and fold count in the artefact that carries it (`tech-stack.md` §7.1). | must |
| FR-045 | EVERY citation introduced by the research brief SHALL be verified against a primary record (DOI resolves, title and year match) before it enters any manuscript-bound artefact, and unverifiable citations SHALL be removed. | must |

## 5. Non-functional requirements

| ID | Requirement | Threshold | Measured by |
|---|---|---|---|
| NFR-001 | Evidence-source coverage of the canonical table | 100% (261/261) | build script abort condition |
| NFR-002 | Contradictory-label structures in any emitted modelling variant | 0 | audit A1 per variant |
| NFR-003 | Build determinism | two runs byte-identical | hash comparison in manifest |
| NFR-004 | Fold-assignment agreement across specs 029–032 | 100% | manifest hash check at train time |
| NFR-005 | Bootstrap resamples for every reported CI | ≥ 2,000 | recorded in metrics CSV |
| NFR-006 | Permutation-null shuffles | ≥ 1,000 | recorded in null CSV |
| NFR-007 | Runtime, full spec on CPU | ≤ 30 min | `time` |
| NFR-008 | Citations verified before manuscript use | 100% | citation-check artefact |

## 6. Constraints

| ID | Constraint | Source |
|---|---|---|
| CON-001 | `activity_putida.csv` is the sole label authority. | ADR-015 |
| CON-002 | The Fitness Browser cannot supply negatives; the evidence-source prior is a mandatory comparator and a `biolog_only` row accompanies every headline metric. | ADR-016 (`USER`) |
| CON-003 | Contradictory labels are dropped, never voted. | ADR-008 |
| CON-004 | Raw inputs are read-only; no file under `Data/` or `GNN_manuscript ` is modified. | `tech-stack.md` §3 |
| CON-005 | No notebook is an input to another step; every reported number comes from a script. | `tech-stack.md` §1 |
| CON-006 | Carbon sources only. | mission §9 |
| CON-007 | CPU-only, laptop-scale compute. | mission §8 |
| CON-008 | The project is not under version control; artefacts must be written so that an overwrite is detectable via the manifest hash. | mission §8, ADR-002 |
| CON-009 | **Writes are confined to `analysis/putida/`.** Every other path — `Data/`, `GNN_manuscript `, `pipeline/`, `analysis/sacc/`, `compound_features_morfeus.csv` — is read-only. A path guard raises on any write outside the Phase P tree. Regenerated artefacts take new names; nothing is replaced in place. | ADR-021 (`USER`) |

## 7. Interfaces & data shapes

**Inputs (read-only)**
- `Data/Data with SMILES/activity_putida.csv` — `SMILES, ACTIVITY`; 261 rows
- `GNN_manuscript /raw data_manuscript/biolog and fitness activity data in putida.xlsx` — provenance and names
- `pipeline/putida/tanimoto/compound.csv` — names and descriptors only, never labels

**Outputs (all under `analysis/putida/out/`)**
- `labels_putida.csv` — the canonical table (FR-010)
- `dataset_combined.csv`, `dataset_biolog_only.csv` — the two modelling variants
- `attrition_putida.csv`, `audit_label_conflicts.csv`, `audit_stereo_groups.csv`
- `splits_{variant}_{random|scaffold|class}.csv` — fold assignment per row
- `splits_manifest.json` — seeds, hashes, fold counts
- `leakage_report.csv` — per-fold Tanimoto leakage fractions
- `metrics_baselines.csv`, `oof_baselines.csv` — metrics and out-of-fold predictions
- `ad_report.csv`, `embedding_quality.csv`, `permutation_null.csv`
- `figures/` — PCA, UMAP sweep, Tanimoto distribution, AD curve

## 8. Edge cases

| Case | Expected behaviour |
|---|---|
| A SMILES fails RDKit parsing | Abort the build, name the row. Never drop silently. |
| A compound has no name in either source | Retain with `compound_name = NA`, `name_source = none`; count in the attrition table. |
| A fingerprint produces an all-zero vector | Report it; exclude from that fingerprint's Tanimoto computation with a named count. Common for the smallest polyols. |
| Tanimoto undefined (both vectors empty) | Define as 0 and report how many pairs hit this case. |
| A scaffold fold ends up with one class only | Abort for that fold; report rather than silently producing an undefined AUROC. |
| `biolog_only` variant loses a chemical class entirely | Report the class loss in the attrition table; do not rebalance. |
| The evidence-source prior reaches the baseline's point estimate | Record the result as **confounded** (`tech-stack.md` §7.14) and say so in the artefact. |
| Two runs disagree on a hash | Abort; nondeterminism is a defect, not a tolerance. |

## 9. Out of scope (non-goals)

- **Not model development.** No descriptor model, no GNN — those are 030 and 031.
- **Not label re-derivation from raw plate-reader OD.** The binarisation threshold question stays
  open (mission §Open questions); this spec takes `ACTIVITY` as given and records its provenance.
- **Not adjudicating the 7 inter-file label conflicts chemically.** They are reported; the
  canonical file's label governs (ADR-015).
- **Not SMILES re-resolution.** Spec 025's QC approach is cited, not re-run, for *P. putida*.
- **Not MAP4/MAP4C.** Noted as a documented cross-check for the chiral fingerprint caveat;
  adding the dependency is deferred unless the stereo analysis proves inconclusive.
- **Not PU learning.** Treating the Fitness Browser's absent negatives as censored is noted as
  future work in ADR-016; it changes the estimand and is out of scope here.
- **Not the cross-model statistical comparison.** That is spec 032.

## 10. Decisions & assumptions

- `[DECIDED — ADR-015]` `activity_putida.csv` is canonical.
- `[DECIDED — ADR-016, USER]` Combined table is primary; Biolog-only is a mandatory sensitivity
  row; the Fitness Browser has no negatives by construction.
- `[DECIDED — ADR-017]` Dedup on canonical isomeric SMILES; stereochemistry retained; both
  chirality settings reported.
- `[ASSUMED]` Row order in `activity_putida.csv` corresponds to the raw workbook's block order,
  which is what makes the 261/261 provenance join exact. Verified once in TG-01; if it fails, the
  join falls back to name matching and coverage is reported, not assumed.
- `[ASSUMED]` The workbook's first 182 rows are Biolog and the remainder Fitness Browser, based on
  the block structure and the 100%-positive prevalence of the second block. **TG-01 must confirm
  this against the workbook's own layout before the number is published.**
- `[ASSUMED]` 5×5 repeated CV is sufficient; 10×5 is preferred where runtime permits and is the
  literature's recommendation. Revisit if CIs are too wide to discriminate models.

## 11. Open questions

| Question | Blocks | Owner |
|---|---|---|
| The 7 structures whose label differs between the two files (glycine, L-leucine, L-methionine, L-phenylalanine, L-threonine, 1,2-propanediol, α-hydroxybutyrate) — which is correct? The canonical file governs meanwhile, but 5 of the 7 are amino acids, which suggests a systematic cause rather than 7 independent typos. | nothing — reported, not blocking | user |
| The 13 stereo-conflicting groups — are these real D/L discrimination, or resolution errors where the wrong enantiomer was fetched? This changes whether they are a biological finding or a data defect. | FR-014's error floor interpretation | user |
| Is the 48 h OD₅₉₅ binarisation threshold recoverable, so that a borderline-call sensitivity analysis is possible? | a limitations paragraph, not this spec | user |
| 5×5 or 10×5 repeated CV? 10×5 doubles runtime and narrows the CIs. | NFR-007 | user |

## 12. Changelog
- 2026-10-11 — created.
