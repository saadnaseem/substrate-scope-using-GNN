#!/usr/bin/env python3
"""Integrity audit for the PM plate maps + organism phenotype library.

Run this after ANY hand edit (Excel, script, or an AI agent) to catch the
mistakes that silently corrupt a growing database: duplicate wells, wells that
don't exist on a plate, orphan organism ids, broken CSV quoting, drifted
substrate_id, phenotypes that disagree with the plate map.

    python3 audit.py            # exits 0 if clean, 1 if any FAIL
"""
import csv, json, re, sys
from pathlib import Path
from collections import Counter

D = Path(__file__).resolve().parent
ROWS, COLS = list("ABCDEFGH"), list(range(1, 13))
PLATES = ["PM1","PM2A","PM3B","PM4A","PM5","PM6","PM7","PM8","PM9","PM10"]
fails, warns = [], []
def check(cond, msg):
    (print(f"  \033[32mPASS\033[0m {msg}") if cond
     else (fails.append(msg), print(f"  \033[31mFAIL\033[0m {msg}")))
def warn(cond, msg):
    if not cond: warns.append(msg); print(f"  \033[33mWARN\033[0m {msg}")
    else: print(f"  \033[32mPASS\033[0m {msg}")

def load(name):
    with open(D / name, encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    n = len(rows[0])
    bad = [i for i, r in enumerate(rows, 2) if len(r) != n or any(k is None for k in r)]
    check(not bad, f"{name}: every row has exactly {n} fields (CSV quoting intact)")
    return rows

print("\n=== 1. pm_plate_maps.csv structure ===")
pm = load("pm_plate_maps.csv")
check(len(pm) == 960, f"960 wells present (found {len(pm)})")
keys = [(r["plate_id"], r["well"]) for r in pm]
dup = [k for k, c in Counter(keys).items() if c > 1]
check(not dup, f"(plate_id, well) is unique — no duplicates {dup[:3]}")
check(sorted({r["plate_id"] for r in pm}) == sorted(PLATES), "exactly the 10 expected plate_ids")
for p in PLATES:
    want = {(R, c) for R in ROWS for c in COLS}
    got = {(r["row"], int(r["col"])) for r in pm if r["plate_id"] == p}
    check(got == want, f"{p}: complete 8x12 grid, no gaps or extras")

print("\n=== 2. well / row / col self-consistency ===")
bad = [r["well"] for r in pm if not re.fullmatch(r"[A-H](0[1-9]|1[0-2])", r["well"])]
check(not bad, f"all wells match [A-H][01-12] {bad[:3]}")
bad = [(r["plate_id"], r["well"]) for r in pm
       if r["well"] != f'{r["row"]}{int(r["col"]):02d}' or r["well_raw"] != f'{r["row"]}{int(r["col"])}']
check(not bad, f"well == row+col and well_raw agree {bad[:3]}")

print("\n=== 3. substrate_id convention ===")
sids = [int(r["substrate_id"]) for r in pm if r["substrate_id"]]
blank = [(r["plate_id"], r["well"]) for r in pm if not r["substrate_id"]]
check(blank == [("PM1", "A01")], f"blank substrate_id only on PM1 A01 (found {blank})")
check(sorted(sids) == list(range(1, 960)), "substrate_id covers exactly 1..959")
check(len(set(sids)) == len(sids), "substrate_id has no duplicates")
warn(sids == list(range(1, 960)), "file is still in canonical plate/well order "
     "(rows were re-sorted — harmless, joins use (plate_id, well), but regenerate "
     "substrate_id only from canonical order)")

print("\n=== 4. label normalisation is documented and reversible ===")
err = {r["well_key"]: r for r in load("pm_errata.csv")}
def renorm(s):
    for a, b in [("’","'"),("ß","β"),("–","-")]: s = s.replace(a, b)
    s = re.sub(r"\blle\b", "Ile", s).replace("Hydroxy-LProline","Hydroxy-L-Proline")
    s = s.replace("3-0-","3-O-")
    s = re.sub(r"Cytidine-([23])-monophosphate", r"Cytidine-\1'-monophosphate", s)
    s = s.replace("Thymidine 3',5'-cyclic","Thymidine-3',5'-cyclic")
    return re.sub(r"\s+", " ", s).strip()
bad = [(r["plate_id"], r["well"]) for r in pm if renorm(r["label_pdf"]) != r["compound_full"]]
check(not bad, f"compound_full == documented normalisation of label_pdf {bad[:3]}")
changed = {f'{r["plate_id"]}:{r["well"]}' for r in pm if r["label_pdf"] != r["compound_full"]}
check(changed == set(err), f"pm_errata.csv lists exactly the changed wells ({len(changed)})")

print("\n=== 5. condition decomposition (PM9 / PM10) ===")
bad = [(r["plate_id"], r["well"]) for r in pm
       if r["base_condition"] and not r["compound_full"].startswith(r["base_condition"])]
check(not bad, f"base_condition is a real prefix of compound_full {bad[:3]}")
bad = [(r["plate_id"], r["well"]) for r in pm
       if r["compound"] and r["compound"] not in r["compound_full"]]
check(not bad, f"compound is a substring of compound_full {bad[:3]}")
for f in ("conc_pct", "conc_mM", "ph"):
    bad = [r[f] for r in pm if r[f] and not re.fullmatch(r"\d+(\.\d+)?", r[f])]
    check(not bad, f"{f} is numeric where present {bad[:3]}")
empty = [(r["plate_id"], r["well"]) for r in pm if not r["compound"]]
check(all(r for r in empty) and len(empty) == 3, f"only the 3 PM9/PM10 reference wells have empty compound: {empty}")
check({r["well_type"] for r in pm} <= {"test","negative_control","positive_control","reference"},
      "well_type uses only the 4 documented values")

print("\n=== 6. JSON mirrors CSV ===")
js = json.load(open(D / "pm_plate_maps.json", encoding="utf-8"))
jn = sum(len(v["wells"]) for v in js["plates"].values())
check(jn == 960, f"JSON holds 960 wells (found {jn})")
bad = [(p, w) for p, v in js["plates"].items() for w, d in v["wells"].items()
       if d["compound_full"] != next(r["compound_full"] for r in pm
                                     if r["plate_id"] == p and r["well"] == w)]
check(not bad, f"every JSON compound_full matches the CSV {bad[:3]}")

print("\n=== 7. pm_plates.csv aggregates ===")
pl = load("pm_plates.csv")
check(len(pl) == 10, f"10 plate rows (found {len(pl)})")
for r in pl:
    sub = [x for x in pm if x["plate_id"] == r["plate_id"]]
    check(int(r["n_wells"]) == len(sub) == 96, f'{r["plate_id"]}: n_wells correct')
    check(int(r["n_test_wells"]) == sum(1 for x in sub if x["well_type"] == "test"),
          f'{r["plate_id"]}: n_test_wells correct')

print("\n=== 8. organisms.csv / phenotypes.csv referential integrity ===")
org = load("organisms.csv"); ph = load("phenotypes.csv")
oids = [r["organism_id"] for r in org]
check(len(set(oids)) == len(oids), "organism_id is unique")
check(all(re.fullmatch(r"[A-Z0-9_]+", o) for o in oids), f"organism_id is a safe slug {oids}")
orphan = sorted({r["organism_id"] for r in ph} - set(oids))
check(not orphan, f"no phenotype references an unknown organism {orphan}")
wells = {(r["plate_id"], r["well"]) for r in pm}
badw = sorted({(r["plate_id"], r["well"]) for r in ph} - wells)
check(not badw, f"every phenotype points at a real well {badw[:5]}")
dup = [k for k, c in Counter((r["organism_id"], r["plate_id"], r["well"]) for r in ph).items() if c > 1]
check(not dup, f"(organism_id, plate_id, well) is unique {dup[:3]}")
sid = {(r["plate_id"], r["well"]): r["substrate_id"] for r in pm}
bad = [(r["organism_id"], r["plate_id"], r["well"]) for r in ph
       if r["substrate_id"] != sid[(r["plate_id"], r["well"])]]
check(not bad, f"phenotype substrate_id agrees with the plate map {bad[:3]}")
bad = [(r["organism_id"], r["plate_id"], r["well"]) for r in ph
       if r["compound"] != next(x["compound"] for x in pm
                                if (x["plate_id"], x["well"]) == (r["plate_id"], r["well"]))]
check(not bad, f"phenotype compound agrees with the plate map {bad[:3]}")
check({r["call"] for r in ph} <= {"positive","negative","unknown"}, "call uses documented values")
bad = [(r["organism_id"], r["well"]) for r in ph
       if r["value_type"] == "binary_activity"
       and r["call"] != {"1":"positive","0":"negative"}.get(r["value"], "unknown")]
check(not bad, f"call is consistent with value for binary_activity {bad[:3]}")

print("\n=== 9. soft checks (data quality, not errors) ===")
warn(all(r["ncbi_taxid"] for r in org), "every organism has an ncbi_taxid")
warn(all(r["strain"] for r in org),
     f'every organism has a strain: missing {[r["organism_id"] for r in org if not r["strain"]]}')
ids = ("pubchem_cid","smiles","inchikey","kegg_id","chebi_id")
filled = {f: sum(1 for r in pm if r[f]) for f in ids}
warn(all(v == 960 for v in filled.values()), f"chemical identifiers populated: {filled}")
mm = sum(1 for r in ph if r["name_agrees_with_plate_map"] == "no")
warn(mm == 0, f"{mm} phenotype rows use a source synonym differing from the plate map "
              f"(see phenotypes_name_mismatches.csv)")
cov = Counter(r["organism_id"] for r in ph)
warn(all(v == 960 for v in cov.values()),
     f"organism coverage of all 960 wells: {dict(cov)}")

print(f"\n{'='*62}\n{len(fails)} FAIL   {len(warns)} WARN")
if fails:
    print("\nFAILURES:"); [print("  -", m) for m in fails]
print()
sys.exit(1 if fails else 0)
