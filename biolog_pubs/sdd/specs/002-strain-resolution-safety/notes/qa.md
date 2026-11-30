# Phase B interview — 002-strain-resolution-safety (2026-09-08)

Round 1, four questions, all answered with the recommended default.

1. **Scope of "carry out phase 2"** → *2.0 only, end to end.* 2.1–2.5 get their own specs
   (ADR-013); 2.3/2.4 are L-sized, network-bound and carry a human review loop.
2. **Role carried by an unmatched, unreviewed designation** → *a new fifth value `unreviewed`.*
   Rejected: reuse `unspecified`; blank role + flag column; abort the build. See ADR-014.
3. **The 25 Phase 1 designations** → *seed all 25 into the registry as reviewed.*
   Rejected: seed only the 9 `wild_type` ones; start empty and re-review.
4. **Audit posture on a non-empty queue** → *WARN on the queue, FAIL on an unbacked `wild_type`.*
   Rejected: hard FAIL on a non-empty queue; report-only.

Fifth item, not asked (the dialog caps at four) and carried as an assumption in
`requirements.md` § 13 for veto at the gate: **add rules for the mechanically unambiguous
notations** (trailing `pcaK-`, `sigB minus`, `cnaA/cnaA`, `SNP` / point mutation) **plus an
explicit wild-type-marker rule**, while `strain 168 trpC2` and `MG1655 evolved clone 7` stay
unreviewed.

Measured during shaping:
- `classify_role` returns `wild_type` for 7/7 of ADR-012's probe designations (re-run 2026-09-08).
- `out/observations.csv`: 2,095 rows, 25 distinct designations —
  `variant_state` 1,518 · `wild_type` 436 (9 designations) · `mutant` 108 · `unspecified` 33.
- 4 of the 9 `wild_type` designations carry an explicit `WT` suffix (`CFBP2957 WT`, `GMI1000 WT`,
  `Psi07 WT`, `UW551 WT`), so FR-003 covers them without a registry entry.
