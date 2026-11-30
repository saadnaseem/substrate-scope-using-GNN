# template_biolog audit

Read-only audit of template_biolog outputs. Command: `python template_biolog/scripts/12_audit.py --pdf-text <Rev. E text> --recompute 6`

**36 pass, 0 fail, 7 notes.**

| check | result | statement |
|---|---|---|
| W1 | PASS | 960 wells: PM1-PM10, each plate A01-H12 exactly once |
| W2 | PASS | names equal the source plate map (inputs/pm_plate_maps.csv) except recorded errata |
| W3 | PASS | label_pdf matches the Rev. E PDF text at the same plate/well position (960 wells parsed; 950 identical after normalising, 10 differ only by text-extraction artefacts, similarity >= 0.85) |
| W4 | NOTE | opm names vs kit names (PM1-PM10): 960 wells compared, 39 differ by more than spelling (listed for eyeballing) |
| W5 | NOTE | ref names vs kit names (PM1-PM8): 768 wells compared, 9 differ by more than spelling (listed for eyeballing) |
| C1 | PASS | in-scope wells are exactly the PM1-PM8 test wells (755) |
| C2 | PASS | every in-scope well has exactly one compound row, and no other well has one |
| C3 | PASS | well_compound names equal the well names |
| C4 | PASS | every compound id used by a well exists, and every compound (642) is used |
| C5 | PASS | compounds.wells lists exactly the wells that point to it |
| C6 | PASS | every non-eligible compound (30) has a class and a reason |
| C7 | PASS | MORFEUS rows (612) = eligible structures (612), same keys |
| C8 | PASS | RDKit-2D rows (612) = eligible structures, same keys |
| C9 | NOTE | 720 of 755 in-scope wells have descriptors; the rest are polymer 15, inorganic 15, mixture 2, metal_complex 2, disputed_label 1 |
| S1 | PASS | all 612 eligible SMILES parse |
| S2 | PASS | stored InChIKey = InChIKey recomputed from the SMILES |
| S3 | PASS | stored formula and MW = recomputed |
| S4 | PASS | every structure is one fragment, net neutral or carrying only a permanent quaternary N+ (choline, thiamine) |
| S5 | PASS | one compound per structure (no two compound ids share an InChIKey) |
| S6 | PASS | labels marked D,L / racemic (13) leave a stereocentre undefined |
| S7 | PASS | free amino acids (29 structures) carry the D/L and identity their label says (checked against hand-written L references, CIP self-tested) |
| S8 | PASS | peptides (278): sequence, D/L and linkage read back from the structure equal the label |
| S10 | PASS | reducing sugars leave the anomeric centre undefined unless the label names α/β |
| S11 | NOTE | 16 structures carry more than one plate label (listed; each must be a synonym) |
| S12 | NOTE | 12 structures keep an undefined carbon stereocentre although the label does not say D,L (listed: commercial racemates or isomer mixtures; each reviewed with the user 2026-11-29, PLAN D-10) |
| S9 | NOTE | confidence grades: A 609, B 8, D 7; B/C/D rows are in out/review_queue.csv |
| M1 | PASS | 39 model features x 612 structures: no missing or infinite value |
| M2 | PASS | SASA area > 0 and volume > 0 |
| M3 | PASS | HOMO < LUMO and gap > 0 |
| M4 | PASS | buried volume fraction in (0, 1] |
| M5 | PASS | >= 1 xTB conformer, Boltzmann max weight in (0, 1] |
| M6 | PASS | xTB window 10 kcal/mol, max 50 conformers (manuscript settings) |
| M7 | PASS | ensemble SDs are never negative |
| M8 | PASS | for every row the pH 7 species, re-neutralised, is the compound's own structure (same connectivity and stereo) and the row SMILES equals compounds.csv |
| M9 | NOTE | SASA volume tracks heavy-atom count (log-log slope 0.73); 2 structures sit > 4 robust SD off the line (listed) |
| M10 | PASS | 134 reused rows carry exactly the manuscript checkpoint's ensemble and weights |
| M11 | PASS | 6 randomly chosen non-reused compounds recomputed from scratch reproduce the stored 18 descriptors (relative difference < 1e-3) |
| L1-ECOLI | PASS | ECOLI: labels.csv equals phenotypes.csv call for call (286 wells with a call; untested wells blank) |
| L1-SCEREVISIAE | PASS | SCEREVISIAE: labels.csv equals phenotypes.csv call for call (383 wells with a call; untested wells blank) |
| L2-ECOLI | PASS | ECOLI: the example workbook re-reads to the same labels |
| L2-SCEREVISIAE | PASS | SCEREVISIAE: the example workbook re-reads to the same labels |
| L3-biolog_pm_template | PASS | biolog_pm_template.xlsx: wells / compounds / morfeus_v2 / rdkit2d sheets equal the CSVs, growth_entry rows are the 960 wells in order |
| L3-example_ECOLI_SCEREVISIAE | PASS | example_ECOLI_SCEREVISIAE.xlsx: wells / compounds / morfeus_v2 / rdkit2d sheets equal the CSVs, growth_entry rows are the 960 wells in order |

## W2 · names equal the source plate map (inputs/pm_plate_maps.csv) except recorded errata

| plate_id | well | compound_src | compound | erratum |
|---|---|---|---|---|
| PM2A | E09 | Glycolic Acid | γ-Hydroxybutyric Acid | Rev. E prints 'Glycolic Acid'; corrected (biolog_pubs erratum) |

## W3 · label_pdf matches the Rev. E PDF text at the same plate/well position (960 wells parsed; 950 identical after normalising, 10 differ only by text-extraction artefacts, similarity >= 0.85)

| plate_id | well | label_pdf | pdf | sim |
|---|---|---|---|---|
| PM10 | A03 | Triethanolamine + Glutaric Acid, pH 4.5 | Triethanolamine + Glutaric Acid, pH | 0.97 |
| PM10 | A04 | Triethanolamine + Glutaric Acid, pH 5 | Triethanolamine + 4.5 Glutaric Acid, pH | 0.95 |
| PM10 | A05 | Triethanolamine + Glutaric Acid, pH 5.5 | Triethanolamine + 5 Glutaric Acid, pH | 0.95 |
| PM10 | A06 | Triethanolamine + Glutaric Acid, pH 6 | Triethanolamine + 5.5 Glutaric Acid, pH | 0.95 |
| PM10 | A07 | Triethanolamine + Glutaric Acid, pH 7 | Triethanolamine + 6 Glutaric Acid, pH | 0.97 |
| PM10 | A08 | Triethanolamine + Glutaric Acid, pH 8 | Triethanolamine + 7 Glutaric Acid, pH | 0.97 |
| PM10 | A09 | Triethanolamine + Glutaric Acid, pH 8.5 | Triethanolamine + 8 Glutaric Acid, pH | 0.95 |
| PM10 | A10 | Triethanolamine + Glutaric Acid, pH 9 | Triethanolamine + 8.5 Glutaric Acid, pH 9 | 0.97 |
| PM10 | A11 | Triethanolamine + Glutaric Acid, pH 9.5 | Triethanolamine + Glutaric Acid, pH | 0.97 |
| PM10 | A12 | Triethanolamine + Glutaric Acid, pH 10 | Triethanolamine + 9.5 Glutaric Acid, pH 10 | 0.97 |

## W4 · opm names vs kit names (PM1-PM10): 960 wells compared, 39 differ by more than spelling (listed for eyeballing)

| plate_id | well | compound | opm_name | sim |
|---|---|---|---|---|
| PM10 | E01 | nan | pH 9.5 | 0.0 |
| PM10 | B01 | nan | pH 4.5 | 0.0 |
| PM10 | A12 | Triethanolamine + Glutaric Acid | pH 10 | 0.06 |
| PM10 | A11 | Triethanolamine + Glutaric Acid | pH 9.5 | 0.06 |
| PM10 | A09 | Triethanolamine + Glutaric Acid | pH 8.5 | 0.06 |
| PM10 | A05 | Triethanolamine + Glutaric Acid | pH 5.5 | 0.06 |
| PM10 | A03 | Triethanolamine + Glutaric Acid | pH 4.5 | 0.06 |
| PM10 | A01 | Triethanolamine + Glutaric Acid | pH 3.5 | 0.06 |
| PM10 | A07 | Triethanolamine + Glutaric Acid | pH 7 | 0.07 |
| PM10 | A10 | Triethanolamine + Glutaric Acid | pH 9 | 0.07 |
| PM10 | A08 | Triethanolamine + Glutaric Acid | pH 8 | 0.07 |
| PM10 | A06 | Triethanolamine + Glutaric Acid | pH 6 | 0.07 |
| PM10 | A04 | Triethanolamine + Glutaric Acid | pH 5 | 0.07 |
| PM10 | A02 | Triethanolamine + Glutaric Acid | pH 4 | 0.07 |
| PM10 | H11 | X-PO4 | 5-Bromo-4-chloro-3-indolyl Phosphate | 0.12 |
| PM10 | H12 | X-SO4 | 5-Bromo-4-chloro-3-indolyl Sulfate | 0.12 |
| PM9 | C01 | KCl | Potassium Chloride + 6% NaCl | 0.16 |
| PM3B | G12 | α-Amino-N-Valeric Acid | L-Norvaline | 0.43 |
| PM1 | B10 | Formic Acid | Sodium Formate | 0.43 |
| PM10 | H01 | X-Caprylate | 5-Bromo-4-chloro-3-indolyl Caprylate | 0.45 |
| PM10 | H03 | X-β-D-Glucoside | 5-Bromo-4-chloro-3-indolyl b-D-Glucoside | 0.45 |
| PM10 | H10 | X-α-D-Mannoside | 5-Bromo-4-chloro-3-indolyl a-D-Mannoside | 0.45 |
| PM10 | H02 | X-α-D-Glucoside | 5-Bromo-4-chloro-3-indolyl a-D-Glucoside | 0.45 |
| PM1 | G01 | Glycyl-L-Glutamic Acid | Gly-Glu | 0.48 |
| PM1 | F01 | Glycyl-L-Aspartic Acid | Gly-Asp | 0.48 |
| PM10 | H07 | X-β-D-Glucuronide | 5-Bromo-4-chloro-3-indolyl b-D-Glucuronide | 0.5 |
| PM10 | H06 | X-α-D-Glucuronide | 5-Bromo-4-chloro-3-indolyl a-D-Glucuronide | 0.5 |
| PM10 | H05 | X-β-D-Galactoside | 5-Bromo-4-chloro-3-indolyl b-D-Galactoside | 0.5 |
| PM10 | H04 | X-α-D-Galactoside | 5-Bromo-4-chloro-3-indolyl a-D-Galactoside | 0.5 |
| PM9 | B01 | nan | 6% NaCl | 0.5 |
| PM5 | H04 | Caprylic Acid | Sodium Caprylate | 0.52 |
| PM4A | F09 | L-Cysteinyl-Glycine | Cys-Gly | 0.52 |
| PM4A | G09 | Glycyl-L-Methionine | Gly-Met | 0.52 |
| PM10 | H08 | X-β-D-Glucosaminide | 5-Bromo-4-chloro-3-indolyl b-D-Glucosaminide | 0.54 |
| PM1 | H12 | 2-Aminoethanol | Ethanolamine | 0.56 |
| PM8 | A02 | Positive Control: L-Glutamine | L-Glutamine | 0.57 |
| PM7 | A02 | Positive Control: L-Glutamine | L-Glutamine | 0.57 |
| PM10 | H09 | X-β-D-Galactosaminide | 5-Bromo-4-chloro-3-indolyl b-D-Galactosaminide | 0.57 |
| PM6 | A02 | Positive Control: L-Glutamine | L-Glutamine | 0.57 |

## W5 · ref names vs kit names (PM1-PM8): 768 wells compared, 9 differ by more than spelling (listed for eyeballing)

| plate_id | well | compound | ref_name | sim |
|---|---|---|---|---|
| PM1 | F01 | Glycyl-L-Aspartic Acid | Gly-Asp | 0.48 |
| PM1 | G01 | Glycyl-L-Glutamic Acid | Gly-Glu | 0.48 |
| PM5 | H05 | D,L-α-Lipoic Acid (oxidized form) | DL-Thioctic acid | 0.51 |
| PM4A | F09 | L-Cysteinyl-Glycine | Cys-Gly | 0.52 |
| PM4A | G09 | Glycyl-L-Methionine | Gly-Met | 0.52 |
| PM4A | F03 | Sodium thiophosphate | Thiosulfate | 0.53 |
| PM6 | A02 | Positive Control: L-Glutamine | L-Glutamine | 0.57 |
| PM7 | A02 | Positive Control: L-Glutamine | L-Glutamine | 0.57 |
| PM8 | A02 | Positive Control: L-Glutamine | L-Glutamine | 0.57 |

## S11 · 16 structures carry more than one plate label (listed; each must be a synonym)

| compound_id | all_names |
|---|---|
| PMC0002 | N-Acetyl-D-Glucosamine / N-Acetyl D-Glucosamine |
| PMC0018 | D,L-α-Glycerol-Phosphate / D,L-α-Glycerol Phosphate |
| PMC0054 | α-Hydroxy Butyric Acid / D,L-α-Hydroxy-Butyric Acid |
| PMC0058 | 2-Deoxy Adenosine / 2'-Deoxy Adenosine |
| PMC0060 | Glycyl-L-Aspartic Acid / Gly-Asp |
| PMC0072 | Glycyl-L-Glutamic Acid / Gly-Glu |
| PMC0077 | L-Alanyl-Glycine / Ala-Gly |
| PMC0084 | Glycyl-L-Proline / Gly-Pro |
| PMC0094 | Phenylethyl-amine / β-Phenylethyl-amine |
| PMC0095 | 2-Aminoethanol / Ethanolamine |
| PMC0140 | γ-Amino Butyric Acid / γ-Amino-N-Butyric Acid |
| PMC0141 | δ-Amino Valeric Acid / δ-Amino-N-Valeric Acid |
| PMC0174 | Hydroxy-L-Proline / trans-4-Hydroxy L-Proline |
| PMC0243 | Gly-Met / Glycyl-L-Methionine |
| PMC0305 | L-Cysteinyl-Glycine / Cys-Gly |
| PMC0313 | Glutathione / Glutathione (reduced form) |

## S12 · 12 structures keep an undefined carbon stereocentre although the label does not say D,L (listed: commercial racemates or isomer mixtures; each reviewed with the user 2026-11-29, PLAN D-10)

| compound_id | name | n_undefined_C | model_smiles |
|---|---|---|---|
| PMC0039 | 1,2-Propanediol | 1 | CC(O)CO |
| PMC0065 | Bromo Succinic Acid | 1 | O=C(O)CC(Br)C(=O)O |
| PMC0146 | Citramalic Acid | 1 | CC(O)(CC(=O)O)C(=O)O |
| PMC0150 | β-Hydroxy Butyric Acid | 1 | CC(O)CC(=O)O |
| PMC0159 | Oxalomalic Acid | 2 | O=C(O)C(=O)C(C(=O)O)C(O)C(=O)O |
| PMC0184 | Sec-Butylamine | 1 | CCC(C)N |
| PMC0188 | 2,3-Butanediol | 2 | CC(O)C(C)O |
| PMC0190 | 3-Hydroxy-2-Butanone | 1 | CC(=O)C(C)O |
| PMC0229 | Allantoin | 1 | NC(=O)NC1NC(=O)NC1=O |
| PMC0311 | Cystathionine | 2 | NC(CCSCC(N)C(=O)O)C(=O)O |
| PMC0312 | Lanthionine | 2 | NC(CSCC(N)C(=O)O)C(=O)O |
| PMC0339 | 2,6-Diaminopimelic acid | 2 | NC(CCCC(N)C(=O)O)C(=O)O |

## M9 · SASA volume tracks heavy-atom count (log-log slope 0.73); 2 structures sit > 4 robust SD off the line (listed)

| name | heavy_atoms | sasa_volume | z |
|---|---|---|---|
| Methylamine | 2.0 | 194.4869522641687 | 4.8 |
| Spermine | 14.0 | 774.1590057051345 | 4.1 |

## M11 · 6 randomly chosen non-reused compounds recomputed from scratch reproduce the stored 18 descriptors (relative difference < 1e-3)

- D-Arabinose · max relative difference 1.03e-15 · 
- β-Ala-Gly · max relative difference 6.90e-16 · 
- D-Galactose · max relative difference 8.38e-16 · 
- Met-Ala · max relative difference 1.49e-16 · 
- D-Cysteine · max relative difference 1.20e-16 · 
- Ala-Asn · max relative difference 1.14e-16 · 
