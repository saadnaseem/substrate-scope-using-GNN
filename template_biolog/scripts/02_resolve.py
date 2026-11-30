#!/usr/bin/env python
"""Step 02 -- look up every in-scope compound name by several independent routes.

Nothing is decided here; step 03 adjudicates. For each distinct name on PM1-PM8 this records
the PubChem compound(s) reached by:

  name    PubChem name lookup: a hand-written query from data/manual_structures.csv if there is
          one, else mechanical spelling variants of the Biolog label (Greek letters spelled
          out, "Keto-Glutaric" -> "Ketoglutaric", ...)
  kegg    KEGG compound id from the DuctApe-derived PM1-PM8 reference -> KEGG's own PubChem deposit
  cas     CAS number from the same reference -> PubChem synonym lookup (often the salt or hydrate)
  chebi   ChEBI id from opm (independently curated; the only curated id on the peptide plates)
  built   peptides only: the structure built residue by residue with RDKit from the label
          ("Ala-Gln", "D-Ala-Gly", "β-Ala-His", "γ-Glu-Gly"), then looked up by InChIKey

Every response is cached in data/structure_cache.json, so a re-run needs no network unless a
name or identifier is new. The only host contacted is pubchem.ncbi.nlm.nih.gov, and the only
things sent are compound names, CAS numbers, KEGG/ChEBI ids and InChIKeys.

Output: data/resolved_raw.json
"""

from __future__ import annotations

import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

import pandas as pd
from rdkit import Chem, RDLogger
from rdkit.Chem import AllChem

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _lib import (DATA, ENC, MANUAL, PM18_REF, RESOLVED_RAW, STRUCTURE_CACHE, WELLS, safe_path,  # noqa: E402
                  trace)

RDLogger.DisableLog("rdApp.*")
UA = "pm-structure-lookup/0.1"
BASE = "https://pubchem.ncbi.nlm.nih.gov/rest/pug"
PROPS = "SMILES,ConnectivitySMILES,InChIKey,MolecularFormula,MolecularWeight,IUPACName,Charge,Title"
OPM = DATA / "opm_identifiers.csv"

CACHE: dict = {}
_last = [0.0]
_new = [0]


def get(path: str):
    """GET one PUG REST path; None for 'not found'. Cached on the path."""
    if path in CACHE:
        return CACHE[path]
    val = "ERROR"
    for attempt in range(6):
        wait = 0.25 - (time.time() - _last[0])          # stay under PubChem's 5 requests/s
        if wait > 0:
            time.sleep(wait)
        _last[0] = time.time()
        try:
            req = urllib.request.Request(BASE + path, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=60) as r:
                val = json.loads(r.read().decode("utf-8"))
            break
        except urllib.error.HTTPError as e:
            if e.code in (400, 404):
                val = None
                break
            time.sleep(2 + 3 * attempt)
        except Exception:  # noqa: BLE001 -- network hiccup: back off and retry
            time.sleep(2 + 3 * attempt)
    if val == "ERROR":
        return val                                       # not cached, so a re-run retries it
    CACHE[path] = val
    _new[0] += 1
    if _new[0] % 50 == 0:
        safe_path(STRUCTURE_CACHE).write_text(json.dumps(CACHE))
        print(f"  .. {_new[0]} new requests", flush=True)
    return val


def _cids(j, key="IdentifierList"):
    if not j or j == "ERROR":
        return []
    if key == "IdentifierList":
        return j.get("IdentifierList", {}).get("CID", [])
    out = []
    for info in j.get("InformationList", {}).get("Information", []):
        out += info.get("CID", [])
    return out


def cids_by_name(name):
    return _cids(get("/compound/name/" + urllib.parse.quote(name, safe="") + "/cids/JSON"))


def cids_by_source(source, sid):
    return _cids(get(f"/substance/sourceid/{source}/{urllib.parse.quote(str(sid), safe='')}/cids/JSON"), "info")


def cids_by_inchikey(key):
    return _cids(get(f"/compound/inchikey/{key}/cids/JSON"))


GREEK = {"α": "alpha", "β": "beta", "γ": "gamma", "δ": "delta", "ε": "epsilon", "ω": "omega"}
JOIN_PREFIX = ("Keto", "Hydroxy", "Amino", "Methyl", "Deoxy", "Phospho", "Bromo", "Mono", "Phenyl",
               "Acetyl", "Thio", "Phosphono", "Dihydroxy", "Oxalo")


def variants(name: str) -> list:
    """Spelling variants of a Biolog label, most literal first."""
    out = [name]
    g = name
    for k, v in GREEK.items():
        g = g.replace(k, v)
    out.append(g)
    j = re.sub(r"(?<=[a-z])-N-(?=[A-Z][a-z])", "-", g)          # "Amino-N-Butyric" -> "Amino-Butyric"
    for _ in range(2):
        for p in JOIN_PREFIX:
            j = re.sub(rf"({p})[\s-]+(?=[A-Za-z])", lambda m: m.group(1), j, flags=re.I)
    out.append(j)
    out.append(re.sub(r"(?<=[a-z])-(?=[A-Z][a-z])", "", j))
    out.append(j.replace("-", " "))
    if re.search(r"\sAcid$", j, flags=re.I):
        out.append(re.sub(r"\s+", "", re.sub(r"\s+Acid$", "", j, flags=re.I)) + " acid")
    seen, res = set(), []
    for v in out:
        v = v.strip()
        if v and v.lower() not in seen:
            seen.add(v.lower())
            res.append(v)
    return res


# ---- peptides ---------------------------------------------------------------------------
AA = dict(Ala="A", Arg="R", Asn="N", Asp="D", Cys="C", Gln="Q", Glu="E", Gly="G", His="H", Ile="I",
          Leu="L", Lys="K", Met="M", Phe="F", Pro="P", Ser="S", Thr="T", Trp="W", Tyr="Y", Val="V")
PEP_TOKEN = re.compile(r"(?:(γ-D|γ|β|D)-)?([A-Z][a-z]{2})")
AMIDE = AllChem.ReactionFromSmarts("[CX3:1](=[O:2])[OX2H1].[NX3;H2;!$(NC=O):3][CX4:4]>>[C:1](=[O:2])[N:3][C:4]")


def build_peptide(name: str):
    """Canonical SMILES for a peptide label, or None if the label is not one.

    Plain residues are L (the Biolog convention, and what PubChem assumes for 'Ala-Gln');
    a ``D-`` prefix makes that residue D; ``β-Ala`` is 3-aminopropanoic acid; ``γ-Glu`` and
    ``γ-D-Glu`` are linked through the side-chain carboxyl.
    """
    toks, pos = [], 0
    while pos < len(name):
        m = PEP_TOKEN.match(name, pos)
        if not m or m.group(2) not in AA:
            return None
        toks.append((m.group(1) or "", m.group(2)))
        pos = m.end()
        if pos < len(name):
            if name[pos] != "-":
                return None
            pos += 1
    if len(toks) < 2:
        return None
    if all(p in ("", "D") for p, _ in toks):
        helm = ".".join((f"[d{AA[a]}]" if p == "D" and a != "Gly" else AA[a]) for p, a in toks)
        mol = Chem.MolFromHELM(f"PEPTIDE1{{{helm}}}$$$$")
        return Chem.MolToSmiles(mol) if mol else None
    if len(toks) != 2:
        return None
    (p1, a1), (p2, a2) = toks
    if p1 in ("γ", "γ-D") and a1 == "Glu" and p2 == "" and a2 == "Gly":
        centre = "[C@@H]" if p1 == "γ" else "[C@H]"
        return Chem.CanonSmiles(f"N{centre}(CCC(=O)NCC(=O)O)C(=O)O")

    def unit(p, a):
        if p == "β" and a == "Ala":
            return Chem.MolFromSmiles("NCCC(=O)O")
        return Chem.MolFromSequence(AA[a]) if p == "" else None
    acid, amine = unit(p1, a1), unit(p2, a2)
    if acid is None or amine is None:
        return None
    prods = {Chem.MolToSmiles(p[0]) for p in AMIDE.RunReactants((acid, amine))}
    prods = {s for s in prods if Chem.MolFromSmiles(s) is not None}
    return sorted(prods)[0] if len(prods) == 1 else None


def main() -> int:
    global CACHE
    if STRUCTURE_CACHE.exists():
        CACHE = json.loads(STRUCTURE_CACHE.read_text())
    wells = pd.read_csv(WELLS, encoding=ENC)
    ref = pd.read_csv(PM18_REF, encoding=ENC)
    ref["plate_id"] = ref.plate_short.map({"PM1": "PM1", "PM2": "PM2A", "PM3": "PM3B", "PM4": "PM4A",
                                           "PM5": "PM5", "PM6": "PM6", "PM7": "PM7", "PM8": "PM8"})
    opm = pd.read_csv(OPM, encoding=ENC, dtype=str)
    manual = pd.read_csv(MANUAL, encoding=ENC, dtype=str).fillna("")
    queries = dict(zip(manual[manual.action == "query"].name, manual[manual.action == "query"].value))

    t = (wells[wells.in_model_scope == "yes"]
         .merge(ref[["plate_id", "well", "compound", "cas", "kegg_compound"]]
                .rename(columns={"compound": "ref_name"}), on=["plate_id", "well"], how="left")
         .merge(opm, on=["plate_id", "well"], how="left"))
    names = list(dict.fromkeys(t["compound"]))
    print(f"{len(names)} distinct in-scope names", flush=True)
    result, all_cids = {}, set()
    for i, name in enumerate(names):
        rows = t[t["compound"] == name]
        rec = {"name": name, "wells": [f"{r.plate_id}:{r.well}" for r in rows.itertuples()],
               "ref_names": sorted(set(rows.ref_name.dropna())), "opm_names": sorted(set(rows.opm_name.dropna())),
               "name_query": None, "name_cids": [], "routes": {},
               "built_smiles": None, "built_inchikey": None, "built_cids": []}
        for q in ([queries[name]] if name in queries else []) + variants(name):
            c = cids_by_name(q)
            if c:
                rec["name_query"], rec["name_cids"] = q, c[:5]
                break
        for k in sorted(set(rows.kegg_compound.dropna()) | set(rows.opm_kegg.dropna())):
            rec["routes"][f"kegg:{k}"] = cids_by_source("KEGG", k)[:5]
        for c in sorted(set(rows.cas.dropna()) | set(rows.opm_cas.dropna())):
            if re.fullmatch(r"\d{2,7}-\d\d-\d", str(c)):          # skip malformed entries (e.g. EC numbers)
                rec["routes"][f"cas:{c}"] = cids_by_name(str(c))[:5]
        for c in sorted(set(rows.opm_chebi.dropna())):
            rec["routes"][f"chebi:{c}"] = cids_by_source("ChEBI", f"CHEBI:{c}")[:5]
        smi = build_peptide(name)
        if smi:
            rec["built_smiles"] = smi
            rec["built_inchikey"] = Chem.MolToInchiKey(Chem.MolFromSmiles(smi))
            rec["built_cids"] = cids_by_inchikey(rec["built_inchikey"])[:3]
        for lst in [rec["name_cids"][:1], rec["built_cids"][:1], *[v[:1] for v in rec["routes"].values()]]:
            all_cids.update(lst)
        result[name] = rec
        if (i + 1) % 100 == 0:
            print(f"{i + 1}/{len(names)} names", flush=True)
    props, cl = {}, sorted(all_cids)
    for i in range(0, len(cl), 80):
        j = get("/compound/cid/" + ",".join(map(str, cl[i:i + 80])) + f"/property/{PROPS}/JSON")
        if j and j != "ERROR":
            for p in j["PropertyTable"]["Properties"]:
                props[str(p["CID"])] = p
    missing_props = [c for c in cl if str(c) not in props]
    safe_path(STRUCTURE_CACHE).write_text(json.dumps(CACHE))
    safe_path(RESOLVED_RAW).write_text(json.dumps({"names": result, "props": props}, ensure_ascii=False, indent=1),
                                       encoding="utf-8")
    n_name = sum(bool(r["name_cids"]) for r in result.values())
    n_built = sum(bool(r["built_smiles"]) for r in result.values())
    print(f"done: {len(result)} names; {n_name} with a name hit; {n_built} built as peptides; "
          f"{len(props)} PubChem records; {_new[0]} new network requests; {len(missing_props)} CIDs without properties")
    trace("Structure lookup (step 02)", "candidate structures for every in-scope name by independent routes",
          [WELLS, PM18_REF, OPM, MANUAL], "python template_biolog/scripts/02_resolve.py",
          [(RESOLVED_RAW, f"{len(result)} names, {len(props)} PubChem records"),
           (STRUCTURE_CACHE, f"{len(CACHE)} cached PubChem responses")],
          f"Routes: name, KEGG, CAS, ChEBI (opm), built peptides. {_new[0]} new requests this run; "
          f"PubChem PUG REST only.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
