# Becoming an authority in cheminformatics + GNNs to evaluate the GNN substrate-prediction manuscript
## A prioritized, annotated reading list

*Curated for the* Substrate prediction of Pseudomonas putida KT2440 via GNN *manuscript. Each entry: a one-line summary + why it matters for you. Priority tags: **P1** = read first (the paper's own methods + the critiques that let you judge it); **P2** = core fluency; **P3** = breadth/context. You already own the Corso et al. 2024 GNN primer (in the GNN folder).*

---

## If you read only 10 (the fastest path to authority on THIS paper)
1. Yang 2019 (chemprop D-MPNN) — the exact model. **[P1]**
2. Corso et al. 2024 (GNN primer, you have it) — how GNNs work + their limitations. **[P1]**
3. Wu 2018 (MoleculeNet) — benchmarks + why scaffold splits. **[P1]**
4. Wallach & Heifets 2018 — why random splits inflate results (the leakage critique). **[P1]**
5. Jiang 2021 — descriptors vs GNNs; when simple baselines win (fair-comparison critique). **[P1]**
6. Stokes 2020 (halicin) — the flagship application your paper is modeled on. **[P1]**
7. van Tilborg 2022 (activity cliffs) — the limits of molecular ML. **[P2]**
8. Richter 2017 (eNTRy rules) — why bacterial uptake is physicochemically gated. **[P1]**
9. Kroll 2024 (SPOT) — SOTA substrate prediction needs the protein/genome, not just structure. **[P1]**
10. Bender & Cortés-Ciriano 2021 — "realistic vs illusions" in ML drug discovery (critical-appraisal mindset). **[P2]**

---

## A. The manuscript's own toolkit — read these to judge its methods

- **[P1] Yang, K. et al. 2019 — "Analyzing Learned Molecular Representations for Property Prediction."** *J. Chem. Inf. Model.* 59, 3370. [10.1021/acs.jcim.9b00237](https://doi.org/10.1021/acs.jcim.9b00237)
  *The chemprop D-MPNN paper — the exact architecture the manuscript uses.* It also gives you the two most load-bearing facts for evaluating the paper: (i) **on ≤1,000 molecules, fixed fingerprints can beat learned representations**; (ii) **scaffold-split evaluation is the norm** and random splits mislead. Read Methods + the split discussion closely.
- **[P1] Heid, E. et al. 2024 — "Chemprop: A Machine Learning Package for Chemical Property Prediction."** *J. Chem. Inf. Model.* 64, 9. [10.1021/acs.jcim.3c01250](https://doi.org/10.1021/acs.jcim.3c01250)
  *The current chemprop software paper (v2).* Documents the recommended workflow — ensembling, HPO, RDKit-feature augmentation, scaffold/CV evaluation — the yardstick for whether the manuscript followed best practice.
- **[P2] Rogers, D. & Hahn, M. 2010 — "Extended-Connectivity Fingerprints."** *J. Chem. Inf. Model.* 50, 742. [10.1021/ci100050t](https://doi.org/10.1021/ci100050t)
  *The ECFP/Morgan fingerprint used in the Tanimoto baseline.* Know radius (ECFP4/6), folding, and bit collisions to judge the fingerprint baseline.
- **[P2] Bickerton, G.R. et al. 2012 — "Quantifying the chemical beauty of drugs" (QED).** *Nat. Chem.* 4, 90. [10.1038/nchem.1243](https://doi.org/10.1038/nchem.1243)
  *One of the ~200 RDKit features.* Representative of the descriptor block; useful for understanding what the "+RDKit features" actually are.
- **[P3] Li, Y./Green, W.H. et al. 2024 — "When Do Quantum Mechanical Descriptors Help GNNs Predict Chemical Properties?"** *J. Am. Chem. Soc.* [10.1021/jacs.4c04670](https://doi.org/10.1021/jacs.4c04670)
  *This is the paper at the DOI the manuscript cites as "Deng et al."* — verify the citation; the author string appears wrong. Read to confirm what the manuscript's "supplementary-descriptor" methodology reference actually says.

## B. GNN & molecular-representation foundations — become fluent

- **[P1] Corso, G., Stark, H., Jegelka, S., Jaakkola, T. & Barzilay, R. 2024 — "Graph neural networks."** *Nat. Rev. Methods Primers* 4, 17. [10.1038/s43586-024-00294-7](https://doi.org/10.1038/s43586-024-00294-7) *(you have the PDF)*
  *The best single primer* — message passing, expressivity, limitations, and "considerations when using GNNs on a new task." From the chemprop group.
- **[P2] Duvenaud, D. et al. 2015 — "Convolutional Networks on Graphs for Learning Molecular Fingerprints."** NeurIPS. [arXiv:1509.09292](https://arxiv.org/abs/1509.09292)
  *The origin of learned (differentiable) molecular fingerprints* — where "graphs beat fixed fingerprints" began.
- **[P2] Gilmer, J. et al. 2017 — "Neural Message Passing for Quantum Chemistry."** ICML. [arXiv:1704.01212](https://arxiv.org/abs/1704.01212)
  *Unified the MPNN framework* that D-MPNN specializes. The conceptual backbone of the field.
- **[P2] Xu, K. et al. 2019 — "How Powerful are Graph Neural Networks?" (GIN).** ICLR. [OpenReview](https://openreview.net/forum?id=ryGs6iA5Km) · **Veličković, P. et al. 2018 — GAT.** [arXiv:1710.10903](https://arxiv.org/abs/1710.10903) · **Xiong, Z. et al. 2020 — AttentiveFP.** [10.1021/acs.jmedchem.9b00959](https://doi.org/10.1021/acs.jmedchem.9b00959)
  *The alternative architectures* (expressivity / attention / interpretable attention) a reviewer expects a GNN paper to at least acknowledge.
- **[P3] Krenn, M. et al. 2020 — "SELFIES: a 100% robust molecular string representation."** *Mach. Learn. Sci. Technol.* 1, 045024. [10.1088/2632-2153/aba947](https://doi.org/10.1088/2632-2153/aba947) · **Ross, J. et al. 2022 — MolFormer.** [10.1038/s42256-022-00580-7](https://doi.org/10.1038/s42256-022-00580-7)
  *String and foundation-model representations* — the alternatives to graphs; know them to place the paper's choices.
- **[P3] Wieder, O. et al. 2020 — "A compact review of molecular property prediction with GNNs."** *Drug Discov. Today Technol.* [10.1016/j.ddtec.2020.11.009](https://doi.org/10.1016/j.ddtec.2020.11.009)
  *A concise molecule-specific GNN review* to consolidate Section B.

## C. The critical-appraisal canon — this is what lets you JUDGE the paper

- **[P1] Wu, Z. et al. 2018 — "MoleculeNet: a benchmark for molecular machine learning."** *Chem. Sci.* 9, 513. [10.1039/C7SC02664A](https://doi.org/10.1039/C7SC02664A)
  *Defines the benchmark suite and popularized scaffold splitting.* States random splits are "often not correct for chemical data." Your yardstick for evaluation design.
- **[P1] Wallach, I. & Heifets, A. 2018 — "Most Ligand-Based Classification Benchmarks Reward Memorization Rather than Generalization."** *J. Chem. Inf. Model.* 58, 916. [10.1021/acs.jcim.7b00403](https://doi.org/10.1021/acs.jcim.7b00403)
  *The single most important cite for judging this manuscript.* Shows that when train/test share analogues, apparent performance reflects memorization — exactly the risk of a random split on a similarity-driven task.
- **[P1] Jiang, D. et al. 2021 — "Could graph neural networks learn better molecular representation? Descriptor-based vs graph-based models."** *J. Cheminform.* 13, 12. [10.1186/s13321-020-00479-8](https://doi.org/10.1186/s13321-020-00479-8)
  *Descriptor + tree models often beat GNNs.* Grounds the fair-baseline critique (the manuscript gives the GNN ~200 features but the AutoML baseline only 21).
- **[P2] Mayr, A. et al. 2018 — "Large-scale comparison of ML methods for drug target prediction on ChEMBL."** *Chem. Sci.* 9, 5441. [10.1039/C8SC00148K](https://doi.org/10.1039/C8SC00148K)
  *ECFP6 + feed-forward net beat graph-conv models* at scale with rigorous nested CV. The counterweight to "graphs always win."
- **[P2] van Tilborg, D., Alenicheva, A. & Grisoni, F. 2022 — "Exposing the Limitations of Molecular ML with Activity Cliffs."** *J. Chem. Inf. Model.* 62, 5938. [10.1021/acs.jcim.2c01073](https://doi.org/10.1021/acs.jcim.2c01073)
  *Where similarity-based ML fails* — descriptor ML beats deep learning on cliffs. Frames the applicability-domain limits.
- **[P2] Bender, A. & Cortés-Ciriano, I. 2021 — "AI in drug discovery: what is realistic, what are illusions? Part 1."** *Drug Discov. Today.* [10.1016/j.drudis.2020.11.037](https://doi.org/10.1016/j.drudis.2020.11.037)
  *The critical-appraisal mindset in one review* — data splitting, leakage, over-optimism. Read to internalize how experts red-team ML papers.
- **[P2] Bajusz, D. et al. 2015 — "Why is Tanimoto index an appropriate choice for fingerprint-based similarity?"** *J. Cheminform.* 7, 20. [10.1186/s13321-015-0069-3](https://doi.org/10.1186/s13321-015-0069-3)
  *The reference on similarity metrics* — grounds your Tanimoto k-NN baseline table.
- **[P2] Fourches, D., Muratov, E. & Tropsha, A. 2010 — "Trust, But Verify: chemical structure curation in QSAR."** *J. Chem. Inf. Model.* 50, 1189. [10.1021/ci100176x](https://doi.org/10.1021/ci100176x)
  *Why data curation determines model quality* — salt/tautomer/dedup. Judge the manuscript's SMILES-curation rigor against this.
- **[P3] Bemis, G. & Murcko, M. 1996 — "The Properties of Known Drugs. 1. Molecular Frameworks."** *J. Med. Chem.* 39, 2887. [10.1021/jm9602928](https://doi.org/10.1021/jm9602928)
  *The scaffold definition* behind scaffold splitting and library diversity.
- **[P3] Joeres, R. et al. 2025 — "Data splitting to avoid information leakage with DataSAIL."** *Nat. Commun.* [10.1038/s41467-025-58606-8](https://doi.org/10.1038/s41467-025-58606-8)
  *A modern, practical splitting tool* — what you'd recommend the authors use.

## D. Application & domain landscape — the context and competitors

### Antibiotic/bioactivity ML (the paradigm the paper borrows)
- **[P1] Stokes, J.M. et al. 2020 — "A Deep Learning Approach to Antibiotic Discovery" (halicin).** *Cell* 180, 688. [10.1016/j.cell.2020.01.021](https://doi.org/10.1016/j.cell.2020.01.021)
  *The flagship chemprop application* — predict a microbial phenotype (growth inhibition) from structure, screen, validate. The template your manuscript adapts.
- **[P2] Liu, G. et al. 2023 — abaucin (A. baumannii).** *Nat. Chem. Biol.* 19, 1342. [10.1038/s41589-023-01349-8](https://doi.org/10.1038/s41589-023-01349-8) · **Wong, F. et al. 2024 — explainable DL, new structural class.** *Nature* 626, 177. [10.1038/s41586-023-06887-8](https://doi.org/10.1038/s41586-023-06887-8)
  *The Collins-lab follow-ons* — narrow-spectrum + explainable GNNs. Shows where the field went next (interpretability).
- **[P2] Wong, F., de la Fuente-Nunez, C. & Collins, J.J. 2023 — "Leveraging AI in the fight against infectious diseases."** *Science* 381, 164. [10.1126/science.adh1114](https://doi.org/10.1126/science.adh1114)
  *The authoritative review* of AI-for-antimicrobials — one-stop context.

### Substrate / metabolic-capability prediction (the paper's actual task)
- **[P1] Kroll, A. et al. 2024 — "SPOT: predicts specific substrates for transport proteins."** *PLoS Biol.* [10.1371/journal.pbio.3002807](https://doi.org/10.1371/journal.pbio.3002807)
  *SOTA structure-based substrate prediction — and it adds the transporter sequence*, because structure alone is insufficient. The crux of the "organism-blind" critique.
- **[P2] Kroll, A. et al. 2023 — "ESP: a general model to predict small-molecule substrates of enzymes."** *Nat. Commun.* 14, 2787. [10.1038/s41467-023-38347-2](https://doi.org/10.1038/s41467-023-38347-2) · **Cui et al. 2025 — EZSpecificity (cross-attention GNN).** *Nature.* [10.1038/s41586-025-09697-2](https://doi.org/10.1038/s41586-025-09697-2)
  *Enzyme-substrate prediction from structure + sequence* — the mechanistic neighbors of substrate utilization.
- **[P2] Yu/Li, Selim, Kuehn et al. 2023 — "Statistical prediction of microbial metabolic traits from genomes."** *PLoS Comput. Biol.* [10.1371/journal.pcbi.1011705](https://doi.org/10.1371/journal.pcbi.1011705)
  *The genome-based competitor* — predicts carbon-source utilization and beats constraint models. The manuscript should engage this.
- **[P3] Zimmermann, J. et al. 2021 — gapseq (GEM/FBA, Biolog-validated).** *Genome Biol.* [10.1186/s13059-021-02295-1](https://doi.org/10.1186/s13059-021-02295-1) · **Puchałka, J. et al. 2008 — P. putida KT2440 GEM (iJN746).** *PLoS Comput. Biol.* [10.1371/journal.pcbi.1000210](https://doi.org/10.1371/journal.pcbi.1000210)
  *The mechanistic (non-ML) baseline modality* — genome-scale metabolic models the paper competes with implicitly.

### Physicochemistry of bacterial uptake (why structure-only is bounded)
- **[P1] Richter, M.F. et al. 2017 — "Predictive compound accumulation rules yield a broad-spectrum antibiotic" (eNTRy rules).** *Nature* 545, 299. [10.1038/nature22308](https://doi.org/10.1038/nature22308)
  *The rules for Gram-negative accumulation* (ionizable amine, low globularity, rigidity) — but largely E. coli-specific.
- **[P2] Leus, I.V. et al. 2022 — "Property space mapping of *P. aeruginosa* permeability."** *Sci. Rep.* 12, 8220. [10.1038/s41598-022-12376-1](https://doi.org/10.1038/s41598-022-12376-1)
  *Why Pseudomonas is different* — substrate-specific porins + efflux; the eNTRy rules don't transfer. Directly relevant to P. putida.
- **[P3] O'Shea, R. & Moser, H. 2008 — "Physicochemical properties of antibacterial compounds."** *J. Med. Chem.* 51, 2871. [10.1021/jm700967e](https://doi.org/10.1021/jm700967e) · **Lipinski 2001 Ro5** [10.1016/S0169-409X(00)00129-0](https://doi.org/10.1016/S0169-409X(00)00129-0) · **Veber 2002** [10.1021/jm020017n](https://doi.org/10.1021/jm020017n)
  *The property rule-sets* — the physicochemical vocabulary of the field.

### The manuscript's data sources (know them cold)
- **[P1] Price, M.N. et al. 2018 — "Mutant phenotypes for thousands of bacterial genes of unknown function" (RB-TnSeq / Fitness Browser).** *Nature* 557, 503. [10.1038/s41586-018-0124-0](https://doi.org/10.1038/s41586-018-0124-0)
  *The Fitness Browser* that supplied the RB-TnSeq augmentation labels.
- **[P2] Wetmore, K.M. et al. 2015 — "Rapid Quantification of Mutant Fitness ... RB-TnSeq."** *mBio* 6, e00306-15. [10.1128/mBio.00306-15](https://doi.org/10.1128/mBio.00306-15) · **Borchert, A.J. et al. 2024 — ML on P. putida RB-TnSeq (fModules).** *mSystems.* [10.1128/msystems.00942-23](https://doi.org/10.1128/msystems.00942-23)
  *The RB-TnSeq method and its P. putida ML application* — the provenance and prior use of your fitness labels.
- **[P2] Bochner, B.R. 2009 — "Global phenotypic characterization of bacteria" (Biolog Phenotype MicroArrays).** *FEMS Microbiol. Rev.* [10.1111/j.1574-6976.2008.00149.x](https://doi.org/10.1111/j.1574-6976.2008.00149.x)
  *The Biolog PM assay* that generated the primary growth labels — and its respiration-vs-growth caveat.

## E. Evaluation & statistics toolkit — for the figures/metrics you're planning

- **[P1] Saito, T. & Rehmsmeier, M. 2015 — "The Precision-Recall Plot Is More Informative than ROC on Imbalanced Datasets."** *PLoS ONE.* [10.1371/journal.pone.0118432](https://doi.org/10.1371/journal.pone.0118432)
  *Why to report AUPRC vs. prevalence* — directly relevant to the S. cerevisiae (0.37-prevalence) result.
- **[P2] Hanley, J. & McNeil, B. 1982 — "The meaning and use of the area under a ROC curve."** *Radiology.* [10.1148/radiology.143.1.7063747](https://doi.org/10.1148/radiology.143.1.7063747)
  *The standard error of AUC vs. sample size* — why n≈44 test compounds → wide CIs. Report CIs.
- **[P2] Varma, S. & Simon, R. 2006 — "Bias in error estimation ... cross-validation for model selection" (nested CV).** *BMC Bioinformatics.* [10.1186/1471-2105-7-91](https://doi.org/10.1186/1471-2105-7-91)
  *Why a single 80/20 split on small n is optimistically biased* — use repeated/nested CV.
- **[P3] Guo, C. et al. 2017 — "On Calibration of Modern Neural Networks."** ICML. [arXiv:1706.04599](https://arxiv.org/abs/1706.04599)
  *Neural nets are over-confident* — report a reliability/ECE plot if you present probabilities.

### Optional breadth — phenotypic profiling (how "phenotype" is represented elsewhere)
- **[P3] Bray, M.-A. et al. 2016 — Cell Painting.** *Nat. Protoc.* [10.1038/nprot.2016.105](https://doi.org/10.1038/nprot.2016.105) · **Subramanian, A. et al. 2017 — L1000/Connectivity Map.** *Cell* 171, 1437. [10.1016/j.cell.2017.10.049](https://doi.org/10.1016/j.cell.2017.10.049)
  *How other fields turn a phenotype into a comparable vector* — useful analogy for structure→phenotype thinking.

---

## Suggested reading path (≈2–3 focused sessions)
1. **Understand the model:** Corso 2024 primer → Yang 2019 (chemprop) → Heid 2024. Then skim Duvenaud 2015 + Gilmer 2017 for lineage.
2. **Learn to judge it:** Wu 2018 (MoleculeNet) → Wallach & Heifets 2018 → Jiang 2021 → van Tilborg 2022 → Bender & Cortés-Ciriano 2021. (These four give you the split/leakage/baseline/cliff lenses.)
3. **Place it in the domain:** Stokes 2020 → Kroll 2024 (SPOT) → Yu/Li 2023 → Richter 2017 + Leus 2022. (Application template + why organism context matters.)
4. **Nail the metrics:** Saito & Rehmsmeier 2015 → Hanley & McNeil 1982 → Varma & Simon 2006.

After path steps 1–2 you can already referee the methods; steps 3–4 make you fluent on the domain and the reporting.
