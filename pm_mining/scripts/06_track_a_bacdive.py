#!/usr/bin/env python3
"""Track A: harvest BacDive metabolite-utilization calls as an independent check.

BacDive records strain-level "does this organism use this metabolite" calls
curated from the taxonomic literature. They are not PM data -- different
assays, different thresholds, mostly older API-strip results -- so this is
not a source of truth we can copy from. It is something better: a second
opinion produced by a completely different pipeline, which means agreement
is real evidence and disagreement is a lead worth chasing.

Writes:
  out/bacdive_utilization.csv  -- one row per (strain, metabolite) call
  out/bacdive_agreement.csv    -- our pilot calls joined against BacDive

Usage: 06_track_a_bacdive.py "Pseudomonas putida" "Listeria monocytogenes" ...
       (with no arguments, uses the species present in the pilot output)
"""
import csv
import json
import re
import os
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pmlib.plates import PlateReference                            # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE = os.path.join(ROOT, "cache", "bacdive")
OUT_UTIL = os.path.join(ROOT, "out", "bacdive_utilization.csv")
OUT_AGREE = os.path.join(ROOT, "out", "bacdive_agreement.csv")
API = "https://api.bacdive.dsmz.de"
UA = "pm-mining/0.1 (LBNL; <EMAIL>)"

_LAST = [0.0]

# Which BacDive assay kinds are comparable to a PM growth call.
#
# This distinction is the whole reason BacDive cannot simply be merged in.
# A Phenotype MicroArray measures respiration/growth with the test compound
# as the SOLE carbon (or N/P/S) source. Most BacDive utilization entries come
# from API strips, where "builds acid from glucose" means the organism
# acidified a rich base medium containing glucose -- an organism can do that
# without being able to grow on glucose alone, and vice versa. Merging those
# in as growth calls would inject thousands of subtly wrong labels.
COMPARABLE_KINDS = {
    "growth",          # explicitly growth
    "carbon source",   # sole-carbon-source test
    "energy source",   # sole-energy-source test
    "respiration",     # what the OmniLog actually measures
    "assimilation",    # API 20NE assimilation = growth on sole C source
}
EXCLUDED_KINDS = {
    "builds acid from",   # acidification of a rich medium, not growth
    "fermentation",       # anaerobic acid/gas production, different question
    "hydrolysis",         # extracellular enzyme activity, not growth
    "reduction",          # e.g. nitrate reduction, not a carbon source test
    "degradation",        # breakdown without demonstrated growth
    "builds gas from",
}


def _get(url, cache_key=None):
    if cache_key:
        p = os.path.join(CACHE, cache_key + ".json")
        if os.path.exists(p):
            try:
                return json.load(open(p, encoding="utf-8"))
            except json.JSONDecodeError:
                pass
    dt = time.time() - _LAST[0]
    if dt < 0.4:
        time.sleep(0.4 - dt)
    _LAST[0] = time.time()
    raw = subprocess.run(
        ["curl", "-s", "--max-time", "60", "-A", UA, "-H", "Accept: application/json", url],
        capture_output=True).stdout
    try:
        d = json.loads(raw.decode("utf-8", "replace"))
    except json.JSONDecodeError:
        return None
    if cache_key:
        os.makedirs(CACHE, exist_ok=True)
        json.dump(d, open(p, "w", encoding="utf-8"))
    return d


def strain_ids(species, cap=60):
    genus, _, sp = species.partition(" ")
    if not sp:
        return []
    ids, page = [], 0
    while len(ids) < cap:
        d = _get(f"{API}/taxon/{genus}/{sp}?page={page}", f"taxon_{genus}_{sp}_{page}")
        if not d or not d.get("results"):
            break
        ids.extend(d["results"])
        if not d.get("next"):
            break
        page += 1
    return ids[:cap]


def fetch_strains(ids):
    """Fetch strain records one at a time.

    The API's /fetch endpoint takes a single BacDive id -- a comma-separated
    list returns 404, so there is no batch form to exploit. Each response is
    cached, so the per-strain cost is paid once.
    """
    out = {}
    for n, sid in enumerate(ids, 1):
        d = _get(f"{API}/fetch/{sid}", f"fetch_{sid}")
        if d and isinstance(d.get("results"), dict):
            out.update(d["results"])
        if n % 40 == 0:
            print(f"      ...{n}/{len(ids)} strains")
    return out


def main(species_list):
    ref = PlateReference()

    if not species_list:
        obs_path = os.path.join(ROOT, "out", "observations_pilot.csv")
        rows = list(csv.DictReader(open(obs_path, encoding="utf-8-sig")))
        species_list = sorted({r["organism_name"] for r in rows if r["organism_name"]})
    print("species:", species_list)

    util = []
    for sp in species_list:
        ids = strain_ids(sp)
        print(f"  {sp:34} {len(ids)} BacDive strains")
        if not ids:
            continue
        for sid, rec in fetch_strains(ids).items():
            tax = rec.get("Name and taxonomic classification", {}) or {}
            lpsn = tax.get("LPSN", {}) if isinstance(tax.get("LPSN"), dict) else {}
            name = lpsn.get("species") or tax.get("species") or sp
            # BacDive reports "Salmonella enterica subsp. enterica"; our
            # extraction records "Salmonella enterica". Join on the binomial.
            name = re.sub(r"\s+(subsp\.|pv\.|var\.|serovar|biovar)\s+\S+", "", name).strip()
            strain = tax.get("strain designation", "")
            pm = rec.get("Physiology and metabolism", {}) or {}
            mu = pm.get("metabolite utilization")
            items = mu if isinstance(mu, list) else ([mu] if mu else [])
            for it in items:
                if not isinstance(it, dict):
                    continue
                kind = (it.get("kind of utilization tested") or "").lower().strip()
                if kind not in COMPARABLE_KINDS:
                    continue
                met = it.get("metabolite", "")
                act = (it.get("utilization activity") or "").strip()
                res = ref.resolve(met)
                w = res["wells"][0] if res["wells"] and res["status"] != "plate_conflict" else None
                util.append({
                    "bacdive_id": sid,
                    "assay_kind": kind,
                    "organism_name": name,
                    "strain_designation": strain if isinstance(strain, str) else "",
                    "metabolite": met,
                    "chebi_id": it.get("Chebi-ID", ""),
                    "activity": act,
                    "call": {"+": "positive", "-": "negative", "+/-": "weak"}.get(act, ""),
                    "plate": w["plate_short"] if w else "",
                    "well": w["well"] if w else "",
                    "compound": w["compound"] if w else "",
                    "kegg_id": w["kegg_compound"] if w else "",
                    "resolution_status": res["status"],
                })

    _write(OUT_UTIL, util)
    onpm = [u for u in util if u["plate"]]
    print(f"\nwrote {OUT_UTIL}  ({len(util)} growth calls; {len(onpm)} map to a PM1-8 well)")

    compare(ref, util)


def compare(ref, util):
    """Join our pilot calls to BacDive at (species, plate, well)."""
    obs_path = os.path.join(ROOT, "out", "observations_pilot.csv")
    if not os.path.exists(obs_path):
        return
    ours = [r for r in csv.DictReader(open(obs_path, encoding="utf-8-sig"))
            if r["plate"] and r["call"] in ("positive", "negative", "weak") and not r["flags"]]

    bd = {}
    for u in util:
        if not u["plate"] or not u["call"]:
            continue
        bd.setdefault((u["organism_name"], u["plate"], u["well"]), set()).add(u["call"])

    rows, agree, disagree = [], 0, 0
    for o in ours:
        key = (o["organism_name"], o["plate"], o["well"])
        if key not in bd:
            continue
        theirs = bd[key]
        # BacDive aggregates many strains; count it as agreement if our call is
        # among the calls BacDive reports for that species
        ok = o["call"] in theirs
        agree += ok
        disagree += (not ok)
        rows.append({
            "organism_name": o["organism_name"], "strain_id": o["strain_id"],
            "plate": o["plate"], "well": o["well"], "compound": o["compound_name"],
            "our_call": o["call"], "bacdive_calls": ";".join(sorted(theirs)),
            "agrees": "yes" if ok else "no",
            "paper_doi": o["paper_doi"],
        })

    _write(OUT_AGREE, rows)
    tot = agree + disagree
    print(f"wrote {OUT_AGREE}  ({tot} comparable cells)")
    if tot:
        print(f"  agree {agree}/{tot} ({100*agree/tot:.0f}%)   disagree {disagree}")
        print("  NOTE: BacDive aggregates across strains of a species, so a disagreement")
        print("        is often real strain variation, not an extraction error.")


def _write(path, rows):
    if not rows:
        print("  (nothing to write for", os.path.basename(path), ")")
        return
    with open(path, "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)


if __name__ == "__main__":
    main(sys.argv[1:])
