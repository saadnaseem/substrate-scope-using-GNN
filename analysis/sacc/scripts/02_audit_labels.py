#!/usr/bin/env python3
"""
02_audit_labels.py — integrity audit of the Saccharomyces label table.

Serves: sdd/specs/021-sacc-label-provenance (V1-V7), sdd/specs/022-sacc-target-definition
Reads : analysis/sacc/out/labels_sacc.csv
Writes: analysis/sacc/out/audit_sacc.json         machine-readable verdict per check
        analysis/sacc/out/audit_resolver_errors.csv
        analysis/sacc/out/audit_label_conflicts.csv

Exit code is 0 only when every BLOCKING check passes, so this can sit in the pre-merge
gate described in sdd/product/tech-stack.md. Modelled on the existing `PM data/audit.py`
convention: checks are declarative, each prints a verdict, and the failures are written
out as CSVs a human can work through.

The four checks that matter
---------------------------
A1  One structure, one label. A SMILES carrying both 0 and 1 means the target is not a
    function of the molecule. BLOCKING for any single-target model.
A2  One name, one structure. Distinct Biolog compounds sharing a SMILES is a resolver
    error, not chemistry. BLOCKING above a tolerance.
A3  One structure, one name. The same compound resolved two ways inflates the
    apparent compound count.
A4  Scope. Rows outside PM1/PM2A are out of the carbon-only scope set in
    sdd/product/mission.md §9 and must be filtered, not silently trained on.
"""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
from rdkit import Chem, RDLogger

RDLogger.DisableLog("rdApp.*")

OUT = Path(__file__).resolve().parents[1] / "out"
# Distinct Biolog wells legitimately share a structure when the plate includes the same
# compound as two salts or two anomers. Above this fraction the resolver is the problem.
RESOLVER_ERROR_TOLERANCE = 0.02


def canon(smi: str) -> str | None:
    mol = Chem.MolFromSmiles(smi)
    return Chem.MolToSmiles(mol) if mol else None


def main() -> int:
    df = pd.read_csv(OUT / "labels_sacc.csv")
    checks: dict[str, dict] = {}
    failures: list[str] = []

    def record(cid, desc, ok, blocking, **detail):
        checks[cid] = dict(description=desc, passed=bool(ok), blocking=blocking, **detail)
        flag = "PASS" if ok else ("FAIL" if blocking else "WARN")
        print(f"[{flag}] {cid}  {desc}")
        for k, v in detail.items():
            print(f"         {k}: {v}")
        if blocking and not ok:
            failures.append(cid)

    # ---- A0: SMILES parse ----
    smi = df.dropna(subset=["smiles"]).copy()
    smi["canonical"] = smi.smiles.map(canon)
    unparseable = smi[smi.canonical.isna()]
    record("A0", "every non-null SMILES parses in RDKit", len(unparseable) == 0, True,
           non_null=len(smi), unparseable=len(unparseable))

    smi = smi.dropna(subset=["canonical"])

    # Canonicalisation itself can merge rows the raw strings kept apart.
    record("A0b", "canonicalisation does not merge distinct raw SMILES",
           smi.canonical.nunique() == smi.smiles.nunique(), False,
           raw_unique=smi.smiles.nunique(), canonical_unique=smi.canonical.nunique())

    # ---- A1: one structure, one label ----
    by_struct = smi.groupby("canonical").agg(
        n=("activity", "size"), labels=("activity", "nunique"),
        wells=("well", lambda s: ";".join(s)), plates=("plate", lambda s: ";".join(s)),
        names=("compound", lambda s: " | ".join(sorted(set(s)))),
        categories=("category", lambda s: ";".join(sorted(set(s)))))
    conflict = by_struct[by_struct.labels > 1].sort_values("n", ascending=False)
    record("A1", "no structure carries both activity=0 and activity=1",
           len(conflict) == 0, True,
           conflicting_structures=len(conflict),
           rows_affected=int(conflict.n.sum()),
           pct_of_rows=f"{conflict.n.sum()/len(smi):.1%}")
    conflict.to_csv(OUT / "audit_label_conflicts.csv")

    # How much of A1 is explained purely by mixing nutrient categories?
    if len(conflict):
        cross_cat = conflict[conflict.categories.str.contains(";")]
        print(f"         of those, {len(cross_cat)} span >1 nutrient category "
              f"({len(cross_cat)/len(conflict):.0%}) -- i.e. explained by the plate merge")
        checks["A1"]["explained_by_category_merge"] = len(cross_cat)

    # ---- A2: one name, one structure (resolver errors) ----
    multi_name = by_struct[by_struct.names.str.contains(r" \| ")].copy()
    # Two names for one structure are benign when they differ only in punctuation /
    # salt wording; treat a shared first alphabetic token as benign.
    def stem(names: str) -> int:
        import re
        toks = {re.sub(r"[^a-z]", "", n.lower().split()[0][:6]) for n in names.split(" | ")}
        return len(toks)
    multi_name["distinct_stems"] = multi_name.names.map(stem)
    resolver_err = multi_name[multi_name.distinct_stems > 1].sort_values("n", ascending=False)
    rate = len(resolver_err) / smi.canonical.nunique()
    record("A2", "distinct Biolog compounds do not share one SMILES",
           rate <= RESOLVER_ERROR_TOLERANCE, True,
           structures_with_multiple_names=len(multi_name),
           likely_resolver_errors=len(resolver_err),
           error_rate=f"{rate:.1%}", tolerance=f"{RESOLVER_ERROR_TOLERANCE:.0%}")
    resolver_err[["n", "names", "categories", "plates", "wells"]].to_csv(
        OUT / "audit_resolver_errors.csv")
    if len(resolver_err):
        print("         worst offenders:")
        for s, r in resolver_err.head(8).iterrows():
            print(f"           {r.names[:88]}")

    # ---- A3: one name, one structure, other direction ----
    by_name = smi.groupby("compound").canonical.nunique()
    record("A3", "one compound name resolves to one structure",
           (by_name > 1).sum() == 0, False,
           names_with_multiple_structures=int((by_name > 1).sum()))

    # ---- A4: scope ----
    off_scope = df[df.category != "Carbon"]
    record("A4", "table contains carbon-source rows only (mission.md §9)",
           len(off_scope) == 0, True,
           off_scope_rows=len(off_scope),
           breakdown=df.category.value_counts().to_dict())

    # ---- A5: provenance completeness (mission M5) ----
    req = ["organism", "plate", "category", "well", "activity", "assay",
           "label_rule", "source_doi"]
    complete = df[req].notna().all(axis=1).mean()
    record("A5", "every row carries source, assay, plate, well and label rule",
           complete == 1.0, True, complete=f"{complete:.1%}")

    # ---- A6: class balance is reportable per plate ----
    prev = df.groupby(["plate", "category"]).activity.agg(["size", "mean"]).round(3)
    spread = prev["mean"].max() - prev["mean"].min()
    record("A6", "prevalence does not differ materially across merged plates",
           spread < 0.10, False,
           prevalence_spread=round(float(spread), 3),
           by_plate=prev.reset_index().to_dict("records"))

    (OUT / "audit_sacc.json").write_text(json.dumps(checks, indent=2, default=str))
    print("\n" + "=" * 72)
    if failures:
        print(f"AUDIT FAILED — blocking checks: {', '.join(failures)}")
        print("The flat table in pipeline/biolog_data_V9_saccromyces_09242025 copy/ must not")
        print("be used for a reported result until these are resolved. See")
        print("sdd/specs/022-sacc-target-definition/ for the remediation plan.")
    else:
        print("AUDIT PASSED")
    print("=" * 72)
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
