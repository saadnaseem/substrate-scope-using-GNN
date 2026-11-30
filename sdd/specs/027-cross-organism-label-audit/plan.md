# Plan — 027-cross-organism-label-audit

> Status: draft · Last updated: 2026-09-08
> **The headline question in requirements §14 is now ANSWERED. See §2.**

## 1. Approach
The Biolog compound layout is a property of the plate catalogue, not of the organism, so the
four-plate layout recovered from the *S. cerevisiae* workbook is reused to assign every
organism's compounds to a `(plate, nutrient category)` group by name. A group-prior classifier
— given only the group, never the molecule — is then run per organism and compared against that
organism's published AUROC. The gap between the two is what the molecule must still explain.

- **Rationale.** This answers the decisive question in one cheap script before any expensive
  re-benchmark or manuscript edit is attempted.
- **Rejected alternative — re-parse each organism's own supplementary workbook first.** Correct
  and still required for exact provenance (TG-02), but it is days of work per source, and the
  shared plate catalogue answers the go/no-go question in minutes.
- **Known bias, reported not hidden:** 83 Biolog names appear on more than one plate (most
  amino acids sit on both a carbon plate and PM3B). A name-based join resolves each to its
  first plate in catalogue order, which is a carbon plate, so name-derived off-scope counts are
  **lower bounds**. *S. cerevisiae* is exempt because its assignment is positional and exact.

## 2. Result — the confound is specific to *S. cerevisiae*

`python analysis/sacc/scripts/08_cross_organism_probe.py`

| Organism | category source | carbon n | carbon prevalence | off-scope frac | prevalence spread | **group-prior AUROC** | published AUROC | gap | **confounded** |
|---|---|---|---|---|---|---|---|---|---|
| *P. putida* KT2440 | name lookup | 191 | 0.419 | 0.298 | 0.857 | **0.684** | 0.86 | **+0.176** | **No** |
| *E. coli* Nissle 1917 | name lookup | 181 | 0.492 | 0.367 | 0.123 | **0.537** | 0.75 | **+0.213** | **No** |
| *S. cerevisiae* S288c | positional (plate, well) | 191 | **0.147** | **0.501** | 0.551 | **0.766** | 0.75 | **−0.016** | **Yes** |

Group composition:

| Organism | Carbon | Nitrogen | P/S | off-PM (other evidence) |
|---|---|---|---|---|
| *P. putida* | 191 @ 0.419 | 7 @ 0.857 | 1 @ 0.000 | **73 @ 0.849** (RB-TnSeq) |
| *E. coli* | 181 @ 0.492 | 53 @ 0.585 | — | 52 @ 0.462 |
| *S. cerevisiae* | 191 @ **0.147** | 96 @ 0.458 | 96 @ 0.698 | — |

**Reading.** The confound's strength depends on how far the groups' prevalences diverge, not on
whether a merge occurred. All three tables merge groups, but only *S. cerevisiae* has a group
whose prevalence (0.147 carbon) is far from the others (0.458, 0.698) — which is exactly what
makes group identity predictive there and not elsewhere.

**Consequences.**
1. The manuscript's **headline *P. putida* claim is not explained by this confound.** A gap of
   +0.176 AUROC remains for the molecule to account for. That is not a proof of correctness —
   the *P. putida* result still has an unseeded split and no leakage control — but it is not
   the *S. cerevisiae* failure mode.
2. The ***E. coli* claim is likewise not confound-explained** (+0.213), though its 53 nitrogen
   rows still violate the carbon-only scope and should be removed before it is reported.
3. The ***S. cerevisiae* claim is confounded** and must be corrected.
4. *P. putida*'s **73 RB-TnSeq compounds sit at 0.849 prevalence against 0.419 for its Biolog
   carbon wells.** That is a 2× evidence-type prevalence gap — a different confound of the same
   family, and the highest-value remaining check on the headline result (TG-04).

## 3. Constitution compliance
- Conforms to mission §9 (carbon only), M5, P1, P2; `PM data/README.md` on the join key.
- Deviation: **one, recorded as ADR-012.** A name-based group assignment is used for
  *P. putida* and *E. coli* instead of the `(plate, well)` key that CON-001 mandates, because
  their sources have not yet been positionally parsed. The bias direction is known and stated,
  and TG-02 replaces it with the exact key.

## 4. Files to touch

| Action | Path | Reason |
|---|---|---|
| create | `analysis/sacc/scripts/08_cross_organism_probe.py` | FR-002, FR-003, FR-009, FR-010 |
| create | `analysis/sacc/out/cross_organism_probe.csv`, `cross_organism_verdict.csv` | outputs |
| modify | `analysis/sacc/scripts/01_build_label_table.py` | FR-001, FR-004 (`--organism`) |
| create | `analysis/{ecoli,putida}/out/labels_*.csv` | FR-001, FR-004 |
| create | `analysis/putida/out/evidence_concordance.csv` | FR-006, FR-007 |
| modify | `sdd/product/roadmap.md`, `decisions.md` | Phase S, ADR-012 |

## 5. Task groups

### TG-01 — the cross-organism group-prior probe   [size: M]   [satisfies: FR-002, FR-003, FR-009, FR-010]
- **Objective:** answer whether each organism's published AUROC is reachable from group identity.
- **Outputs:** `08_cross_organism_probe.py` and its two CSVs.
- **Acceptance:** a `confounded` verdict per organism with the gap quoted.
- **Verify:** `python analysis/sacc/scripts/08_cross_organism_probe.py`
- [x] complete — §2 is the result

### TG-02 — positional provenance for *E. coli* and *P. putida*   [size: L]   [satisfies: FR-001, FR-004, FR-005]
- **Objective:** re-parse each organism's own source into `(plate, well)` rows and generalise
  the builder with `--organism`.
- **Inputs:** `Data/ecoli/Table S2…xlsx`, `Table S3…xlsx`;
  `GNN_manuscript /raw data_manuscript/biolog and fitness activity data in putida.xlsx`
  (confirmed to carry a `Chemical Name` column, so FR-005 is satisfiable);
  `PM data/pm_plate_maps.json` as the authoritative catalogue.
- **Acceptance:** name agreement ≥ 99% per organism; 83 ambiguous names resolved exactly.
- **Verify:** `python analysis/scripts/01_build_label_table.py --organism ecoli`
- [ ] complete — **not started. Highest-priority remaining work in Phase S**, because it is
  what converts §2's lower bounds into exact off-scope counts.

### TG-03 — carbon-only variants for the other two organisms   [size: S]   [satisfies: FR-011, CON-002]
- **Objective:** run `03_splits.py`'s variant builder per organism.
- **Acceptance:** *E. coli*'s 53 nitrogen rows and *P. putida*'s 8 off-plate rows excluded from
  any reported modelling table.
- **Depends on:** TG-02
- [ ] complete — **not started**

### TG-04 — Biolog ↔ RB-TnSeq evidence probe for *P. putida*   [size: M]   [satisfies: FR-006, FR-007]
- **Objective:** treat evidence type as the group and re-run the prior probe; measure
  concordance on compounds with both evidence types.
- **Inputs:** the putida workbook's evidence provenance; roadmap F2.4.
- **Acceptance:** an evidence-prior AUROC reported beside the published 0.86, and a concordance
  table for dual-evidence compounds.
- **Depends on:** TG-02
- [ ] complete — **not started. This is the single most consequential open check on the
  manuscript's headline number**, given the 0.849-vs-0.419 prevalence gap already visible.

### TG-05 — reconcile the compound counts   [size: S]   [satisfies: FR-008, NFR-005]
- **Objective:** explain 220 (Table 3) vs 261 (file rows) vs 233 (unique structures) vs 265
  (earlier text) for *P. putida*, and publish the attrition flow.
- **Depends on:** TG-02, and the user's choice of the authoritative count
- [ ] complete — **blocked on user input**

### TG-06 — strain attribution for *E. coli*   [size: S]   [satisfies: CON-005]
- **Objective:** record which strain each label belongs to; Table S2 is a Nissle-1917-vs-K-12
  comparison, so a two-strain merge would be a further confound.
- **Depends on:** TG-02, and the user's answer on strain
- [ ] complete — **blocked on user input**

## 6. Coverage check

| Requirement | Task group(s) |
|---|---|
| FR-001, FR-004, FR-005 | TG-02 |
| FR-002, FR-003, FR-009, FR-010 | TG-01 |
| FR-006, FR-007 | TG-04 |
| FR-008 | TG-05 |
| FR-011 | TG-03 |
| NFR-001 | TG-02 |
| NFR-002 | TG-02 |
| NFR-003 | TG-03 |
| NFR-004 | TG-01 |
| NFR-005 | TG-05 |
| CON-001 | TG-02 (ADR-012 covers the interim deviation) |
| CON-002 | TG-03 |
| CON-005 | TG-06 |
| CON-003 | TG-01, TG-04 |
| CON-004 | TG-01, TG-02 |

Orphan requirements: none · Orphan task groups: none

## 7. Parallelization
- Independent: TG-05, TG-06 are documentation/decision tasks.
- Strictly sequential: TG-02 → {TG-03, TG-04}.
- **TG-01 was deliberately front-loaded** so that the go/no-go on the headline result did not
  wait on TG-02's days of parsing work.

## 8. Risks

| Risk | Likelihood | Impact | Mitigation | Early signal |
|---|---|---|---|---|
| The *P. putida* headline is confounded by evidence type rather than plate | **medium** | **high** — it is the paper's central claim | TG-04 measures it directly; the 0.849-vs-0.419 gap means this cannot be assumed away | evidence-prior AUROC approaches 0.86 |
| Name-based assignment understated off-scope contamination | **certain** | medium | direction of bias stated; TG-02 replaces it | 83 ambiguous names already counted |
| *E. coli* labels mix two strains | medium | medium | TG-06 | Table S2 is a comparative table |
| Correcting only *S. cerevisiae* leaves a reviewer to find the rest | medium | high | this spec exists precisely to pre-empt that; §2 is the evidence that the other two differ | — |
| TG-02 is slower than December allows | medium | medium | §2 already supports a scoped correction; TG-02 upgrades precision rather than changing the verdict | — |

## 9. Rollout
- Feature flag: n/a.
- Staged enablement: §2 is sufficient to scope the manuscript correction now; TG-02–TG-04
  refine it and gate any *re-reported* *P. putida* or *E. coli* number.
- Monitor: `08_cross_organism_probe.py` re-run after any label change.
- Rollback trigger: TG-02's exact assignment contradicts §2's name-based one for either
  organism — in which case §2's verdicts must be re-derived before use.
