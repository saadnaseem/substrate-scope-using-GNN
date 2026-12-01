# TRACE — 11222026 workspace

Append-only log of every step run in this folder: what went in, what came out, and why.
One entry per step, newest at the bottom. Never edit an old entry; add a correction entry instead.
Hashes are the first 12 hex characters of SHA-256.

Entry format:

    ## T-NNN · YYYY-MM-DD · <short title>
    - Goal:     why this step was run
    - Inputs:   path · sha256 · rows/notes
    - Command:  script or command that produced the outputs
    - Outputs:  path · sha256 · rows/notes
    - Notes:    decisions, caveats, open questions

---

## T-001 · 2026-11-22 · Locate candidate inputs (read-only, nothing produced)
- Goal: find the file(s) holding compound name + MORFEUS descriptors + growth label for P. putida.
- Inputs inspected (paths relative to the GNN repo root):

  | sha256 | modified | path | contents |
  |---|---|---|---|
  | fd853094d0e1 | 2026-11-22 | analysis/putida/out/dataset_combined.csv | inchikey, compound_name, activity (0/1), evidence_group; 226 compounds (112 grow / 114 no-grow) |
  | 58c6e456ac4e | 2026-11-22 | analysis/putida/out/dataset_biolog_only.csv | same columns, Biolog evidence only; 172 compounds (52 / 120) |
  | 74b678239d3f | 2026-10-12 | analysis/putida/out/descriptors_morfeus_v2.csv | MORFEUS + xTB descriptors, multi-conformer, Boltzmann-weighted, with protonation provenance; 233 rows, keyed on inchikey |
  | 93d4ea86a64b | 2026-10-12 | analysis/putida/out/features_combined.csv | inchikey + 39 m3d_* (MORFEUS/xTB) + 200 rd_* (RDKit 2D); 232 rows |
  | 9f45b9498103 | 2025-11-25 | compound_features_morfeus.csv | original single-conformer MORFEUS set; Substrate ID, SMILES + 21 descriptors; 260 rows; no names, no labels |
  | 2097d8ae9bf1 | 2025-10-06 | GNN_manuscript /raw data_manuscript/activity_putida.csv | SMILES, ACTIVITY; 260 rows; no names |
  | fc4a52c0249e | 2025-12-30 | GNN_manuscript /raw data_manuscript/biolog and fitness activity data in putida.xlsx | SMILES, ACTIVITY, Chemical Name; 282 data rows; the raw source with names |

- Command: `head`, `wc -l`, `shasum -a 256` (no files written outside this TRACE).
- Outputs: none.
- Notes:
  - No single existing file holds name + descriptors + label. A join on `inchikey` is needed
    (dataset_combined 226 rows vs features_combined 232 rows, so a few descriptor rows are unlabelled).
  - Label is binary (grow / no-grow), not a continuous growth value.
  - dataset_combined.csv and dataset_biolog_only.csv were modified 2026-11-22 as part of
    uncommitted work in analysis/putida/; they may still change. Pin by hash before use.
  - Which label set and which descriptor version to use: pending the user's answer.

## T-002 · 2026-11-22 · Constitution drafted (documents only, no analysis)
- Goal: set the mission, tech stack, feature list and decisions for the descriptor→AutoML paper.
- Inputs: the user's figure plan (pasted in chat); T-001 inventory; user answers on SDD home,
  label set, descriptor version and missing-data panels.
- Command: `sdd-scaffold.sh init` from `11222026/`, then documents written by hand.
- Outputs: `sdd/product/mission.md`, `sdd/product/tech-stack.md`, `sdd/product/roadmap.md`
  (features F1–F11), `sdd/product/decisions.md` (ADR-001…006), `sdd/README.md`.
- Notes:
  - Decisions: standalone SDD tree (ADR-001); combined label set only, 226 compounds (ADR-002);
    MORFEUS v2 descriptors, all 226 compounds covered (ADR-003); binary endpoint, four panels
    dropped for lack of data (ADR-004); this trace (ADR-005).
  - Check run: inner join of dataset_combined.csv and descriptors_morfeus_v2.csv on inchikey
    → 226 / 226 matched, 112 grow / 114 no-grow.
  - Status: draft, awaiting the user's approval at the constitution gate.

## T-003 · 2026-11-29 · Analysis table: name + MORFEUS v2 descriptors + growth label
- Goal: one table holding compound name, label and MORFEUS descriptors, keyed on InChIKey,
  for every later step (roadmap F1; user request).
- Inputs (pinned copies, byte-identical to the T-001 upstream files):
  | sha256 | path | contents |
  |---|---|---|
  | fd853094d0e1 | input/upstream/dataset_combined.csv | 226 labelled compounds (ADR-002) |
  | 74b678239d3f | input/upstream/descriptors_morfeus_v2.csv | 233 rows of MORFEUS v2 descriptors + provenance (ADR-003) |
- Command: `~/miniconda3/envs/substrate-gnn/bin/python analysis/01_build_table.py` (run from 11222026/)
- Outputs:
  | sha256 | path | contents |
  |---|---|---|
  | 7c808b5064d4 | input/analysis_table.csv | 226 rows × 44 columns |
  | — | output/manifest_01_build_table.json | full input/output hashes, producer hash, counts |
- Columns: `inchikey, compound_name, smiles_canonical, activity, evidence_group`;
  charge state at pH 7 (`net_charge, is_zwitterion, n_charged_atoms`); 18 Boltzmann-weighted
  descriptors (SASA area/volume, dispersion area/volume/P_int/P_max/P_min, buried volume fraction,
  xTB HOMO/LUMO/gap/IP/EA, electrophilicity, nucleophilicity, electrofugality, nucleofugality,
  dipole); and the 18 matching `_sd` columns (spread across conformers).
- Checks passed: every labelled compound has descriptors (226/226); SMILES agree between the two
  files for every InChIKey; no duplicate keys; activity is 0/1; no missing descriptor values.
  A second run produced a byte-identical file.
- Notes:
  - Counts: 112 grow / 114 no-grow; evidence biolog 146, fitness_browser 60, both 20.
  - 7 descriptor rows have no label (the contradictory-label structures dropped upstream); they are
    not in the table.
  - `evidence_group` is for description only (Fig 2b); it must never be used as a model feature (ADR-002).
  - Compounds labelled by both sources carry both name spellings joined by " | " (e.g. "L-Isoleucine | L-isoleucine").
  - Conformer/protonation provenance columns stay in the pinned v2 file, not in this table.
  - RDKit 2D descriptors (for the 2D-vs-3D ablation, F6) are not joined yet.

## T-004 · 2026-11-29 · Chemical-space maps: t-SNE (structure) and PCA / ICA / t-SNE (MORFEUS)
- Goal: user request. Step 1: a t-SNE map of structure space coloured by chemical class and growth.
  Step 2: decide whether t-SNE, PCA or ICA on the MORFEUS v2 descriptors best shows clusters and
  how growth relates to descriptor values. Exploratory; feeds F3 (Fig 2d) and F4 but is not their spec.
- Inputs:
  | sha256 | path | contents |
  |---|---|---|
  | 7c808b5064d4 | input/analysis_table.csv | T-003 table, 226 rows |
  | 658813212ad1 | input/upstream/annotations_putida.csv | new pinned copy (byte-identical to analysis/putida/out/annotations_putida.csv); `chem_class` = the GNN manuscript's 10 SMARTS classes (analysis/putida/scripts/03_splits.py, sha256 7149a8b008de) |
- Command: `~/miniconda3/envs/substrate-gnn/bin/python analysis/02_chemical_space.py` (producer sha256 9bb4a2cb2865; ~1.5 min)
- Outputs (all in output/02_chemical_space/; full hashes and settings in output/manifest_02_chemical_space.json):
  | sha256 | file | contents |
  |---|---|---|
  | 742e6e4786a5 | embedding_metrics_summary.csv | one row per method: trustworthiness, neighbourhood preservation, growth / class / source kNN scores |
  | 1ec48d798cbe | embedding_metrics_all.csv | every t-SNE run (4 perplexities × 5 seeds, both spaces) |
  | e45e90001cb6 | descriptor_growth_auroc.csv | per-descriptor and per-component growth AUROC, bootstrap CI, PC loadings, sugar/polyol-removed check |
  | d32f33d28cb6 | embedding_coordinates.csv | 2-D coordinates of every map shown |
  | 4387c87060a8 | fig1_structure_tsne.png/.pdf | structure t-SNE by class, growth, evidence source |
  | 3cfb8efc2782 | fig2_structure_tsne_by_class.png/.pdf | same map, one panel per class |
  | d276e2ab7250 | fig3_morfeus_pca_ica_tsne.png/.pdf | MORFEUS PCA, ICA-2, ICA-4, t-SNE by growth and class |
  | 8c191450ce52 | fig4_embedding_scorecard.png/.pdf | the comparison scores |
  | 04b8e08adfd5 | fig5_morfeus_drivers.png/.pdf | PC loadings + single-descriptor growth AUROC |
- Settings chosen by me (defaults; open for the user to change): ECFP4 counts, 2048, stereo-blind, MinMax
  distance (matches the GNN manuscript); the 18 Boltzmann-weighted MORFEUS descriptors, z-scored (charge-state
  and `_sd` columns left out); k = 10; perplexity 5/15/30/50 (30 shown); 5 seeds; 1000 label permutations;
  ICA-k with k = 4 (PCs to 90 % variance), two ICs shown chosen by |kurtosis| (label-blind).
- Results (growth kNN AUROC = do a compound's 10 map neighbours predict its label; null 95th pct ≈ 0.57):
  | map | trustworthiness | neighbourhood pres. | growth kNN AUROC | class kNN acc. | source kNN AUROC |
  |---|---|---|---|---|---|
  | ECFP4 full space | — | — | 0.845 | 0.71 | 0.93 |
  | structure t-SNE | 0.968 | 0.68 | 0.847 | 0.69 | 0.91 |
  | MORFEUS full space | — | — | 0.811 | 0.70 | 0.84 |
  | MORFEUS PCA | 0.854 | 0.44 | 0.711 | 0.44 | 0.73 |
  | MORFEUS ICA-2 | 0.855 | 0.44 | 0.711 | 0.46 | 0.74 |
  | MORFEUS ICA-4 (top 2) | 0.750 | 0.32 | 0.737 | 0.34 | 0.75 |
  | MORFEUS t-SNE | 0.973 | 0.72 | 0.801 | 0.70 | 0.82 |
- Notes:
  - t-SNE keeps the neighbourhoods (and the growth signal) of the full MORFEUS space almost entirely; PCA/ICA
    lose about a third of it. ICA-2 is a rotation of the PC plane, so it adds nothing over PCA.
  - PCA is still the only map with readable axes: PC1 (35 %) is molecular size (SASA, dispersion area/volume,
    buried volume) and runs against growth (AUROC 0.33); PC2 (30 %) is the xTB orbital block (LUMO, gap,
    nucleofugality vs EA, electrophilicity) and carries no growth signal (0.50).
  - Size signal is mostly sugars and polyols (big, 9/62 grow): with those two classes removed, size AUROCs
    move from ~0.32 to ~0.43–0.45; buried volume stays lowest (0.36). With them removed, LUMO / gap /
    nucleofugality (~0.66) and EA / electrophilicity (~0.33) become the stronger single descriptors.
  - Confound: evidence source is as easy to read off the maps as growth (structure t-SNE 0.91, MORFEUS
    t-SNE 0.82). Fitness-Browser compounds (all growers) sit in their own regions, so part of the visible
    grow / no-grow separation is the source, not chemistry (putida-dataset-facts; ADR-002).
  - 65 compound pairs have identical stereo-blind fingerprints (D/L pairs etc.) and sit on top of each other
    in Figs 1–2.
  - MORFEUS t-SNE uses PCA init, so its five seeds are identical; the spread shown is across perplexity.
    The structure t-SNE uses random init (precomputed distances), sd over seeds ≤ 0.009.
  - The GNN manuscript chose not to report t-SNE (analysis/putida/out/embedding_notes.json); this paper
    can, but t-SNE inter-cluster distances and axes carry no meaning and should be stated in the legend.
  - Two runs produced byte-identical CSVs. A first run with stdout redirected into the Drive folder exited
    120 (stdout flush failure on Drive); logs now go to the scratchpad.

## T-005 · 2026-11-29 · Constitution approved; F2 (classes and splits) requirements drafted (documents only)
- Goal: record the user's approval of the constitution and of the F2 scope, and specify F2.
- Inputs (read-only): `input/analysis_table.csv` (7c808b5064d4); upstream `analysis/putida/out/splits_manifest.json`,
  `splits_combined_{random,tanimoto_cluster,class_holdout}.csv`, `annotations_putida.csv` (= pinned
  `input/upstream/annotations_putida.csv`, 658813212ad1), `scripts/03_splits.py` (class SMARTS rules).
- Outputs: `sdd/specs/001-classes-and-splits/requirements.md` (ae029dee31e3); `sdd/product/decisions.md` ADR-007;
  mission/roadmap/tech-stack status set to approved.
- Notes:
  - The user's decision is one whole analysis on all 226 combined compounds, with no Biolog-only analysis and no untouched test set (ADR-007).
  - Proposed primary split (spec 001 D-2, awaiting the user): Tanimoto-cluster groups (56). The upstream "random"
    split groups only stereoisomers (188 groups).
  - Chemical class is itself confounded with evidence source: polyols are 31/32 Biolog (prevalence 0.125) and
    sugars 28/30 Biolog (0.167), while Fitness-Browser compounds sit in amine/amide, alcohol/carbonyl and aromatic.
    Leave-one-class-out results therefore partly measure the source.
  - Build script for F2 will be `analysis/03_classes_splits.py` (02 is taken by the chemical-space session).

## T-005 · 2026-11-29 · Standalone Fig 1a, Table 1 CSV, manuscript text
- Goal: user request: Fig 1a (class-coloured structure t-SNE) as its own figure; the class table as
  a CSV with caption; copy-paste Methods, Results and Discussion for the chemical-space analysis.
- Inputs: output/02_chemical_space/embedding_coordinates.csv (sha256 d32f33d28cb6, from T-004).
- Commands (from 11222026/):
  `~/miniconda3/envs/substrate-gnn/bin/python analysis/03_fig1a_structure_tsne_class.py`
  `~/miniconda3/envs/substrate-gnn/bin/python analysis/04_table1_class_composition.py`
- Outputs:
  | sha256 | file |
  |---|---|
  | 1136c5b670cd | output/02_chemical_space/fig1a_structure_tsne_class.png (+ .pdf) |
  | f26b5d5c77d2 | output/02_chemical_space/table1_class_composition.csv |
  | 86adfe741c49 | output/02_chemical_space/manuscript_text_chemical_space.md (hand-written; numbers checked against T-004 outputs) |
  | — | output/manifest_03_fig1a.json, output/manifest_04_table1.json |
- Notes:
  - Fig 1a is a redraw from stored coordinates; no t-SNE was re-run, so it is the same map as fig1 panel a.
  - Table 1 adds Wilson 95% CIs on share growing and per-class evidence-source counts (descriptive only).
  - Manuscript text marks every literature claim with [REF: …]; no citation was inserted or verified.
  - Biological statements about KT2440 (ED pathway, no PFK, Crc repression, aromatic funnelling
    pathways) are framed as consistent-with and need the user's chosen references.

## T-006 · 2026-11-29 · Three-panel t-SNE figure
- Goal: user request: only the three t-SNE maps (structure by class, structure by growth, MORFEUS by class) in one figure with print-size fonts, plus a caption.
- Input: output/02_chemical_space/embedding_coordinates.csv (sha256 d32f33d28cb6, from T-004); redraw only, no t-SNE re-run.
- Command: `~/miniconda3/envs/substrate-gnn/bin/python analysis/05_fig_tsne_three_panel.py` (from 11222026/)
- Outputs: output/02_chemical_space/fig_tsne_three_panel.png (sha256 ead7301a83f0) and .pdf (editable text, Type 42 fonts); output/manifest_05_fig_tsne.json. Caption appended to manuscript_text_chemical_space.md.
- Notes: 180 mm wide x 96 mm; text 7.5-10 pt at that size; panel c shows MORFEUS t-SNE coloured by class with fill = growth, so it also carries the growth label.
- T-006 update (same day): panel b recoloured at the user's request to filled deep pink (#c2185b) = grows,
  hollow slate grey (#8f96a3) = no growth, so it is not read as a class colour; caption updated.
  New png sha256 158b67fd140e.

## T-007 · 2026-11-29 · Decisions for the model comparison; spec 001 folds pinned
- Goal: user accepted the five defaults of the model-comparison plan ("yes use defaults"); spec 001
  approved with D-2 = Tanimoto-cluster grouped split; build the pinned folds every model reads.
- Documents: `sdd/product/decisions.md` ADR-008; roadmap F12 added, "GNN comparison" removed from
  not-now; spec 001 status approved.
- Inputs (pinned into input/upstream/, byte-identical to analysis/putida/out/, hashes checked
  against the upstream splits_manifest.json):
  | sha256 | path |
  |---|---|
  | f06cc516741a | input/upstream/splits_manifest.json |
  | 993c4f919ebc | input/upstream/splits_combined_tanimoto_cluster.csv |
  | f5e4ce0445ba | input/upstream/splits_combined_random.csv |
  | b8e0b12e5790 | input/upstream/splits_combined_class_holdout.csv |
  | 7c808b5064d4 | input/analysis_table.csv (T-003) |
  | 658813212ad1 | input/upstream/annotations_putida.csv (T-004) |
- Command: `~/miniconda3/envs/substrate-gnn/bin/python analysis/06_classes_splits.py` (producer fdf4622adb33)
- Outputs (full hashes in output/manifest_06_classes_splits.json):
  | sha256 | path | contents |
  |---|---|---|
  | 95cf8123d7c8 | input/folds.csv | inchikey, split_type ∈ {grouped, random, loco}, repeat, fold; 3 × 5 × 226 rows |
  | 7d0f0b5427ad | input/classes_clusters.csv | class, Tanimoto cluster, stereo group, scaffold per compound |
  | 759cc35099ee | output/tables/split_summary.csv | per fold: sizes, prevalence, nearest-neighbour similarity, evidence counts |
  | 46ea3f99fbdd | output/tables/class_summary.csv | per class: n, prevalence, evidence source |
- Checks: key sets equal the 226-row table; no stereo group spans two folds; 0 single-label test
  folds; second run byte-identical.
- Result: mean nearest-training-neighbour similarity of test compounds 0.59 (random), 0.44
  (grouped), 0.45 (loco): the grouped split does remove close analogues.

## T-008 · 2026-11-29 · Spec 002 written; resumable run harness built and smoke-tested (no paper numbers)
- Goal: spec 002 (model comparison) and checkpointed runners, with a keep-awake launcher (user request).
- Documents: sdd/specs/002-model-comparison/{requirements,plan,validation}.md (status draft).
- Code: analysis/_ckpt.py (68c76d113069), analysis/07_model_comparison.py (4f211bd62fec),
  analysis/07b_chemprop_cells.py (8d62bff130fe), analysis/run_model_comparison.sh (1899089e0a07),
  analysis/08_model_comparison_summary.py (draft).
- New pinned inputs: 8220042eadc9 input/upstream/oof_dmpnn.csv;
  2a613bd670fa input/upstream/oof_baselines.csv (byte-identical to upstream).
- Smoke tests (all outputs in ~/gnn_runs/11222026/smoke/, outside the paper folder):
  - kill -9 after 8 of 25 RF cells: rerun kept the 8, ran the rest; a deliberately corrupted cell
    was detected by hash and redone with the same AUROC (0.929); stale lock cleared.
  - Chemprop wrapper (2 trials, 1 member, 2 epochs): 2 cells; deleting a Drive record led to a
    copy-only resume from the local archive.
  - AutoML cell grouped r0f0: 171 s, 21 models, ensemble weights and all members' test scores saved.
  - Reused upstream predictions sit in exactly the folds of input/folds.csv; reused pooled AUROCs
    reproduce upstream (Chemprop + RDKit 0.838 / 0.838, Chemprop 0.825, prior 0.831 / 0.829).
- Feature check: the 39 MORFEUS columns equal upstream features_morfeus3d.csv (max rel. diff 4.9e-6).
  - AutoML determinism (spec 002 NFR-004): grouped r0f0 refitted from scratch in a separate folder
    gives identical predictions (max |difference| = 0). The seeded AutoGluon fit is reproducible.
- Status: harness ready; full run not started, awaiting the user's sign-off on spec 002.

## T-009 · 2026-11-29 · Model comparison: full run, tables and figure (spec 002)
- Goal: user approved spec 002 and the launch ("Yes, launch it").
- Command: `nohup analysis/run_model_comparison.sh &` (keep-awake via caffeinate, PID 38140), started
  17:36:48, ended 18:35:10, exit 0, 0 failed cells. A first launch at 17:36:31 stopped at once (zsh
  reserves `status`; renamed to `rc`, launcher sha256 2945a6ceeee9). Log:
  ~/gnn_runs/11222026/logs/model_comparison.log (local).
- Cells written (output/07_model_comparison/cells/, one record + oof per cell, hashes in each record
  and in manifest_08): svm_morfeus 50, rf_morfeus 50, automl_morfeus 50 (+ members.csv),
  chemprop_graph grouped 25. Reused: chemprop_rdkit both splits and chemprop_graph random from
  input/upstream/oof_dmpnn.csv (8220042eadc9); prior and majority from oof_baselines.csv (2a613bd670fa).
- Then: `~/miniconda3/envs/substrate-gnn/bin/python analysis/08_model_comparison_summary.py`
  (producer 1283f59dec9d).
- Outputs:
  | sha256 | file |
  |---|---|
  | 4653aaa6d6ee | output/07_model_comparison/per_fold.csv |
  | d72833136149 | output/07_model_comparison/pooled.csv |
  | dda938722124 | output/07_model_comparison/paired.csv |
  | 8c35df035960 | output/07_model_comparison/automl_leaderboard.csv |
  | 694235af4e89 | output/07_model_comparison/fig_model_comparison.png (+ .pdf e2fa8d055fc9) |
  | 0cde9fc8a331 | output/07_model_comparison/si_model_comparison_auprc.png (+ .pdf) |
  | 9eaf3c75c44e | output/07_model_comparison/RESULTS_model_comparison.md (hand-written; numbers checked against the CSVs) |
- Results (pooled AUROC, random / grouped): prior 0.831 / 0.829; SVM 0.759 / 0.690; RF 0.811 / 0.713;
  AutoML 0.805 / 0.706; Chemprop 0.825 / 0.834; Chemprop + RDKit 0.838 / 0.838.
- Notes: random split, no pair differs after Holm (corrected t). Grouped split, Chemprop + RDKit >
  SVM, RF, AutoML (Holm p 0.04, 0.04, 0.01). No model exceeds the no-molecule prior. AutoML ≈ RF. The
  AutoML weighted ensemble was internally best in 25/25 folds but ranked 12th / 15th of 21 by
  outer median; k-NN carried weight while being worst alone (hypothesis: ungrouped internal bagging).
- Status: awaiting the independent rubric review.

## T-010 · 2026-11-29 · Rubric review round 1 (score 3, fails) and fixes
- Goal: adversarial rubric review of T-009 (reviewer agent). Scores: D1 4, D2 3, D3 3, D4 3, D5 4. The
  reviewer found no leakage, and every number reproduced from the cells. The failures: three wrong or
  overstated sentences in RESULTS; no model-vs-prior test; Holm only within split; no permuted-label
  control; provenance (11222026/ gitignored; producer hashes and envs missing); no guard tests.
- Changes:
  - analysis/06_classes_splits.py (54ebddfa935b) adds the leakage fractions (nn ≥ 0.999,
    ≥ 0.7, median). folds.csv is unchanged (95cf8123d7c8); split_summary.csv is now df2cf700364a.
    Random: 25% of test compounds have a ≥ 0.7 neighbour; grouped: 0%.
  - analysis/08_model_comparison_summary.py (a355af27f43c) adds model-vs-prior tests,
    a grid-wide Holm family (20 pairs) and full provenance in manifest_08 (producer and upstream-module
    hashes, upstream git HEAD plus uncommitted status, both environments' versions, the AutoML portfolio).
  - paired.csv is now bff53010d938. RESULTS_model_comparison.md is rewritten (3f3fc4084985).
  - tests/test_spec002_guards.py (6e1167c121ba): 10 tests, all pass.
- Corrected findings: on the grouped split the SVM, RF and AutoML pooled CIs lie below the prior's
  (RF touches it). Over the 20-pair grid only Chemprop + RDKit > AutoML (grouped) survives (p = 0.028).
- Checked: the upstream AutoGluon PORTFOLIO and AG_FIT are untouched by the uncommitted edit to
  13_automl_ladder.py. All 75 reused Chemprop cells carry the harness's trials, ensemble, epochs and
  seed rules. 21_dmpnn_harness.py is unmodified since commit 13a088b.
- Open: permuted-label control; committing 11222026/ (both need the user's decision).

## T-011 · 2026-11-29 · Rubric review round 2 (fresh reviewer; score 3, fails) and fixes
- Goal: user asked for an independent review of the results, code and claims. Scores: D1 4,
  D2 4 (provisional on the AutoML null), D3 3, D4 3, D5 4. Of the 11 claims made to the user, 8 true,
  3 overstated (no model above the prior; ensemble vs best single; exact reproducibility generalised
  from one cell). No numerical errors; refits of SVM, RF and permuted-SVM cells reproduce exactly.
- Key new finding (verified here, not by refit, from existing OOF predictions): within the 146
  Biolog-only compounds (32 grow), where the prior carries no signal, pooled AUROC on the
  random / grouped split is: Chemprop + RDKit 0.679 / 0.672 (CI lower bounds 0.594 / 0.577); Chemprop
  0.646 / 0.655; RF 0.652 / 0.556; AutoML 0.651 / 0.530; SVM 0.588 / 0.546 (grouped CIs of the
  MORFEUS models include 0.5). The earlier text claiming no model showed signal beyond the source is
  withdrawn. Whether to report this readout is pending the user's decision (ADR-007 scope).
- Changes: analysis/08_model_comparison_summary.py (ab0d3a0ada59): auroc_within_prior_ci flag,
  provenance (AutoGluon 1.6.4.dev0 from vendor git 8e375c1, chemprop 1.7.1, _common.py status,
  run_perm_null.sh hash), figure hatching and panel-c SE bars. tests/test_spec002_stats.py
  (ab4993671e4e); 14/14 tests pass. RESULTS rewritten (38fc6a1cf4c1); spec 002 D-2 corrected.
- Note: analysis/07_model_comparison.py changed after the production run (perm mode only). The
  production cells were made by the earlier version; the reviewer's refits with the current code
  reproduce them to 1e-16.

## T-012 · 2026-11-29 · Baseline removed from figure and table (ADR-010); manuscript text written
- Goal: user request: "remove No-molecule prior (evidence source only) from figure and table;
  include materials and methods, figure captions, results and discussion". Before deciding, the
  user was told the consequences (rubric D1; ADR-007).
- Documents: decisions.md ADR-010, which partly supersedes ADR-007.
- Code: analysis/08_model_comparison_summary.py (65c157a086b2). The figure no longer draws
  the baseline; new manuscript table writer.
- Outputs:
  | sha256 | file |
  |---|---|
  | 3b84186d24db | output/07_model_comparison/fig_model_comparison.png (+ .pdf a9e510e743f4) |
  | 28664bfa900c | output/07_model_comparison/si_model_comparison_auprc.png |
  | 5d08dccb3eeb | output/07_model_comparison/table_model_comparison.csv (5 models + majority, both splits) |
  | 78dd5cf650a3 | output/07_model_comparison/manuscript_text_model_comparison.md (hand-written; numbers checked against the CSVs; [REF] and [PENDING] marked) |
- Notes: pooled.csv, paired.csv and per_fold.csv still contain the baseline rows as an internal
  record. The Discussion keeps one limitation sentence on how the labels were collected. The
  AutoML permuted-label numbers are [PENDING] until that run finishes.

## T-013 · 2026-11-29 · Permuted-label null finished (spec 002 FR-019)
- Command: `nohup analysis/run_perm_null.sh &` (caffeinate PID 13002), 18:51–20:54, exit 0, 0 failed.
  600 null cells: SVM, RF and AutoML × 2 splits × 20 shuffles × 5 folds of repeat 0, in
  output/07_model_comparison/cells_perm/ (hashes in manifest_08 null_cell_records).
- Then: analysis/08_model_comparison_summary.py → output/07_model_comparison/perm_null.csv (541a9a497ca2).
- Result (observed vs null mean): SVM 0.751/0.474 random, 0.690/0.489 grouped; RF 0.797/0.489,
  0.683/0.498; AutoML 0.778/0.487, 0.684/0.492. Every observed value is above all 20 shuffles
  (p = 0.048, the floor). Largest single shuffle 0.617.
- Manuscript text and RESULTS updated (36d3326522e0); no PENDING values remain.
- Not run: the within-source null (FR-020). Since ADR-010 removed the baseline, the user has been
  asked whether it is still wanted.

## T-014 · 2026-11-29 · Final numbering, SI tables S1–S8, Supplementary description
- Goal: user request: Results and Discussion with Figure 2 = AUROC and Figure S1 = AUPRC; number and
  cite every table; a separate Supplementary file describing each SI table.
- Code: analysis/08_model_comparison_summary.py (b0b0f1501a1c) writes Table 2 and Tables S1–S8
  (evidence-source baseline left out, ADR-010) and the renamed figure files. New pinned input:
  input/upstream/dmpnn_hyperparams_per_fold.csv (5cdeadfa3532, byte-identical to upstream). 14/14 tests pass.
- Outputs:
  | sha256 | file |
  |---|---|
  | c857283c11d5 | output/07_model_comparison/Figure_2_model_comparison_auroc.pdf |
  | 3b84186d24db | output/07_model_comparison/Figure_2_model_comparison_auroc.png |
  | b95243aed0d5 | output/07_model_comparison/Figure_S1_model_comparison_auprc.pdf |
  | 5d08dccb3eeb | output/07_model_comparison/Table_2_model_performance.csv |
  | de1729f3dc2f | output/07_model_comparison/si_tables/Table_S1_folds_and_similarity.csv |
  | a12661bec4ae | output/07_model_comparison/si_tables/Table_S2_pooled_metrics.csv |
  | 68e12a30483f | output/07_model_comparison/si_tables/Table_S3_per_fold_metrics.csv |
  | fc547d0832eb | output/07_model_comparison/si_tables/Table_S4_pairwise_tests.csv |
  | 7273826b9868 | output/07_model_comparison/si_tables/Table_S5_automl_portfolio.csv |
  | 06461dca9fe8 | output/07_model_comparison/si_tables/Table_S6_automl_ensemble_weights.csv |
  | 27858e7144e7 | output/07_model_comparison/si_tables/Table_S7_permuted_label_control.csv |
  | 60d5e18a3b7f | output/07_model_comparison/si_tables/Table_S8_selected_hyperparameters.csv |
  | e82dd4b21280 | output/07_model_comparison/manuscript_text_model_comparison.md |
  | 18ba43b258ec | output/07_model_comparison/SUPPLEMENTARY_tables.md |
- Notes: numbering assumes Table 1 = chemical-class composition (chemical-space section). That
  section's text still uses its own Figures 2–4 and S1 and will need renumbering. Checked: ensemble
  weights sum to 1 in all 50 folds; S1 leakage fractions match the text. table_model_comparison.csv
  and the fig_/si_ figure names were superseded and removed. The within-source null (FR-020) was not run.

## T-015 · 2026-11-29 · Results and Discussion merged into one section
- Goal: user request to combine Results and Discussion into a single "Results and Discussion" section.
- Output: bb1bd61a1963 output/07_model_comparison/manuscript_text_model_comparison.md (hand-edited; every number and figure/table citation of the two former sections
  checked as kept; the previous version is in the session scratchpad).
- Structure: four themed subsections (graph vs descriptor models; 2D/3D descriptors; permuted-label control;
  AutoML), each giving the result and then its interpretation, followed by Limitations.

## T-016 · 2026-11-29 · Citations with verified links
- Goal: user request to include citation links for later import into Sciwheel.
- Output: 14860e55f1eb output/07_model_comparison/manuscript_text_model_comparison.md. 13 [REF] placeholders replaced by author–year citations, plus a References list (25
  entries plus 3 software URLs). Added citations for scikit-learn and the Holm correction.
- Verification: every DOI was checked against the Crossref API (author, year, title, journal) and resolves (HTTP 302) at
  doi.org. Non-DOI sources (arXiv, NeurIPS, PMLR, JMLR, GitHub, RDKit) return HTTP 200. Two
  wrong identifiers were caught and fixed: Stokes 2020 (Cell) is 10.1016/j.cell.2020.01.021, not .040; the
  OpenAlex DOI for Holm 1979 (10.2307/4615733) gives 404, so the JSTOR stable URL is used.
- Note: the four label-source references (Bochner 2001; Wetmore 2015; Price 2018; Thompson 2019) are
  generic method and P. putida RB-TnSeq papers. The user should confirm the papers the labels actually came from.

## T-017 · 2026-11-29 · Citation fix: Stokes 2020 removed
- The sentence on learned graph representations vs fixed descriptors under structure-based splits now cites
  Yang et al. 2019 only. Its abstract was checked through OpenAlex and supports the claim. Stokes et al. 2020 is an
  application of the model, not a comparison of models under different splits, so it was removed from the text and
  the References. Output: 04583233700d output/07_model_comparison/manuscript_text_model_comparison.md.

## T-018 · 2026-11-29 · Cross-organism datasets, folds and Chemprop run launched (spec 003, ADR-011)
- Goal: user request to include the cross-organism table for S. cerevisiae and E. coli Nissle (P. putida
  omitted), re-evaluated with this paper's protocol, in two views ("Both views").
- Earlier numbers traced: pipeline/biolog_data_V9_{ecoli,saccromyces} performance_results.txt (single unseeded
  80/20 splits). S. cerevisiae: AUROC 0.753 / AUPRC 0.605 (n_test 73). E. coli: AUROC 0.760 / AUPRC 0.788 (n_test 57; the table
  had 0.75). P. putida 0.868 / 0.871 is the published run audited in spec 031 (not used here).
- Pinned inputs (input/upstream/cross_organism/):
  - 664b74fb4cb6 input/upstream/cross_organism/Ecoli_substrate_utilization.xlsx
  - 3c05ff0e8d40 input/upstream/cross_organism/Nissle_TableS2.xlsx
  - 22abf6208222 input/upstream/cross_organism/dataset_carbon_only.csv
  - 008663b7a0c9 input/upstream/cross_organism/dataset_merged_as_published.csv
  - 93fce8a9b1b5 input/upstream/cross_organism/labels_sacc.csv
- Command: analysis/09_cross_organism_data.py (2809cb820181); outputs, deterministic over two runs:
  - f7e10e98fc33 input/cross_organism/E_coli_carbon.csv
  - 9e14fc1ad1e3 input/cross_organism/E_coli_merged.csv
  - 82db35db5438 input/cross_organism/S_cerevisiae_carbon.csv
  - 7b3ed9d5e947 input/cross_organism/S_cerevisiae_merged.csv
  - e87bd8160515 output/tables/cross_organism_datasets.csv
- Datasets: yeast merged 271 / 99 grow (matches audit), yeast carbon 156 / 20 (matches audit); E. coli merged 182 / 86;
  E. coli carbon 149 / 64. 0 single-label test folds.
- E. coli QC: plate provenance recovered by aligning with Table S2 (PM1 A01-H12, PM2 A02-H12, PM3 A02-H12). All 286 labels
  equal the Nissle 1917 calls (K-12 agrees at only 255), so the strain is confirmed as Nissle. 14 name mismatches; 13 are
  synonyms and 1 is an error. Correction: PM2 H11 2,3-butanedione CC(=O)C(C)=O (had been resolved as butanone).
- Plate prior, checked against the audit: yeast merged random 0.767. E. coli carbon plates differ (PM1 0.71 vs PM2 0.19
  prevalence), which reflects plate composition, not an assay difference.
- Run: analysis/run_cross_organism.sh -> analysis/10_cross_organism_chemprop.py (74399d2d355d),
  200 cells, 8 workers, caffeinate PID 64725, started 22:07:44; smoke test and copy-only resume passed.
- Sources: yeast Lu et al. 2019 (10.1038/s41467-019-11581-3, recorded in the labels); E. coli likely Kim et al. 2021
  (10.3390/ijms22042122); the user needs to confirm the latter.

## T-019 · 2026-11-29 · Graph-only Chemprop added to the cross-organism run
- Goal: user request for AUROC and AUPRC of Chemprop (graph) and Chemprop + RDKit 2D, each on the random and
  Tanimoto-cluster splits, for S. cerevisiae and E. coli Nissle.
- Code: analysis/10_cross_organism_chemprop.py now reads MC_ARM (rdkit default, or graph) (dbd2eb61cc4f). The RDKit run that was
  already going (PID 64719) uses the earlier version, which differs only in this setting. New records carry
  producer_sha256. Smoke test: 2 graph cells passed.
- Queued: analysis/run_cross_organism_graph.sh (PID 2223) waits for the RDKit lock, then runs 200 graph cells.
- Summary (analysis/11_cross_organism_summary.py, cdfbe8f68414): Table 3 has graph and RDKit AUROC/AUPRC per split plus the
  plate prior; Figure S2 has 3 boxes per panel. Spec 003 FR-004 and the Methods are updated.

## T-020 — 2026-11-29 · Cross-organism: MORFEUS descriptors and SVM / RF / AutoML (spec 003 FR-008…010, ADR-012)
- **Ask (user):** "determine the morfeus descriptors of the yeast and ecoli … SVM / RF / AutoML (MORFEUS),
  random and Tanimoto-cluster split … a comprehensive study of all the models".
- **Done:** `analysis/12_cross_organism_descriptors.py` (upstream `10_descriptors.py` imported unchanged; per-structure
  local checkpoints; P. putida checkpoints reused only for an identical pH-7 species). 427 structures, 84 with a
  P. putida checkpoint. `analysis/13_cross_organism_morfeus.py` (spec-002 `fit_svm`/`fit_rf`/`fit_automl`, features and
  seed rule imported; spec-003 folds; 600 cells). `analysis/run_cross_organism_morfeus.sh` queued (PID 88317), waits
  for both Chemprop launchers, keep-awake, log `~/gnn_runs/11222026/logs/cross_organism_morfeus.log`.
- **Smoke:** descriptors on 3 structures (reused formate identical to P. putida v2, |Δ| ≈ 1e-16); SVM/RF/AutoML cells
  on a 49-structure stand-in set run end to end; label/descriptor alignment checked.
- **Summary:** `11_cross_organism_summary.py` now loads five models; Table 3 one row per dataset × model with both
  splits side by side; Figure S2 (AUROC) and new Figure S3 (AUPRC), 2 × 2 panels.
- **Defaults (same as P. putida, not asked):** pH 7, window 10 kcal/mol, cap 50; failures left out, not imputed.

## T-021 — 2026-11-30 · Cross-organism study finished: all five models, both splits
- **Runs (logs in `~/gnn_runs/11222026/logs/`):**
  - Chemprop + RDKit 2D: 200/200 cells, 0 failed (ended 00:55).
  - Chemprop (graph): 200/200, 0 failed (03:13).
  - MORFEUS descriptors: 422 ok, 5 failed (03:59), 84 reused from P. putida.
  - SVM / RF / AutoML: 600/600, 0 failed (06:13).
- **Descriptor failures** (`output/tables/cross_organism_descriptor_failures.csv`), all in S_cerevisiae_merged:
  - phosphate and pyrophosphate (xTB SCC did not converge);
  - a polythionate (topology changed in every conformer);
  - two fused heterocycles (ETKDGv3 embedded no conformer).
  - Left out of the descriptor models only (266/271); not imputed.
- **Summary:** `11_cross_organism_summary.py` run without `--allow-partial`. It wrote Table 3, Tables S9–S11, Figures S2/S3
  and manifest_11. The interim folder was deleted.
- **Findings (AUROC, random / Tanimoto-cluster):**
  - Yeast merged: the plate prior (0.77 / 0.76) is at or above every model (best Chemprop 0.74 / 0.72).
  - E. coli carbon: the plate prior (0.73 / 0.69; PM1 71% vs PM2 19% growth) matches the best model, Chemprop + RDKit
    (0.69 / 0.66).
  - Yeast carbon: all models 0.60–0.68 vs a plate prior at chance; 20 positives, wide CIs.
  - E. coli merged: Chemprop + RDKit 0.72 / 0.69 vs a plate prior at chance.
  - Descriptor models lose up to 0.10 AUROC on the cluster split; Chemprop at most 0.04.
- **Text:** Results paragraph, failure counts and Table 3 caption in `output/10_cross_organism/manuscript_text_cross_organism.md`;
  S2/S3 and S9–S11 entries appended to `output/07_model_comparison/SUPPLEMENTARY_tables.md`.
- **Open:** confirm Kim et al. 2021 as the E. coli source; decide whether to merge this section into the main
  manuscript text.

## T-022 — 2026-11-30 · Cross-organism: full Methods / Results and Discussion; V2 figures without the plate prior
- **Ask (user):** "provide materials and methods, results and discussion, mentioning that the approach can be used
  for other systems; make another V2 figures where remove plate priors from the figures."
- **Code:** `analysis/11_cross_organism_summary.py` `figure()` takes `shown` (default: models + plate prior). It writes
  `Figure_S2_cross_organism_auroc_v2` and `Figure_S3_cross_organism_auprc_v2` with the five models only (no divider). The
  rerun regenerated the tables and the original figures unchanged.
- **Text:** `output/10_cross_organism/manuscript_text_cross_organism.md` was rewritten. It now has:
  - Materials and Methods: datasets, representations, models and CV, baselines, metrics, reproducibility.
  - Results and Discussion: transfer, plate-prior dependence, graph vs descriptor models, comparison with P. putida
    Table 2, use for other organisms and systems, limitations.
  - Captions for both figure versions.
- **Supplementary:** V2 note added to `SUPPLEMENTARY_tables.md`.

## T-023 — 2026-11-30 · Graphical abstract (grayscale SVG)
- **Ask (user):** "instructions for abstract figure. grayscale, looks professional. goes over the workflow. in-depth description in
  SVG format"; the plan was approved ("Yes, build it").
- **Code:** `analysis/14_graphical_abstract.py` writes `output/graphical_abstract/graphical_abstract.svg` (180 × 90 mm, 5 panels).
  - Panel 4 numbers are read from Table 2; the panel 5 value (0.74) from Table 3.
  - The script refuses any non-gray colour.
  - The example molecule is benzoic acid (in the training set, activity 1).
- **Exports:** PNG at 4252 × 2126 px (600 dpi) and a one-page 180 × 90 mm PDF, both rendered with headless Chrome
  (`render_page.html`, `render_print.html`). The PNG's maximum channel spread is 0, so it is pure gray.
- **Spec:** `output/graphical_abstract/graphical_abstract_spec.md` gives element-by-element positions, wording, gray levels,
  number sources and editing notes.
