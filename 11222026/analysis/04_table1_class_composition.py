"""Table 1: composition of the training set by chemical class, with growth and evidence source.

Why this exists: the user wants the class table shown in the chemical-space report as a CSV to
put in the manuscript. It is computed from the same coordinates file step 02 wrote (which holds
chem_class, activity and evidence_group for all 226 compounds), so the counts match Figs 1-2.

Share growing carries a Wilson 95% interval: with n as small as 2-7 a bare percentage overstates
what is known. Evidence-source counts are included because the Fitness Browser records only growth
conditions (no negatives), so a class's share growing partly reflects where its labels came from.

Input:  output/02_chemical_space/embedding_coordinates.csv (T-004)
Output: output/02_chemical_space/table1_class_composition.csv, output/manifest_04_table1.json
Run from 11222026/:
    ~/miniconda3/envs/substrate-gnn/bin/python analysis/04_table1_class_composition.py
"""
import hashlib
import json
import math
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
COORDS = ROOT / "output/02_chemical_space/embedding_coordinates.csv"
OUT = ROOT / "output/02_chemical_space/table1_class_composition.csv"

# Display order = Table order (by class size, as in the figures); first-match SMARTS priority
# from analysis/putida/scripts/03_splits.py is given so a reader can see how ties were broken.
ORDER = ["carboxylic_acid", "amine_amide", "polyol", "sugar", "amino_acid", "aromatic",
         "alcohol_carbonyl", "nucleoside", "phosphate", "sulfur_species"]
NICE = {"carboxylic_acid": "Carboxylic acid", "amine_amide": "Amine / amide", "polyol": "Polyol",
        "sugar": "Sugar", "amino_acid": "Amino acid", "aromatic": "Aromatic",
        "alcohol_carbonyl": "Alcohol / carbonyl", "nucleoside": "Nucleoside / nucleobase",
        "phosphate": "Phosphate", "sulfur_species": "Sulfur-containing"}
PRIORITY = {"phosphate": 1, "sulfur_species": 2, "nucleoside": 3, "aromatic": 4, "amino_acid": 5,
            "amine_amide": 6, "sugar": 7, "carboxylic_acid": 8, "polyol": 9, "alcohol_carbonyl": 10}


def wilson(k, n, z=1.959964):
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return max(0.0, c - h), min(1.0, c + h)


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


df = pd.read_csv(COORDS)
assert len(df) == 226 and set(df.chem_class) == set(ORDER)


def row(label, s, prio=""):
    n, k = len(s), int(s.activity.sum())
    lo, hi = wilson(k, n)
    ev = s.evidence_group.value_counts()
    return {"Chemical class": label, "SMARTS priority": prio, "n": n, "Grows": k,
            "No growth": n - k, "Share growing (%)": round(100 * k / n, 1),
            "95% CI low (%)": round(100 * lo, 1), "95% CI high (%)": round(100 * hi, 1),
            "Biolog only": int(ev.get("biolog", 0)),
            "Fitness Browser only": int(ev.get("fitness_browser", 0)),
            "Both sources": int(ev.get("both", 0))}


rows = [row(NICE[c], df[df.chem_class == c], PRIORITY[c]) for c in ORDER]
rows.append(row("All compounds", df))
pd.DataFrame(rows).to_csv(OUT, index=False)

(ROOT / "output/manifest_04_table1.json").write_text(json.dumps(dict(
    step="04_table1", run_utc=datetime.now(timezone.utc).isoformat(timespec="seconds"),
    producer=dict(path="analysis/04_table1_class_composition.py", sha256=sha(__file__)),
    inputs={str(COORDS.relative_to(ROOT)): sha(COORDS)},
    outputs={str(OUT.relative_to(ROOT)): sha(OUT)},
    settings=dict(interval="Wilson score, 95%")), indent=2))
print(pd.DataFrame(rows).to_string(index=False))
