# Verdict — does the published *S. cerevisiae* result stand?

> Status: **provisional pending the 10-seed D-MPNN ensemble (spec 024 TG-07)**
> Date: 2026-09-08 · Serves: spec 022 FR-011, spec 024 FR-012, spec 026 FR-009
> Evidence: `analysis/sacc/out/metrics_all_models.csv`, `leakage_report.csv`,
> `cross_organism_verdict.csv` · Figures: F1, F4, F5, F10

---

## The verdict

**SUPERSEDED.** The published *S. cerevisiae* numbers — AUROC 0.75, AUPRC 0.60 — are not
withdrawn as arithmetic; they are reproducible from the stored predictions. They are superseded
as *evidence*, because they were measured on a target that merges four Biolog plates with
5-fold different prevalences, and a comparator that never sees a molecule matches them.

The claim that must change is not "the number is wrong" but **"the number does not measure
carbon-source prediction."**

### The comparison that decides it

| | AUROC | 95% CI |
|---|---|---|
| Published D-MPNN (10-seed ensemble, single unseeded 80/20 split) | 0.753 | **[0.629, 0.856]** — never reported |
| **Plate prior — predicts each compound's source-plate prevalence, no molecular input** | **0.767** | **[0.703, 0.823]** |
| D-MPNN re-run on the identical merged target, scaffold split, 1 seed/fold | 0.695 | — |
| D-MPNN re-run, random split | 0.725 | — |
| Heteroatom counts (P, S, N, heavy atoms) — four integers | 0.745 | — |

The published point estimate lies **inside** the plate prior's confidence interval, and *below*
its point estimate. Spec 022 FR-009's condition — "if plate_prior attains an AUROC point
estimate within the 95% CI of the best structural model on the same split, record the result as
confounded" — is met, so the result is recorded as **confounded**.

### Why the confound exists

`labels_sacc.csv`, figure F1. The source workbook holds four plates measuring three phenotypes,
merged into one `Activity` column:

| Plate | Category | n | prevalence |
|---|---|---|---|
| PM1 | Carbon | 95 | 0.158 |
| PM2A | Carbon | 96 | 0.135 |
| PM3B | Nitrogen | 96 | 0.458 |
| PM4A | Phosphorus / Sulfur | 96 | **0.698** |

Plate membership is near-perfectly inferable from structure — a phosphate means PM4A, an amino
acid means PM3B — so a structure-only model can read off the plate and inherit its prevalence.
Figure F10 panel C shows the published model doing exactly that: its mean predicted probability
tracks each plate's observed prevalence (carbon 0.283 vs 0.229; P/S 0.567 vs 0.611).

**This is confirmed to be the reported target, not a scoping ambiguity.** Manuscript Table 3
gives the *S. cerevisiae* column as "Training data 363, Average activity 0.37" — exactly the
merged four-plate row count and prevalence.

### Three aggravating factors

1. **Leakage.** 27 of 73 test compounds (37.0%) have a Tanimoto-1.00 twin in training; 46.6%
   sit at T ≥ 0.7.
2. **The split is unreproducible.** `data_analysis_V2.ipynb` cells 7–8 call `df.sample(frac=1)`
   and `df.sample(frac=0.8)` with no `random_state`.
3. **The target is not a function of the molecule.** 25 structures carry both labels; 84% of
   those span more than one nutrient category.

---

## What replaces it

Restricted to carbon sources (PM1 + PM2A), deduplicated, contradictory labels dropped:
**n = 156 structures, 20 positives, prevalence 0.128.** Figure F5.

| Model | AUROC scaffold | 95% CI | AUPRC scaffold | 95% CI | chance |
|---|---|---|---|---|---|
| **ECFP4 + logistic** | **0.741** | [0.626, 0.848] | **0.280** | [0.172, 0.491] | 0.128 |
| Tanimoto 1-NN | 0.710 | [0.593, 0.813] | 0.241 | [0.148, 0.402] | 0.128 |
| RDKit-2D + GBM | 0.695 | [0.575, 0.809] | 0.255 | [0.148, 0.461] | 0.128 |
| D-MPNN (1 seed/fold) | 0.769 | — | 0.267 | — | 0.128 |

**A weak but genuine signal survives every split type**, including chemical-class holdout
(ECFP4 + logistic: 0.748 [0.603, 0.871]). That is a stronger result than expected and is the
defensible *S. cerevisiae* finding. Its limits:

- AUPRC is a **2–3× lift over chance**, not a confident individual call.
- **Tanimoto 1-NN's CI overlaps every learned model's.** At 20 positives no model can be ranked
  above nearest-neighbour similarity, so the manuscript's "GNNs beat descriptors" claim cannot
  be tested on this organism in either direction.

---

## Scope of the correction — it is one organism

`cross_organism_verdict.csv`, spec 027. The same probe run on all three organisms:

| Organism | carbon prevalence | off-scope frac | group-prior AUROC | published | gap | confounded |
|---|---|---|---|---|---|---|
| *P. putida* KT2440 | 0.419 | 0.298 | 0.684 | 0.86 | **+0.176** | **No** |
| *E. coli* Nissle 1917 | 0.492 | 0.367 | 0.537 | 0.75 | **+0.213** | **No** |
| *S. cerevisiae* S288c | **0.147** | **0.501** | **0.766** | 0.75 | **−0.016** | **Yes** |

All three tables merge nutrient categories. Only *S. cerevisiae* has a group whose prevalence
sits far from the others, which is what makes group identity predictive there and nowhere else.

**The manuscript's headline *P. putida* result is not affected by this failure mode.** A gap of
+0.176 AUROC remains for the molecule to explain. That is not a clean bill of health — the
*P. putida* evaluation still has an unseeded split and no leakage control — but it is a
different problem, and it is not this one.

**One check outstanding before the headline is re-reported:** *P. putida*'s 73 RB-TnSeq
compounds sit at 0.849 prevalence against 0.419 for its Biolog carbon wells. A 2× evidence-type
prevalence gap on 27% of rows is the same *family* of confound. Spec 027 TG-04 measures it; it
is one script and should be run before anything else.

---

## Manuscript changes required

Source: `GNN_manuscript /June2026/GNN manuscript.md`.

| # | Location | Current | Required change |
|---|---|---|---|
| 1 | **Abstract, line 10** | "Initial testing on *Saccharomyces cerevisiae* (AUROC 0.75) and *Escherichia coli* Nissle 1917 (AUROC 0.75) indicates that the framework is **broadly applicable across phylogenetically diverse organisms**." | Replace the *S. cerevisiae* figure with the carbon-only result and its CI, and drop "broadly applicable" — two organisms at ~0.74 with overlapping similarity baselines do not support it. Suggested: "Transfer to *S. cerevisiae* S288c gives AUROC 0.74 (95% CI 0.63–0.85) on carbon sources under a scaffold-held-out split, indistinguishable from a Tanimoto nearest-neighbour baseline, which bounds rather than demonstrates cross-organism generality." |
| 2 | **Table 3, *S. cerevisiae* column** | Training data 363 · Average activity 0.37 · AUPRC 0.60 · AUROC 0.75 | Replace with the carbon-only variant: **n 156 · prevalence 0.128 · AUPRC 0.28 [0.17, 0.49] · AUROC 0.74 [0.63, 0.85]**, scaffold split. Add a footnote stating that the previous column pooled PM1, PM2A, PM3B and PM4A. |
| 3 | **Methods, Evaluation Metrics** | "as observed for *S. cerevisiae*, average activity = 0.37" | 0.37 is the four-plate pooled prevalence. Carbon-only is **0.128**. |
| 4 | **Methods, Evaluation Metrics** | "Confidence intervals were estimated via bootstrapping (n = 1,000 resamples)." | The method is described but **no CI appears in Table 3**. Either report them or remove the sentence. They are now computed for every cell. |
| 5 | **Methods, Training Procedure** | "An ensemble of **5** models trained with different random seeds" | The shipped checkpoints are seeds 0–9, i.e. **10** models (`checkpoints_rdkit/0…9`). |
| 6 | **Methods, Training Procedure** | "All models were trained using an 80/20 train/test split." | State that the split was random and unseeded, that 37% of the *S. cerevisiae* test set had an identical training structure, and report the scaffold- and class-held-out results alongside. |
| 7 | **Methods, Data** | — | Add: the plate scope per organism (which PM plates entered each table), and the SMILES-resolution provenance including the measured 5.1% structure-level error rate. |
| 8 | **Table 3, *E. coli* column** | Training data 286 · Average activity 0.50 | Not confound-explained, but still carries **53 nitrogen rows** violating the carbon-only scope. Re-scope before reporting. |
| 9 | **Table 3, *P. putida* column** | Training data 220 | Unreconciled: 220 (Table 3) vs 261 (file rows) vs 233 (unique structures) vs 272 (raw workbook) vs 265 (earlier text). Publish an attrition flow. |
| 10 | **New Limitations text** | — | State the structure-only ceiling: the model never sees the genome, so it predicts *whether*, never *by which transporter or enzyme*; and bound every claim to the organisms and plates actually evaluated. |

**Also superseded, outside the manuscript:** `GNN_Substrate_Prediction_Seminar.pptx`,
`_2.pptx` and `_3.pptx` in the repository root all carry the pre-correction numbers.

---

## Provenance of the superseded artefacts

Recorded per spec 026 FR-012 so the old numbers stay attributable rather than disappearing.

| File | SHA-256 (first 16) | Role |
|---|---|---|
| `performance_results.txt` | `7a92874f473d1eb4` | the published metrics (AUROC 0.753, AUPRC 0.605) |
| `test_20_results_rdkit.csv` | `349ed67d2c8f9009` | the published predictions (input to figure F10) |
| `activity_20.csv` | `3c4d924548a0add3` | the published test labels (73 rows, 24 positives) |
| `activity_80.csv` | `5c906d61742c45f3` | the published training set (290 rows) |
| `sacc_activity.csv` | `48e150e66dda65b3` | the flat four-plate table the split was drawn from |
| `chemprop/checkpoints_rdkit/0…9/` | *directories, not hashed* | the 10 trained models, seeds 0–9 |

None of these files was modified by any script in `analysis/sacc/scripts/`. Verify with:

```bash
shasum -a 256 "pipeline/biolog_data_V9_saccromyces_09242025 copy/"{performance_results.txt,test_20_results_rdkit.csv,activity_20.csv,activity_80.csv,sacc_activity.csv} | cut -c1-16
```

---

## What would change this verdict

Stated in advance so the verdict is falsifiable.

1. **If the four-plate merge was deliberate** and the intended target is "usable as any nutrient
   source", the confound framing is wrong — but the target then needs its own name, its own
   prevalence table, and the plate prior reported beside it as a mandatory baseline. The
   correction becomes a definitional clarification rather than a retraction. *This is open
   question 1 for the user.*
2. **If the 10-seed D-MPNN ensemble on the carbon-only target substantially exceeds 0.74**, the
   §"What replaces it" table changes and the D-MPNN may become rankable above the baselines.
   It would not affect the confound verdict, which rests on the plate prior beating the
   *published* ensemble number.
3. **If the 15 mis-resolved structures are adjudicated** and `carbon_only_strict` converges with
   `carbon_only`, the headline variant question resolves itself.
4. Nothing plausible restores 0.75 as a carbon-source result. The carbon-only prevalence is
   0.128 and the plate prior explains the rest.

---

## Sign-off

| Role | Who | Needs | Date |
|---|---|---|---|
| Author | <EMAIL> | answers to open questions 1–4 in `RESULTS.md` §10; the 10-seed ensemble decision | — |
| Advisor review | — | this memo plus figures F1, F4, F5, F10 | — |
