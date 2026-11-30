# Best-practice brief: similarity baselines & unsupervised chemical-space analysis
**Context:** n≈260 compounds, binary label (growth on compound as sole C source), ~50% positive, small polar acyclic metabolites (sugars, organic acids, amino acids). Target audience: SDD feature spec.

---

## 1. Fingerprints and the Tanimoto/kNN baseline

**P1. Run a fingerprint panel, not a single fingerprint; pre-register it.** Benchmarks show no universal winner and strong task dependence (Riniker & Landrum, *J Cheminform* 2013, 5:26, doi:10.1186/1758-2946-5-26; O'Boyle & Sayle, *J Cheminform* 2016, 8:36, doi:10.1186/s13321-016-0148-0). Panel: Morgan/ECFP4 (r=2) and ECFP6 (r=3), FCFP4 (feature-invariants), RDKit path FP, Atom-Pair, Topological Torsion, Avalon, MACCS(166), MAP4/MAP4C. Report all; do not report only the best.

**P2. Use counts, not bits, and avoid short folds.** Count (and log(1+x)-transformed count) variants improve specificity and chemical-space resolution over binary vectors ("Count your bits", *J Cheminform* 2026, doi:10.1186/s13321-026-01245-y). Folding collisions are severe at 512–1024 bits (11–75% and 3–51% collision rates respectively; still 1–23% at 2048) and worsen with radius (doi:10.1186/s13321-026-01170-0). **Prescription:** `rdFingerprintGenerator.GetMorganGenerator(radius=2, fpSize=2048, includeChirality=...)` with `GetCountFingerprint()`; additionally compute an *unfolded*/sparse (`GetSparseCountFingerprint`) version and show Tanimoto values are unchanged — this is a cheap, decisive collision control.

**P3. Expect ECFP to underperform on this chemotype; say so explicitly.** ECFP-type substructure fingerprints are tuned to drug-like scaffolds; >70% of Human Metabolome Database metabolites are indistinguishable from their nearest neighbour under substructure fingerprints, which motivated MAP4 (Capecchi, Probst & Reymond, *J Cheminform* 2020, 12:43, doi:10.1186/s13321-020-00445-4). The same group had earlier shown ECFP4 degrades for lipids, oligosaccharides and peptides. Small acyclic polyols set very few bits, so Tanimoto is noisy and dominated by shared generic C–C–O environments. **Report** the bit-count distribution (mean on-bits per molecule) per fingerprint — if median on-bits < ~15, state that Tanimoto is low-resolution here.

**P4. Use Tanimoto/Jaccard as the coefficient.** Justified by systematic metric comparison (Bajusz, Rácz & Héberger, *J Cheminform* 2015, 7:20, doi:10.1186/s13321-015-0069-3); use MinMax/generalised Tanimoto for count vectors (it reduces to Tanimoto for binary input).

**P5. kNN baseline spec.** k∈{1,3,5,7} tuned *inside* the CV loop; score = similarity-weighted fraction of positive neighbours (continuous, so AUROC is defined). Also report the trivial "1-NN label copy" and a majority-class baseline. Report the kNN baseline for *every* fingerprint in P1. Precedent for similarity-only inference: Keiser et al., *Nat Biotechnol* 2007, doi:10.1038/nbt1284.

---

## 2. Stereochemistry

**P6. RDKit Morgan ignores stereo by default (`includeChirality=False`) — D- and L-glucose are bit-identical.** Decide and document. Recommended: compute **both** `includeChirality=False` and `True` and report both. Caveat for the manuscript: RDKit's chiral Morgan implementation deviates from the published ECFP rules and distinguishes chiral atoms "too early" (rdkit issues #2388, #7986; Landrum, rdkit-discuss 2019), so enantiomer Tanimoto is <1 but not interpretable as a calibrated distance. A purpose-built chiral fingerprint is MAP4C (Orsi & Reymond, "One chiral fingerprint to find them all", *J Cheminform* 2024, doi:10.1186/s13321-024-00849-6).

**P7. Audit stereoisomer label conflicts before modelling.** Group compounds by `Chem.MolToSmiles(mol, isomericSmiles=False)` (or InChIKey first block). **Report** a table of all stereo-only groups and whether labels agree. Any group with conflicting labels is a hard ceiling on any stereo-blind model: compute and report the **Bayes-optimal accuracy/AUROC under stereo-blind features**. Do not silently deduplicate. If conflicts exist, you *must* run the stereo-aware fingerprint — this is the single most important chemistry-specific control in this dataset.

**P8. Treat stereo-only pairs with opposite labels as activity cliffs** and report baseline performance on that subset separately (framework: van Tilborg, Alenicheva & Grisoni, *JCIM* 2022, 62:5938, doi:10.1021/acs.jcim.2c01073; Maggiora, *JCIM* 2006, doi:10.1021/ci060117s).

---

## 3. Applicability domain / similarity-to-training

**P9. Use max-Tanimoto-to-training as the primary AD metric, with its documented caveats.** Origin: Sheridan et al., *JCIM* 2004, 44:1912, doi:10.1021/ci049782w. Critique to cite: similarity alone is not sufficient and its weight depends on training-set diversity — for narrow chemical series `SIMILARITY_NEAREST1` dominates, for diverse sets other metrics matter more (Sheridan, *JCIM* 2012, doi:10.1021/ci300004n; Sheridan, *JCIM* 2015, doi:10.1021/acs.jcim.5b00110). Distance-based AD only handles interpolation and admits points in empty interior regions (Sahigara et al., *Molecules* 2012, 17:4791, doi:10.3390/molecules17054791; review: Jaworska et al., *ATLA* 2005, doi:10.1177/026119290503300508; OECD principle 3).

**P10. Report, don't threshold.** Plot held-out accuracy/AUROC binned by max-Tanimoto-to-train (Sheridan's binning). Also report **k=3 mean similarity** and a **leverage/PCA-hull** metric as a second AD axis, since Sheridan 2015 shows no single metric suffices. State the fingerprint used — AD conclusions are fingerprint-dependent.

---

## 4. Dimensionality reduction

**P11. PCA is the honest default; UMAP is illustrative only.** PCA on count fingerprints (or classical MDS on the Tanimoto distance matrix) is linear, deterministic and has interpretable axes; report % variance explained. n≈260 is far below the regime where neighbour embeddings are informative.

**P12. If UMAP is shown: `metric='jaccard'` (binary) or `metric='braycurtis'`/precomputed 1−Tanimoto (counts), `random_state` fixed and stated, and a parameter sweep.** Sweep `n_neighbors ∈ {5,10,15,30,50}` × `min_dist ∈ {0.0,0.1,0.5}`; put the grid in the SI and state that the main-text panel is one cell of it (McInnes et al., arXiv:1802.03426). UMAP without a fixed seed is not reproducible (contrast: Probst & Reymond, TMAP, *J Cheminform* 2020, doi:10.1186/s13321-020-0416-x).

**P13. Caveat the figure in the legend, with a citation.** Required caveat text: inter-cluster distances, cluster sizes and apparent densities are not quantitatively meaningful. Cite Chari & Pachter, *PLoS Comput Biol* 2023, 19:e1011288, doi:10.1371/journal.pcbi.1011288 ("mirages of structure"); Kobak & Berens, *Nat Commun* 2019, doi:10.1038/s41467-019-13056-x; Wang et al., *JMLR* 2021 (arXiv:2012.04456). **Flag the disagreement:** the rebuttal of Chari & Pachter argues their quality metrics were too narrow (bioRxiv 2024, doi:10.1101/2024.03.26.586728) — cite both.

**P14. Every embedding figure must carry a quantitative companion.** Minimum set: (a) **trustworthiness & continuity** across k∈{5,10,20,50} (Venna & Kaski, ICANN 2001; *Neural Networks* 2006, doi:10.1016/j.neunet.2006.05.014; `sklearn.manifold.trustworthiness`); (b) **k-NN label-preservation** in the embedding vs. in fingerprint space; (c) a **label-permutation test** for whether positives/negatives are separated more than chance in the embedding. Co-ranking/Q_NX is an alternative (Lee & Verleysen, *Neurocomputing* 2009, doi:10.1016/j.neucom.2008.12.017). Report PCA's trustworthiness alongside UMAP's — if PCA matches it, show PCA.

---

## 5. Statistics on n≈260

**P15. Repeated stratified k-fold (10×5-fold), nested for any hyperparameter.** Non-nested tuning is optimistically biased on small n (Varma & Simon, *BMC Bioinformatics* 2006, 7:91, doi:10.1186/1471-2105-7-91; Vabalas et al., *PLoS ONE* 2019, doi:10.1371/journal.pone.0224365).

**P16. Never use the naive paired t-test across CV folds.** Folds share training data; Type-I error is grossly inflated (Dietterich, *Neural Comput* 1998, 10:1895, doi:10.1162/089976698300017197). Use the **Nadeau–Bengio corrected resampled t-test** (*Mach Learn* 2003, 52:239, doi:10.1023/A:1024068626366; extension to repeated k-fold: Bouckaert & Frank, PAKDD 2004, doi:10.1007/978-3-540-24775-3_3; R package `correctR`). With 10×5-fold the correction factor is 1/50 + 1/4, so the corrected SE is ~3.7× naive — expect few significances, and say so.

**P17. DeLong only for a single fixed test set; bootstrap for small n.** DeLong (*Biometrics* 1988, 44:837, doi:10.2307/2531595) is asymptotic and anti-conservative below ~30 per class. **Prescription:** primary = paired/stratified bootstrap of the AUROC *difference* on pooled out-of-fold predictions, B≥2000, seed reported, BCa interval; DeLong as sensitivity check. Do not apply DeLong per fold and average p-values.

**P18. McNemar only for a single split at one threshold** (Dietterich 1998). It cannot absorb training-set variance, so it is misused when applied to repeated-CV predictions. If used on pooled out-of-fold predictions, label it descriptive, not inferential.

**P19. Label-permutation null (≥1000 shuffles, whole CV pipeline re-run inside each shuffle).** Ojala & Garriga, *JMLR* 2010, 11:1833. **Cite their caveat:** the plain label-permutation test yields small p-values even for weak class structure; add their *within-class feature permutation* test to show the model exploits feature interdependence. Also run a **scrambled-SMILES / random-fingerprint** control.

**P20. Correct for multiplicity.** With a fingerprint × model grid, control FDR with Benjamini–Hochberg (*JRSS-B* 1995, doi:10.1111/j.2517-6161.1995.tb02031.x); for a small fixed family of confirmatory comparisons use Holm. Report corrected and uncorrected p-values plus effect sizes with CIs (Demšar, *JMLR* 2006, 7:1).

---

## 6. Microbial substrate / growth prediction from structure

- **Gap:** no published model predicts sole-carbon-source growth from *compound* structure at this scale; existing work predicts growth from the *organism's genome*. Closest: Statistical prediction of microbial metabolic traits from genomes, *PLoS Comput Biol* 2023, doi:10.1371/journal.pcbi.1011705 — 96 strains × 10 carbon sources, OD at 72 h; key finding that phylogeny-based models succeed only for taxa close to training, which is the direct analogue of your AD analysis.
- **Protocol templates to mirror:** ESP — Kroll et al., *Nat Commun* 2023, doi:10.1038/s41467-023-38347-2 (enzyme–small-molecule substrate prediction; explicit negative-sampling strategy, similarity-stratified test splits); SPOT — Kroll et al., *PLoS Biol* 2024, 22:e3002807, doi:10.1371/journal.pbio.3002807 (transporter substrates; >8,500 pairs; sampled non-substrates). Both report performance **stratified by similarity to training compounds** — adopt that as the headline evaluation table.
- **Assay-side labelling:** Biolog PM / CarboLogR (bioRxiv doi:10.1101/695676) for how OD→binary growth calls and normalisation should be documented.
- **Fingerprint vs. GNN expectation at n≈260:** Chemprop is outperformed by an ECFP4 baseline below ~1,024 training points (arXiv:2011.12203); descriptor/fingerprint models match or beat GNNs on most small benchmarks (Jiang et al., *J Cheminform* 2021, doi:10.1186/s13321-020-00479-8). State up front that the similarity baseline is expected to be competitive and that beating it is the bar.

---

## Flagged disagreements
1. **t-SNE/UMAP validity:** Chari & Pachter 2023 vs. the 2024 "elephant in the room" rebuttal — present both.
2. **Chiral Morgan:** RDKit's implementation vs. the published ECFP chirality rules (Landrum's own acknowledgement) — hence MAP4C as a cross-check.
3. **AD metric sufficiency:** max-Tanimoto is standard but Sheridan's own later work argues it is insufficient alone.
4. **Counts vs bits:** the count advantage is from a 2025/26 benchmark and a preprint lineage; verify on your own data rather than asserting it.
5. **T&C metrics:** recent work reports T&C ≈0 on adversarial examples and proposes alternatives (Saturn coefficient, *PeerJ CS* 2025) — report T&C plus kNN label preservation, not T&C alone.
