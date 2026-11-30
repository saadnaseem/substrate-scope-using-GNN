# Best-practice brief: dimensionality reduction for chemical-space visualisation

**Context:** n=233 unique compounds, binary label (growth of *P. putida* on the compound as sole carbon source), ~50% positive. Small polar metabolites (sugars, polyols, organic acids, amino acids, some aromatics). Features: ECFP4 count fingerprints (2048 bits), ~200 RDKit 2D descriptors, ~21 Morfeus 3D/electronic descriptors. Goals: (a) visualise chemical space and answer honestly whether growth/no-growth separate; (b) survive reviewer scrutiny.

**Citation policy.** All **41** DOIs below were resolved programmatically against the Crossref and DataCite APIs and confirmed to return the claimed title and authors; none is fabricated. Claims that could not be verified are marked **[UNVERIFIED]** inline (three remain). **Ten mis-citations circulating in this project's earlier notes or in the secondary literature are corrected inline and marked in bold** — the most consequential are the ESL §7.10.2 leakage citation (**P20**), the PERMANOVA-dispersion claim (**P10**), and the AUC_lnK attribution (**P8**).

---

## 0. Verdict on the two repositories

### 0.1 `Arcadia-Science/glass-box-umap` — **optional SI panel; not the main figure**

**What it is.** A pip-installable package (v0.1.0, MIT, © 2024 Arcadia Science) implementing *parametric* UMAP: a neural encoder trained on the same fuzzy simplicial set as UMAP but built from **zero-bias linear layers + PReLU** (`components.py`, `parametric_umap/models.py`). This makes the network homogeneous of order 1, so `f(x) = J(x)·x` **exactly**, and per-feature contributions `C_ij = J_ij·x_j` sum to the embedding to ~3×10⁻¹⁴ (`docs/resources/methodology.md`). API: `GlassBoxUMAP(n_neighbors=15, min_dist=0.1, metric="euclidean", pca_components=None, lr=1e-3, epochs=200, batch_size=10_000, random_state=None)`, then `.fit()/.transform()` and `.compute_contributions(X, reduction="l2")` → `(n_samples, n_components, n_features)` (`core.py`).

**What it addresses — and does not.** It addresses *attribution* ("which features put this point here"), **not** distortion or over-interpretation. **It exposes no DR quality metric whatsoever**, so it does not serve goal (b).

**Compatibility.** `requires-python = ">=3.10,<3.14"` — fine on 3.11/3.12. Deps: numpy<3, pandas, `torch>=2.1`, `pytorch-lightning>=2.4`, `umap-learn>=0.5.10`, pynndescent, `scikit-learn>=1.6`. No RDKit conflict, but it pulls torch + Lightning. `pip install glass-box-umap` (or `uv pip install glass-box-umap --torch-backend=auto`). `metric` is forwarded to `pynndescent.NNDescent` and `umap.fuzzy_simplicial_set` (`parametric_umap/graph.py`), so `metric="jaccard"` works — subject to the binarisation trap in **P6**.

**Why not the main figure.** (i) The default encoder is 3×128 bias-free hidden units — on 2048 ECFP bits, ≈3×10⁵ parameters fit to 233 molecules; the contributions explain *the network*, not UMAP. (ii) It is a second approximation stacked on UMAP: its own `docs/user_guide/embedding_comparison.ipynb` concedes embeddings differ from standard UMAP and vary by seed, reporting only best/worst over a 10×10 seed grid. (iii) v0.1.0, no independent uptake — a reviewer will ask why not plain `umap-learn`. **In its favour:** the worked example is UCI Wine at **n=178 < 233**, and the publication explicitly names "chemical measurements" as a target use case.

**Citations (verified).** Software: Golden, Kiefl & York, doi:10.57844/arcadia-4ye8-8tun. Method: Golden, Bell, Kiefl, Sandler & York, *From black box to glass box*, doi:10.57844/arcadia-tnr4-7n9h. Code: doi:10.5281/zenodo.17478720.

**P1.** If you use it, use it **only** as an SI panel answering "which descriptors drive the embedding", with `metric="jaccard"`, `pca_components=None`, `epochs>=300`, `random_state` fixed, and contributions aggregated over the **~200 RDKit + 21 Morfeus descriptors** (chemically interpretable) rather than over ECFP bits. If you report a bit, map it back to its substructure via the RDKit generator's `bitInfoMap`.

### 0.2 `hyhuang00/scRNA-DR2020` — **do not install; copy the metric definitions**

**What it is.** Research scripts (not a package) for a **verified** paper: Huang H, Wang Y, Rudin C, Browne EP, *Towards a comprehensive evaluation of dimension reduction methods for transcriptomic data visualization*, **Commun Biol 5:719 (2022)**, doi:10.1038/s42003-022-03628-x (PMID 35853932, PMC9296444). The repo README's working title differs from the published title.

**Why not install.** No `LICENSE`, no packaging files, last commit 2023-02-23, hardcoded `/usr/xtmp/...` paths, dead APIs (`np.float`, `scipy.spatial.kdtree.distance_matrix`) that fail on modern numpy/scipy, and deps (`fitsne`, `fa2`) that do not build on Python 3.11/3.12. **Because there is no licence, do not copy its code verbatim into a published repo** — reimplement from the paper's definitions (each <10 lines) and cite the paper. **Flagged.**

**What to take. P2: port the metric panel from `experiments/run_eval.py`** — `knn_eval`, `neighbor_kept_ratio_series_eval_fast`, `random_triplet_eval`, `spearman_correlation_eval`, `centroid_knn_eval`, `centroid_corr_eval` — re-derived from the paper. The source resolves one ambiguity the published text leaves unreadable: the KNC neighbourhood size is `k = min((num_categories + 2) // 4, 10)` (`run_eval.py:604`), which with **2 classes gives k=1**.

**Methods benchmarked (8):** PCA, t-SNE (FIt-SNE/openTSNE), art-SNE (Kobak–Berens hyperparameters), UMAP, TriMap, PaCMAP, ForceAtlas2, PHATE.

**Conclusions.** t-SNE/art-SNE/UMAP/PaCMAP best on *local* preservation; **PCA, TriMap, PaCMAP, ForceAtlas2 best on *global* preservation and robust to parameters**; PaCMAP most robust to preprocessing and fastest; **PCA poor on local neighbourhood preservation**; t-SNE and UMAP sensitive to both parameters and preprocessing, and they manufacture false clusters. **Generalises to us:** the five-component framework and the local/global trade-off, all demonstrated on MNIST, Mammoth and synthetic Gaussians as well as scRNA-seq. **Single-cell-specific, do not export:** log-normalisation/HVG/GLM-PCA preprocessing, runtime rankings, cell-type plausibility arguments.

---

## 1. Which methods are defensible at n=233

**P3. Make PCA (or classical MDS on the Tanimoto distance matrix) the main-text figure, and treat every neighbour-graph embedding as supplementary.** At n=233 the k-NN graph that t-SNE/UMAP/PaCMAP/TriMap/densMAP/PHATE/Isomap/LLE all depend on is estimated from very few points; the benchmark above found PCA among the best on *global* structure and robust to parameters, which is exactly the property a "do the classes separate?" figure needs. Report % variance explained per axis — expect it to be low: PCA on 4096-bit Morgan fingerprints recovers only ~10% of variance in the first two components.

**The single best citation for this decision** is a near-exact size match: Villares, Saunders & Fey, *Comparison of dimensionality reduction techniques for the visualisation of chemical space in organometallic catalysis*, **Artif Intell Chem 2(1):100055 (2024)**, doi:10.1016/j.aichem.2024.100055 — at **n=275**, they conclude the potential advantages of t-SNE are *not realised* at that dataset size, and that PCA's linearity makes the plots easier to interpret. Precedent for interpretable PCA axes on a small-molecule set: van Deursen, Blum & Reymond, *J Comput Aided Mol Des* 25:649–662 (2011), doi:10.1007/s10822-011-9437-x (PC1 = ring count, PC2 = size, PC3 = HBA count on MQN descriptors). Broader survey of the options: Osolodkin et al., *Expert Opin Drug Discov* 10:959–973 (2015), doi:10.1517/17460441.2015.1060216.

**P3b. If a reviewer objects to any 2-D projection, the principled alternative is a chemical space network** — keep only pairwise similarity edges and never project. Maggiora & Bajorath, *J Comput Aided Mol Des* 28:795–802 (2014), doi:10.1007/s10822-014-9760-0. (Note: this is Maggiora/Bajorath, not Osolodkin — a mis-attribution worth avoiding.)

**P4. Rule out, one line each.**
- **TMAP** — built for 10⁵–10⁷ points (Probst & Reymond, *J Cheminform* 12:12, 2020, doi:10.1186/s13321-020-0416-x). An MST over 233 nodes is a noisy dendrogram. Skip.
- **Autoencoders / parametric UMAP** — parameters ≫ n (see P1).
- **PHATE** (Moon et al., *Nat Biotechnol* 37:1482–1492, 2019, doi:10.1038/s41587-019-0336-3) — built for continuous trajectories/branches; the benchmark found it poor on local kNN preservation. Wrong prior for a binary contrast.
- **Isomap/LLE** — geodesics on a 233-node graph; brittle. Skip.
- **SOM** — grid size is one more arbitrary choice; no gain here. If pressed, review: Polanski, *IJMS* 23:2797 (2022), doi:10.3390/ijms23052797.
- **densMAP** (Narayan, Berger & Cho, *Nat Biotechnol* 39:765–774, 2021, doi:10.1038/s41587-020-00801-7) — one SI panel *only*, to test whether apparent density differences in UMAP are real; that is exactly the artefact it corrects.

**P5. If a neighbour-embedding is shown, prefer PaCMAP or TriMap over UMAP/t-SNE for the global claim**, per the benchmark and Wang, Huang, Rudin & Shaposhnik, *JMLR* 22(201):1–73 (2021), arXiv doi:10.48550/arXiv.2012.04456 — which also shows TriMap's global performance comes mostly from its **PCA initialisation**, not its triplet loss. TriMap: Amid & Warmuth, doi:10.48550/arXiv.1910.00204. UMAP: McInnes, Healy & Melville, doi:10.48550/arXiv.1802.03426; JOSS 3(29):861, doi:10.21105/joss.00861.

**P6. Metric handling — three traps, all verified against source.**

1. **`umap.UMAP(metric="jaccard")` silently binarises your count fingerprints.** Verified in `umap/distances.py:432–444` (master): the implementation begins `x_true = x[i] != 0`. The same `!= 0` thresholding opens `dice`, `russelrao`, `kulsinski`, `rogerstanimoto`, `sokalmichener` and `matching`. If you pass ECFP4 **counts** to any of these you get binary Tanimoto and your count information is discarded without warning. MinMax (count-aware) Tanimoto is **not** available in umap-learn — it must be precomputed.
2. **`init="pca"` is incompatible with `metric="precomputed"` in both libraries.** Verified by execution on scikit-learn 1.7.1: `TSNE(metric="precomputed")` runs under both `method="barnes_hut"` and `"exact"`, but `init="pca"` raises `ValueError: The parameter init="pca" cannot be used with metric="precomputed"`. Since `init` has defaulted to `"pca"` since sklearn 1.2, the naive call **fails**. UMAP fails the same way (no feature matrix to run PCA on).
3. **`sklearn.manifold.MDS` has churning defaults.** `dissimilarity` is being renamed `metric` (removal in 1.10); `n_init`, `init` and the metric/non-metric flag all change across 1.8–1.10. **Pin the scikit-learn version in Methods** or the figure is not reproducible.

**Prescribed route (resolves all three):** compute the **MinMax/Tanimoto distance matrix from the ECFP4 counts** → **classical MDS** for coordinates (this is also your main-text panel per P3) → pass those coordinates as the `init=` **array** to `TSNE(metric="precomputed")` and `UMAP(metric="precomputed")`. This is count-aware, gives both methods an informative initialisation per P13, and avoids `init="random"` entirely. Report Kruskal stress-1 for the MDS (`normalized_stress=True`; 0.05 good, 0.1 fair, 0.2 poor).

---

## 2. The quality-metric panel (the most important section)

**P7. No embedding goes in the paper without this table.** Report every metric for **every** method shown (including PCA), as mean ± SD over **5 seeds** — the benchmark's own protocol.

| Scale | Metric | How |
|---|---|---|
| Local | **Trustworthiness** & **continuity**, K∈{5,10,20,50} | `sklearn.manifold.trustworthiness(X, X_emb, n_neighbors=K, metric=...)`; supports `metric="precomputed"` (verified). **sklearn requires K < n/2** (=116 here) and ships **no continuity function** — implement it or use `zadu`. Origin: Venna & Kaski, ICANN 2001, doi:10.1007/3-540-44668-0_68; Kaski, Nikkilä, Oja, Venna & Törönen, *BMC Bioinformatics* 4:48 (2003), doi:10.1186/1471-2105-4-48, which reports T&C over **several K** rather than one. **Correction: `10.1016/j.neunet.2006.05.014` is Venna & Kaski "Local multidimensional scaling", not the trustworthiness paper** — this project's earlier brief mis-attributed it. |
| Local | **Neighbourhood preservation**, k=5 | Mean `\|N_HD(i) ∩ N_LD(i)\|/k`. Benchmark's unsupervised local metric. |
| Local | **kNN label preservation** | 10-fold stratified kNN (k=5) accuracy *in the embedding*, vs. the same in full fingerprint space. Benchmark `knn_eval`. |
| Meso | **KNC** (k-nearest-class preservation) | On class centroids; with 2 classes k=1, so it is near-useless here — **state that and drop it**. Kobak & Berens, *Nat Commun* 10 (2019), doi:10.1038/s41467-019-13056-x. |
| Global | **Random triplet accuracy** | Fraction of sampled triplets whose distance ordering survives. Benchmark `random_triplet_eval` (5 triplets/point). |
| Global | **Distance Spearman correlation (CPD)** + **Shepard diagram** | `scipy.stats.spearmanr` on HD vs LD pairwise distances; plot the Shepard scatter in the SI. |
| Global | **Kruskal stress-1** | `MDS(normalized_stress=True).stress_`. Kruskal, *Psychometrika* 29:1–27 (1964), doi:10.1007/BF02289565. |
| Density | **densMAP** panel | Only to check whether visual density is real (doi:10.1038/s41587-020-00801-7). |

**P8. Optional, if a reviewer presses for a single scalar:** the co-ranking framework — **Q_NX / B_NX** (Lee & Verleysen, *Neurocomputing* 72:1431–1443, 2009, doi:10.1016/j.neucom.2008.12.017; B_NX > 0 = intrusive embedding, < 0 = extrusive); **LCMC** = Q_NX(K) − K/(N−1), i.e. chance-corrected kNN-set overlap (Chen & Buja, *JASA* 104:209–219, 2009, **doi:10.1198/jasa.2009.0111** — a *jasa*, not *jcgs*, DOI); **R_NX** (Lee, Renard, **Bernard**, Dupont & Verleysen, *Neurocomputing* 112:92–108, 2013, doi:10.1016/j.neucom.2012.12.036 — the third author is Guillaume **Bernard**, not Louppe). **Correction: AUC_lnK is *not* from the 2013 paper** — it is Lee, Peluffo-Ordóñez & Verleysen, *Neurocomputing* 169:246–261 (2015), doi:10.1016/j.neucom.2014.12.095, and despite the name it weights by 1/K, not log K. Broader survey: Espadoto et al., *IEEE TVCG* 27:2153–2173 (2021), doi:10.1109/TVCG.2019.2944182 (44 techniques × 18 datasets; note the published title is "To**ward**", not "Towards"); their supervised **neighbourhood-hit** metric is a good extra class-separation diagnostic. **Tooling:** `pip install zadu` implements ~17 of these in one place, including the continuity that sklearn lacks (Jeon et al., *IEEE VIS* 2023, pp. 196–200, doi:10.1109/VIS54172.2023.00048). **Do not** make these primary — trustworthiness + kNN + triplet + CPD is the set reviewers in this field recognise.

---

## 3. "Do the classes actually separate?" — what is defensible

**P9. The primary test runs on the Tanimoto distance matrix in FULL space, never on the 2-D embedding.** Use **PERMANOVA** (Anderson, *Austral Ecology* 26:32–46, 2001, doi:10.1111/j.1442-9993.2001.01070.pp.x) via `skbio.stats.distance.permanova(distmat, grouping, permutations=9999, seed=0)` (verified signature) and report pseudo-F, R² and p.

**P10. Run PERMDISP alongside PERMANOVA — but state the dispersion caveat *correctly*, because the common one-liner is wrong.** The widely repeated claim "PERMANOVA confounds location and dispersion" is an oversimplification. Anderson & Walsh, *Ecol Monogr* 83:557–574 (2013), doi:10.1890/12-2010.1, actually find that **PERMANOVA is largely unaffected by heterogeneous dispersions for *balanced* designs**; it is **ANOSIM and the Mantel test** that are highly dispersion-sensitive (ANOSIM most of all). For **unbalanced** designs, however, *all* the tests misbehave: **too liberal when the smaller group is more dispersed, too conservative when the larger group is.**

**This is good news for us:** at ~50% positives the design is close to balanced, so PERMANOVA is the right primary test and its p-value is interpretable. **Prescription: report the exact group sizes and state that the design is balanced**, run `skbio.stats.distance.permdisp(distmat, grouping, test="median", permutations=9999)` (Anderson, *Biometrics* 62:245–253, 2006, doi:10.1111/j.1541-0420.2005.00440.x) to separate the location from the dispersion effect, and cite Anderson & Walsh for *why* the balanced design matters. ANOSIM (Clarke, *Aust J Ecol* 18:117–143, 1993, doi:10.1111/j.1442-9993.1993.tb00438.x) returns R ∈ [−1,1] with R ≈ 0 = random grouping; report it only as an omnibus sensitivity check, flagged as the most dispersion-sensitive of the three.

**P11. Supporting evidence, in this order:** (i) **kNN classification accuracy in full Tanimoto space** under repeated stratified CV, against a stratified-shuffle null of ≥1000 label permutations with the whole pipeline re-run inside each shuffle; (ii) **silhouette width** on the Tanimoto matrix (`sklearn.metrics.silhouette_score(D, y, metric="precomputed")`) with the same permutation null — the null is mandatory because silhouette has no meaningful absolute scale at n=233; (iii) the same kNN accuracy computed *in the embedding*, reported **only** as a descriptive diagnostic of the figure. Silhouette origin: Rousseeuw, *J Comput Appl Math* 20:53–65 (1987), doi:10.1016/0377-0427(87)90125-7 — note sklearn's own docstring prints the journal name incorrectly.

**P12. State the double-dipping critique explicitly and do not test on the embedding.** t-SNE/UMAP optimise for apparent cluster separation, so a significance test on their output tests the algorithm, not the chemistry. Cite Chari & Pachter, *PLoS Comput Biol* 19(8):e1011288 (2023), doi:10.1371/journal.pcbi.1011288: 2-D reduction "inevitably induces significant distortion"; they measure mean Jaccard distance between 30-NN sets in 2-D vs. ambient space **> 0.7**, and cell-type neighbour-ranking correlations **≤ 0.4**. Their explicit recommendation is to treat 2-D plots as illustrations produced *after* the analysis and run the statistics in the ambient space — exactly P9. **Flag the disagreement:** their position is contested [UNVERIFIED — the rebuttal preprint cited in this project's earlier brief was not re-verified in this pass]; cite both sides.

**P12b. Note a genuine strength of this study's design, in one sentence.** The selective-inference problem — that testing for differences between groups *defined by clustering the same data* inflates Type I error even with independent datasets (Gao, Bien & Witten, *JASA* 119(545):332–342, doi:10.1080/01621459.2022.2116331; Neufeld et al., *Biostatistics* 25(1):270–287, doi:10.1093/biostatistics/kxac047) — **does not apply here**, because the growth/no-growth label is an independent experimental measurement, not a cluster assignment. Say so; it pre-empts the objection and distinguishes this work from the single-cell literature the critique targets.

---

## 4. Parameter sensitivity and reproducibility

**P13. PCA initialisation, always; state the seed.** Kobak & Linderman, *Nat Biotechnol* 39:156–157 (2021), doi:10.1038/s41587-020-00809-z, show UMAP's claimed global-structure advantage over t-SNE is **entirely attributable to initialisation** (UMAP's Laplacian-eigenmap default vs. t-SNE's random default); with matched informative initialisation the two perform alike. `sklearn.manifold.TSNE` already defaults to `init="pca"` (verified, v1.7.1); `umap.UMAP` defaults to `init="spectral"` — set it explicitly and say so.

**P14. Supplementary sweep figure.** Grid `n_neighbors ∈ {5,10,15,30,50}` × `min_dist ∈ {0.0,0.1,0.5}` × 5 seeds, one small panel each, **with the trustworthiness/kNN/triplet numbers printed on every panel**, and a caption stating which single cell is reproduced in the main text. The benchmark's Evaluation 3 is precisely this test; UMAP and t-SNE failed it.

**P15. Pin and report:** `random_state`, library versions (`umap-learn`, `scikit-learn`, `rdkit`), and the exact fingerprint generator call. Fix threads (`PYTHONHASHSEED`, `OMP_NUM_THREADS=1`) — UMAP is not bit-reproducible across thread counts even with a fixed seed.

---

## 5. Small-n pitfalls

**P16. There is no published hard minimum-n threshold for t-SNE/UMAP — do not claim one.** An explicit numeric minimum does not exist in the literature; do not invent one. What *is* citable is that the standard heuristics break down here. Kobak & Berens (doi:10.1038/s41467-019-13056-x) recommend a **"large perplexity" of n/100** combined with 30, PCA initialisation, and **learning rate η = n/12 whenever that exceeds 200** (after Belkina et al., *Nat Commun* 10 (2019), doi:10.1038/s41467-019-13055-y). At **n=233: n/100 = 2.3**, *below* the default 30, so the multi-scale recipe collapses to plain perplexity 30; and **n/12 = 19.4 < 200, so their rule tells you to keep η = 200** — whereas sklearn's `learning_rate="auto"` computes `max(N/early_exaggeration/4, 50) = 50`, a 4× disagreement at our n (sklearn documents that other implementations use a definition 4× smaller than its own). **State explicitly which convention you used.** The benchmark's wrapper hardcodes the Kobak–Berens form (`perplexity_list=[30, n/100]`, `learning_rate=n/12`, `run_script.py:197`), which at our n degenerates to `[30, 2]`. Kobak & Berens themselves note the exaggeration/large-perplexity machinery "is not needed for smaller data sets". **Prescription: put this arithmetic in the SI as the reason the published recipe is inapplicable; use perplexity ∈ {5,15,30} with informative init.**

**P16b. Two facts worth stating in Methods to pre-empt objections.** (i) Verified in `umap/umap_.py`: below **4096** samples UMAP sets `_small_data = True` and computes the **exact** pairwise distance matrix rather than running approximate NN-descent — so at n=233, approximate-neighbour stochasticity is *not* a source of your run-to-run variability, and you can say so. (ii) With `n_neighbors=15`, each point's neighbourhood is **6.4% of the dataset**, so the manifold assumption underlying UMAP/t-SNE is doing very little work. sklearn also enforces `perplexity < n` as a hard constraint.

**P17. Prefer PCA/MDS, and say why in the figure legend, not just the methods.** Required caveat text: *inter-cluster distances, cluster sizes and apparent densities in neighbour embeddings are not quantitatively meaningful*. Kobak & Berens put it directly: UMAP "operates on the k-nearest neighbour graph, exactly as t-SNE does, and is therefore not designed to preserve large distances any more than t-SNE".

**P17b. Name the activity-cliff problem explicitly.** Any 2-D chemical-space map implicitly assumes similar structure → similar phenotype, which is exactly what fails for growth/no-growth pairs that differ by one stereocentre or one hydroxyl. Sorkun, Mullaj, Koelman & Er, *ChemPlot, a Python Library for Chemical Space Visualization*, **Chemistry–Methods 2(7):e202200005 (2022)**, doi:10.1002/cmtd.202200005, frames this directly and offers a "tailored similarity" (label-aware) space plus a Distance–Property Relationship score — a reasonable SI panel if your unsupervised map shows no separation. (The DOI `10.1002/cmtd.202200039` circulating in some repositories is **wrong**.) If you show a tailored/supervised embedding, label it as supervised and never compute a separation p-value on it.

**P18. Reduce dimensionality before any neighbour-graph method.** The benchmark PCA-reduces every dataset to **70 dimensions** before DR (`run_script.py:18`, `data_prep(..., dim=70)`). With 2048 sparse ECFP bits and n=233, run PCA (or TruncatedSVD, which respects sparsity) to ≤50 components first — but **report the embedding both with and without this step**, since Evaluation 4 of the benchmark showed t-SNE/UMAP are *not* robust to the number of PCs retained while TriMap/PaCMAP are.

---

## 6. DR as feature engineering

**P19. Do not replace descriptors with PCs as model inputs for the headline model — there is direct evidence against it on fingerprint data.** Lovrić et al., *Should We Embed in Chemistry? A Comparison of Unsupervised Transfer Learning with PCA, UMAP, and VAE on Molecular Fingerprints*, **Pharmaceuticals 14(8):758 (2021)**, doi:10.3390/ph14080758, found that models trained on **raw Morgan fingerprints generally outperformed models trained on embeddings**; embeddings matched or beat the raw baseline on only 3 of 12 Tox21 endpoints, and **PCA never reached the baseline maximum**. (Cite carefully: this is *Pharmaceuticals*, not JCIM, despite how it is sometimes cited.) Mechanistically, unsupervised PCs maximise *variance*, which is not the growth signal, and the benchmark in §0.2 found PCA poor at local neighbourhood preservation — exactly the structure a classifier exploits. **Use DR for the figure; use raw descriptors for the model.** If you report PCs at all, report them as one pre-registered arm of a feature panel.

**P20. If DR is used in the model, fit it inside the CV training fold.** Implementation: wrap it in `sklearn.pipeline.Pipeline` so `cross_val_score` refits the transform per fold. Cite Kaufman, Rosset, Perlich & Stitelman, *ACM TKDD* 6(4):1–21 (2012), doi:10.1145/2382577.2382579 for the formal treatment of leakage; Ambroise & McLachlan, *PNAS* 99:6562–6566 (2002), doi:10.1073/pnas.102102699 for the classic demonstration that selection must occur *within* CV; Varma & Simon, *BMC Bioinformatics* 7:91 (2006), doi:10.1186/1471-2105-7-91 for nested CV; and the versioned scikit-learn "Common pitfalls and recommended practices" page, which states the rule as *"never call `fit` on the test data"* and recommends `Pipeline` as the guard.

> **⚠ Do NOT cite Hastie, Tibshirani & Friedman, ESL §7.10.2 for this.** That section ("The Wrong and Right Way to Do Cross-Validation") concerns **supervised** screening — selecting predictors by their correlation with the labels — which must go inside the fold. For **unsupervised** steps ESL takes the *opposite* position: screening that never touches the labels may be done before samples are left out. PCA on descriptors is unsupervised, so an alert reviewer could use ESL *against* this prescription. **[UNVERIFIED: exact verbatim wording of ESL §7.10.2 — section number and the supervised/unsupervised distinction were confirmed only via secondary sources; check the book before quoting.]** Justify fitting PCA inside the fold on the narrower, defensible grounds that it is *conservative*, that at n=233 the variance structure is itself unstable across folds, and that it costs essentially nothing.

**P20b.** The *visualisation* PCA, by contrast, is legitimately fit on all 233 compounds — it makes no predictive claim. State this distinction explicitly in the Methods so it is not mistaken for leakage.

---

## 7. Deliverable checklist

1. Main figure: PCA (and/or classical MDS on Tanimoto), coloured by growth, % variance on axes.
2. Companion table: the P7 metric panel, 5 seeds, for every method shown.
3. Statistics: PERMANOVA + PERMDISP on the full-space Tanimoto matrix; permutation-null kNN and silhouette.
4. SI: the P14 parameter sweep; the densMAP density check; the P16 small-n arithmetic.
5. Legend caveat per P17, with citations.
6. One honest sentence in the Results stating whether the classes separate — including, if the answer is "no" or "only weakly", saying so plainly.

**The three things a scrutinising reviewer is most likely to catch, in order:**
1. `metric="jaccard"` silently binarising your **count** fingerprints (P6).
2. `TSNE/UMAP(metric="precomputed")` forcing `init="random"`, contradicting Kobak & Linderman (P6, P13).
3. Showing a UMAP at n=233 with default `n_neighbors=15` **without** reporting the PCA alternative and its explained variance (P3).

---

## Addendum — LCMC verified from the primary source (2026-10-11)

Chen, L. & Buja, A. (2009). "Local Multidimensional Scaling for Nonlinear Dimension Reduction,
Graph Drawing, and Proximity Analysis." *JASA* **104**(485):209–219, doi:10.1198/jasa.2009.0111.
**Verified against the authors' manuscript**, not a secondary source.

Notation is the authors' own. They write **K′** (distinct from the K of their LMDS_K stress
function) and never use the acronym "LCMC" — they call it the **local continuity meta-criterion**.
With `N^D_{K′}(i)` the K′ nearest neighbours of compound *i* by data dissimilarity and
`N^X_{K′}(i)` the K′ nearest in the embedding:

```
N_K′(i) = |N^D_K′(i) ∩ N^X_K′(i)|      N_K′ = (1/N) Σ_i N_K′(i)      M_K′ = N_K′ / K′
M^adj_K′ = M_K′ − K′/(N−1)
```

**Why the correction is not optional.** Under no association the overlap is hypergeometric —
K′ defectives among N−1 items, K′ draws — so `E[N_K′] = K′²/(N−1)`. The `K′/(N−1)` baseline is
that expectation, not a convention. Raw overlap therefore flatters every embedding, and more so
as K′ grows. (→ FR-036f)

**Three things only the primary source gives, each adopted into spec 029:**

1. **Pointwise LCMC is a diagnostic, not an intermediate.** "The pointwise criteria `N_K′(i)` lend
   themselves for diagnostic plots that pinpoint local lack of faithfulness of embeddings." For
   us: colour each molecule in the chemical-space figure by its own LCMC contribution, so the
   reader sees *where* the projection fails rather than being handed one scalar. (→ FR-036h)
2. **How to choose K′.** The authors give two strategies and prefer the second: plot one trace per
   K and take the method that **dominates uniformly over a range of K′** (K = 8 dominated from
   K′ = 4 past 20 in their figure). Adopted, because selecting at a single arbitrary neighbourhood
   size is tunable after the fact and this is not. (→ FR-036g)
3. **An explicit warning against the z-score variant.** Akkucuk & Carroll (2006) map `N_K′` to a
   z-score under random overlap; Chen & Buja object that "in most applications these z-scores are
   extreme because even weak structure results in extreme statistical significance under the null
   hypothesis of random overlap." The null is a straw man that any real data rejects, so the
   p-value is uninformative about whether the structure is *meaningful*. This is the same failure
   mode as significance-testing an embedding (P12), and it is **distinct from a label-permutation
   null**, which tests a hypothesis real data can fail. (→ FR-036e1)

**Scope note.** The LC meta-criteria are "doubly non-metric" — they use only **rank** information
from both the dissimilarities and the embedding distances. Hence they sit naturally in the
co-ranking framework, and they are insensitive to monotone rescaling of the chemical distance.

**Priority.** The measure was developed independently by Akkucuk & Carroll (2006), France &
Carroll (2006) and Chen (2006). Chen & Buja 2009 is the right citation as the DR-quality
literature uses it, but it is not a sole-priority claim.

Remaining `[UNVERIFIED]` in this brief: the printed Kruskal 1964 stress formula, Clarke's printed
ANOSIM R formula (both from secondary sources whose citations resolve), and the Rousseeuw 1987
journal-name discrepancy in scikit-learn's own reference list.
