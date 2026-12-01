# Graphical abstract: specification

**Files**

| File | What it is |
|---|---|
| `graphical_abstract.svg` | Master file. Text is editable and each panel is its own `<g id="panel-…">` group. |
| `graphical_abstract.png` | 4,252 × 2,126 px, which is 600 dpi at 180 mm wide. |
| `graphical_abstract.pdf` | One page, 180 × 90 mm. |

**Producer.** `analysis/14_graphical_abstract.py` writes the SVG. The PNG and PDF are rendered from
it with headless Chrome:
- PNG: `render_page.html` at device scale 2.3622.
- PDF: `render_print.html`, printed to PDF.

**What it shows.** In one image: the workflow from Biolog well to prediction, the main *P. putida*
result, and the transfer of the pipeline to two further organisms.

---

## 1. Format and style

| Item | Specification |
|---|---|
| Size | 180 × 90 mm (2:1 landscape). SVG viewBox 0 0 1800 900, so 10 units = 1 mm. |
| Colour | Grayscale only. The script refuses to write any colour whose R, G and B differ. |
| Gray levels | `#1a1a1a` ink (headings, key numbers, test points); `#4d4d4d` body text and dark fills; `#808080` arrows and connectors; `#bfbfbf` mid fills and thin rules; `#ececec` panel backgrounds; `#ffffff` page and inner boxes. |
| Font | Arial / Helvetica (sans-serif). Headings 30 units (8.5 pt); labels 23 units (6.5 pt); smallest text 21.5 units (6.1 pt). Species names in italics. |
| Lines | 1.2–3 units (0.3–0.85 pt), round caps. No shadows, gradients or 3D effects. |
| Panels | Rounded rectangles (r = 16) on `#ececec`. Each has a numbered black disc and a bold title. |
| Flow | Left to right through panels 1→4, with gray arrows between panels. A full-width band (panel 5) carries the result to other organisms. |
| Encodings | Every encoding uses shape or fill, not colour. Wells: filled = grows, open = no growth. CV dots: filled = test, open = train. Random split: light gray disc with dark rim. Tanimoto-cluster split: small black dot. These two split markers are the same in panels 3 and 4. |

Layout (x positions in viewBox units; panel tops at y = 20; panel height 585):

| Panel | x range | Width |
|---|---|---|
| 1 Growth data | 20–350 | 330 |
| 2 Represent each molecule | 390–860 | 470 |
| 3 Train and test | 900–1350 | 450 |
| 4 Result · *P. putida* | 1390–1780 | 390 |
| 5 Same pipeline, other organisms | 20–1780, y 630–880 | 1760 |

---

## 2. Panel by panel

### Panel 1. Growth data
- **Subtitle:** "Biolog phenotype plates".
- **Plate graphic.** A white rounded rectangle with a 12 × 8 grid of wells (r = 8).
  - Filled `#4d4d4d` wells grow; open wells with a gray rim do not.
  - The fill pattern is illustrative: a fixed random draw with seed 7, about half filled. It is not
    the real plate map.
  - One well (row C, column 4) has a black ring. It marks the example compound.
- **Legend:** filled disc "grows", open disc "no growth".
- **Organism:** "*P. putida* KT2440" in bold, then "226 compounds · 112 grow".
  - Source: the training set, `input/analysis_table.csv` (226 rows; 112 with activity = 1).
- **Well name → structure:**
  - a boxed well name, "benzoic acid";
  - a small down-arrow;
  - "SMILES: O=C(O)c1ccccc1".
  - Benzoic acid is in the training set and supports growth (activity = 1). It is used as the
    example throughout panels 1–2.

### Panel 2. Represent each molecule
Two lanes, each in a white inner box.

**Top lane, "3D quantum chemistry · MORFEUS".** Three steps joined by arrows:
1. **Molecule.** Skeletal benzoate, the pH-7 species: aromatic ring with three inner double-bond
   lines, and a carboxylate drawn as C=O and C–O⁻. Caption: "pH 7 species (benzoate)".
2. **Conformer energy ladder.** A vertical energy axis labelled *E*.
   - Five solid black levels lie inside a bracket: the conformers kept within the 10 kcal/mol
     window.
   - Two dashed gray levels lie above it: conformers that were discarded.
   - Caption: "GFN2-xTB conformers".
   - Method behind it: ETKDGv3 conformers, MMFF94 optimisation, then GFN2-xTB in implicit water
     (ALPB), at most 50 conformers.
3. **Feature bars.** Ten vertical bars in alternating dark and mid gray, standing for the
   descriptor vector. Caption: "39 features (Boltzmann)".
   - These are the 39 Boltzmann-weighted MORFEUS/xTB features: means and SDs of 18 descriptors,
     plus 3 charge features.

**Bottom lane, "2D molecular graph · Chemprop".**
1. **Graph.** Benzoate drawn as a graph:
   - 7 carbon nodes (white discs) and 2 oxygen nodes (gray discs);
   - edges for the bonds;
   - two curved black arrows that show messages passing along bonds.
   - Caption: "message passing".
2. **Learned features.** An arrow leads to a vertical stack of eight shaded cells, the learned
   molecular vector. Caption: "learned features".
3. **RDKit descriptors.** "+" then five light bars. Caption: "RDKit 2D (optional)".
   - This is the 200 normalised RDKit 2D descriptors used by Chemprop + RDKit 2D.

### Panel 3. Train and test
- **Two model boxes:**
  - "Descriptors": SVM, Random forest, AutoML.
  - "Graph": Chemprop, Chemprop + RDKit.
- **Protocol line:** "5 × 5 repeated cross-validation", in bold.
- **Mini legend:** open dot "train", filled dot "test".
- **Two split diagrams.** Each white box holds four dashed ellipses. Each ellipse is a chemotype
  (structural cluster) containing five compounds.
  - **Random split.** Test compounds (filled) are scattered across all clusters.
    - Caption: light-gray split marker, "Random split", "mixed chemotypes".
  - **Cluster split.** One whole cluster is held out: its compounds are filled, and its ellipse is
    hatched with a dark outline.
    - Caption: black split marker, "Cluster split", "unseen chemotypes".
    - This is the Tanimoto-cluster split: ECFP4 average-linkage clusters cut at a Tanimoto distance
      of 0.65.

### Panel 4. Result · *P. putida*
- **Legend:**
  - light-gray disc with dark rim = "Random split";
  - black dot = "Tanimoto-cluster split".
- **Dumbbell chart of pooled AUROC.**
  - Rows: SVM, RF, AutoML, then a thin rule, then Chemprop and "+ RDKit 2D" (Chemprop + RDKit 2D).
  - Each row joins the random-split value to the cluster-split value with a gray line.
  - x-axis: 0.65–0.90, with ticks and dotted guides at 0.7, 0.8 and 0.9. Axis title "AUROC".
  - Values are read from `output/07_model_comparison/Table_2_model_performance.csv` (random →
    cluster):

| Model | Random | Cluster |
|---|---|---|
| SVM | 0.759 | 0.690 |
| RF | 0.811 | 0.713 |
| AutoML | 0.805 | 0.706 |
| Chemprop | 0.825 | 0.834 |
| Chemprop + RDKit 2D | 0.838 | 0.838 (markers coincide) |

- **Headline:** "Graph models keep their accuracy on unseen chemotypes", in bold over three lines.
- **Footnote:** "Descriptor models lose 0.07–0.10". This is the AUROC drop from random to cluster
  split, computed from Table 2.

### Panel 5 (band). Same pipeline, other organisms
- **Icons:**
  - a budding yeast cell: mid-gray ellipse with a bud and a nucleus;
  - a rod-shaped bacterium: white rounded rod with a wavy flagellum.
- **Organisms:** "*S. cerevisiae* S288c" and "*E. coli* Nissle 1917", then:
  - "New input: growth calls only";
  - "Descriptors reused per compound". 84 of the 427 cross-organism structures were reused from
    *P. putida*.
- **Arrow, then the cross-organism result:**
  - "AUROC up to **0.74**". This is the highest Chemprop random-split AUROC in
    `output/10_cross_organism/Table_3_cross_organism.csv` (S. cerevisiae, all plates). The script
    reads it from the table.
  - "Best model: Chemprop, both organisms".
  - "Plate-only baseline as control".
- **Arrow, then the ranked-list icon:** five rows, each a small open dot (a compound) and a bar of
  decreasing length and gray level (a prediction score). Text:
  - "Rank new compounds before bench work", in bold;
  - "rhizosphere exudates, waste-stream compounds".

---

## 3. Checks done

- **Grayscale.** All six colours in the SVG are pure gray. In the rendered PNG, the maximum R/G/B
  channel difference is 0.
- **Numbers.** All are read from Table 2 or Table 3 at build time. The 226 / 112 counts match the
  training table.
- **Readability.**
  - Viewed at full size and at 30% size: headings and the panel flow stay legible.
  - The smallest text is 6.1 pt at 180 mm wide. If a journal shows the image smaller than about
    120 mm wide, cut the captions rather than shrink the font.
- **Overlaps.** No text overlaps a shape or crosses a box edge. Checked on the 600-dpi render.
- **Chemistry.** The benzoate is drawn as the pH-7 carboxylate. Its C=O double bond is drawn as two
  parallel lines.

## 4. Editing notes

- **Text.** Change any text by editing the string in `analysis/14_graphical_abstract.py` and
  rerunning it. Alternatively, edit the SVG directly: each `<text>` element is plain text.
- **Journal size.** For a different aspect ratio, change `W`, `H` and the panel x positions in
  section 1. Every element is placed relative to its panel's `x0`.
- **Text to cut if space is tight**, in this order:
  - the panel 4 footnote;
  - the panel 5 grey sub-lines;
  - the "(optional)" and "(benzoate)" captions.
- **The 0.74 value.** For yeast across all plates, a plate-only baseline scores 0.77 (Table 3). The
  line "Plate-only baseline as control" signals this. If a reviewer asks, the full comparison is in
  Table 3.

## 5. Caption

Many journals (e.g. ACS, Cell Press) print graphical abstracts without a caption. Use the short
version where a caption or alt text is allowed, and the full version for a cover letter, preprint or
SI.

**Short version.** Workflow from Biolog growth data to structure-based growth prediction. Graph
models (Chemprop) keep their accuracy on unseen chemotypes, where 3D-descriptor models lose
0.07–0.10 AUROC. The same pipeline transfers to *S. cerevisiae* and *E. coli* Nissle 1917.

**Full version.** Predicting which compounds a microbe can grow on from molecular structure alone.
(1) Growth calls from Biolog phenotype plates for *Pseudomonas putida* KT2440: 226 compounds, 112 of
which support growth. Each well name is resolved to a structure (SMILES). (2) Each molecule is
represented in two ways. The first is 39 Boltzmann-weighted 3D descriptors, computed with MORFEUS
from GFN2-xTB conformer ensembles of the pH 7 species. The second is a 2D molecular graph for
Chemprop message passing, optionally combined with 200 RDKit 2D descriptors. (3) Three descriptor
models (SVM, random forest, AutoML) and two graph models (Chemprop, Chemprop + RDKit) are evaluated
by 5 × 5 repeated cross-validation on two splits: a random split, and a Tanimoto-cluster split that
holds out whole chemotypes. (4) For *P. putida*, descriptor models lose 0.07–0.10 AUROC on unseen
chemotypes, while the graph models stay at 0.82–0.84 on both splits. Gray discs show random-split
AUROC; black dots show cluster-split AUROC. (5) Given only new growth calls, the same pipeline
transfers to *Saccharomyces cerevisiae* S288c and *Escherichia coli* Nissle 1917. Cross-validated
AUROC reaches 0.74, and Chemprop is the best model for both organisms. A plate-only baseline
controls for accuracy that comes from plate membership rather than chemistry. Trained models can
rank untested compounds, such as rhizosphere exudates and waste-stream compounds, before bench work.
In panels 1 and 3, filled symbols mark growth and test compounds.
