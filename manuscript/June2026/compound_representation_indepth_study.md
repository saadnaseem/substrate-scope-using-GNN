# Representing compounds, libraries, features, and linking them to phenotype — an in-depth cheminformatics study

*Built from full-text mining of the paperclip corpus (PMC/bioRxiv/arXiv, 3.4M papers) + PubMed + web. Paperclip-grounded claims carry line-anchored `citations.gxl.ai` URLs; canonical papers carry DOIs. Compiled to inform the* P. putida *carbon-source-utilization GNN project. Inline citations are author-year; full grouped reference list at the end.*

---

## 0. Executive answer (the short version)

- **No single representation is universally best — it depends on data size, task, and split.** The field genuinely contradicted itself: pro-graph evidence (MoleculeNet 2018; Yang/chemprop 2019; Stokes 2020) vs. pro-descriptor evidence (Mayr 2018; Jiang 2021; van Tilborg 2022). The reconciling rule: **learned graph / pretrained representations win on large (≳1k–10k), multi-task, or out-of-distribution problems; tuned ECFP/physicochemical-descriptor + gradient-boosting/SVM win on small data, activity cliffs, and non-drug-like chemistry — and frequently are not beaten by foundation models in-distribution.** Yang 2019 states it plainly: *on ≤1,000 training molecules, fixed fingerprints outperform learned representations.*
- **Best default feature set:** **count-based ECFP/Morgan fingerprints + a compact block of interpretable physicochemical descriptors** (logP/logD, TPSA, MW, HBD/HBA, rotatable bonds, aromatic-ring count, Fsp3), optionally concatenated to a D-MPNN. A handful of these descriptors — **lipophilicity and TPSA above all** — carry most of the predictive signal.
- **Compare compounds with Tanimoto** (or its equivalents Dice/cosine) on fingerprints as the rational default, but **instrument for activity cliffs** (SALI) and define an **applicability domain**.
- **For a microbial growth/utilization phenotype, structure alone is not enough**: uptake is gated by organism-specific porins, transporters, and efflux. Condition the model on the **organism (genome/transporter features)** — the proteochemometric paradigm — and evaluate under **scaffold/cluster splits** to avoid leakage.

---

## 1. How best to represent a single compound

Seven representation families, each encoding a different slice of chemistry.

### 1.1 String-based (SMILES, SELFIES, InChI, DeepSMILES)
A molecule as a character sequence. **SMILES** (Weininger 1988) is the lingua franca; canonical SMILES makes it (mostly) unique. **SELFIES** (Krenn 2020) is valid-by-construction — every string decodes to a real molecule (after 1/2/3 random mutations, SMILES validity collapses to 9.9%/3.0%/1.1% while SELFIES stays 100%), making it the right choice for **generative design**. **InChIKey** is for deduplication/database joins, not as an ML feature. *Weakness:* raw SMILES is non-unique and imposes an arbitrary 1-D order on a 2-D object; sequence models need more data.

### 1.2 2D molecular descriptors
Fixed vectors of pre-computed physicochemical (logP, TPSA, MW, HBD/HBA), constitutional, topological-index (Wiener, Randić, χ), E-state, and autocorrelation values. *Strengths:* interpretable, cheap, low-dimensional, excellent with tree ensembles/SVM, strong in low-data. *Weakness:* lossy, descriptor-choice-dependent, redundant/correlated (need feature selection), can't adapt to the task.

### 1.3 Fingerprints (the workhorse for similarity & small-data QSAR)
Bit/count vectors flagging substructures. **ECFP/Morgan** (circular, radius-defined; Rogers & Hahn 2010) are the de-facto standard for drug-like molecules; **MACCS** (166 keys), **atom-pair**, **topological-torsion**, **pharmacophore** (ErG, 2/3/4-point) capture complementary information. Key practical knobs: **radius** (ECFP4=r2, ECFP6=r3), **bit length** (folding short vectors causes **bit collisions** → use 2048+), and **count vs binary** (count often wins — Adamczyk 2026). *Weaknesses:* fixed vocabulary, collisions, no 3D/stereo (use MAP4/variants), degraded on natural products/peptides (Boldini 2024).

### 1.4 Molecular graphs + GNNs
Atoms=nodes (type, degree, charge, hybridization, aromaticity, chirality, #H), bonds=edges; message passing learns a **task-specific** representation. **D-MPNN/chemprop** (Yang 2019, messages over directed bonds) is the dominant antibacterial variant; **GIN** (most expressive simple MPNN), **GAT** (attention), **AttentiveFP** (interpretable, SOTA on 6/11 MoleculeNet sets). *Critical caveat:* **atom-featurization choice matters as much as architecture** (Wojtuch 2023; Pocha 2020) — optimal feature subset is task- and model-specific. *Weaknesses:* data-hungry (lose to fingerprints ≤1k molecules), scaffold-memorization, no 3D.

### 1.5 3D / conformer-based
Geometry-dependent: 3D descriptors (WHIM, GETAWAY, RDF, autocorr), shape (ROCS/shape-Tanimoto), electrostatics; learned equivariant nets (**SchNet**, **Uni-Mol** — SE(3)-Transformer pretrained on 209M conformers, SOTA on 14/15 tasks). *Strength:* captures stereochemistry, shape, electronics essential for QM properties and binding pose. *Weakness:* the **conformer-dependence problem** (properties need Boltzmann ensembles, not one geometry; Haas 2024); most expensive; can lose to 2D when conformers are poor.

### 1.6 Learned / pretrained embeddings & foundation models
Self-supervised dense vectors: **Mol2vec**, **ChemBERTa/-2**, **MolFormer** (1.1B-molecule pretraining), **Uni-Mol**, **MolE**. *Strength:* transfer to low-label tasks; MolE found and confirmed repurposed *S. aureus* inhibitors (Olayo-Alarcon 2025). *The honest caveat:* **pretrained embeddings do not reliably beat ECFP or D-MPNN in-distribution** — swapping only the representation, ECFP4 matched/surpassed pretrained GCN and MolFormer on standard DDI splits; the pretrained model led **only** under strict scaffold-OOD splits (Gil-Sorribes 2026).

### 1.7 Quantum / semiempirical descriptors
HOMO/LUMO, partial charges, Fukui, electrophilicity (DFT or cheap GFN2-xTB). Best as **enrichment** of GNN atom features for electronics/reactivity endpoints ("quantum atom pairs" beat plain descriptors; Fliszkiewicz 2024), usually via a learned surrogate to avoid per-molecule DFT (Haas 2024). For most ADMET endpoints they add little over 2D features.

### Comparative evidence — what wins when
| Study | Finding |
|---|---|
| MoleculeNet (Wu 2018) | Graph/convolutional models beat descriptors on most of 17 datasets → seeded "graphs win" |
| Mayr 2018 (1300 ChEMBL assays, nested CV) | **Feed-forward net on ECFP6 beat graph-convolution (GC, Weave) and SMILES-LSTM** overall |
| Yang 2019 (chemprop) | Hybrid learned-graph + descriptors matched/beat baselines on 12/19 public + all 16 industrial sets — **but ≤1,000 molecules → fingerprints win**; HPO + ensembling decisive; scaffold split mandatory |
| Jiang 2021 (descriptor vs graph, 11 sets) | **Descriptor models (SVM/XGBoost/RF) beat GNNs on average** on accuracy *and* compute |
| van Tilborg 2022 (activity cliffs, 30 targets) | **Descriptor ML beats deep learning on activity cliffs** — the cases that matter for lead-opt |
| Adamczyk 2026 (132 peptide sets) | **Count fingerprints + LightGBM beat GNNs and Transformers** |
| Gil-Sorribes 2026 (DDI, representation swap) | **ECFP4 ≥ pretrained GCN/MolFormer** on standard splits; pretrained leads only OOD |

| Representation | Encodes | Data appetite | Best for | Key weakness |
|---|---|---|---|---|
| SMILES / canonical | graph as string | low–high | DB exchange, seq-Transformer input | non-unique; invalid in generation |
| SELFIES | valid-by-grammar string | medium | **de novo / generative** | less readable |
| 2D descriptors | physchem/topological | low | **interpretable QSAR, small data** | lossy; choice-dependent |
| Fingerprints (ECFP…) | substructure presence/count | low–med | **similarity search, small-data QSAR** | collisions; no 3D; fixed vocab |
| Graph + GNN | learned topology | high | **large multi-task; learned interpretability** | data-hungry; featurization-sensitive |
| 3D / equivariant | geometry/shape/electronics | high | QM properties, binding pose | conformer dependence; cost |
| Pretrained / foundation | self-supervised vector | huge pretrain / low downstream | low-label transfer, OOD | often no gain vs ECFP; opaque |
| Quantum/semiempirical | electronic structure | low–med (as features) | reactions, optoelectronics | costly; conformer-dependent |

---

## 2. Representing compound libraries (collections)

### 2.1 Diversity, coverage, and library design
A library is a *distribution over chemical space*. Design intent: **diverse** (broad coverage for hit-finding), **focused** (around a scaffold/pharmacophore), or **combinatorial** (dense but locally redundant). Coverage is measured by fingerprint-similarity distributions, scaffold counts, low-D embeddings, and **multi-criteria/consensus diversity plots** (diversity in ECFP space ≠ diversity in property space; González-Medina 2016). Representative-subset selection: **MaxMin**, **sphere exclusion**, cluster-centroid picking (Meng 2025 Selector). Caution: **more molecules ≠ more diversity** (López-Pérez 2025).

### 2.2 Clustering & scaffold analysis
**Butina (Taylor–Butina)** leader-clustering on a Tanimoto distance matrix is the default; also k-means/hierarchical. **Bemis–Murcko frameworks** (ring+linker cores) → **scaffold trees** (Scaffold Hunter), with open SCINS naming (Petrov & Bender 2024). Real libraries are dominated by a few frameworks with a long singleton tail (Langdon 2011) → diversify deliberately. **Cluster-based train/test splitting** is where this meets modeling: random splits leak near-duplicates; scaffold/Butina/UMAP-cluster splits (Guo 2025) and leakage-minimizing optimizers (DataSAIL; Joeres 2025) give realistic estimates.

### 2.3 Data curation & standardization — the under-appreciated foundation
"**Trust, but Verify**" (Fourches, Muratov & Tropsha 2010): uncorrected structural errors propagate straight into similarity, clustering, and QSAR. Standard pipeline: salt/solvent strip → normalize functional groups → neutralize/charge-parent → **tautomer canonicalize** → stereo handling → validate → **deduplicate** with activity-conflict resolution. Operationalized by the **RDKit/ChEMBL Structure Pipeline** (Bento 2020) and **QSAR-ready** workflow (Mansouri 2024). Reality check: PubChem modifies ~44% of submitted structures during standardization, ~60% differ on tautomer choice (Hähnke 2018) — *"the same molecule" is not unique until you fix a convention.* Two standardized datasets are comparable **only if the same pipeline was used** → report it as a "dataset contract" (Nael 2026).

---

## 3. Which properties/features are most informative

### 3.1 Drug-likeness rule sets and what each property means
- **Lipinski Ro5** (2001): MW≤500, cLogP≤5, HBD≤5, HBA≤10 — a model of passive permeability + solubility (antibacterials are a noted exception class).
- **Veber** (2002): rotatable bonds ≤10, TPSA ≤140 Å² → added **flexibility** and **TPSA** as independent signals beyond MW.
- **QED** (Bickerton 2012): desirability over 8 properties → graceful 0–1 score, not hard cutoffs.
- **Fsp3 / "escape from flatland"** (Lovering 2009): more sp³ character (3-D-ness) → better solubility, lower attrition.
- **Rule of 3** (fragments), **Ghose** filter — screening envelopes.

What each carries: **cLogP/logD** (lipophilicity — strongest passive-permeability driver), **TPSA** (polar desolvation cost), **MW** (size/diffusion), **HBD/HBA** (H-bonding, donors most penalizing), **rotatable bonds** (flexibility/entropy), **aromatic rings vs Fsp3** (complexity/shape), **pKa/ionization** (neutral fraction for permeation, charge for membrane interaction).

### 3.2 Which descriptors carry the signal
A handful dominate QSAR/ADME variance, with **lipophilicity (logP/logD) and TPSA foremost**, then MW, molar refractivity, H-bonding, flexibility (König & Vellido 2024 via SHAP/permutation). PCA of bacterial-permeability space resolves two orthogonal axes: **size/polarity** (MW, HBD/HBA, TPSA, rotatable bonds) and **lipophilicity/shape** (logP, logD, Fsp3) (Leus 2022).

### 3.3 Physicochemical determinants of bacterial uptake (the crux for microbial phenotype)
**Structure → whole-cell activity is gated by the cell envelope, not just target/enzyme affinity.**
- **Antibacterial property space is distinct** (O'Shea & Moser 2008): Gram-negative-active agents are *small and very hydrophilic* (mean cLogD ≈ −2.8 vs +1.6 for typical drugs). Partly confounded by which scaffolds reached market (Ebejer 2016; Mugumbate & Overington 2015).
- **eNTRy rules** (Richter & Hergenrother, Nature 2017): Gram-negative accumulation favors an **ionizable amine**, **low globularity** (flat), **rigidity** (few rotatable bonds), and high amphiphilic moment — *no correlation with logP or MW within accumulators*. **But these are largely E. coli/Enterobacteriaceae-specific**, because they depend on abundant general porins.
- ***Pseudomonas* (directly relevant to P. putida) lacks abundant general porins** — it uses **substrate-specific porins** that restrict uptake to amino acids, simple sugars, and short peptides, so the eNTRy rules do not transfer; most small molecules permeate slowly through the OM bilayer (Leus 2022).
- **Efflux is the second gate**, and optimizing OM influx often worsens efflux; whole-cell accumulation ≠ MIC (Mehla 2021). A 13,056-compound LC/MS screen found **no single property explains retention** — a gradient-boosted model over 36 descriptors was needed (Le Goff 2025). → strong applicability-domain caveat for structure-only models.

### 3.4 Substrate-recognition determinants
Whether a molecule is a **transporter substrate / catabolic input** depends on recognition by specific proteins. **SPOT** (Kroll 2024) predicts transporter–substrate pairs from molecular structure **+ transporter sequence** (>92% accuracy), with accuracy degrading outside the structural/sequence applicability domain. Substrate classes organize into sugars, amino acids/oligopeptides, cations, anions, etc., discriminated by size/polarity/charge/functional groups. TonB-dependent active import can bypass passive size/polarity limits. **Implication:** catabolizability hinges on the organism's transporter/enzyme repertoire — argues for **structural descriptors + genome-derived features**.

### 3.5 Identifying which features drive a prediction
**SHAP** (model-agnostic additive attribution; TreeSHAP exact for trees) for global ranking + per-compound explanation — but cross-implementation Shapley estimates can disagree, so check consistency. **Permutation importance** (global). **Atom/fragment attribution & attention** for graph models. **Matched molecular pairs (MMP)** to isolate single-transformation effects (already used to find Gram-negative-activity-boosting motifs: primary amines, thiophenes, aryl chlorides).

---

## 4. How to compare compounds, and learn structure↔phenotype relationships

### 4.1 Similarity & distance metrics
**Tanimoto/Jaccard** `c/(a+b−c)` is the rational default; **Dice**, **cosine**, **Soergel** give identical rankings (monotonic transforms). Bajusz 2015 showed Tanimoto/Dice/cosine/Soergel reproduce the consensus ranking and are size-robust, while Euclidean/Manhattan deviate (use only as data-fusion add-ons). Caveats: Tanimoto biases toward small compounds and plateaus near ~1/3; **fingerprint choice and count-vs-binary move the number as much as the coefficient does**. Beyond 2D: **MCS / graph-edit distance** (interpretable, expensive); **3D shape-Tanimoto/ROCS, electrostatic, pharmacophore** (bioisostere/scaffold-hop sensitive, conformer-dependent); **embedding distance** in a learned space.

### 4.2 The similarity principle and its limits — activity cliffs
The **similar-property principle** licenses neighbor-based QSAR; **activity cliffs** (structurally near-identical, large potency difference) are its canonical failure (Stumpfe 2019). Quantify with **SALI = |Δactivity|/(1−similarity)** (Guha & Van Drie 2008). Cliffs are **representation- and threshold-dependent**, and not all are statistically significant once assay error is considered (Guha & Medina-Franco 2014). Standard ML systematically underperforms in cliff-rich regions (van Tilborg 2022) → flag cliff neighborhoods as low-confidence.

### 4.3 SAR tools
**MMP/MMPA** (Hussain & Rea 2010 algorithm; Tyrchan & Evertsson 2016 review) — attribute property change to one transformation; effects are near-symmetric (a methyl is ~as likely to lose as gain potency; ≥100× boosts <1%) and assume additivity (test it — strong non-additivity usually signals a binding-mode change; Kramer 2015). **Free-Wilson/R-group**, **Bemis–Murcko scaffolds**, **SAR matrices** (Gupta-Ostermann & Bajorath 2014).

### 4.4 Representation / metric learning to link structure to phenotype
- **Supervised end-to-end** (D-MPNN) learns task-specific encodings; **hybrid learned+descriptor** generalizes best (Yang 2019).
- **Contrastive / metric learning** can make latent distance *activity-aware*: **ACANet** (Shen 2024) adds a triplet loss to organize the space around potency, gaining 6–22% in cliff-rich regimes — i.e., links structure to *phenotype* rather than mere 2D likeness.
- **Multitask / transfer** (task-similarity-guided; Li 2022 MoTSE) helps low-data tasks.
- **Proteochemometrics (PCM)** — concatenate compound descriptors with **target/organism descriptors** so one model spans many targets/organisms (van Westen 2013; SLC5 transporter PCM, Juhás & Ecker 2026). **The route to cross-organism phenotype prediction.** But rigorous evaluation matters: in kinase PCM, **data splitting + class imbalance dominate measured performance**, and learned protein embeddings contributed minimally under permutation testing with random splits badly overstating generalization (Avdiunina & Isayev 2025).

### 4.5 Chemical-space comparison & visualization
PCA (linear), **t-SNE / UMAP** (nonlinear; McInnes 2018), **GTM**, chemical-space networks. No method is universally best, and **a clean-looking 2D map is not guaranteed to be neighborhood-faithful** (similar ≠ co-located) (Orlov 2024) — don't over-read embeddings.

### 4.6 Benchmarks & the leakage problem
**MoleculeNet** (Wu 2018), **Therapeutics Data Commons / TDC-2** (Huang 2021; Velez-Arce 2024), **Polaris**. The dominant methodological lesson: **split design and leakage matter more than the model.** **Wallach & Heifets 2018** — most ligand-based benchmarks **reward memorization** (their AVE bias correlates with reported performance regardless of model/fingerprint). Cluster/scaffold splits and leakage cleaning (Graber 2025) collapse inflated scores. Always pair with an explicit **applicability domain** (Sahigara 2013; Hosni 2026).

---

## 5. Linking chemistry to PHENOTYPE

### 5.1 Representing the phenotype as a comparable vector
- **Cell Painting** (Bray 2016): 6 dyes / 5 channels / 8 components → ~1,500 morphological features per treatment — a "morphological fingerprint." Scaled by **JUMP-Cell Painting** (Chandrasekaran 2024): ~3M images of *matched chemical and genetic* perturbations.
- **L1000 / Connectivity Map** (Lamb 2006; Subramanian 2017): a perturbation as a gene-expression signature; >1M profiles. Caveat: responses can be strongly cell-type-specific (Niepel 2017).
- **Why this matters:** both convert a biological effect into a fixed-length vector, so compounds can be compared in **phenotype space** — structurally dissimilar compounds can share a phenotype (biological scaffold-hopping). Cell-Painting bioactivity prediction boosts HTS hit-rate **and** structural diversity of hits (Fredin Haslum 2024).

### 5.2 QSAR / phenotype read-across with biological descriptors
Define "similar" by **biology as well as structure**. **HTS / bioactivity fingerprints** — a compound's activity vector across assays — reframed similarity (Petrone 2012, "Rethinking molecular similarity"). **Fusing structural + bioactivity fingerprints improves prediction and scaffold-hopping** (Laufkötter 2019). Limitation: biological descriptors exist only for assayed compounds (cold-start for novel chemistry) → fuse with structure.

### 5.3 Microbial / growth phenotypes specifically (your project)
- **Biolog Phenotype MicroArrays** (Bochner 2009): ~2,000 phenotypes (carbon/N/S sources, stressors) via tetrazolium respiration → a standardized substrate×organism matrix. A coarse respiration proxy, *not always growth*.
- **RB-TnSeq** (Wetmore 2015): genome-wide mutant fitness per condition (including individual carbon sources); ML recovers functional gene modules in *P. putida* KT2440 (Borchert 2024).
- **Structure → growth needs organism context.** Genome-based trait prediction (gene content + phylogeny) predicts carbon-utilization and generalizes across taxa (Li/Kuehn 2023); PCM carries organism context into the model (Juhás & Ecker 2026; Karlsen 2023 review). **The same molecule is a substrate for one organism and inert for another** — so condition on the genome/transporter complement.

---

## 6. What this means for the P. putida structure→utilization model (recommendations)

1. **Features:** use **count-based ECFP/Morgan + a compact physicochemical block** (logP/logD, TPSA, MW, HBD/HBA, rotatable bonds, aromatic rings, Fsp3, ionizable-N/charge, globularity/rigidity) as the strong baseline; concatenate to the D-MPNN (the current design) — and **give the baseline the same features** for a fair comparison (the field norm; Jiang 2021).
2. **Compare compounds** with Tanimoto on ECFP; report the **chemical-class/scaffold distribution** of the 265-compound library (Bemis–Murcko) and its diversity.
3. **Split by scaffold/Butina/UMAP cluster, not randomly** — leakage on a similarity-driven task is the dominant risk (Wallach & Heifets 2018; Yang 2019); report an **applicability domain**.
4. **Curate explicitly** (salt strip, tautomer canonicalization, dedup with label-conflict resolution; Bento 2020) and report the pipeline.
5. **Condition on the organism.** Pure structure has a hard ceiling because *P. putida* uptake is gated by substrate-specific porins/transporters and catabolic enzymes (Leus 2022; Kroll 2024). Add **genome/transporter-derived features** (PCM-style) or frame the model honestly as a within-applicability-domain QSAR triage — this is the single highest-leverage scientific upgrade and directly answers the earlier review's "organism-blind" critique.
6. **Interpret** with SHAP + MMP to surface which substructures/properties drive predicted utilization.

---

## References (grouped; paperclip URLs are line-anchored, others are DOIs)

**Representations & comparative benchmarks.**
Weininger, SMILES, *JCICS* 28:31 (1988) https://pubs.acs.org/doi/10.1021/ci00057a005 ·
Heller et al., InChI, *J Cheminform* 7:23 (2015) https://jcheminf.biomedcentral.com/articles/10.1186/s13321-015-0068-4 ·
Krenn et al., SELFIES, *Mach Learn Sci Technol* 1:045024 (2020) https://citations.gxl.ai/papers/arx_1905.13741#L10 ·
O'Boyle & Dalke, DeepSMILES, ChemRxiv (2018) https://chemrxiv.org/engage/chemrxiv/article-details/60c73ed6567dfe7e5fec388d ·
Rogers & Hahn, ECFP, *JCIM* 50:742 (2010) https://pubs.acs.org/doi/10.1021/ci100050t ·
Wojtuch et al., atom featurization, *J Cheminform* 15:81 (2023) https://citations.gxl.ai/papers/PMC10507875#L6 ·
Pocha et al., atom representations, arXiv:2012.04444 (2020) https://citations.gxl.ai/papers/arx_2012.04444#L1 ·
Yang et al., chemprop D-MPNN, *JCIM* 59:3370 (2019) https://citations.gxl.ai/papers/PMC6727618#L16 ·
Xu et al., GIN, *ICLR* (2019) https://openreview.net/forum?id=ryGs6iA5Km ·
Veličković et al., GAT, *ICLR* (2018) https://arxiv.org/abs/1710.10903 ·
Xiong et al., AttentiveFP, *J Med Chem* 63:8749 (2020) https://pubs.acs.org/doi/10.1021/acs.jmedchem.9b00959 ·
Schütt et al., SchNet, *NeurIPS* (2017) https://arxiv.org/abs/1706.08566 ·
Zhou et al., Uni-Mol, *ICLR* (2023) https://openreview.net/forum?id=6K2RM6wVqKu ·
Jaeger et al., Mol2vec, *JCIM* 58:27 (2018) https://pubs.acs.org/doi/10.1021/acs.jcim.7b00616 ·
Chithrananda et al., ChemBERTa, arXiv:2010.09885 (2020) https://arxiv.org/abs/2010.09885 ·
Ahmad et al., ChemBERTa-2, arXiv:2209.01712 (2022) https://arxiv.org/abs/2209.01712 ·
Ross et al., MolFormer, *Nat Mach Intell* 4:1256 (2022) https://www.nature.com/articles/s42256-022-00580-7 ·
Olayo-Alarcon et al., MolE, *Nat Commun* (2025) https://citations.gxl.ai/papers/PMC11986102#L11 ·
Gil-Sorribes & Molina, DDI representation, *J Cheminform* (2026) https://citations.gxl.ai/papers/PMC13014892#L6 ·
Adamczyk et al., fingerprints for peptides, *Bioinformatics* (2026) https://citations.gxl.ai/papers/PMC13143419#L6 ·
Boldini et al., fingerprints for natural products, *J Cheminform* 16:35 (2024) https://citations.gxl.ai/papers/PMC10964529#L10 ·
Fliszkiewicz & Sajdak, quantum atom pairs, *JCIM* (2024) https://citations.gxl.ai/papers/PMC10851243#L7 ·
Haas et al., conformer DFT descriptors via GNN, *Chem Sci* (2024) https://citations.gxl.ai/papers/PMC11626426#L8 ·
Wu et al., MoleculeNet, *Chem Sci* 9:513 (2018) https://citations.gxl.ai/papers/PMC5868307#L1 ·
Mayr et al., large-scale ChEMBL comparison, *Chem Sci* 9:5441 (2018) https://citations.gxl.ai/papers/PMC6011237#L30 ·
Jiang et al., descriptor vs graph, *J Cheminform* 13:12 (2021) https://citations.gxl.ai/papers/PMC7888189#L17 ·
van Tilborg et al., activity cliffs, *JCIM* 62:5938 (2022) https://citations.gxl.ai/papers/PMC9749029#L7 ·
Stokes et al., halicin, *Cell* 180:688 (2020) https://doi.org/10.1016/j.cell.2020.01.021

**Properties, drug-likeness & bacterial uptake.**
Lipinski et al., Ro5, *Adv Drug Deliv Rev* 46:3 (2001) https://doi.org/10.1016/S0169-409X(00)00129-0 ·
Veber et al., *J Med Chem* 45:2615 (2002) https://doi.org/10.1021/jm020017n ·
Congreve et al., Rule of 3, *Drug Discov Today* 8:876 (2003) https://doi.org/10.1016/S1359-6446(03)02831-9 ·
Bickerton et al., QED, *Nat Chem* 4:90 (2012) https://doi.org/10.1038/nchem.1243 ·
Ghose et al., *J Comb Chem* 1:55 (1999) https://doi.org/10.1021/cc9800071 ·
Lovering et al., Fsp3, *J Med Chem* 52:6752 (2009) https://doi.org/10.1021/jm901241e ·
O'Shea & Moser, antibacterial property space, *J Med Chem* 51:2871 (2008) https://doi.org/10.1021/jm700967e ·
Mugumbate & Overington, target-class properties, *Bioorg Med Chem* 23:5218 (2015) https://citations.gxl.ai/papers/PMC4537081#L24 ·
Ebejer et al., antibacterial properties, *J Cheminform* 8:30 (2016) https://citations.gxl.ai/papers/PMC4891840#L33 ·
Richter et al., eNTRy rules, *Nature* 545:299 (2017) https://doi.org/10.1038/nature22308 ·
Richter & Hergenrother, Gram-neg review, *Ann NY Acad Sci* 1435:18 (2019) https://doi.org/10.1111/nyas.13598 ·
Leus et al., *P. aeruginosa* permeability space, *Sci Rep* 12:8220 (2022) https://citations.gxl.ai/papers/PMC9114115#L34 ·
Mehla et al., efflux rules *P. aeruginosa*, *mBio* 12:e02785-20 (2021) https://citations.gxl.ai/papers/PMC7845643#L18 ·
Le Goff et al., LC/MS retention screen, *Sci Rep* (2025) https://citations.gxl.ai/papers/PMC12260110#L8 ·
Kroll et al., SPOT transporter substrates, *PLoS Biol* (2024) https://citations.gxl.ai/papers/PMC11426516#L21 ·
König & Vellido, explainable ADME, *J Cheminform* (2024) https://citations.gxl.ai/papers/PMC11293102#L20 ·
Rodríguez-Pérez & Bajorath, SHAP for compounds, *J Comput Aided Mol Des* 34:1013 (2020) https://citations.gxl.ai/papers/PMC7449951#L15

**Similarity, SAR, learning, benchmarks.**
Bajusz et al., Tanimoto appropriateness, *J Cheminform* 7:20 (2015) https://citations.gxl.ai/papers/PMC4456712#L60 ·
Rácz et al., interaction-fp metrics, *J Cheminform* (2018) https://citations.gxl.ai/papers/PMC6755604 ·
Cleves et al., eSim 3D similarity, *JCAMD* (2019) https://citations.gxl.ai/papers/PMC6856045 ·
Stumpfe et al., activity cliffs, *ACS Omega* (2019) https://citations.gxl.ai/papers/PMC6740043#L5 ·
Guha & Van Drie, SALI, *JCIM* (2008) https://doi.org/10.1021/ci8001414 ·
Guha & Medina-Franco, landscape validity, *J Cheminform* 6:11 (2014) https://citations.gxl.ai/papers/PMC4021161 ·
Hussain & Rea, MMP algorithm, *JCIM* (2010) https://doi.org/10.1021/ci900450m ·
Tyrchan & Evertsson, MMPA review, *Comput Struct Biotechnol J* 15:86 (2016) https://citations.gxl.ai/papers/PMC5198793#L9 ·
Bemis & Murcko, molecular frameworks, *J Med Chem* 39:2887 (1996) https://doi.org/10.1021/jm9602928 ·
Gupta-Ostermann & Bajorath, SAR Matrix, *F1000Res* (2014) https://citations.gxl.ai/papers/PMC4215758 ·
Kramer et al., non-additivity, *JCIM* (2015) https://citations.gxl.ai/papers/PMC4372821 ·
Shen et al., ACANet AC-aware contrastive, (2024) https://citations.gxl.ai/papers/PMC11643338#L18 ·
Li et al., MoTSE transfer, *iScience* (2022) https://citations.gxl.ai/papers/PMC9579493 ·
van Westen et al., PCM protein descriptors, *J Cheminform* (2013) https://citations.gxl.ai/papers/PMC4015169 ·
Avdiunina & Isayev, rigorous PCM evaluation, *JCIM* (2025) https://citations.gxl.ai/papers/PMC12529762#L12 ·
Juhás & Ecker, SLC5 PCM, *JCIM* (2026) https://citations.gxl.ai/papers/PMC12809628 ·
Orlov et al., dim-reduction benchmark, (2024) https://citations.gxl.ai/papers/PMC11733715#L10 ·
McInnes et al., UMAP, arXiv:1802.03426 (2018) https://arxiv.org/abs/1802.03426 ·
Wu/MoleculeNet (above); Huang et al., TDC, *NeurIPS D&B* (2021) https://doi.org/10.7910/DVN/21LKWG ; Velez-Arce et al., TDC-2 (2024) https://citations.gxl.ai/papers/PMC11212894 ·
Wallach & Heifets, memorization/AVE, *JCIM* 58:916 (2018) https://pubs.acs.org/doi/10.1021/acs.jcim.7b00403 ·
Graber et al., PDBbind CleanSplit leakage, (2025) https://citations.gxl.ai/papers/PMC12552120 ·
Sahigara et al., k-NN applicability domain, *J Cheminform* (2013) https://citations.gxl.ai/papers/PMC3679843 ·
Hosni et al., AD vs uncertainty, *JCIM* (2026) https://citations.gxl.ai/papers/PMC12854501

**Libraries, curation, diversity, splits.**
González-Medina et al., consensus diversity plots, *J Cheminform* (2016) https://citations.gxl.ai/papers/PMC5105260 ·
Naveja & Medina-Franco, ChemMaps, (2017) https://citations.gxl.ai/papers/PMC5538041 ·
Meng et al., Selector subset selection, (2025) https://citations.gxl.ai/papers/PMC12667815 ·
López-Pérez et al., growth vs diversity, (2025) https://citations.gxl.ai/papers/PMC11870478 ·
Petrov & Bender, SCINS scaffolds, *JCIM* (2024) https://citations.gxl.ai/papers/PMC11523071 ·
Langdon et al., scaffold diversity, *JCIM* (2011) https://citations.gxl.ai/papers/PMC3180201 ·
Guo et al., UMAP-cluster split, (2025) https://citations.gxl.ai/papers/PMC12153141 ·
Fooladi et al., OOD evaluation, (2025) https://citations.gxl.ai/papers/PMC12529777 ·
Joeres et al., DataSAIL leakage-aware splitting, *Nat Commun* (2025) https://citations.gxl.ai/papers/PMC11978981 ·
Fourches, Muratov & Tropsha, "Trust but Verify", *JCIM* 50:1189 (2010) https://doi.org/10.1021/ci100176x ·
Bento et al., ChEMBL structure pipeline, *J Cheminform* (2020) https://citations.gxl.ai/papers/PMC7458899 ·
Mansouri et al., QSAR-ready workflow, *J Cheminform* (2024) https://citations.gxl.ai/papers/PMC10880251 ·
Hähnke et al., PubChem standardization, *J Cheminform* (2018) https://citations.gxl.ai/papers/PMC6086778 ·
Nael et al., dataset contract, *JCIM* (2026) https://citations.gxl.ai/papers/PMC13014448

**Phenotype profiling & microbial.**
Bray et al., Cell Painting protocol, *Nat Protoc* 11:1757 (2016) https://doi.org/10.1038/nprot.2016.105 ·
Bray et al., 30k-treatment dataset, *GigaScience* (2017) https://citations.gxl.ai/papers/PMC5721342 ·
Chandrasekaran et al., JUMP-Cell Painting, *Nat Methods* (2024) https://citations.gxl.ai/papers/PMC11166567 ·
Fredin Haslum et al., Cell-Painting bioactivity, (2024) https://citations.gxl.ai/papers/PMC11043326 ·
Lamb et al., Connectivity Map, *Science* 313:1929 (2006) https://doi.org/10.1126/science.1132939 ·
Subramanian et al., L1000/CMap, *Cell* 171:1437 (2017) https://doi.org/10.1016/j.cell.2017.10.049 ·
Niepel et al., cell-type-specific responses, *Nat Commun* (2017) https://citations.gxl.ai/papers/PMC5662764 ·
Petrone et al., HTS fingerprint, *ACS Chem Biol* 7:1399 (2012) https://doi.org/10.1021/cb3001028 ·
Laufkötter et al., structural+bioactivity fp, *J Cheminform* (2019) https://citations.gxl.ai/papers/PMC6686534 ·
Bochner, Phenotype MicroArrays, *FEMS Microbiol Rev* (2009) https://citations.gxl.ai/papers/PMC2704929 ·
Wetmore et al., RB-TnSeq, *mBio* (2015) https://citations.gxl.ai/papers/PMC4436071 ·
Borchert et al., *P. putida* fModules, (2024) https://citations.gxl.ai/papers/PMC10949508 ·
Li/Kuehn et al., genome trait prediction, *PLoS Comput Biol* (2023) https://citations.gxl.ai/papers/PMC10729968 ·
Karlsen et al., genotype→phenotype review, *FEMS Microbiol Rev* (2023) https://citations.gxl.ai/papers/PMC10337747
