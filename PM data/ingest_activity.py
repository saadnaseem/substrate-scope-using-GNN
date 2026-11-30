"""Seed organisms.csv + phenotypes.csv from the activity files already in this repo.

Each source file is a bare ordered list of substrates with no well labels. The
`well_order` below records the positional convention that was verified against
pm_plate_maps.csv by exact compound-name match (see README.md, 'Provenance').
Re-run this script to regenerate; edit ORGANISMS/SOURCES to add datasets.
"""
import csv, os, re, json
import openpyxl

GNN = "<REPO>"
OUT = f"{GNN}/PM data"
MAP = list(csv.DictReader(open(f"{OUT}/pm_plate_maps.csv", encoding="utf-8")))
BY_WELL = {(r["plate_id"], r["well"]): r for r in MAP}

def well_order(spec):
    """spec: [(plate_id, skip_A01), ...] -> ordered list of (plate_id, well)"""
    o = []
    for plate, skip in spec:
        for R in "ABCDEFGH":
            for c in range(1, 13):
                w = f"{R}{c:02d}"
                if skip and w == "A01": continue
                o.append((plate, w))
    return o

ORGANISMS = [
 dict(organism_id="ECOLI",  scientific_name="Escherichia coli", strain="",
      ncbi_taxid="562", genome_accession="", domain="Bacteria", gram="negative",
      notes="STRAIN UNCONFIRMED - source workbook sits alongside a table comparing "
            "Nissle 1917 vs K-12 MG1655; confirm which strain Sheet3 reports."),
 dict(organism_id="PPUTIDA", scientific_name="Pseudomonas putida", strain="KT2440",
      ncbi_taxid="160488", genome_accession="", domain="Bacteria", gram="negative",
      notes="activity_putida.csv has 261 rows in an ordering that does NOT match the "
            "PM plate sequence - not ingested, see README 'Open questions'."),
 dict(organism_id="SCEREVISIAE", scientific_name="Saccharomyces cerevisiae", strain="",
      ncbi_taxid="4932", genome_accession="", domain="Eukaryota", gram="",
      notes="Ingested from activity_sacc.csv (383 rows = PM1 A02-H12 + PM2A + PM3B + PM4A)."),
]

SOURCES = [
 dict(organism_id="ECOLI", dataset="ecoli_acitivity.xlsx#Sheet3",
      path="Data/ecoli/ecoli_acitivity.xlsx", sheet="Sheet3",
      name_col="Compound", act_col="Activity",
      order=well_order([("PM1", False), ("PM2A", True), ("PM3B", True)])),
 dict(organism_id="SCEREVISIAE", dataset="activity_sacc.csv",
      path="Data/Data with SMILES/activity_sacc.csv", sheet=None,
      name_col="Compound", act_col="Activity",
      order=well_order([("PM1", True), ("PM2A", False), ("PM3B", False), ("PM4A", False)])),
]

def read_rows(src):
    p = f"{GNN}/{src['path']}"
    if src["sheet"]:
        ws = openpyxl.load_workbook(p, read_only=True)[src["sheet"]]
        it = ws.iter_rows(values_only=True)
        hdr = [str(c) if c is not None else "" for c in next(it)]
        return [dict(zip(hdr, r)) for r in it if r and r[0] is not None]
    return list(csv.DictReader(open(p, encoding="utf-8-sig")))

def nm(s):
    s = str(s).lower().replace("’", "'").replace("ß", "b").replace("β", "b")
    for a, b in [("gamma","g"),("γ","g"),("alpha","a"),("α","a"),("delta","d"),
                 ("δ","d"),("beta","b"),("epsilon","e"),("ε","e")]:
        s = s.replace(a, b)
    return re.sub(r"[^a-z0-9]", "", s)

pheno, mismatch = [], []
for src in SOURCES:
    rows = read_rows(src)
    if len(rows) != len(src["order"]):
        raise SystemExit(f"{src['dataset']}: {len(rows)} rows but convention expects "
                         f"{len(src['order'])} - refusing to guess.")
    for i, (row, (plate, well)) in enumerate(zip(rows, src["order"])):
        ref = BY_WELL[(plate, well)]
        src_name = str(row[src["name_col"]]).strip()
        act = str(row[src["act_col"]]).strip()
        agree = nm(src_name) == nm(ref["compound_full"])
        if not agree:
            mismatch.append(dict(organism_id=src["organism_id"], dataset=src["dataset"],
                                 position=i+1, plate_id=plate, well=well,
                                 plate_map_compound=ref["compound_full"],
                                 source_label=src_name))
        pheno.append(dict(
            organism_id=src["organism_id"], plate_id=plate, well=well,
            substrate_id=ref["substrate_id"], compound=ref["compound"],
            value=act, value_type="binary_activity",
            call={"1":"positive","0":"negative"}.get(act, "unknown"),
            source_label=src_name, source_dataset=src["dataset"],
            name_agrees_with_plate_map="yes" if agree else "no", notes=""))

with open(f"{OUT}/organisms.csv","w",newline="",encoding="utf-8") as f:
    w=csv.DictWriter(f,list(ORGANISMS[0].keys())); w.writeheader(); w.writerows(ORGANISMS)
with open(f"{OUT}/phenotypes.csv","w",newline="",encoding="utf-8") as f:
    w=csv.DictWriter(f,list(pheno[0].keys())); w.writeheader(); w.writerows(pheno)
with open(f"{OUT}/phenotypes_name_mismatches.csv","w",newline="",encoding="utf-8") as f:
    w=csv.DictWriter(f,list(mismatch[0].keys())); w.writeheader(); w.writerows(mismatch)

from collections import Counter
print("organisms:", len(ORGANISMS))
print("phenotype rows:", len(pheno), dict(Counter(p["organism_id"] for p in pheno)))
print("calls:", dict(Counter(p["call"] for p in pheno)))
print("name mismatches to review:", len(mismatch))
