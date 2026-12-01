# Requirements — 001-classes-and-splits (roadmap F2)

> Status: approved · Approved by: user, 2026-11-29 (ADR-008) · Last updated: 2026-11-29
> The **what & why**. Behaviour and constraints only; implementation goes in `plan.md`.

## 1. Summary
Every later figure and model needs the same three things for the 226 compounds: a chemical-class
tag, a structural-cluster tag, and fixed cross-validation folds. This feature pins them, with
hashes, into `11222026/`. The folds are reused from the upstream spec-029 build, so this paper's
numbers can be compared with the GNN manuscript's. Nothing is held out and nothing is split by
evidence source: one analysis on the whole combined set (user decision, 2026-11-29).

## 2. Mission & roadmap link
- Serves M2 (honest headline on a grouped split) and M5 (trust boundary needs cluster and class tags).
- Roadmap Phase 1, F2. Depends on F1 (`input/analysis_table.csv`, T-003). Blocks F3–F9.

## 3. User stories
### US-001 — One set of folds for every model
As the author I want every model in the paper scored on the same committed folds, so that
differences between models are not differences between splits.
- WHEN any modelling step reads folds THE pipeline SHALL read them only from the pinned files, and verify their hashes first.

### US-002 — Compare split types honestly
As the author I want grouped, random and leave-one-class-out results side by side, so that a
reader sees how much performance depends on structural similarity.
- THE split table SHALL report, for each split type, groups, fold sizes, per-fold prevalence and train–test similarity.

### US-003 — Classes for Fig 2 and per-class error
As the author I want each compound tagged with one chemical class, so that Fig 2 and the
per-class error breakdown use one definition.

## 4. Functional requirements
**Inputs and identity**
- FR-001: THE feature SHALL use all 226 compounds of `input/analysis_table.csv` and no others.
- FR-002: IF the set of InChIKeys in any fold file or annotation file differs from the analysis table THEN the build SHALL stop with an error naming the missing or extra keys.
- FR-003: THE build SHALL copy each upstream file it uses into `input/upstream/` and record its SHA-256. IF a copy's hash differs from the upstream manifest THEN it SHALL stop.

**Classes and clusters**
- FR-004: THE class table SHALL give every compound exactly one chemical class from the upstream SMARTS rules: 10 classes, first match wins, most specific first (`analysis/putida/scripts/03_splits.py`).
- FR-005: THE class table SHALL give every compound its upstream Tanimoto cluster (ECFP4, 2,048 bits, achiral; average linkage cut at distance 0.65; 56 clusters).
- FR-006: THE build SHALL publish a class summary: n, growth prevalence and evidence-source counts per class.

**Folds**
- FR-007: THE folds SHALL be the upstream 5 repeats × 5 folds (seeds 20261011–20261015), grouped so that stereoisomers never span train and test.
- FR-008: THE build SHALL provide three split types: **grouped** (Tanimoto-cluster groups, primary; D-2), **random** (stereo-group only) and **leave-one-class-out** (whole classes held out).
- FR-009: For each split type, repeat and fold, THE split table SHALL report n train, n test, test prevalence, and the mean and maximum test-to-train ECFP4 similarity.
- FR-010: THE build SHALL write a single tidy fold file (`inchikey`, `split_type`, `repeat`, `fold`) for downstream steps.

**Confound guard**
- FR-011: THE build SHALL keep `evidence_group` in the table for reporting only, and SHALL mark it as not a model feature in the column manifest.
- FR-012: THE build SHALL report per-fold evidence-source composition, so that later steps can score the no-molecule prior on exactly these folds.

## 5. Non-functional requirements
- NFR-001: Determinism. Re-running the build SHALL produce byte-identical outputs (checked by SHA-256).
- NFR-002: Traceability. Each run SHALL append a `TRACE.md` entry listing inputs and outputs with hashes.
- NFR-003: Runtime under 1 minute on the laptop (no model fitting).

## 6. Constraints
- CON-001: `analysis/putida/` is read-only input (ADR-001). Nothing there is written.
- CON-002: No new folds are drawn. Upstream folds are reused byte for byte, so results are comparable with the GNN manuscript.
- CON-003: No untouched test set (user decision). Fig 6b, which needed one, is dropped.
- CON-004: Combined set only (ADR-002). No Biolog-only folds are copied or used.
- CON-005: The no-molecule evidence-source prior must be reported beside every model result in later features. This feature supplies what that needs (FR-012).

## 7. Interfaces & data
- `input/classes_clusters.csv`: inchikey, compound_name, chem_class, tanimoto_cluster, scaffold, ring_containing, activity, evidence_group.
- `input/folds.csv`: inchikey, split_type ∈ {grouped, random, loco}, repeat 0–4, fold 0–4.
- `output/tables/split_summary.csv`: one row per split_type × repeat × fold (FR-009, FR-012).
- `output/tables/class_summary.csv`: one row per class (FR-006).
- `output/manifest_03_classes_splits.json`: input and output hashes, upstream manifest hashes.

## 8. Edge cases
- EC-1: Classes too small to score on their own (phosphate n = 4, all no-growth; sulfur species n = 2). Leave-one-class-out folds can hold out a single-label class, which has no AUROC. FR: the split table SHALL flag any test fold with one label class. Later features report pooled out-of-fold metrics, plus accuracy for these classes.
- EC-2: Classes are themselves confounded with evidence source. For example, polyols (31 of 32 Biolog, prevalence 0.125) and sugars (28 of 30 Biolog, 0.167). FR-006 must make this visible, because a leave-one-class-out result partly measures the source.
- EC-3: A stereo group splits across Tanimoto clusters. The build SHALL check that the grouped folds never put members of one stereo group in different folds.
- EC-4: An upstream file has changed since it was pinned. FR-003 stops the build.

## 9. Reuse
- Folds: `analysis/putida/out/splits_combined_{random,tanimoto_cluster,class_holdout}.csv` and `splits_manifest.json` (hashes, seeds, cluster distance).
- Classes and clusters: `analysis/putida/out/annotations_putida.csv`, already pinned as `input/upstream/annotations_putida.csv` (identical hash, 658813212ad15d1b…).
- Similarity definition: as in upstream `si_leakage` (ECFP4 counts, MinMax).
- Build pattern: `analysis/01_build_table.py` (pinned inputs, asserts, manifest, `float_format`).

## 10. Out of scope
- Drawing new folds, or changing the class SMARTS rules.
- A held-out test set; Biolog-only folds; scaffold split as a reported comparison (it is a ring vs no-ring partition here: 67% acyclic).
- Any model fitting or metric, which is F5.
- Fig 2 itself, which is F3. This feature only supplies its class tags.

## 11. Decisions
- D-1: Reuse the upstream folds rather than draw new ones. Why: like-for-like comparison with the GNN manuscript (CON-002). Rejected: new folds tuned for this paper.
- D-2 (accepted, ADR-008): "grouped" = Tanimoto-cluster groups (56 clusters) as the **primary** split. Why: it is the structural-leakage split. Upstream "random" groups only stereoisomers (188 groups), so it is close to plain random. Scaffold groups are a ring vs no-ring split here. Rejected as primary: random (optimistic), scaffold (degenerate), leave-one-class-out (10 groups, too few for a stable headline).
- D-3: Leave-one-class-out uses the upstream 10-class rule assigned to 5 folds, not 10 single-class folds. Why: it reuses the committed folds. Rejected: a new 10-fold leave-one-class-out run, which would break CON-002.

## 12. Assumptions
- [ASSUMED] The upstream `annotations_putida.csv` classes are acceptable for Fig 2. The rule is coarse (10 classes, "first match wins"), so, for example, phosphorylated sugars count as phosphate.

## 13. Open questions
| Question | Owner | Needed by |
|---|---|---|
| Target journal (figure widths) | user | F11 |
