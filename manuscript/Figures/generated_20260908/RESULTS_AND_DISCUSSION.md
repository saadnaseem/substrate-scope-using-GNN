# Results and Discussion — three-organism analysis

Draft text for the manuscript, keyed to the nine figures in this directory.
Every number below was computed from the files in this repository by `prep.py`,
`figs.py`, `figs23.py` and `fig3.py` (archived here). Figures are named
`Fig{A,B,C}{1,2,3}` where A = *P. putida* KT2440, B = *E. coli* Nissle 1917,
C = *S. cerevisiae*.

---

## Results

### 3.1 Dataset composition, assay scope and label integrity differ systematically across the three organisms

**Figures A1, B1, C1.**

The three activity tables were assembled by different routes, and the resulting
datasets are not comparable in the way the published tables imply. We resolved every
compound name against the Biolog PM1–PM10 plate reference and canonicalised every
SMILES string with RDKit before counting.

**Assay scope (panels a–b).** The project scopes the prediction target to carbon
sources — Biolog PM1 (cat. 12111) and PM2A (cat. 12112), 190 unique carbon tests. Only
the *P. putida* table respects that scope. Of 271 rows with a parseable structure,
204 (75.3%) correspond to a well on a carbon plate and only 11 (4.1%) map exclusively
to a non-carbon plate. The *E. coli* table contains 209 carbon-plate compounds (73.4%)
but 66 rows (23.1%) that appear only on nitrogen, peptide or sulfur plates — PM3B, PM6
and PM8 dipeptides (Gly-Asp, Gly-Glu, Ala-Gly, Gly-Pro) and PM3B amines (ethanolamine,
β-phenylethylamine). The *S. cerevisiae* table is the extreme case: of 383 rows, 191
are PM1/PM2A carbon wells and 192 — a full 50.1% — are PM3B (nitrogen, 96 wells) and
PM4A (phosphorus/sulfur, 96 wells).

That matters because the plates do not measure the same thing and do not have the same
positive rate. In *S. cerevisiae* the prevalence is 0.158 on PM1 and 0.135 on PM2A but
0.458 on PM3B and 0.698 on PM4A — a spread of 0.563 across plates that were merged into
a single binary "growth" column. The frequently quoted *S. cerevisiae* prevalence of
0.363 is therefore an artefact of the merge; the true carbon-source prevalence is
approximately 0.15.

**Label provenance in *P. putida* (panels a–b of Figure A1).** The *P. putida* table is
in scope but has a different problem. Beyond the 204 carbon-plate wells and 11 off-scope
wells, 56 rows (20.7%) match no PM plate at all. These are literature- and
RB-TnSeq-derived additions — acetate, butyrate, propionate, succinate, valerate,
benzoate, *p*-coumarate, protocatechuate, vanillate, ferulate, vanillin, the C6–C14
fatty acids (hexanoic through myristic, oleic), the C3–C5 alcohols and diols, and the
lactams. Their prevalence is 55/56 = **0.982**, and the 11 off-scope rows are 11/11 =
**1.000**. The Biolog carbon wells, by contrast, are 82/204 = **0.402** positive.

The consequence is arithmetic: of 148 positives in the *P. putida* table, 82 (55%) come
from Biolog carbon wells and 66 (45%) come from a 67-row augmentation set that is 98.5%
positive. The dataset's stated near-balance (mean activity 0.546, described in the
manuscript as "balanced") is produced by appending an almost purely positive block to a
40%-positive assay.

**Structure-level integrity (panel d).** Canonicalisation collapses all three tables.
*P. putida*: 271 rows → 233 unique structures, with 35 duplicated structures spanning 73
rows and 7 structures carrying contradictory labels (14 rows, 5.2%). *E. coli*: 284 rows
→ 211 unique structures, 54 duplicated structures spanning 127 rows, and 28 structures
in label conflict (72 rows, 25.4%). *S. cerevisiae*: 363 rows → 296 unique structures, 53
duplicated, 25 in conflict (62 rows, 17.1%).

The mechanism is a name-to-structure resolution failure. Distinct Biolog compounds were
assigned identical SMILES: one pyranose string is shared by D-galactose, D-mannose,
L-glucose, α-D-glucose, sedoheptulosan, α-methyl-D-mannoside and β-methyl-D-galactoside;
D-mannitol, D-sorbitol and dulcitol collapse to one structure; and two assignments are
chemically impossible rather than merely stereochemically lossy — glycerol (C₃H₈O₃)
shares a SMILES with 2,3-butanediol (C₄H₁₀O₂), and D-aspartic acid is assigned alanine's
structure. In *P. putida* the same class of error appears once (adonitol and xylitol,
two different pentitols) alongside three harmless synonym pairs.

**Attrition (panel f).** Carried through to a scope-respecting, structurally unique set:
*P. putida* retains 174 of 271 rows (64%); *S. cerevisiae* retains 161 unique carbon
structures from 384 wells (42%), of which only **23 are positive** — a 14.3% prevalence
on 161 compounds.

**Chemical class composition (panel c)** is broadly similar across organisms — sugars and
polyols plus organic acids account for 60–66% of every library — but the class-conditional
prevalence is not. In *P. putida*, sugars and polyols are 18/89 = 20% positive while amino
acids are 40/49 = 82%; in *E. coli*, sugars are 0.58 positive. This is real biology
(*P. putida* is a notoriously poor sugar utiliser, lacking a functional Embden–Meyerhof–Parnas
pathway) and is the first genuinely interpretable signal in the data.

### 3.2 All three libraries are chemically diverse, but label source is chemically clustered

**Figures A2, B2, C2.**

**Diversity (panel d).** All three libraries are diverse rather than congeneric. Mean
pairwise ECFP4 Tanimoto similarity is 0.144 (*P. putida*), 0.134 (*E. coli*) and 0.121
(*S. cerevisiae*); the fraction of pairs exceeding T = 0.7 is 0.46%, 0.49% and 0.19%
respectively. Two principal components of the 2048-bit fingerprint space explain only
20.8%, 21.4% and 17.9% of variance, confirming that these libraries occupy a
high-dimensional space that 2-D projections compress heavily.

This is the strongest defence available against a generic leakage objection: these are
not analogue series, and a similarity-based method cannot succeed by trivially copying
near-neighbour labels.

**Label structure (panels a–b).** Neither PCA nor t-SNE shows a clean class boundary in
any organism. Growth and no-growth compounds are interspersed, with the one consistent
exception of a sugar/polyol lobe that is predominantly negative in *P. putida* and
*S. cerevisiae*.

**Provenance is chemically clustered (panel c).** Re-colouring the identical t-SNE
embedding by label source rather than by label reveals the central problem. In
*P. putida* the 56 augmentation compounds do not scatter through the embedding; they
occupy a coherent region — the short-chain acids, aromatic acids and alcohols — which is
precisely the region that panel b shows to be growth-dominated. Label source and
chemistry are not independent.

**The confound quantified (panel e).** Cross-tabulating prevalence by chemical class ×
label source makes the confounding explicit. In *P. putida*, aromatic compounds are 2/9 =
0.22 positive when the label comes from a Biolog carbon well, but 8/8 = 1.00 positive
when it comes from the augmentation set. Organic acids are 0.44 on plate and 1.00 in the
augmentation. "Other" (largely the alcohols and diols) is 0.17 on plate and 1.00 in the
augmentation. The same chemistry receives opposite label distributions depending only on
which source the row came from.

**Leakage in the published splits (panel f).** For the two organisms whose published
80/20 split files are recoverable, we canonicalised both sides and counted exact
structural matches. **21 of 57 *E. coli* test compounds (36.8%) and 25 of 73
*S. cerevisiae* test compounds (34.2%) are structurally identical to a compound in their
own training set.** Mean maximum Tanimoto similarity from test to train is 0.695 and
0.665. For *P. putida* no split file was saved, so this diagnostic cannot be run; panel f
instead shows why the Bemis–Murcko scaffold split degenerates for this chemistry — 187 of
271 compounds (69%) are acyclic and map to an empty scaffold, leaving only 33 non-empty
scaffold groups.

### 3.3 Predictive performance, and where the signal comes from

**Figures A3, B3, C3.** Full metrics in `_metrics_performance.csv`.

**P. putida (Figure A3).** Ten independent chemprop D-MPNN runs (seeds 0–9, each a fresh
random 80/10/10 split, `rdkit_2d_normalized` features, recovered from
`checkpoints_rdkit/*/test_scores.csv`) give held-out AUROC of **0.830 ± 0.050**
(mean ± SD), median 0.816, range **0.766–0.929**, 95% CI on the mean [0.794, 0.865]
(panel a). The single value of 0.86 reported in the manuscript sits at the 70th
percentile of this distribution and essentially at its upper confidence bound. The
seed-to-seed range of 0.162 AUROC exceeds every model-to-model difference the manuscript
reports.

Panel b decomposes the signal. A rule that knows nothing about chemistry and only
answers "did this row come from the augmentation set?" achieves **AUROC 0.719** (AUPRC
0.742 against a prevalence of 0.546). The held-out D-MPNN achieves 0.830. Predicting
in-sample on all 261 training compounds gives 0.897, and 0.845 when restricted to
Biolog carbon wells.

Panel c shows the model's behaviour directly: mean in-sample predicted probability is
**0.453** on Biolog carbon wells (n = 202), **0.793** on augmentation rows (n = 49) and
**0.850** on off-scope rows (n = 10). The model's output tracks label provenance.

Panel f compares observed prevalence with mean predicted probability by chemical class.
Agreement is close throughout (sugars 0.20 observed / 0.19 predicted; amino acids 0.80 /
0.76; fatty acids 0.87 / 0.91), which is what a well-fit in-sample model looks like — and
also what a model that has learned the class-to-provenance-to-label mapping looks like.

**E. coli (Figure B3).** On the published 80/20 split (n = 57, prevalence 0.614) the
D-MPNN reaches AUROC 0.760 and AUPRC 0.797, a lift of only **1.30×** over the prevalence
floor. Accuracy is 0.719, F1 0.765, MCC 0.419. Calibration is the poorest of the three
organisms (ECE 0.104, Brier 0.194), with the reliability curve sitting below the diagonal
across the mid-range — the model is systematically over-confident about growth. Score
separation is modest (Δmean = +0.174). Panel f shows the leakage: a vertical stack of 21
compounds at max Tanimoto = 1.0, of which a substantial fraction are nonetheless
predicted incorrectly, because their identical training twin carries the opposite label.

**S. cerevisiae (Figure C3).** On the published split (n = 73, prevalence 0.329) AUROC is
0.753 and AUPRC 0.616 — a 1.87× lift, the best relative lift of the three, which is
purely a consequence of the low prevalence. Calibration is the best of the three
(ECE 0.064, Brier 0.183). But the confusion matrix at threshold 0.5 recovers only 10 of
24 true positives (recall 0.417, F1 0.488, MCC 0.304): as a screening tool at the default
threshold this model misses 58% of usable substrates.

Critically, panel a also plots the scope-corrected result. When the dataset is rebuilt to
carbon-source wells only and evaluated on a scaffold split (fold 0, n = 31, prevalence
0.129), AUROC falls to **0.676** and AUPRC to **0.257** — a 1.99× lift over a much lower
floor, on a test set of 31 compounds containing 4 positives. The published 0.753/0.616
is not a carbon-source prediction result.

### 3.4 Cross-organism synthesis

| | *P. putida* | *E. coli* | *S. cerevisiae* |
|---|---|---|---|
| Rows (valid structure) | 271 | 284 | 363 |
| Unique canonical structures | 233 | 211 | 296 |
| Rows in label conflict | 14 (5.2%) | 72 (25.4%) | 62 (17.1%) |
| Off-scope (non-carbon) rows | 11 (4.1%) | 66 (23.1%) | 192 (50.1%) |
| Literature augmentation | 56 (20.7%), 98% positive | 10 (3.5%) | 0 |
| Carbon-plate prevalence | 0.402 | ~0.50 | ~0.15 |
| Reported prevalence | 0.54 | 0.50 | 0.37 |
| Mean pairwise Tanimoto | 0.144 | 0.134 | 0.121 |
| Test set identical to train | not recoverable | 36.8% | 34.2% |
| Published AUROC | 0.86 | 0.76 | 0.75 |
| Best-supported AUROC | 0.830 ± 0.050 (10 seeds) | 0.760 (leaky split) | 0.676 (carbon-only, scaffold) |
| Published AUPRC / prevalence | 0.87 / 0.54 | 0.80 / 0.61 | 0.60 / 0.37 |
| AUPRC lift over prevalence | — | 1.30× | 1.87× (0.99× → 1.99× carbon-only) |

The apparent ordering of performance — *P. putida* > *E. coli* ≈ *S. cerevisiae* — is
matched, rank for rank, by the ordering of data hygiene: 4% off-scope and 5% label
conflict for *P. putida*, 23% and 25% for *E. coli*, 50% and 17% for *S. cerevisiae*.

---

## Discussion

### The cross-organism gradient is confounded with data provenance, not established as phylogenetic

The manuscript's generalisation claim rests on a performance ordering across three
phylogenetically distant organisms. Our analysis shows that ordering co-varies exactly
with how cleanly each dataset was assembled. *P. putida*, the only table that respects
the carbon-source scope, performs best; *S. cerevisiae*, half of whose rows measure
nitrogen or phosphorus/sulfur utilisation, performs worst once corrected. Because scope
violation, label-conflict rate and performance move together across only three
organisms, the data cannot separate a biological explanation from a data-quality one.
The honest statement is that the current evidence does not distinguish them — not that
the model degrades with phylogenetic distance.

### Label provenance is an available shortcut, and the model's outputs are consistent with taking it

In *P. putida*, knowing only a row's source recovers AUROC 0.719 of the 0.830 the model
achieves. This is not by itself proof of a shortcut: the augmentation compounds were
chosen from the literature *because* they are known *P. putida* substrates, so they are
genuinely positive, and short-chain organic acids and β-ketoadipate-pathway aromatics
are genuinely catabolised. A model that ranks them highly may be right for the right
reason.

The difficulty is that the dataset makes the two explanations observationally
equivalent. Provenance predicts the label at 98.5% accuracy and is chemically clustered
(Figure A2c), so "learned carbon catabolism" and "learned which block of the spreadsheet
this row came from" produce the same predictions. The provenance-stratified output
distribution (0.45 vs 0.79, Figure A3c) is what both hypotheses predict. Resolving this
requires an experiment the current data cannot supply: evaluating on Biolog carbon wells
only, with augmentation compounds confined to training, and reporting performance
stratified by provenance. That evaluation is cheap and should precede any claim that the
model has learned chemistry rather than bookkeeping.

We note the effect is not hypothetical in the other direction either: restricting the
in-sample evaluation to carbon wells drops AUROC from 0.897 to 0.845, and the
scope-corrected *S. cerevisiae* rebuild drops AUROC from 0.753 to 0.676 and AUPRC from
0.616 to 0.257. In both cases the correction moves in the same direction.

### One third of the published test compounds are structurally identical to training compounds

The *E. coli* and *S. cerevisiae* splits place 36.8% and 34.2% of test compounds in the
training set as exact canonical structures. This is memorisation, not generalisation, and
it inflates the reported metrics. It arises from the same resolution failure that
produces the label conflicts: because seven different sugars share one SMILES string, a
random split will distribute copies of that string across train and test.

The two defects interact perversely. Leakage raises the metric by letting the model
recall a training answer; contradictory labels on the same structure cap it, because no
function of structure can satisfy both. The reported 0.76 and 0.75 are therefore neither
upper nor lower bounds — they are uninterpretable, and the direction of net bias cannot
be determined without rebuilding the tables.

### The scaffold split is not a leakage control for this chemistry

Bemis–Murcko decomposition assigns 69% of the *P. putida* library to the empty scaffold,
because sugars, straight-chain acids and amino acids are acyclic. Under the standard
convention that puts the largest scaffold group in training, the "held-out" set becomes
exclusively ring-containing — a chemically meaningful partition, but one that changes
what is being tested rather than making it harder. This is why the Tanimoto k-NN baseline
scores *higher* on the scaffold split (0.845) than on the random split (0.718): the
scaffold test set is accidentally easier. Reporting a scaffold-split number as a leakage
control would be misleading. Chemical-class holdout and a Tanimoto-threshold split are
the appropriate controls here, and the *S. cerevisiae* rebuild already implements both.

### Seed variance exceeds the effects being interpreted

Across ten random splits, *P. putida* held-out AUROC spans 0.766–0.929. Any claim that
rests on a difference smaller than ~0.16 AUROC — including the reported GNN-versus-AutoML
gap — is not resolvable from single-split point estimates at this sample size.
Repeated or nested cross-validation with interval estimates is not a refinement here; it
is the minimum required to make the comparison meaningful. The ten runs already exist in
`checkpoints_rdkit/`, so the distribution in Figure A3a can be reported immediately.

### Calibration is usable in two of three organisms

Expected calibration error is 0.064 (*S. cerevisiae*) and 0.104 (*E. coli*), with Brier
scores of 0.183 and 0.194. For a screening application the *S. cerevisiae* model's
probabilities are close to trustworthy, while the *E. coli* model is materially
over-confident about growth. No calibration curve exists yet for *P. putida* on a
held-out split; generating one is a one-command addition and belongs in the paper, since
a triage tool whose probabilities cannot be read as probabilities is of limited use.

### The default threshold is wrong for the stated use case

The *S. cerevisiae* model at threshold 0.5 recovers 10 of 24 positives. If the purpose is
to shortlist compounds worth bench time, recall at a controlled false-positive budget is
the operative metric, not accuracy, and the threshold should be tuned on a validation
split and reported. The same applies to *E. coli*, where precision and recall are
0.70/0.68 at the default.

### Limitations of this analysis

Four caveats bound what we have shown. First, the *P. putida* per-compound predictions
available to us come from a model trained on all 261 compounds, so the ROC, PR and
class-wise panels of Figure A3 are in-sample and optimistic by construction; only the
ten-seed distribution in panel a is a held-out estimate. Second, no split file was saved
for the *P. putida* run, so the identical-structure leakage diagnostic that we could run
for the other two organisms could not be run for the primary organism — this is a gap,
not a clean result. Third, the compound-name-to-plate mapping uses normalised string
matching against the PM reference; 56 *P. putida* names (20.6%) and 10 *E. coli* names
(3.5%) matched no plate, and while manual inspection indicates these are predominantly
RB-TnSeq and literature additions rather than mismatches, a small number may be encoding
failures. Fourth, the scope-corrected *S. cerevisiae* comparison rests on a single
scaffold fold with 31 test compounds and 4 positives; it establishes the direction of the
correction, not its magnitude.

### What follows

The *P. putida* arm is recoverable and is the paper. Its dataset respects the assay scope,
its label-conflict rate is 5% rather than 25%, and a ten-seed held-out distribution
already exists. What it needs is an evaluation that separates chemistry from provenance:
Biolog carbon wells as the test set, augmentation compounds restricted to training,
performance reported stratified by source, and the seed distribution shown rather than
a single favourable draw.

The *E. coli* and *S. cerevisiae* arms should not be reported as carbon-source prediction
results in their current form. Both require the label tables to be rebuilt — names
resolved deterministically against `(plate, well)` rather than by string, one structure
per compound enforced, off-scope plates dropped or modelled as separate tasks — before
their numbers mean anything. The *S. cerevisiae* rebuild in `analysis/sacc/` demonstrates
the procedure and shows what it costs: 384 wells reduce to 161 unique carbon structures
with 23 positives, which is a small but honest dataset.
