# Saccharomyces cerevisiae substrate prediction — results summary

> Run date: 2026-09-08 · Organism: *S. cerevisiae* S288c · Source: Nat Commun 10:3586,
> Supplementary Data 1 (DOI 10.1038/s41467-019-11581-3)
> Every number below cites the CSV it came from. Regenerate everything with the commands in §9.
> Governing specs: `sdd/specs/021`–`028`.

---

## 1. Headline

**The published *S. cerevisiae* result (AUROC 0.75, AUPRC 0.60) is confounded and should not be
reported as evidence of structure-based carbon-source prediction.** A classifier given *only*
which Biolog plate a compound came from — and no molecular information whatsoever — reaches
**AUROC 0.767 (95% CI 0.703–0.823)**, which contains the published 0.753. On the same merged
target the re-run D-MPNN reaches only 0.725 (random split) and 0.695 (scaffold split), i.e.
**worse than the plate prior on every split.**

**The underlying task is not hopeless.** Restricted to carbon sources alone — the scope the
project's own mission declares — a weak but genuinely reproducible signal survives every split
type: **AUROC ≈ 0.74 (CI lower bound above 0.5) and AUPRC 2–3× the 0.128 chance level.** It is
just much smaller than 0.75 suggested, and no model beats a Tanimoto nearest-neighbour baseline.

**The defect is specific to *S. cerevisiae*.** The same probe applied to *P. putida* and
*E. coli* does **not** explain their published numbers (gaps of +0.18 and +0.21 AUROC remain).
The manuscript's headline organism is not affected by this failure mode.

---

## 2. What was actually trained — the root cause

`analysis/sacc/out/labels_sacc.csv`, `manifest_01.json` · figure **F1**

The source workbook holds **four different Biolog plates measuring three different nutrient
phenotypes**, and all four were merged into one `Activity` column:

| Plate | Nutrient category | wells | positives | **prevalence** |
|---|---|---|---|---|
| PM1 | Carbon | 95 | 15 | 0.158 |
| PM2A | Carbon | 96 | 13 | 0.135 |
| PM3B | Nitrogen | 96 | 44 | 0.458 |
| PM4A | Phosphorus / Sulfur | 96 | 67 | **0.698** |
| **pooled** | — | **383** | **139** | **0.363** |

Prevalence differs **5-fold** between PM2A and PM4A. Because plate membership is close to
perfectly readable from structure — a phosphate group means PM4A, an amino acid means PM3B — a
structure-only model can infer the plate and inherit its prevalence without learning any biology.

**This is confirmed to be what the manuscript reports.** Table 3's *S. cerevisiae* column gives
"Training data 363" and "Average activity 0.37" — exactly the merged four-plate row count and
prevalence. It is not a scoping ambiguity; the reported column is the merged target.

Two direct consequences:

- **The target is not a function of the molecule.** 25 structures carry *both* labels; 84% of
  those span more than one nutrient category. L-glutamine, L-leucine, L-alanine, glycine and
  L-proline are each simultaneously a 0 and a 1 — poor carbon sources, good nitrogen sources.
- **Half the training table is out of scope.** 192 of 383 rows are nitrogen or phosphorus/sulfur
  wells, which `sdd/product/mission.md` §9 explicitly excludes.

The model's own predictions show the confound directly (figure **F10**, panel C): mean predicted
probability tracks each plate's observed prevalence almost exactly — carbon 0.283 predicted vs
0.229 observed; P/S 0.567 predicted vs 0.611 observed.

---

## 3. The published evaluation

`pipeline/biolog_data_V9_saccromyces_09242025 copy/` · figures **F3**, **F10**

| Property | Value | Source |
|---|---|---|
| Reported AUROC / AUPRC | 0.753 / 0.605 | `performance_results.txt` |
| **Bootstrap 95% CI (never reported)** | **AUROC [0.629, 0.856]**, AUPRC [0.428, 0.797] | recomputed from `test_20_results_rdkit.csv` |
| Test set | 73 compounds, 24 positives | `activity_20.csv` |
| Split | single 80/20, **unseeded** | `data_analysis_V2.ipynb` cells 7–8: `df.sample(frac=1)` and `df.sample(frac=0.8)` with no `random_state` |
| **Identical-structure leakage** | **27 of 73 test compounds (37.0%)** have a Tanimoto-1.00 twin in training | recomputed |
| Near-analogue leakage (T ≥ 0.7) | 46.6% | recomputed |
| Ensemble | seeds 0–9, i.e. **10** models | `checkpoints_rdkit/0…9/args.json` — the methods text says 5 |
| Architecture | depth 3, dropout 0.05, hidden 1500, FFN 3×1500, batch 50, 30 epochs, `rdkit_2d_normalized`, CPU | `hyperparameters.json`, `args.json` |

Three separate reproducibility defects: the split cannot be regenerated (unseeded), the CI the
methods section promises was never reported, and the stated ensemble size does not match the
shipped checkpoints.

---

## 4. Corrected evaluation

Three dataset variants (`03_splits.py`), three split types, seven models, 5-fold pooled
out-of-fold metrics with 2,000-sample bootstrap CIs. Every model consumes the **identical**
committed fold assignment. `metrics_all_models.csv`.

### 4a. The merged target — the confound, demonstrated

n = 271 structures, prevalence 0.365. Figure **F4**.

| Model | AUROC random | AUROC scaffold | AUROC class | AUPRC scaffold |
|---|---|---|---|---|
| **plate prior — no molecular input at all** | **0.767** [0.703, 0.823] | **0.762** [0.700, 0.819] | **0.704** | 0.603 |
| heteroatom counts (P, S, N, size) | 0.745 | 0.719 | 0.556 | 0.644 |
| Tanimoto 1-NN | 0.555 | 0.575 | 0.461 | 0.419 |
| ECFP4 + logistic | 0.746 | 0.744 | 0.497 | 0.619 |
| ECFP4 + GBM | 0.799 | 0.770 | 0.533 | 0.636 |
| RDKit-2D + GBM *(feature-matched to the D-MPNN)* | 0.772 | 0.731 | 0.642 | 0.651 |
| **D-MPNN (chemprop, re-run)** | **0.725** | **0.695** | **0.536** | 0.615 |
| *published D-MPNN* | *0.753* | — | — | *0.605* |

Read the first and last rows together. **The plate prior beats the D-MPNN on all three splits**,
and its CI contains the published number. Four integers (heteroatom counts) get within 0.02 of
the plate prior. Nothing here evidences learned chemistry.

### 4b. Carbon sources only — the real task

n = 156 structures, **20 positives**, prevalence 0.128. Figure **F5**.

| Model | AUROC random | AUROC scaffold | AUROC class | AUPRC scaffold (chance 0.128) |
|---|---|---|---|---|
| heteroatom counts | 0.604 | 0.547 | 0.558 | 0.143 |
| Tanimoto 1-NN | 0.725 | 0.710 | 0.708 | 0.241 |
| **ECFP4 + logistic** | **0.739** [0.625, 0.845] | **0.741** [0.626, 0.848] | **0.748** [0.603, 0.871] | **0.280** [0.172, 0.491] |
| ECFP4 + GBM | 0.622 | 0.590 | 0.651 | 0.170 |
| RDKit-2D + GBM | 0.742 | 0.695 | 0.669 | 0.255 |
| D-MPNN (re-run, 1 seed/fold) | 0.571 | 0.769 | 0.672 | 0.267 |

Four things to take from this table.

1. **The signal is real.** ECFP4 + logistic holds ≈ 0.74 across random, scaffold **and**
   chemical-class holdout, with the CI lower bound above 0.5 in all three. Leakage control does
   not destroy it — which is a genuinely positive result and stronger than expected.
2. **The signal is weak.** AUPRC 0.24–0.37 against a 0.128 chance level is a 2–3× lift. Useful
   for triage, not for a confident individual call.
3. **No model beats similarity.** Tanimoto 1-NN's CI overlaps every learned model's. At 20
   positives, model ranking is not supportable — the manuscript's "GNNs beat descriptors" claim
   cannot be tested on this organism.
4. **The D-MPNN is unstable here**, swinging 0.571 → 0.769 across split types and collapsing to
   0.47–0.54 on the stricter `carbon_only_strict` variant. See the caveat in §6.

### 4c. Leakage control worked

`leakage_report.csv` · figure **F3**

| Split | fraction of held-out compounds with an **identical** training structure |
|---|---|
| published 80/20 partition | **0.370** |
| random 5-fold (this work) | 0.103 |
| **scaffold 5-fold** | **0.000** |
| **chemical-class 5-fold** | **0.000** |

---

## 5. Data-quality findings

### 5a. SMILES resolution has real chemical errors
`audit_resolver_errors.csv` · spec 025. **15 of 296 structures (5.1%)** are shared by
chemically distinct compounds. The resolver (`sonar-pro`) reported confidence 0.9 for all of them:

- `D-Serine | L-Homoserine | L-Serine` — three different compounds, one SMILES
- `L-Leucine | L-Valine` — differ by a methylene
- `D-Galactose | L-Glucose | α-D-Glucose` — different hexoses
- `Adonitol | L-Arabitol | Xylitol` — three different pentitols
- `D-Mannitol | D-Sorbitol | Dulcitol`, `D-Alanine | L-Alanine`, `D-/L-Glutamic Acid`,
  `L-Methionine | S-Methyl-L-Cysteine`

The `carbon_only_strict` variant excludes these, so a headline can be reported without waiting
for adjudication — at the cost of dropping to 18 positives.

### 5b. Attrition
`attrition_sacc.csv` · figure **F2**

384 wells → 383 in the resolved table → 363 with a SMILES → **191 carbon wells** → 178 with a
SMILES → **161 unique structures → 156 after dropping label conflicts → 20 positives.**

The binding constraint is **positives**, not compounds.

### 5c. Cross-organism check — the defect is *S. cerevisiae*-specific
`cross_organism_verdict.csv` · spec 027

| Organism | carbon n | carbon prevalence | off-scope frac | **group-prior AUROC** | published | gap | **confounded** |
|---|---|---|---|---|---|---|---|
| *P. putida* KT2440 | 191 | 0.419 | 0.298 | 0.684 | 0.86 | **+0.176** | **No** |
| *E. coli* Nissle 1917 | 181 | 0.492 | 0.367 | 0.537 | 0.75 | **+0.213** | **No** |
| *S. cerevisiae* S288c | 191 | **0.147** | **0.501** | **0.766** | 0.75 | **−0.016** | **Yes** |

The confound's strength depends on how far the groups' prevalences diverge, not on whether a
merge happened. All three tables merge groups; only *S. cerevisiae* has a group (carbon, 0.147)
far from the others. **The manuscript's headline *P. putida* result is not affected by this.**

Two items still open on the other organisms:
- ***P. putida*'s 73 RB-TnSeq compounds sit at 0.849 prevalence against 0.419 for its Biolog
  carbon wells** — a 2× evidence-type gap on 27% of rows. This is the same *family* of confound
  and is the highest-value unrun check on the headline number (spec 027 TG-04).
- ***E. coli* still carries 53 nitrogen rows** that violate the carbon-only scope, and 28
  contradictory-label structures of 211.

---

## 6. Caveats on this work

Stated plainly, because they bound what the tables above support.

1. **The D-MPNN used one seed per fold, not the original 10-seed ensemble** (ADR-010). 45 folds
   × 10 seeds is ~10 h CPU. The single-seed D-MPNN numbers in §4b are therefore **noisy and
   probably pessimistic**; the swing from 0.571 to 0.769 across split types is seed/fold
   variance, not a property of the split. **The D-MPNN should not be ranked against the
   baselines from this run.** The confound conclusion in §4a does not depend on it — the plate
   prior beats the D-MPNN's best case and matches the published ensemble number.
2. **A defect in my own class-split code was found and fixed mid-run.** The chemical-class
   SMARTS were comma-joined and then split on `,`, which shredded every in-bracket OR
   (`[OX1H0-,OX2H1]`) into invalid patterns that silently never matched. Only 5 of 12 classes
   fired, `polyol` + `alcohol` absorbed 130 of 156 compounds, and the class split degenerated to
   fold sizes 4–67 with three folds holding zero positives. After the fix: 12 classes,
   fold-size ratio 1.8, no empty folds. **All class-split numbers here are post-fix.** Random
   and scaffold fold assignments were verified byte-identical across the fix, so those were
   unaffected. This is exactly what spec 028's negative tests exist to catch automatically.
3. **The 20-positive carbon set cannot support model ranking.** Every CI in §4b is ~0.2 wide.
4. **The binarisation is inherited, not re-derived.** Supplementary Data 1 publishes colour-coded
   calls, not OD values, so no threshold sensitivity analysis is possible for this organism.
5. **The `carbon_only_strict` D-MPNN collapse (0.47–0.54)** may be the seed variance of item 1
   rather than a real effect of removing 12 structures. Unresolved.
6. **Nothing here is under version control.** Eight scripts, three tables and ten figures exist
   only in a Google Drive folder with no history.

---

## 7. Figures

`analysis/sacc/figures/` — PNG (300 dpi) + PDF, colourblind-safe, captions in
`figure_manifest.json`. Regenerate: `python analysis/sacc/scripts/06_figures.py`.

| Figure | Shows | Suggested use |
|---|---|---|
| **F1** `plate_confound` | prevalence by plate + the contradictory-label examples | **main text** — the root cause in one panel |
| F2 `attrition` | 384 wells → 20 positives | supplementary |
| F3 `leakage` | leakage by split type vs the published 37% | supplementary (or main, beside F4) |
| **F4** `confound_vs_models` | plate prior vs all 7 models, both metrics, 3 splits, CIs | **main text** — the correction |
| **F5** `carbon_only` | the mission-scope result across three splits | **main text** — the defensible result |
| F6 `roc_pr_curves` | pooled OOF ROC + PR, scaffold split, chance line | supplementary |
| F7 `calibration` | reliability curves + ECE | supplementary |
| F8 `applicability_domain` | max training Tanimoto; AUROC in/out of a T ≥ 0.4 domain | supplementary |
| F9 `chemical_space` | ECFP4 PCA by plate, then by carbon activity | supplementary — shows the plates are separable |
| F10 `published_reproduction` | the published result + its missing CI + plate-tracking | supplementary — the audit trail |

---

## 8. How to make this better

Ranked by value per unit of effort.

**Do first — cheap and decisive**
1. **`git init`.** Nothing else on this list is safe without it. (roadmap F0.1)
2. **Run spec 027 TG-04**: the Biolog↔RB-TnSeq evidence probe for *P. putida*. One script,
   answers whether the headline number has a confound of its own.
3. **Adopt `carbon_only` as the reported *S. cerevisiae* target** and report §4b, not §4a.
4. **Report the bootstrap CIs the methods section already promises.** They exist; Table 3
   omits them.
5. **Add the two negative tests** that would have caught this session's defects (spec 028
   TG-02): SMARTS compile-and-coverage, and split-file row alignment.

**Do next — moderate effort, materially better science**
6. **Re-run the D-MPNN as a 10-seed ensemble per fold** (~10 h CPU) so it can be fairly ranked.
   Until then it cannot be compared to the baselines.
7. **Adjudicate the 15 mis-resolved structures** against PubChem/ChEBI (spec 025 TG-05). The
   only step that cannot be automated.
8. **Recover positional provenance for *E. coli* and *P. putida*** (spec 027 TG-02), which turns
   §5c's lower bounds into exact off-scope counts. Both sources have compound-name columns, so
   this is feasible.
9. **Nested CV with an equal, reported tuning budget for every model.** The current comparison
   freezes hyperparameters, which is fair but leaves "was the GNN under-tuned?" open.
10. **Repeat the 5-fold CV over 10 seeds** to put an interval on the split choice itself, not
    just on the sample.

**Structural improvements to the modelling**
11. **Multi-task D-MPNN with carbon / nitrogen / P-S heads.** This is the *right* use of the
    four-plate data: it uses all 363 rows instead of 156, and it makes the nutrient category an
    explicit output rather than a hidden confound. Deferred only because 20 carbon positives
    remain the binding constraint (spec 022 plan §"Not now").
12. **Pool the three organisms with an organism indicator.** Quadruples n. The objection is that
    organism is exactly what a structure-only model cannot see — but with an explicit indicator
    it becomes a feature rather than a confound.
13. **Class-imbalance handling.** Nothing in the current setup addresses 12.8% prevalence: no
    `--class_balance`, no focal loss, no threshold optimisation on a validation fold. The
    original notebook picked a 0.22 threshold by hand in `binary_result.ipynb`.
14. **Report at a fixed operating point too.** For triage, precision@k matters more than AUROC.
    `eval_V1.ipynb` already has the F1-vs-threshold sweep; make it a committed figure.
15. **Get more positives.** 20 is the ceiling on everything above. `pm_mining/` already
    harvests published PM data — that pipeline is the highest-leverage way to raise n.

**What not to bother with**
- Larger GNNs or pretrained molecular embeddings (ChemBERTa, MolFormer). At 20 positives an
  ECFP4 + logistic regression already matches everything tried; capacity is not the constraint.

---

## 9. Reproducing this

```bash
# 1. build the modelling environment (chemprop 1.7.1 needs Python <= 3.12)
uv venv --python 3.12 .venv
VIRTUAL_ENV=.venv uv pip install "rdkit==2025.3.3" torch "numpy<2" pandas scikit-learn \
    scipy matplotlib seaborn openpyxl descriptastorus typed-argument-parser \
    tensorboardX tqdm pandas-flavor hyperopt
VIRTUAL_ENV=.venv uv pip install --no-deps \
    "pipeline/biolog_data_V9_saccromyces_09242025 copy/chemprop"

# 2. the pipeline, in order
python analysis/sacc/scripts/01_build_label_table.py      # ~3 s
python analysis/sacc/scripts/02_audit_labels.py           # exits 1 by design: A1/A2/A4 fail
python analysis/sacc/scripts/03_splits.py                 # ~35 s
python analysis/sacc/scripts/04_benchmark_baselines.py    # ~15 min
python analysis/sacc/scripts/05_benchmark_dmpnn.py --epochs 30   # ~45 min, 45 folds, CPU
python analysis/sacc/scripts/08_cross_organism_probe.py   # ~12 s
python analysis/sacc/scripts/06_figures.py                # ~60 s
```

`02_audit_labels.py` exits non-zero on purpose: checks A1 (contradictory labels), A2 (resolver
errors) and A4 (off-scope rows) are *findings about the data*, and they stay red until specs
022 and 025 close them.

### Outputs

| File | Contents |
|---|---|
| `out/labels_sacc.csv` | 383 rows, one per (plate, well), full provenance |
| `out/attrition_sacc.csv` | the 9-stage reduction flow |
| `out/audit_sacc.json`, `audit_label_conflicts.csv`, `audit_resolver_errors.csv` | integrity verdicts and work lists |
| `out/dataset_{merged_as_published,carbon_only,carbon_only_strict}.csv` | modelling tables |
| `out/splits_*_{random,scaffold,class}.csv` + `splits_manifest.json` | 9 hashed fold assignments, seed 20260908 |
| `out/leakage_report.csv` | per-fold max-Tanimoto statistics |
| `out/metrics_all_models.csv` | **the results table** — 60 rows, all with CIs |
| `out/oof_baselines.csv`, `oof_dmpnn.csv` | per-compound out-of-fold predictions |
| `out/cross_organism_{probe,verdict}.csv` | the three-organism comparison |
| `figures/F1…F10.{png,pdf}` + `figure_manifest.json` | the figure set |

---

## 10. Open questions for the user

| # | Question | Blocks |
|---|---|---|
| 1 | **Was the four-plate merge deliberate?** If the intent was "can yeast metabolise this at all, by any route", that is a legitimate target — but it needs its own name, its own prevalence table and a plate-prior comparator. It is not carbon-source utilization. | spec 022 approval |
| 2 | Given 20 carbon positives, should *S. cerevisiae* be reported as a **result** or as a **limitations / transfer-bound** subsection? | the manuscript's structure |
| 3 | Headline variant: `carbon_only` (20 positives, includes 12 known-mis-resolved structures) or `carbon_only_strict` (18 positives, excludes them)? | specs 024, 026 |
| 4 | Is the ~10 h CPU cost of the 10-seed D-MPNN ensemble acceptable? Without it the D-MPNN cannot be fairly ranked. | §4b's model comparison |
| 5 | Who adjudicates the 15 mis-resolved structures? | `carbon_only_strict` |
| 6 | Authoritative *P. putida* compound count — 220 (Table 3), 261 (file), 233 (unique structures), 272 (raw workbook) or 265 (earlier text)? Five values, none agreeing. | spec 027 TG-05 |
| 7 | Should `nitrogen_only` and `ps_only` be modelled as separate targets? Each has more positives (44, 65) than carbon does. | scope |
| 8 | `git init` now? | everything |
