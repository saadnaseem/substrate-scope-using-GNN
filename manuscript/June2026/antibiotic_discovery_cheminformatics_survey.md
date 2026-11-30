# Architectures and approaches for antibiotic discovery using cheminformatics — a literature survey

*Citation-grounded; every reference resolves to a retrievable URL. Compiled to support the GNN substrate-prediction manuscript (the same ligand-based GNN paradigm, and the same evaluation pitfalls, apply directly). Method families where antibiotic-specific validation is weak are flagged explicitly.*

Computational antibiotic discovery splits into four method paradigms plus a cross-cutting evaluation layer: **(1) ligand-based** activity/property prediction from structure; **(2) structure-based** (target-centric) modeling; **(3) generative / de novo** design; **(4) genome- and peptide-based** discovery (natural products, AMPs); and **(5)** the data/evaluation problems that undermine all of them.

---

## 1. Ligand-based activity & property prediction

### 1.1 Classical QSAR — descriptors/fingerprints + shallow ML (RF, SVM, XGBoost)
- **What:** Encode molecules as fixed vectors (ECFP/Morgan fingerprints [7] or RDKit descriptors) → train tree ensembles / SVM. The QSAR workhorse.
- **Antibiotic use:** Standard baselines in antibacterial screens; Stokes et al. benchmarked deep models against fingerprint baselines for *E. coli* growth inhibition [1]. Head-to-head studies show descriptor + RF/XGBoost remains competitive with — often superior to — GNNs on small sets [10][11].
- **Pros:** Cheap, robust on small/imbalanced data (the norm in antibacterials), interpretable feature importance, hard-to-beat baseline.
- **Cons:** Fixed features can't adapt to the task; fingerprint bit-collisions lose information; poor extrapolation past training chemistry (activity cliffs); metrics inflated by train/test similarity leakage [12].

### 1.2 Similarity-based / ligand-based virtual screening (Tanimoto-kNN)
- **What:** Rank a library by fingerprint similarity (Tanimoto) to known actives; "similar-property principle."
- **Antibiotic use:** Used in the halicin work to confirm hits were *novel* (halicin Tanimoto ≈0.21 to nearest antibiotic) — i.e., it is the negative motivation for learned models, which would have discarded halicin [1].
- **Pros:** Instant, training-free, transparent, scalable; good for scaffold-hopping in dense neighborhoods.
- **Cons:** Cannot find novel chemotypes dissimilar to known actives (the whole goal in antibiotics); blind to activity cliffs; retrospective benchmarks reward memorization [12].

### 1.3 Graph neural networks / message-passing (chemprop D-MPNN; GIN, GAT, AttentiveFP)
- **What:** Molecule = graph (atoms/bonds); learn a task-specific representation by message passing. D-MPNN (chemprop) is the dominant antibacterial variant [8][9]; AttentiveFP is the canonical interpretable graph-attention model [13].
- **Antibiotic use:** The headline results. Chemprop trained on *E. coli* growth inhibition → **halicin** (screened >10⁷ molecules) [1]; → **abaucin** vs *A. baumannii* [2]; ensemble GNN → a **new structural class** vs MRSA across >12M compounds [3].
- **Pros:** End-to-end feature learning (no fingerprint engineering); SOTA on larger antibacterial datasets; scales to 10⁸-compound in-silico screens.
- **Cons:** Data-hungry, overfits small sets (loses to RF/XGBoost there) [10][11]; sensitive to dataset bias/leakage; black-box without added explainability; needs careful tuning/ensembling.

### 1.4 Pretrained molecular foundation models / transformers (ChemBERTa, MolFormer, Uni-Mol)
- **What:** Self-supervised pretraining on 10⁸–10⁹ unlabeled molecules → fine-tune on small tasks. SMILES LMs (ChemBERTa [14][15], MolFormer [16]) vs 3D models (Uni-Mol [17]).
- **Antibiotic use:** **Limited and emerging** — the field is dominated by D-MPNN; canonical papers report on general MoleculeNet tasks, not dedicated antibacterial MIC benchmarks [16][17]. No single transformer-discovered antibiotic to cite.
- **Pros:** Leverages vast unlabeled space; can help low-data fine-tuning; reusable embeddings; 3D models capture geometry 2D graphs miss.
- **Cons:** Gains over tuned fingerprint/D-MPNN baselines often small/inconsistent [10][11]; heavy compute; SMILES models can learn syntax not chemistry; pretraining→antibacterial domain shift; few prospective wins.

### 1.5 Explainable / interpretable DL for antibiotics
- **What:** Extract human-readable substructure rationales from a trained model (Monte-Carlo-tree-search subgraph search, or built-in attention [13]).
- **Antibiotic use:** A clear success — Wong et al. paired ensemble GNNs with MCTS rationales to define a **new MRSA-active structural class**, validated in mice [3]; generalized as a Nature Protocols platform [4].
- **Pros:** Turns black-box scores into testable medicinal-chemistry hypotheses (SAR, structural classes); de-risks/prioritizes; addresses the need for mechanistic insight.
- **Cons:** Rationales are correlative, not causal, and can be seed/ensemble-unstable; MCTS is expensive; explanations inherit training-data bias; attention ≠ faithful explanation.

### 1.6 Multi-task / transfer learning across bioactivity endpoints
- **What:** Shared trunk + many task heads so data-rich endpoints regularize data-poor ones.
- **Antibiotic use:** Dedicated antibacterial multitask studies are limited; canonical demo is "Massively Multitask Networks" [18]; appears implicitly when models jointly predict activity + cytotoxicity to filter hits [3].
- **Pros:** Mitigates small-data; shared representations improve generalization; can co-predict activity + ADMET/toxicity.
- **Cons:** Negative transfer when tasks conflict; sensitive to task weighting/missing labels; harmonized multi-endpoint antibacterial data is scarce.

---

## 2. Structure-based (target-centric) approaches

### 2.1 Molecular docking & structure-based virtual screening (AutoDock Vina, Glide)
- **What:** Dock library compounds into a bacterial target pocket (PBPs, DNA gyrase, LpxC, ribosome), score and rank. Vina is the free standard [19].
- **Antibiotic use:** Pharmacophore/SBVS campaigns vs *P. aeruginosa* LpxA [22]; DNA gyrase B is a heavily-worked SBVS target [23].
- **Pros:** Fast, cheap (millions of compounds); needs only a structure (now often AlphaFold); interpretable poses; mature tooling.
- **Cons:** Scoring functions correlate poorly with affinity (many false positives); usually rigid receptor, neglects waters/protonation; bacterial pockets are shallow/polar/conserved; predicts binding, **not whole-cell activity, outer-membrane permeation, or efflux** — a docking hit often has no MIC.

### 2.2 Molecular dynamics & free-energy methods (FEP+, MM/GBSA)
- **What:** Physics-based affinity refinement for lead-opt. MM/GBSA = fast end-point re-scoring [20]; FEP+ = rigorous alchemy, ~1 kcal/mol on benchmarks [21].
- **Antibiotic use:** Mostly the optimization stage inside target pipelines (e.g., GyrB) [23]; **antibiotic-specific prospective FEP successes are sparse** — most are retrospective.
- **Pros:** FEP+ is the most accurate routine affinity predictor; captures solvent/flexibility/entropy; MM/GBSA cheaply re-ranks docking poses.
- **Cons:** FEP is GPU-expensive, congeneric-series-only, needs a good starting pose; sensitive to force-field/protonation; MM/GBSA absolute values unreliable; neither predicts cell entry/efflux.

### 2.3 Pharmacophore modeling & 3D-QSAR (CoMFA/CoMSIA)
- **What:** Abstract the spatial feature arrangement required for activity; regress activity on 3D fields.
- **Antibiotic use:** DNA gyrase B is the standard exemplar (3D-QSAR + docking + MD; multi-target pharmacophore profiling) [23].
- **Pros:** Works without a target structure (ligand-based); fast library filtering; interpretable, actionable SAR; good for scaffold-hopping.
- **Cons:** Bounded by training set (narrow space, overfitting); alignment-dependent/subjective; predicts target affinity not whole-cell activity or selectivity over human orthologs.

### 2.4 Deep-learning structure-based scoring & AlphaFold-enabled screening
- **What:** (i) DL models learning activity directly (the GNN thread, §1.3); (ii) docking into AlphaFold-predicted structures of targets lacking crystals.
- **Antibiotic use:** Stokes [1] and Wong [3] anchor the DL thread; AlphaFold2 structures have been evaluated as VS receptors for antibacterials [24].
- **Pros:** Learns phenotype from data without a mechanistic model; AlphaFold removes the "no crystal" bottleneck for novel essential targets.
- **Cons:** Needs large balanced datasets; raw AlphaFold models are **apo** and miss ligand-induced pocket rearrangement, so direct docking underperforms holo structures unless refined [24].

---

## 3. Generative / de novo molecular design

### 3.1 VAEs, GANs, RL, and diffusion/pocket-conditioned generators
- **What:** *Propose* new molecules. VAE latent-space optimization [25]; MolGAN graph GAN [26]; REINVENT RL on SMILES [27]; GeoDiff [28], Pocket2Mol [29], DiffSBDD [30] (3D, pocket-conditioned).
- **Antibiotic use:** **Genuine validated case:** Krishnan/Collins et al. (Cell 2025) used a fragment-VAE to generate >36M molecules → lead **DN1** at MIC 4 µg/mL vs MRSA with mouse efficacy [6]. Most general generators (MolGAN/GeoDiff/Pocket2Mol/DiffSBDD) have **no synthesized antibiotic** — benchmark-only.
- **Pros:** Explores chemical space beyond enumerated libraries (escapes known-antibiotic bias — key for AMR); multi-objective steering; pocket-conditioned 3D generators bake in target geometry.
- **Cons:** Outputs may be invalid/unstable/unsynthesizable; reward-hacking/mode-collapse (RL/GAN); optimizing a surrogate ≠ real activity; thin antibacterial prospective validation.

### 3.2 Active learning / Bayesian optimization
- **What:** Model-in-the-loop selection of the most informative next compounds to test, iterating with the wet lab.
- **Antibiotic use:** Mostly general/combination screening (e.g., BATCHIE) rather than antibiotic-specific; the Stokes/Wong predict-then-test funnels are related but not formal BO loops.
- **Pros:** Minimizes expensive assays; principled exploration/exploitation; fits design-make-test-analyze cycles.
- **Cons:** Hinges on surrogate uncertainty calibration; batched/noisy bio readouts are hard; can over-exploit and miss novel chemotypes; needs iterative experimental infrastructure.

---

## 4. Genome / natural-product mining & antimicrobial peptides

### 4.1 BGC mining — antiSMASH (rules/HMM), DeepBGC (BiLSTM), BGC language models
- **What:** Locate biosynthetic gene clusters that make secondary metabolites. antiSMASH = curated profile-HMM rules [32]; DeepBGC = Pfam2vec + BiLSTM sequence labeling [33]; transformer "BGC language models" scan whole metagenomes / design novel clusters [34].
- **Pros:** antiSMASH interpretable + high precision on known classes; DeepBGC/LMs flag *novel* clusters that rules miss and scale to metagenomes.
- **Cons:** antiSMASH is rule-bound (blind to novel architectures); all predict cluster *presence*, not whether the product is made, its structure, or whether it's an antibiotic; DL tools bounded by the small biased MIBiG reference; huge candidate pools, few validations.

### 4.2 Antimicrobial-peptide (AMP) deep learning — classifiers, generators, proteome mining
- **What:** (i) sequence classifiers (AMPlify, attention-based [35]); (ii) generative design (Das et al. CLaSS WAE + MD [31]); (iii) DL mining of microbiomes/proteomes/extinct proteomes for "encrypted" AMPs [36][37][38].
- **Antibiotic use:** Das 2021 — 20 synthesized, 2 broad-spectrum incl. MDR *K. pneumoniae* [31]; Ma 2022 — gut-microbiome mining, 181/216 active, in-vivo efficacy [36]; de la Fuente lab encrypted/de-extinct peptides [37][38].
- **Pros:** Searches real synthesizable sequence space (high validity); strikingly high experimental hit rates (>80% in [36]); recovers sequences far from training distribution; some in-vivo efficacy.
- **Cons:** Hit rates computed on the model-selected synthesized subset (survivorship bias); cationic membrane-active peptides carry mammalian-toxicity/hemolysis + PK/stability risks that classifiers under-model; candidate pools dwarf validation capacity.

---

## 5. Cross-cutting evaluation problems (apply to ALL of §1–§4)

When a method "works on paper" but fails prospectively, the cause is almost always one of these.

- **C1 — Data scarcity & class imbalance.** Antibacterial labels are small/lopsided (Stokes trained on ~2,300 molecules [1]; ~9,000 known AMPs vs ~1.7M peptides [31]). *Mitigation:* report **AUPRC + per-class recall** under imbalance [10]; balance/cluster training sets; pretrain on unlabeled corpora; regress to MIC rather than binary labels [39].
- **C2 — Train/test similarity & leakage → over-optimistic metrics (the single biggest reason lab results disappoint).** Random splits of redundant data leave near-duplicates on both sides; Wallach & Heifets show benchmark scores track train/test redundancy regardless of model [12]. *Mitigation:* **scaffold / cluster / homology-aware splits** [10]; report AVE redundancy; prefer prospective synthesize-and-test.
- **C3 — Applicability domain / poor extrapolation.** Models are reliable only near training data — exactly where mining/generative methods (which seek novelty) extrapolate worst [12][39]. *Mitigation:* define & report an applicability domain; flag out-of-domain predictions; use embedding density / homology distance as honesty checks.
- **C4 — "Predicted activity" ≠ developability.** Toxicity, PK, stability, resistance, and especially Gram-negative permeability + efflux are largely unmodeled; toxicity is harder to predict than activity [31][39]. *Mitigation:* multi-property co-optimization with explicit toxicity screens; orthogonal physics/structure filters; gate on resistance + animal data.
- **C5 — Reproducibility & benchmark fragmentation.** No shared leakage-controlled benchmark; tools use different representations, negatives, and metrics, so "outperforms prior work" is often not comparable [39]. *Mitigation:* standardized versioned datasets with fixed homology-aware splits + common metrics; mandatory split-method/redundancy reporting; open code/data.

---

## Comparison at a glance
| Approach | Input needed | Data appetite | Interpretability | Antibiotic exemplar | Dominant weakness |
|---|---|---|---|---|---|
| QSAR (fp/desc + RF/XGB) | structure | low | medium (feature importance) | Stokes baselines [1] | leakage-inflated; fixed features |
| Similarity / Tanimoto-kNN | structure | none | high | halicin novelty check [1] | can't find novel chemotypes |
| GNN / D-MPNN (chemprop) | structure | medium–high | low (unless +XAI) | halicin [1], abaucin [2], MRSA class [3] | data-hungry; leakage-sensitive |
| Transformers (ChemBERTa/MolFormer/Uni-Mol) | structure | high (pretrain) | low–medium | *limited* [16][17] | small/inconsistent gains; compute |
| Explainable DL | structure | medium–high | high | MRSA structural class [3][4] | rationales correlative/unstable |
| Docking / SBVS | target 3D | none (pretrained scoring) | high (poses) | LpxA/GyrB [22][23] | scoring noise; no whole-cell activity |
| MD / FEP+ | target 3D + pose | n/a (physics) | high | GyrB opt [23] | expensive; congeneric-only; no cell entry |
| Pharmacophore / 3D-QSAR | actives (±target) | low | high | GyrB [23] | narrow space; affinity≠whole-cell |
| Generative (VAE/GAN/RL/diffusion) | structure (±pocket) | medium–high | low | DN1, Cell 2025 [6] | validity/synthesizability; surrogate≠activity |
| Active learning / BO | model + assay loop | iterative | medium | general/combination [—] | calibration; few antibiotic-specific loops |
| BGC mining (antiSMASH/DeepBGC/LM) | genome | low–high | medium | antiSMASH/DeepBGC [32][33] | presence≠product≠antibiotic |
| AMP DL (classify/generate/mine) | sequence | medium | low–medium | Das [31], Ma [36] | survivorship bias; toxicity/PK under-modeled |

## Relevance to this work
The present manuscript adapts the **§1.3 ligand-based GNN paradigm** (chemprop D-MPNN + RDKit features) pioneered for antibacterial-activity prediction (Stokes [1], Liu [2], Wong [3]) to the inverse phenotype — carbon-source *utilization* rather than growth *inhibition*. The same cross-cutting caveats (§5) therefore apply directly and should be addressed explicitly: report AUPRC under imbalance (C1), use a scaffold/chemical-class-held-out split to rule out similarity leakage (C2, the dominant risk given a structure-similarity task), and bound claims to the model's applicability domain (C3). A fair benchmark would also include a strong classical baseline (§1.1) with matched features, mirroring the field norm that descriptor models often rival GNNs on small datasets [10][11].

---

## References
[1] Stokes JM, et al. A Deep Learning Approach to Antibiotic Discovery. *Cell* 180:688–702 (2020). https://doi.org/10.1016/j.cell.2020.01.021
[2] Liu G, et al. Deep learning-guided discovery of an antibiotic targeting *Acinetobacter baumannii*. *Nat. Chem. Biol.* 19:1342–1350 (2023). https://www.nature.com/articles/s41589-023-01349-8
[3] Wong F, et al. Discovery of a structural class of antibiotics with explainable deep learning. *Nature* 626:177–185 (2024). https://www.nature.com/articles/s41586-023-06887-8
[4] Wong F, et al. An explainable deep learning platform for molecular discovery. *Nat. Protoc.* (2024). https://www.nature.com/articles/s41596-024-01084-x
[5] Wong F, de la Fuente-Nunez C, Collins JJ. Leveraging AI in the fight against infectious diseases. *Science* 381:164–170 (2023). https://www.science.org/doi/10.1126/science.adh1114
[6] Krishnan A, Anahtar MN, Valeri JA, … Collins JJ. A generative deep learning approach to de novo antibiotic design. *Cell* (2025). https://pmc.ncbi.nlm.nih.gov/articles/PMC12790861/
[7] Rogers D, Hahn M. Extended-Connectivity Fingerprints. *J. Chem. Inf. Model.* 50:742–754 (2010). https://pubs.acs.org/doi/10.1021/ci100050t
[8] Yang K, et al. Analyzing Learned Molecular Representations for Property Prediction. *J. Chem. Inf. Model.* 59:3370–3388 (2019). https://pubs.acs.org/doi/10.1021/acs.jcim.9b00237
[9] Heid E, et al. Chemprop: A ML Package for Chemical Property Prediction. *J. Chem. Inf. Model.* 64:9–17 (2024). https://pubs.acs.org/doi/10.1021/acs.jcim.3c01250
[10] Wu Z, et al. MoleculeNet: A Benchmark for Molecular Machine Learning. *Chem. Sci.* 9:513–530 (2018). https://arxiv.org/abs/1703.00564
[11] Jiang D, et al. Could graph neural networks learn better molecular representation…? *J. Cheminform.* 13:12 (2021). https://jcheminf.biomedcentral.com/articles/10.1186/s13321-020-00479-8
[12] Wallach I, Heifets A. Most Ligand-Based Classification Benchmarks Reward Memorization Rather than Generalization. *J. Chem. Inf. Model.* 58:916–932 (2018). https://pubs.acs.org/doi/10.1021/acs.jcim.7b00403
[13] Xiong Z, et al. Pushing the Boundaries of Molecular Representation … Graph Attention Mechanism (AttentiveFP). *J. Med. Chem.* 63:8749–8760 (2020). https://pubs.acs.org/doi/10.1021/acs.jmedchem.9b00959
[14] Chithrananda S, Grand G, Ramsundar B. ChemBERTa: Large-Scale Self-Supervised Pretraining for Molecular Property Prediction. arXiv:2010.09885 (2020). https://arxiv.org/abs/2010.09885
[15] Ahmad W, et al. ChemBERTa-2: Towards Chemical Foundation Models. arXiv:2209.01712 (2022). https://arxiv.org/abs/2209.01712
[16] Ross J, et al. Large-scale chemical language representations capture molecular structure and properties (MolFormer). *Nat. Mach. Intell.* 4:1256–1264 (2022). https://www.nature.com/articles/s42256-022-00580-7
[17] Zhou G, et al. Uni-Mol: A Universal 3D Molecular Representation Learning Framework. *ICLR* (2023). https://openreview.net/pdf?id=6K2RM6wVqKu
[18] Ramsundar B, et al. Massively Multitask Networks for Drug Discovery. arXiv:1502.02072 (2015). https://arxiv.org/abs/1502.02072
[19] Trott O, Olson AJ. AutoDock Vina. *J. Comput. Chem.* 31:455–461 (2010). https://onlinelibrary.wiley.com/doi/10.1002/jcc.21334
[20] Genheden S, Ryde U. The MM/PBSA and MM/GBSA methods to estimate ligand-binding affinities. *Expert Opin. Drug Discov.* 10:449–461 (2015). https://pmc.ncbi.nlm.nih.gov/articles/PMC4487606/
[21] Wang L, et al. Accurate and Reliable Prediction of Relative Ligand Binding Potency … FEP+. *J. Am. Chem. Soc.* 137:2695–2703 (2015). https://pubs.acs.org/doi/10.1021/ja512751q
[22] Dangkulwanich M, et al. Structure-Based Virtual Screening of *P. aeruginosa* LpxA Inhibitors. *Biomolecules* 10:266 (2020). https://www.mdpi.com/2218-273X/10/2/266
[23] Durcik M, et al. Selective DNA Gyrase Inhibitors: Multi-Target in Silico Profiling with 3D-Pharmacophores. *Pharmaceuticals* 14:789 (2021). https://www.ncbi.nlm.nih.gov/pmc/articles/PMC8400042/
[24] Leveraging AlphaFold2 structural space for structure-based virtual screening (2025). https://www.ncbi.nlm.nih.gov/pmc/articles/PMC12275061/
[25] Gómez-Bombarelli R, et al. Automatic Chemical Design Using a Data-Driven Continuous Representation (VAE). *ACS Cent. Sci.* 4:268–276 (2018). https://pubmed.ncbi.nlm.nih.gov/29532027/
[26] De Cao N, Kipf T. MolGAN: An implicit generative model for small molecular graphs. arXiv:1805.11973 (2018). https://arxiv.org/abs/1805.11973
[27] Olivecrona M, et al. Molecular de-novo design through deep reinforcement learning (REINVENT). *J. Cheminform.* 9:48 (2017). https://jcheminf.biomedcentral.com/articles/10.1186/s13321-017-0235-x
[28] Xu M, et al. GeoDiff: A Geometric Diffusion Model for Molecular Conformation Generation. *ICLR* (2022). https://arxiv.org/abs/2203.02923
[29] Peng X, et al. Pocket2Mol: Efficient Molecular Sampling Based on 3D Protein Pockets. *ICML* (2022). https://arxiv.org/abs/2205.07249
[30] Schneuing A, et al. Structure-based drug design with equivariant diffusion models (DiffSBDD). *Nat. Comput. Sci.* (2024). https://pubmed.ncbi.nlm.nih.gov/39653846/
[31] Das P, et al. Accelerated antimicrobial discovery via deep generative models and MD simulations (CLaSS). *Nat. Biomed. Eng.* 5:613–623 (2021). https://www.nature.com/articles/s41551-021-00689-x
[32] Blin K, et al. antiSMASH 6.0: improving cluster detection and comparison. *Nucleic Acids Res.* 49:W29–W35 (2021). https://www.ncbi.nlm.nih.gov/pmc/articles/PMC8262755/
[33] Hannigan GD, et al. A deep learning genome-mining strategy for BGC prediction (DeepBGC). *Nucleic Acids Res.* 47:e110 (2019). https://www.ncbi.nlm.nih.gov/pmc/articles/PMC6765103/
[34] BGC-Prophet: BGC language-processing neural network. *Nucleic Acids Res.* 53:gkaf305 (2025). https://pmc.ncbi.nlm.nih.gov/articles/PMC11995264/
[35] Li C, et al. AMPlify: attentive deep learning model for AMP discovery vs WHO priority pathogens. *BMC Genomics* 23:77 (2022). https://pmc.ncbi.nlm.nih.gov/articles/PMC8788131/
[36] Ma Y, et al. Identification of antimicrobial peptides from the human gut microbiome using deep learning. *Nat. Biotechnol.* 40:921–931 (2022). https://www.nature.com/articles/s41587-022-01226-0
[37] Torres MDT, et al. Mining for encrypted peptide antibiotics in the human proteome. *Nat. Biomed. Eng.* 6:67–75 (2022). https://www.nature.com/articles/s41551-021-00801-1
[38] Maasch JRMA, Torres MDT, de la Fuente-Nunez C, et al. Molecular de-extinction of antimicrobial peptides via deep learning (2024). https://pmc.ncbi.nlm.nih.gov/articles/PMC11625410/
[39] Wan F, Wong F, Collins JJ, de la Fuente-Nunez C. Machine learning for antimicrobial peptide identification and design. *Nat. Rev. Bioeng.* 2:392–407 (2024). https://pmc.ncbi.nlm.nih.gov/articles/PMC11756916/
