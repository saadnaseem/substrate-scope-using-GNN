# Best-practice brief: 3D/quantum descriptors + AutoGluon for a small binary classification set (n ≈ 260)

**Scope.** Binary growth/no-growth of *P. putida* on small polar metabolites (sugars, organic acids, amino acids), n ≈ 260, ~50% positive. Deliverable: prescriptive settings + required reporting, each tied to a citation. Disagreements flagged with **[DISPUTE]**.

---

## 1. MORFEUS: what it is and whether it fits this problem

MORFEUS (`morfeus-ml`, Jorner, Gensch, dos Passos Gomes, Friederich et al.; https://github.com/digital-chemistry-laboratory/morfeus, Zenodo concept DOI via badge `zenodo.org/badge/latestdoi/291745112`) computes: bite angle, buried volume (%V_bur), conformer tools, dispersion descriptor (P_int / dispersion surface area & volume), exact ligand cone angle, ligand solid angle, local force constants, pyramidalization, SASA, Sterimol (L, B1, B5), and XTB electronic descriptors (IP, EA, HOMO/LUMO, electrophilicity/nucleophilicity indices, dipole, atomic charges, Fukui coefficients) — the repo README is the authoritative feature list; the docs site gives no citation text, so cite the Zenodo record plus the application papers.

Design intent is unambiguously **catalysis/organometallics**. Sterimol (Verloop) and %V_bur are the canonical steric parameters of the Sigman-style multivariate enantioselectivity workflow; the flagship application is **kraken**, a descriptor platform for 1,558 monodentate organophosphorus(III) ligands built from conformer ensembles (Gensch et al., *JACS* 2022, 144, 1205–1217, **10.1021/jacs.1c09718**). MORFEUS is also the descriptor backend of AQME/QDESCP (*Digital Discovery* 2025, **10.1039/D4DD00329B**), which computes per-conformer descriptors and Boltzmann-weights them.

**Appropriateness for small polar metabolites — be honest in the manuscript.**
- *Defensible*: SASA, dispersion descriptors, %V_bur (whole-molecule), pyramidalization, and all XTB electronic descriptors (IP/EA/HOMO/LUMO/electrophilicity/dipole) are molecule-level and physically meaningful for glucose or citrate.
- *Weakly defensible*: **Sterimol and cone/solid angle require a defined attachment vector (L-axis)**. For a ligand this is the P–M bond. Glucose has no such bond. Any Sterimol value you report is a function of an arbitrary axis choice, and Sterimol is known to be highly sensitive to that choice. **Prescription: either omit Sterimol/cone angle, or define the axis by a documented, chemically motivated rule (e.g. carboxylate C→C vector) and report the rule.**
- No published validation of MORFEUS descriptors for microbial catabolism exists. Frame them as exploratory physicochemical features, not as established QSAR descriptors for this endpoint.

## 2. Conformers: generation and the conformer-dependence problem

Use RDKit **ETKDGv3** (Riniker & Landrum, *JCIM* 2015, 55, 2562–2574, **10.1021/acs.jcim.5b00654**; v3 ring/macrocycle update: Wang, Witek, Landrum, Riniker, *JCIM* 2020, 60, 2044–2058, **10.1021/acs.jcim.0c00025**). ETKDGv3 is the RDKit default since 2024.03.

**Counts.** Ebejer, Morris & Deane (*JCIM* 2012, 52, 1146–1158, **10.1021/ci2004658**) is the standard rule: ~50 confs for <8 rotatable bonds, ~200 for 8–12, ~300 for >12. Sugars/amino acids/organic acids sit mostly at 2–7 rotatable bonds, so **200 confs with `pruneRmsThresh=0.5`, `randomSeed` fixed** is generous and cheap. Sugars are the exception: ring pucker + exocyclic OH rotation means **use 300 for pyranoses/furanoses**.

**Optimisation ladder.** MMFF94s (RDKit) → prune by heavy-atom RMSD 0.5 Å → GFN2-xTB optimisation (Bannwarth, Ehlert, Grimme, *JCTC* 2019, 15, 1652–1671, **10.1021/acs.jctc.8b01176**) with **ALPB(water)** implicit solvation (Ehlert, Stahn, Spicher, Grimme, *JCTC* 2021, 17, 4250–4261, **10.1021/acs.jctc.1c00471**). Do **not** compute descriptors on gas-phase geometries of anions. For the most flexible species, CREST metadynamics sampling (Pracht, Bohle, Grimme, *PCCP* 2020, 22, 7169, **10.1039/C9CP06869D**) is the gold standard but is probably over-budget for 260 molecules — state this as a limitation.

**Conformer dependence is the single biggest validity threat.** Brethomé, Fletcher & Paton (*ACS Catal.* 2019, 9, 2313–2323, **10.1021/acscatal.8b04043**) showed Sterimol values vary substantially across the ensemble, that **Boltzmann-weighted** parameters improve multivariate models over single-conformer values, and that the **spread across conformers within 3 kcal/mol is itself the uncertainty estimate**. kraken and AQME both adopt Boltzmann weighting as default.

**Prescription:** compute descriptors per conformer, then report **Boltzmann-weighted mean (298.15 K, GFN2-xTB/ALPB free energies, 3 kcal/mol window)** as the primary feature, and the **ensemble standard deviation as a second feature**. Run a sensitivity ablation: lowest-energy-conformer features vs Boltzmann-weighted features, same CV protocol. If AUC differs by less than the CV standard error, say so — that is a useful negative result.

**[DISPUTE]** Boltzmann weighting assumes the descriptor-relevant state is the thermodynamic ensemble. COREPA-style work argues the *bioactive* conformer, not the global minimum or the ensemble mean, drives activity. For transporter/enzyme recognition this is a real concern and cannot be resolved here — declare the assumption.

## 3. Protonation and tautomers

At pH ≈ 7 in M9-type medium, carboxylic acids (pKa 3–5) are **anionic**, amines (pKa 9–10) are **cationic**, and amino acids are **zwitterionic**. Computing GFN2-xTB electronic descriptors on the neutral form is a **physical error, not a rounding error**: HOMO/LUMO, IP/EA, dipole and electrophilicity all shift by electronvolt-scale amounts on (de)protonation, and SASA/dispersion change with the added/removed H. This systematically mis-features exactly the class (organic acids) that dominates the positive label.

**Prescription:** enumerate dominant microstates with **Dimorphite-DL** (Ropp et al., *J. Cheminform.* 2019, 11, 14, **10.1186/s13321-019-0336-9**; PMID 30867873) at `min_ph=6.9, max_ph=7.1, pka_precision=1.0`, take the dominant state, and set the xTB `--chrg` flag to the formal charge of that state. Amino acids: force the zwitterion explicitly (Dimorphite-DL handles this but verify). Record the assigned charge per compound as a column in the feature table. Commercial alternative: Schrödinger Epik (Shelley et al., *JCAMD* 2007, 21, 681, **10.1007/s10822-007-9133-z**) — use only if licensed, and report which was used. Run a **neutral-form ablation** so reviewers can see the magnitude of the effect.

## 4. AutoGluon on n ≈ 260

AutoGluon-Tabular (Erickson et al., **arXiv:2003.06505**) relies on multi-layer stacking with repeated k-fold bagging and out-of-fold predictions; AMLB (Gijsbers et al., *JMLR* 2024, 25(101), **arXiv:2207.12560**) is the reference benchmark.

The critical fact: **the leaderboard `score_val` is a model-selection score, not a generalisation estimate.** It is chosen as the maximum over dozens of configurations evaluated on the same out-of-fold rows — a winner's-curse / selection-bias problem (Varma & Simon, *BMC Bioinformatics* 2006, 7, 91, **10.1186/1471-2105-7-91**; Cawley & Talbot, *JMLR* 2010, 11, 2079–2107). AutoGluon itself acknowledges **stacked overfitting** and added `dynamic_stacking` in v1.0 to mitigate it. On datasets ≤500 samples, Knauer & Rodner (**arXiv:2405.07662**) found L2-regularised logistic regression matches AutoGluon and AutoPrognosis on most of 44 datasets — so a penalised linear model is a mandatory baseline, not a courtesy.

**Prescription (exact settings):**
- `presets='best_quality'`, `num_bag_folds=10`, `num_bag_sets=3`, `num_stack_levels=0` (**level 0, not 1**: at n=260 a stacker layer trains on ~260 OOF rows and is the main leakage/overfit route), `dynamic_stacking=True`, `time_limit` ≥ 600 s, fixed `random_seed`.
- `eval_metric='roc_auc'`; also report balanced accuracy and MCC.
- **Do not** call `refit_full()` for the reported model (it destroys the validation score); if used for deployment, report the bagged model's score.
- **Outer nested CV is mandatory**: 5×5 repeated stratified CV; inside each outer training fold, run a *complete, fresh* `TabularPredictor.fit()` (including all preprocessing/feature selection) and predict the untouched outer fold. Report mean ± SD of outer-fold AUC as *the* headline number, alongside the AutoGluon internal `score_val`, and explicitly report the gap.
- **Leakage controls:** deduplicate by InChIKey *before* splitting; check for near-duplicates (e.g. D/L pairs, α/β anomers, mono- vs disaccharide fragments) and keep related compounds in the same fold via a group/scaffold split; report both random-split and scaffold-split results.
- Report a permutation/label-shuffle null (≥100 shuffles) to show the pipeline yields AUC ≈ 0.5 on scrambled labels.

## 5. Feature importance with correlated descriptors

Molecular descriptors are heavily collinear, which breaks naive importance. Strobl et al. (*BMC Bioinformatics* 2008, 9, 307, **10.1186/1471-2105-9-307**, PMID 18620558) showed RF permutation importance is inflated for correlated predictors and proposed **conditional permutation**. Hooker, Mentch & Zhou (*Stat. Comput.* 2021, 31, 82, **10.1007/s11222-021-10057-z**) showed unrestricted permutation evaluates the model off-manifold (extrapolation) and recommend **refit-based (drop-and-relearn / LOCO) importance** — "variable importance requires at least one more model". TreeSHAP (Lundberg et al., *Nat. Mach. Intell.* 2020, 2, 56–67, **10.1038/s42256-019-0138-9**) is exact and fast but its `tree_path_dependent` mode is also distorted by correlation.

**Prescription:** (i) cluster features by Spearman |ρ| ≥ 0.8 (hierarchical, average linkage) and compute importance **per cluster**, not per feature; (ii) report **TreeSHAP with `feature_perturbation='interventional'` and an explicit 200-row background set** on the best bagged tree model; (iii) corroborate the top 10 clusters with **LOCO/drop-column refit** importance inside the outer CV; (iv) report permutation importance only as a supplementary figure, with the Strobl/Hooker caveat stated in the caption. Never interpret a single feature's rank when it sits in a correlated cluster.

## 6. Descriptor preprocessing

1. Drop zero/near-zero variance (variance threshold 0.0; also drop features constant in >95% of rows).
2. Collinearity: within each |ρ| ≥ 0.95 pair keep the more interpretable member; optionally VIF-prune to VIF < 10. Tree models tolerate collinearity for prediction — prune mainly for interpretability and for the logistic-regression baseline.
3. Scaling: not needed for GBMs; **required** (standardise) for the L2-logistic baseline.
4. Missing values (failed xTB/SCF): first *fix* them (retry with looser convergence, different conformer seed, corrected charge). Report the exact count and identity of failures. Do **not** impute 3D/QM descriptors silently; if n_fail is small (<5%), drop those compounds and report; otherwise use median imputation **fit inside the training fold only** plus a binary `xtb_failed` indicator column.
5. **All of steps 1–4, plus any feature selection, go inside the outer CV loop.** Selecting features on the full dataset and then cross-validating is the classic selection bias that produces near-perfect phantom classifiers (Ambroise & McLachlan, *PNAS* 2002, 99, 6562–6566, **10.1073/pnas.102102699**; Varma & Simon 2006). AutoGluon's own preprocessing is fold-internal only if you fit the predictor inside the fold — hence §4.

## 7. Baselines for feature-budget parity

A 3D/QM descriptor claim is only credible against strong cheap baselines, and the literature is clear that descriptor-based GBMs are hard to beat on small sets: Jiang et al. (*J. Cheminform.* 2021, 13, 12, **10.1186/s13321-020-00479-8**) found descriptor-based models (SVM/XGBoost/RF/DNN) on average **outperform** GCN/GAT/MPNN/AttentiveFP across 11 datasets; van Tilborg, Alenicheva & Grisoni (*JCIM* 2022, 62, 5938–5951, **10.1021/acs.jcim.2c01073**; corrections 10.1021/acs.jcim.3c00423, 10.1021/acs.jcim.3c01576) found descriptor-based ML beats deep learning on activity-cliff-rich bioactivity data. **[DISPUTE]** Yang et al. (*JCIM* 2019, 59, 3370–3388, **10.1021/acs.jcim.9b00237**, Chemprop; note the Dec-2019 RF-baseline correction, 10.1021/acs.jcim.9b01076) report their D-MPNN matches or beats fixed descriptors across 19 public + 16 proprietary sets — but their gains concentrate on large datasets, and their own best configuration augments the D-MPNN with 200 RDKit descriptors. On 2D-vs-3D specifically, information-overlap studies put 2D/3D redundancy near 40% and find combining the two beats either alone; no general superiority of 3D is established.

**Prescribed baseline ladder (all under the identical nested-CV protocol):**
(a) L2-logistic on RDKit 2D descriptors (Knauer & Rodner); (b) AutoGluon on ~200 RDKit 2D descriptors; (c) LightGBM/XGBoost on ECFP4 (2048 bits, radius 2); (d) AutoGluon on MORFEUS/xTB 3D features alone; (e) AutoGluon on 2D + 3D concatenated. Report the full 5×5 outer-CV AUC distribution for all five, with paired tests across the *same* folds (corrected resampled t-test or Wilcoxon over fold pairs) and effect sizes — not just means. Also report a trivial baseline (majority class, carbon-count-only).

---

## Reporting checklist (put in the SI)

RDKit/xtb/morfeus/AutoGluon versions and seeds · confs generated and retained per molecule · Boltzmann window and temperature · assigned formal charge and protonation tool/settings per compound · per-conformer descriptor SD · xTB failure list · exact `fit()` kwargs · outer-CV AUC mean ± SD **and** AutoGluon `score_val`, with the gap · label-shuffle null · scaffold-split result · correlation-cluster map used for importance.
