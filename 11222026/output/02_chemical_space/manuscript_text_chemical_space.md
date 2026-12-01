# Manuscript text: chemical space of the *P. putida* training set

Copy-paste draft. Square-bracket items such as **[REF: …]** mark statements that need a citation you choose and check; no reference has been inserted for you. Figure and table numbers are suggestions; the file behind each is named in its legend note.

---

## Materials and Methods

### Training set and growth labels

The training set comprised 226 unique compounds with a binary growth label for *Pseudomonas putida* KT2440 (1 = growth, 0 = no growth). Labels were assembled from Biolog Phenotype MicroArray carbon-source plates and from RB-TnSeq growth conditions recorded in the Fitness Browser **[REF: Biolog PM; REF: Fitness Browser / Price et al.]**. Structures were standardised to canonical isomeric SMILES and keyed by InChIKey. Of 233 unique structures, 7 carried contradictory labels across sources and were removed. The final set contained 112 growth and 114 no-growth compounds; 146 were labelled from Biolog only, 60 from the Fitness Browser only and 20 from both. Because the Fitness Browser reports only conditions in which the organism grew, every Fitness-Browser-only compound is a growth label. The evidence source was recorded for description and was never used as an input to any embedding or model.

### Chemical-class annotation

Each compound was assigned to one of ten chemical classes by SMARTS substructure rules applied in a fixed priority order, with the first match deciding the class: phosphate, sulfur-containing, nucleoside/nucleobase, aromatic, amino acid, amine/amide, sugar, carboxylic acid, polyol and alcohol/carbonyl. The priority order means, for example, that aromatic amino acids are classed as aromatic and uronic acids as sugars. Class sizes and growth frequencies are given in Table 1, with Wilson 95% confidence intervals on the fraction of compounds that support growth.

### Structural fingerprints and similarity

Each compound was encoded as an extended-connectivity count fingerprint (ECFP4; Morgan radius 2, 2,048 bits, stereochemistry ignored) in RDKit **[REF: Rogers & Hahn 2010; REF: RDKit]**. Pairwise dissimilarity was computed as the MinMax distance, the generalisation of the Tanimoto coefficient to count vectors, d(a, b) = 1 − Σ min(aᵢ, bᵢ) / Σ max(aᵢ, bᵢ). Because the fingerprint does not encode stereochemistry, 65 compound pairs, including D/L sugar and amino-acid enantiomers, have identical fingerprints and a distance of zero.

### t-SNE map of structure space

The 226 × 226 MinMax distance matrix was embedded in two dimensions with t-distributed stochastic neighbour embedding (t-SNE) **[REF: van der Maaten & Hinton 2008]** as implemented in scikit-learn (precomputed metric, random initialisation, learning rate set automatically, 2,000 iterations). The map shown uses perplexity 30. To check that conclusions did not depend on this choice, embeddings were also computed at perplexities 5, 15, 30 and 50, each with five random seeds, and every embedding was scored as described below.

### MORFEUS three-dimensional descriptors

Three-dimensional descriptors were computed for the species dominant at pH 7.0, assigned with Dimorphite-DL from the largest organic fragment after removal of counter-ions **[REF: Dimorphite-DL]**. Conformers were generated with RDKit ETKDGv3 (200 conformers, or 300 for molecules with five or more rotatable bonds; 0.5 Å RMSD pruning) and optimised with MMFF94 using a distance-dependent dielectric (ε = 4). Conformers within 10 kcal mol⁻¹ of the MMFF minimum (at most 50, mutually separated by >0.5 Å RMSD) were re-optimised with GFN2-xTB with ALPB implicit water at the species' formal charge (xtb 6.7.1) **[REF: GFN2-xTB; REF: ALPB]**. Conformers whose bond topology changed during optimisation were rejected and near-duplicates (heavy-atom RMSD < 0.25 Å and |ΔE| < 0.1 kcal mol⁻¹) were merged, leaving a median of 8 conformers per compound (range 1–50).

For each conformer, 18 descriptors were computed with MORFEUS 0.8.0 **[REF: MORFEUS]**: solvent-accessible surface area and volume; dispersion-descriptor area, volume, and P_int, P_max and P_min; buried volume fraction (3.5 Å sphere around the topologically central heavy atom, Bondi radii scaled by 1.17, hydrogens excluded); and the xTB HOMO and LUMO energies, HOMO–LUMO gap, ionisation potential, electron affinity, global electrophilicity, nucleophilicity, electrofugality, nucleofugality and dipole moment magnitude. Each descriptor was Boltzmann-weighted over the conformer ensemble at 298.15 K using xTB total energies.

### Descriptor-space embeddings

The 18 Boltzmann-weighted descriptors were standardised to zero mean and unit variance and embedded in two dimensions in three ways. (i) Principal component analysis (PCA) on all 18 standardised descriptors. (ii) Independent component analysis (ICA; FastICA with unit-variance whitening) **[REF: Hyvärinen & Oja 2000]**, run with two components and with four components, four being the number of principal components needed to explain 90% of the variance. For the four-component solution, the two components with the largest absolute excess kurtosis were displayed; this choice does not use the growth labels. (iii) t-SNE on Euclidean distances between standardised descriptor vectors (PCA initialisation, 2,000 iterations), at the same perplexities and seeds as for structure space.

### Embedding quality and label structure

Every two-dimensional map was compared with the full-dimensional space it was computed from (the MinMax fingerprint distances, or Euclidean distances on the 18 standardised descriptors) using five measures, all with k = 10 neighbours.

- **Trustworthiness**, the extent to which neighbours in the map are also neighbours in the full space **[REF: Venna & Kaski 2001]**.
- **Neighbourhood preservation**, the mean fraction of each compound's 10 nearest full-space neighbours that are also among its 10 nearest map neighbours.
- **Growth kNN AUROC.** For each compound, the fraction of its 10 nearest map neighbours (excluding itself) that support growth was used as a score, and its area under the ROC curve against the growth label was computed. This measures how strongly growth is organised by neighbourhood on the map.
- **Class kNN accuracy**, the fraction of compounds whose chemical class matches the majority class of their 10 nearest map neighbours.
- **Evidence-source kNN AUROC**, the growth kNN AUROC computed with the Fitness-Browser-only indicator as the label, used to measure how strongly the map separates compounds by evidence source.

The same measures were computed in the full-dimensional spaces as reference values. For the growth kNN AUROC, a null distribution was obtained by permuting the growth labels 1,000 times while keeping the neighbour structure fixed.

### Association of single descriptors with growth

For each descriptor, and for the first five principal components and the two displayed independent components, the AUROC for separating growth from no-growth compounds was computed, with a 95% percentile bootstrap interval (2,000 resamples). An AUROC above 0.5 means that higher values occur more often among compounds that support growth. Because sugars and polyols are both large and rarely support growth, the descriptor AUROCs were recomputed with these two classes removed (n = 164) to separate descriptor effects from class composition.

### Software and reproducibility

Analyses used Python 3.12, RDKit 2026.09.1, scikit-learn 1.9.1, NumPy 2.5.4, pandas 2.3.3, SciPy 1.18.1 and Matplotlib 3.11.2. All analyses were run from scripts with fixed random seeds. Input and output files are recorded with SHA-256 hashes, and repeated runs produced byte-identical result tables. Code and data are available at **[repository / Zenodo DOI]**.

---

## Results

### The training set covers distinct chemical classes with different growth frequencies

The 226 compounds fall into ten chemical classes dominated by carboxylic acids (n = 58), amines and amides (35), polyols (32), sugars (30), amino acids (23) and aromatic compounds (21) (Table 1). The fraction of compounds supporting growth differed widely between classes. It was high for amino acids (78%; 95% CI 58–90%), alcohols and carbonyls (71%), nucleosides and nucleobases (71%), amines and amides (63%), aromatic compounds (62%) and carboxylic acids (59%). It was low for sugars (17%; 7–34%), polyols (13%; 5–28%) and phosphorylated compounds (0 of 4).

### Structural neighbourhoods organise growth

In the t-SNE map of structure space, compounds grouped by chemical class (Figure 1). Two separate regions in the lower half of the map contained almost all sugars, polyols and phosphorylated compounds, and nearly all of these did not support growth. The upper region contained the carboxylic acids, amines, amino acids and alcohols, most of which did. Aromatic compounds formed a separate group on the right in which growth and no-growth compounds were intermixed (Figure 1; per-class panels in Figure S1).

This visual impression was supported quantitatively. The growth status of a compound's ten nearest neighbours on the map predicted its own growth status with an AUROC of 0.847, compared with a permutation-null 95th percentile of 0.57 (p ≤ 0.001). This equals the value obtained in the full fingerprint space (0.845), so the two-dimensional map preserves the relationship between structure and growth. The map was faithful to the full space (trustworthiness 0.968), and the result was stable across perplexities 5–50 (growth kNN AUROC 0.830–0.850).

The map also separated compounds by evidence source (evidence-source kNN AUROC 0.91). Compounds labelled only from the Fitness Browser, all of which are growth labels, were concentrated in the upper region. In contrast, the sugars, polyols and phosphorylated compounds that make up the lower regions were labelled almost entirely from Biolog (63 of 66; one polyol from the Fitness Browser only and two sugars from both sources; Table 1).

### t-SNE preserves descriptor-space structure best; PCA provides interpretable axes

We next asked which projection of the MORFEUS descriptors best displays how compounds cluster and how growth is distributed (Figure 2). The full 18-descriptor space carried growth information comparable to, though somewhat below, structure space (growth kNN AUROC 0.811; class kNN accuracy 0.70).

t-SNE retained almost all of this structure in two dimensions (trustworthiness 0.973, neighbourhood preservation 0.72, growth kNN AUROC 0.801, class kNN accuracy 0.70; Figure 3). In this map sugars and polyols formed compact groups apart from the compounds that support growth. PCA explained 65% of the descriptor variance in its first two components (PC1 35%, PC2 30%) but preserved local neighbourhoods less well (trustworthiness 0.854, neighbourhood preservation 0.44). Growth and chemical class were also less well organised in the PCA plane (growth kNN AUROC 0.711; class kNN accuracy 0.44). Two-component ICA reproduced the PCA plane up to rotation and scaling and gave nearly identical scores (trustworthiness 0.855, growth kNN AUROC 0.711). Four-component ICA recovered slightly more growth signal (0.737) but disrupted neighbourhoods and class structure (trustworthiness 0.750, class kNN accuracy 0.34). All maps exceeded the permutation null (95th percentile ≈ 0.56–0.57).

### Molecular size and electronic descriptors are associated with growth

The PCA loadings identify what the main axes of descriptor variation represent (Figure 4a). PC1 is a molecular-size axis on which surface area, dispersion area and volume, and buried volume load almost equally (loadings ≈ 0.38). PC2 contrasts LUMO energy, HOMO–LUMO gap and nucleofugality with electron affinity and electrophilicity. PC3 contrasts ionisation potential and electrofugality with HOMO energy and nucleophilicity.

Larger compounds were less likely to support growth: PC1 alone separated growth from no growth with an AUROC of 0.33 (that is, 0.67 in the opposite direction). Among single descriptors, buried volume fraction (0.25), solvent-accessible volume (0.32) and surface area (0.32) were the strongest negative associations, and dipole moment (0.67; 95% CI 0.60–0.74) and HOMO energy (0.63; 0.56–0.71) the strongest positive ones (Figure 4b). PC2 carried no growth information (0.50), whereas the minor component PC4 (5% of variance) did (0.69). The directions of greatest descriptor variance are therefore not the directions most related to growth.

Much of the size association reflected class composition. With sugars and polyols removed, size-related AUROCs moved towards 0.5 (surface area 0.43, dispersion volume 0.45), although buried volume fraction remained associated (0.36). In the remaining compounds the frontier-orbital descriptors became the strongest single predictors: LUMO energy (0.66), HOMO–LUMO gap (0.64) and nucleofugality (0.67) were higher, and electron affinity (0.33) and electrophilicity (0.34) lower, among compounds that support growth.

---

## Discussion

### What the maps say about *P. putida* substrate use

The clearest pattern in structure space is the separation of carbohydrates from everything else. Of the 62 sugars and polyols, only 9 supported growth. Those that did are a short, recognisable list: D-glucose, D-fructose, D-mannose, D-glucuronic and D-galacturonic acids, glycerol, 1,3-butanediol, D-ribono-1,4-lactone and L-galactonic acid γ-lactone. Pentoses (D-xylose, L-arabinose, D-ribose), deoxy- and methyl sugars (L-rhamnose, L- and D-fucose), disaccharides and trisaccharides (lactose, maltose, cellobiose, sucrose, raffinose), and sugar alcohols (sorbitol, mannitol, xylitol, arabitol) did not support growth. This agrees with the known narrow carbohydrate range of KT2440, which catabolises glucose through the Entner–Doudoroff route and lacks 6-phosphofructokinase **[REF: KT2440 genome / ED-EMP cycle, e.g. Nelson et al. 2002; Nikel et al. 2015]**. The absence of growth on most disaccharides and oligosaccharides, and on all four phosphorylated sugars, is consistent with a lack of the corresponding uptake systems or hydrolases **[REF]**. The four phosphorylated sugars are charged at assay pH, which may limit uptake; this is a hypothesis these data do not test.

The upper region of the map, where most growth compounds lie, is made up of organic acids, amino acids, amines and short-chain alcohols. This matches the preference of *P. putida* for organic acids and amino acids over sugars, which is enforced by Crc-mediated catabolite repression **[REF: Rojo 2010; Moreno et al.]**. Growth on 18 of 23 amino acids is consistent with the organism's broad amino-acid catabolism **[REF]**. Two of the non-growth amino acids, D-aspartate and D-serine, are enantiomers of L-forms that do support growth. A stereochemistry-blind fingerprint cannot separate such pairs, which caps how well any model built on it can perform.

Aromatic compounds were the one structurally coherent group in which growth was mixed (13 of 21). Compounds that grew include benzoate, 4-hydroxybenzoate, 3-hydroxybenzoate, protocatechuate, vanillate, vanillin, ferulate, p-coumarate, phenylacetate and nicotinate, all of which are substrates of known KT2440 funnelling pathways (β-ketoadipate, phenylacetyl-CoA and nicotinate routes) **[REF: Jiménez et al. 2002]**. Non-growth aromatics include glycosides (arbutin, salicin, amygdalin), 2-hydroxybenzoate and the hydroxyphenylacetates. For aromatics, growth therefore depends on whether a specific catabolic entry point exists, not on overall structural similarity. This is where a similarity-based map, or a model built on it, is least informative.

### What the descriptors add

The descriptor analysis supports two conclusions. First, the strong association of molecular size with no growth is largely a property of the carbohydrate classes: sugars and polyols are bulky, highly hydroxylated and rarely used. Once they are removed, size is only weakly related to growth. Second, among the remaining acids, amines and amino acids, frontier-orbital descriptors (LUMO energy, gap, electron affinity, electrophilicity) separate growth from no growth better than size does. These are correlations within this training set. They may reflect underlying chemical features, such as the charge state and redox character of carboxylates and amines at pH 7, rather than any direct mechanistic role of orbital energies, and should be treated as hypotheses for targeted testing.

### Choice of projection

The projections answer different questions. t-SNE best preserves local neighbourhoods and the growth and class structure of the full descriptor space, so it is the better way to show that compounds form groups and how growth is distributed across them. However, its axes, cluster sizes and between-cluster distances carry no quantitative meaning. PCA preserves less neighbourhood structure but has axes that are linear combinations of named descriptors, which allows statements such as "larger molecules are less likely to support growth". ICA offered no advantage: with two components it is a rotation of the PCA plane, and with four components it degraded neighbourhoods. We therefore use PCA with its loadings to interpret descriptors, and t-SNE to display grouping.

### Limitations

The most important limitation is the evidence-source confound. The Fitness Browser contributes only growth labels, and its compounds occupy a distinct region of both structure and descriptor space (evidence-source kNN AUROC 0.91 and 0.82). Part of the visual separation between growth and no-growth compounds therefore reflects which source labelled a compound rather than its chemistry. Among growth compounds, the Fitness Browser alone contributed 18 of 22 amines and amides, 9 of 10 alcohols and carbonyls, and 10 of 13 aromatics. Second, the analyses are associations in a training set of 226 compounds, and several classes are small (phosphates n = 4, sulfur-containing n = 2). Third, the stereochemistry-blind fingerprint places 65 compound pairs, including D/L pairs with opposite labels, at identical positions. Finally, the class assignments come from a fixed SMARTS priority order and are coarse. A compound such as an aromatic amino acid or a sugar acid could reasonably belong to more than one class.

---

## Table 1

**File:** `output/02_chemical_space/table1_class_composition.csv` (produced by `analysis/04_table1_class_composition.py`).

**Table 1. Composition of the *P. putida* KT2440 training set by chemical class.** Compounds (n = 226) were assigned to one of ten classes by SMARTS substructure rules applied in a fixed priority order (column "SMARTS priority"; 1 is checked first, and the first match assigns the class). "Grows" and "No growth" are counts of compounds with growth label 1 and 0. "Share growing" is the percentage of compounds in the class that support growth, with a Wilson score 95% confidence interval. The last three columns give the source of each compound's label: Biolog Phenotype MicroArray only, Fitness Browser (RB-TnSeq) only, or both. Fitness Browser compounds are growth labels by construction, so a class's share growing partly reflects how many of its compounds come from that source.

*(If the journal table needs fewer columns, keep Chemical class, n, Grows, Share growing (95% CI) and the three source columns; the SMARTS priority can move into a footnote.)*

---

## Figure legends

**Figure 1. Chemical space of the *P. putida* training set by structure.** t-SNE map of 226 compounds computed from ECFP4 count fingerprints (radius 2, 2,048 bits, stereochemistry ignored) and MinMax (count-Tanimoto) distances (perplexity 30, seed 0). Each point is a compound coloured by chemical class; filled markers support growth (label 1) and hollow markers do not (label 0). Counts of growth compounds per class are given in the key. Phosphates (n = 4) and sulfur-containing compounds (n = 2) share one grey colour. t-SNE preserves local neighbourhoods; axis values, cluster sizes and distances between clusters have no quantitative meaning. Neighbours on this map predict growth with a kNN AUROC of 0.847 (k = 10; permutation-null 95th percentile 0.57). *File: `fig1a_structure_tsne_class.png/.pdf`.*

**Figure S1. Structure t-SNE by chemical class.** The map of Figure 1 shown once per class. Compounds of the named class are coloured by growth (blue, grows; orange, no growth); all other compounds are grey. Panel titles give the number of growth compounds in each class. *File: `fig2_structure_tsne_by_class.png/.pdf`.*

**Figure 2. Two-dimensional projections of the MORFEUS descriptor space.** The 18 Boltzmann-weighted MORFEUS/xTB descriptors (z-scored) projected by PCA, two-component ICA, four-component ICA (the two components with the largest absolute excess kurtosis) and t-SNE (perplexity 30). Top row: coloured by growth label. Bottom row: coloured by chemical class, with filled markers for growth compounds. Panel titles give the growth kNN AUROC (k = 10). Two-component ICA is a rotation and rescaling of the PCA plane. *File: `fig3_morfeus_pca_ica_tsne.png/.pdf`.*

**Figure 3. Comparison of embedding methods.** Each map is scored on trustworthiness and neighbourhood preservation relative to its full-dimensional space, on growth kNN AUROC, on chemical-class kNN accuracy and on evidence-source kNN AUROC (all with k = 10). Dots show values; for t-SNE, dots are the mean of five seeds at perplexity 30 and bars span the means across perplexities 5–50. Dashed and dotted lines give the same score in the full MORFEUS and ECFP4 spaces. The grey band marks the 95th percentile of a label-permutation null (1,000 permutations). *File: `fig4_embedding_scorecard.png/.pdf`.*

**Figure 4. Descriptors associated with growth.** (a) PCA loadings of the 18 standardised descriptors on PC1–PC3 (variance explained beneath each column). (b) AUROC of each descriptor alone for separating growth from no-growth compounds, with 95% bootstrap confidence intervals (2,000 resamples). Values below 0.5 indicate that higher descriptor values occur more often among no-growth compounds. n = 226. *File: `fig5_morfeus_drivers.png/.pdf`.*

---

## Figure 1 (three-panel version)

**File:** `output/02_chemical_space/fig_tsne_three_panel.png` / `.pdf` (180 mm wide; produced by `analysis/05_fig_tsne_three_panel.py`). Use this in place of the single-panel Figure 1 above if you want structure and descriptor maps side by side.

**Figure 1. Chemical space of the *P. putida* KT2440 training set.** t-SNE maps of the 226 labelled compounds (112 growth, 114 no growth). (**a**) Structure space: ECFP4 count fingerprints (radius 2, 2,048 bits, stereochemistry ignored) embedded from MinMax (count-Tanimoto) distances, coloured by chemical class; filled markers support growth and hollow markers do not. (**b**) The same map coloured by growth label (filled pink, growth; hollow grey, no growth). (**c**) Descriptor space: the 18 Boltzmann-weighted MORFEUS/xTB descriptors (z-scored) embedded from Euclidean distances, coloured and filled as in (a). Numbers in the key give growth compounds over all compounds in each class; phosphates (n = 4) and sulfur-containing compounds (n = 2) share one grey colour. All maps use perplexity 30 (seed 0). In each map the growth status of a compound's 10 nearest neighbours predicts its own growth (kNN AUROC 0.847 in structure space, 0.801 in descriptor space; label-permutation 95th percentile ≈ 0.57), and the maps preserve neighbourhoods of the full space (trustworthiness 0.968 and 0.973, k = 10). t-SNE preserves local neighbourhoods only: axis values, cluster sizes, distances between clusters and the orientation of (c) relative to (a, b) have no meaning. Compounds labelled only from the Fitness Browser, all of which are growth labels, lie mainly in the upper region of (a, b), so part of the growth/no-growth separation reflects evidence source (Methods).
