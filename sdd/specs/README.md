# `sdd/specs/` — feature specifications

One directory per feature. Each holds five documents:

| File | Holds |
|---|---|
| `README.md` | the **mission** — why this feature exists, what it serves, what it blocks, outcome so far, next action |
| `requirements.md` | the **what & why** — EARS acceptance criteria, NFRs with numbers and a measurement method, constraints, interfaces, edge cases, mandatory non-goals, open questions |
| `plan.md` | the **how & in what order** — approach with rejected alternatives, files to touch, task groups with acceptance checks, coverage matrix, risks |
| `validation.md` | **how we know it's done** — traceability matrix with a verdict per requirement, the exact commands, real pasted output, sign-off |
| `tasks.md` | the **to-do list** — every task group with its blocker, at a glance |

Verdict symbols in `validation.md`: ⬜ not run · ✅ pass · ❌ fail · ⚠ partial or accepted exception.

---

## Phase S — Saccharomyces audit and correction

Ran 2026-09-08. Triggered by re-parsing the raw supplementary workbook, which showed the
*S. cerevisiae* target merges four Biolog plates measuring three different nutrient phenotypes.

| Spec | Mission, in one line | Status |
|---|---|---|
| [021-sacc-label-provenance](021-sacc-label-provenance/) | Recover the `(plate, well, category, source)` key the label table was stripped of | **done** · 1 task blocked on user |
| [022-sacc-target-definition](022-sacc-target-definition/) | Define what is being predicted; carbon-only scope; plate-prior confound probe as a mandatory comparator | **core done** · gate open (TG-06) |
| [023-sacc-splits-and-leakage](023-sacc-splits-and-leakage/) | Seeded, hashed, committed splits — random / scaffold / class — with a per-fold leakage report | **done** · 2 tasks open |
| [024-sacc-honest-rebenchmark](024-sacc-honest-rebenchmark/) | 7 models × 3 splits × 3 variants on identical folds, feature-matched, all with CIs | **run complete** · polish open |
| [025-sacc-smiles-resolution-qc](025-sacc-smiles-resolution-qc/) | Structural QC gate over the LLM-generated SMILES; 5.1% are chemically wrong | **specified, not built** |
| [026-sacc-figures-and-report](026-sacc-figures-and-report/) | Ten script-generated figures, results table, verdict memo, manuscript change list | **figures + reports done** · delivery open |
| [027-cross-organism-label-audit](027-cross-organism-label-audit/) | Is the defect specific to *S. cerevisiae*, or does it affect the headline organism? | **go/no-go answered** · exact work open |
| [028-sacc-test-harness](028-sacc-test-harness/) | pytest harness, negative test per abort path, golden metrics, pinned environment | **specified, not built** |

### The finding, in three numbers

- A comparator given **only the source plate and no molecule** reaches AUROC **0.767**
  [0.703, 0.823] — containing the published **0.753**.
- **37%** of the published test set had a structurally identical compound in training.
- Restricted to carbon sources, a **real but weak** signal survives every split type:
  AUROC ≈ **0.74**, AUPRC 2–3× the 0.128 chance level, not better than Tanimoto 1-NN.

**The defect is organism-specific.** The same probe does *not* explain *P. putida* (0.684 vs
published 0.86) or *E. coli* (0.537 vs 0.75). The manuscript's headline is not affected by this
failure mode — but *P. putida*'s RB-TnSeq subset carries an unchecked 2× evidence-type
prevalence gap (spec 027 TG-04).

Full results: [`analysis/sacc/RESULTS.md`](../../analysis/sacc/RESULTS.md) ·
verdict and manuscript changes: [`analysis/sacc/VERDICT.md`](../../analysis/sacc/VERDICT.md)

---

## Phase P — *P. putida* three-method benchmark (the manuscript's core)

Opened 2026-10-11 by the user. This is the phase that produces the manuscript's results section.
Scope decisions: **ADR-015 … ADR-018**. Research briefs: [`../research/`](../research/).

| Spec | Mission, in one line | Status |
|---|---|---|
| [029-putida-tanimoto-chemspace](029-putida-tanimoto-chemspace/) | Canonical label table + committed folds (shared by all of Phase P), then the similarity floor and chemical space | **specified, not built** |
| [030-putida-descriptors-automl](030-putida-descriptors-automl/) | Morfeus 3D descriptors regenerated at assay pH + AutoGluon, against a feature-matched 2D ladder | **specified, not built** |
| [031-putida-chemprop-dmpnn](031-putida-chemprop-dmpnn/) | The headline D-MPNN, re-run with external folds, per-fold tuning, calibration and seed variance | **specified, not built** |
| [032-putida-model-comparison](032-putida-model-comparison/) | One table, paired statistics, the verdict and the manuscript change list | **specified, not built** |

### What specification established, before anything was run

- **The three published numbers are not comparable.** The Tanimoto baseline (0.72) and the D-MPNN
  (0.868) were measured on **different datasets** that disagree on 7 labels. ADR-015 makes
  `activity_putida.csv` canonical and requires all three families onto identical committed folds.
- **Spec 027 TG-04 — the last open confound question on the headline organism — is answered.**
  Evidence source recovered for 261/261 rows: Biolog 204 @ prevalence 0.402, Fitness Browser
  57 @ prevalence **1.000**. A comparator seeing only the source reaches **AUROC ≈0.70** against
  the published 0.868 — verified three ways (boundary sweep 0.687–0.709; independent plate-catalogue
  assignment 0.7045; boundaries below 178 ruled out by the data). Real signal survives the ≈0.17
  gap, but 21.8% of rows come from a source that is positive by construction, so the combined
  table's 53.3% prevalence is an artefact of assembly.
  ADR-016 makes the source prior a standing comparator and a Biolog-only row mandatory.
- **The dataset is 233 unique structures, not 261** — 28 duplicate rows, 7 of them contradictory;
  and 13 stereo-pairs carry opposite labels, which sets a hard ceiling on any stereo-blind
  representation (ADR-017).
- **Two defects were found by reading the installed source and the descriptor files**, not from
  documentation: chemprop 1.7.1's `--num_folds` re-splits at `seed + fold` and does not partition
  the data; and the published Morfeus descriptors were computed on neutral species, though 41% of
  this dataset is anionic or zwitterionic at assay pH.

### The thesis, and why the protocol is severe (ADR-020)

**The manuscript argues that the GNN approach is meaningful and successful.** Phase P is the
instrument that tests that claim to a standard a reviewer will accept, and spec 032
pre-registers it as a **directional hypothesis** before any number is seen.

The severity is in service of the thesis, not against it. The present evidence cannot support the
claim at all — three numbers from three datasets, a headline from 52 compounds on an unseeded
split, leakage never measured — and any reviewer who runs the no-molecule comparator ends the
paper. A margin established on committed folds, against a properly tuned similarity floor and a
source-prior comparator, holding on the Biolog-only subset, is a claim that survives.

Phase P also asks **where** the advantage arises (ring-containing versus acyclic chemistry, and
by similarity-to-training bin). An advantage concentrated where graph structure plausibly matters
is stronger evidence for the thesis than a uniform margin — and it is the mechanism-adjacent
story the manuscript wants to tell.

The verdict vocabulary stays upheld / weakened / withdrawn, because a prediction that cannot fail
is not evidence.

### Next action

**029 TG-01** — build the canonical label table. The boundary question that gated it is
resolved (TG-01a, 2026-10-11): `analysis/putida/scripts/00_verify_dataset_facts.py` establishes
the provenance join from the PM1/PM2A catalogue and 26 tests lock every fact ADR-015 … ADR-017
rest on.

---

## Phases 0–3 — the original roadmap

Specs `001`–`020` are listed in [`../product/roadmap.md`](../product/roadmap.md) and are not yet
written. Phase S supplies a working reference implementation for several of them — F1.1
(splitting), F1.2 (CV harness), F1.4 (applicability domain) and F2.1 (feature-matched baselines)
are all built for one organism in `analysis/sacc/scripts/` and can be generalised rather than
written fresh.

## The four highest-value open actions

1. **`git init`** — everything in Phase S is unversioned (spec 028).
2. **Spec 027 TG-04** — the Biolog↔RB-TnSeq evidence probe; the last confound question over the
   paper's central claim. One script.
3. **Spec 022 TG-06** — point the audit at the emitted variant; closes the target-definition gate.
4. **Spec 028 TG-02** — the two negative tests that would have caught this session's own defects.
