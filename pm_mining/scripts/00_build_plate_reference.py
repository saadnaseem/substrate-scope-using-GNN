#!/usr/bin/env python3
"""Build the merged PM1-PM8 plate reference from two independent sources.

Sources:
  * DuctApe          -- combogenomics/DuctApe, ductape/storage/data/biolog.tsv
  * PMkbase          -- SBRG/PM_Activity_Calls, Plate_layouts/*.tsv

They agree on all 768 wells of PM1-PM8 and on 764/768 compound names, which
is strong evidence both are faithful transcriptions of the Biolog layouts.
The disagreements are worth keeping rather than averaging away:

  * DuctApe truncates two compound names, so PMkbase is preferred for names.
  * The two disagree on 5 KEGG compound IDs, and neither source is right in
    every case -- so each is adjudicated explicitly below, with a reason.

Using one source alone would silently carry 2-3 wrong KEGG identifiers into
every downstream mapping.
"""
import csv
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
OUT = os.path.join(DATA, "pm_plate_reference_PM1-PM8.v2.csv")

PMK_FILES = {"PM01": "PM1", "PM02A": "PM2", "PM03B": "PM3", "PM04A": "PM4",
             "PM05": "PM5", "PM06": "PM6", "PM07": "PM7", "PM08": "PM8"}

# Adjudicated KEGG IDs where the two sources conflict.
# value = (kegg_id_to_use, reason). kegg_id "" means "neither is right --
# leave empty and flag", which is preferable to recording a wrong identifier.
KEGG_ADJUDICATION = {
    ("PM1", "B09"): ("C00186", "L-Lactic acid = (S)-lactate = C00186; DuctApe's C01432 is generic lactate"),
    ("PM1", "C03"): ("", "DL-Malic acid is a racemate; PMkbase gives a KEGG DRUG id (D04843), DuctApe gives (R)-malate only. Neither represents the racemate -- left empty, see kegg_note"),
    ("PM2", "E03"): ("C02226", "Citraconic acid = 2-methylmaleate = C02226; PMkbase's C00815 (citramalate) is a different compound"),
    ("PM3", "D04"): ("C00192", "Parent compound hydroxylamine; PMkbase gives the hydrochloride salt"),
    ("PM3", "E12"): ("C01132", "N-Acetyl-D-galactosamine exactly; DuctApe's C01074 is the generic form"),
}
KEGG_NOTE = {
    ("PM1", "C03"): "racemate; L-form C00149, D-form C00497",
}


def load_ductape():
    path = os.path.join(DATA, "ductape_biolog_plates_PM1-PM25.tsv")
    out = {}
    for line in open(path, encoding="utf-8"):
        if line.startswith("#") or not line.strip():
            continue
        f = line.rstrip("\n").split("\t")
        if len(f) < 9:
            f += [""] * (9 - len(f))
        plate, well, _conc, zero, chem, cas, co, moa, cat = f[:9]
        n = plate[2:].lstrip("0")
        if not n.isdigit() or not (1 <= int(n) <= 8):
            continue
        out[(f"PM{n}", well)] = {"compound": chem.strip(), "cas": cas.replace("CAS", "").strip(),
                                 "kegg": co.strip(), "moa": moa.strip(),
                                 "category": cat.strip(), "control_well": zero.strip()}
    return out


def load_pmkbase():
    out = {}
    for fname, short in PMK_FILES.items():
        path = os.path.join(DATA, "pmkbase", f"{fname}.tsv")
        if not os.path.exists(path):
            continue
        for r in csv.DictReader(open(path, encoding="utf-8"), delimiter="\t"):
            out[(short, r["Well"].strip())] = {
                "compound": r["Compound"].strip(),
                "kegg": (r.get("KEGG ID") or "").strip(),
                "cas": (r.get("CAS ID") or "").replace("CAS", "").strip(),
                "moa": (r.get("Description") or "").strip(),
            }
    return out


def main():
    duc, pmk = load_ductape(), load_pmkbase()
    keys = sorted(set(duc) | set(pmk), key=lambda k: (int(k[0][2:]), k[1]))
    print(f"DuctApe wells={len(duc)}  PMkbase wells={len(pmk)}  union={len(keys)}")

    rows, stats = [], {"name_from_pmkbase": 0, "kegg_adjudicated": 0,
                       "kegg_one_source": 0, "kegg_agreed": 0, "kegg_none": 0}
    for k in keys:
        plate, well = k
        d, p = duc.get(k, {}), pmk.get(k, {})

        # names: PMkbase preferred (DuctApe truncates a couple)
        name = p.get("compound") or d.get("compound", "")
        alias = d.get("compound", "") if d.get("compound", "").lower() != name.lower() else ""
        if p.get("compound") and d.get("compound") and p["compound"] != d["compound"]:
            stats["name_from_pmkbase"] += 1

        dk, pk = d.get("kegg", ""), p.get("kegg", "")
        kegg_note = KEGG_NOTE.get(k, "")
        if k in KEGG_ADJUDICATION:
            kegg, reason = KEGG_ADJUDICATION[k]
            source = "adjudicated"
            kegg_note = (kegg_note + ("; " if kegg_note and reason else "") + reason).strip("; ")
            stats["kegg_adjudicated"] += 1
        elif dk and pk and dk == pk:
            kegg, source = dk, "both"
            stats["kegg_agreed"] += 1
        elif dk or pk:
            kegg = dk or pk
            source = "ductape" if dk else "pmkbase"
            stats["kegg_one_source"] += 1
        else:
            kegg, source = "", "none"
            stats["kegg_none"] += 1

        # A KEGG DRUG id (D-prefix) is not a COMPOUND id -- joining on it
        # against KEGG COMPOUND silently fails or hits the wrong entry. Move
        # it to its own column rather than discarding the information.
        kegg_drug = ""
        if kegg.startswith("D"):
            kegg_drug = kegg
            kegg_note = (kegg_note + "; KEGG DRUG id moved to kegg_drug").strip("; ")
            kegg, source = "", "drug_id_only"

        is_ctrl = "negative control" in name.lower()
        rows.append({
            "plate": f"PM{int(plate[2:]):02d}",
            "plate_short": plate,
            "well": well,
            "compound": name,
            "compound_alias": alias,
            "is_negative_control": "yes" if is_ctrl else "no",
            "cas": p.get("cas") or d.get("cas", ""),
            "kegg_compound": kegg,
            "kegg_drug": kegg_drug,
            "kegg_url": f"https://www.kegg.jp/entry/{kegg}" if kegg else "",
            "kegg_source": source,
            "kegg_note": kegg_note,
            "moa_class": d.get("moa") or p.get("moa", ""),
            "nutrient_category": d.get("category", ""),
            "control_well": d.get("control_well", ""),
            "in_ductape": "yes" if d else "no",
            "in_pmkbase": "yes" if p else "no",
        })

    with open(OUT, "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)

    print(f"wrote {OUT}  ({len(rows)} wells)")
    for k, v in stats.items():
        print(f"  {k:20} {v}")
    print(f"  with KEGG compound {sum(1 for r in rows if r['kegg_compound'])}")
    print(f"  KEGG DRUG id only  {sum(1 for r in rows if r['kegg_drug'])}")
    print(f"  with CAS           {sum(1 for r in rows if r['cas'])}")
    print(f"  in both sources    {sum(1 for r in rows if r['in_ductape']=='yes' and r['in_pmkbase']=='yes')}")


if __name__ == "__main__":
    main()
