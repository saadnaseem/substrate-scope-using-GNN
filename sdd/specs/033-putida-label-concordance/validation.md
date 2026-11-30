# Validation — 033-putida-label-concordance

> Status: draft | approved · Last updated: 2026-10-26
> **How we know it's done.** Durable: keep after the feature ships.
> Every requirement gets ≥ 1 check. "Looks right" is not a check.

## 1. Definition of done
- [ ] All task groups in `plan.md` complete.
- [ ] Every row of the traceability matrix has a verdict with evidence.
- [ ] Pre-merge gate from `tech-stack.md` passes.
- [ ] Out-of-scope confirmation passes (nothing extra built).
- [ ] Spec documents updated to describe what was actually built.
- [ ] <feature-specific criteria>

## 2. Traceability matrix
| ID | Requirement (short) | Task group | Check | Type | Verdict | Evidence |
|---|---|---|---|---|---|---|
| FR-001 |  | TG-01 | CK-01 | automated | ⬜ |  |
| NFR-001 |  | TG-02 | CK-05 | measured | ⬜ |  |

Verdicts: ⬜ not run · ✅ pass · ❌ fail · ⚠ accepted exception (with reason).

## 3. Automated checks
### CK-01 — <what it proves>
- Covers: FR-001
- Command: `<exact command>`
- Expected: <pass condition>
- Test name: `test_FR_001_<behaviour>`

## 4. Manual verification script
Setup / seed data: <…>

1. <action> → expected: <observable result>
2. <action> → expected: <observable result>

## 5. Non-functional verification
| NFR | Tool | Measurement | Threshold | Result |
|---|---|---|---|---|
|  |  |  |  |  |

## 6. Edge-case checks
| Case (from requirements § 9) | Check | Expected |
|---|---|---|
|  |  |  |

## 7. Regression protection
| Existing behaviour at risk | Why | Check that proves it still works |
|---|---|---|
|  |  |  |

## 8. Human review checklist
- [ ] <security-sensitive path reviewed>
- [ ] <migration correctness / reversibility>
- [ ] <accessibility: keyboard, focus, contrast, labels>
- [ ] <error messages and copy>
- [ ] <no debug output, TODOs, or dead code>

## 9. Out-of-scope confirmation
- [ ] <non-goal> was not implemented.

## 10. Sign-off
| Role | Who | Evidence needed | Date |
|---|---|---|---|
| Owner |  | matrix green + check output |  |
