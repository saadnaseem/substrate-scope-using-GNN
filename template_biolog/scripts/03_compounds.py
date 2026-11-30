#!/usr/bin/env python
"""Step 03 -- adjudicate the lookup routes into one structure per compound.

For every in-scope name (PM1-PM8 test wells) this picks a structure, says how well the
independent routes agree on it, and collapses names that are the same molecule into one
compound row.

Choice (first that applies):
  1. ``data/manual_structures.csv``: ``exclude`` (no single structure: polymer, mixture, metal
     complex, inorganic nutrient salt, disputed label), ``route`` (use the KEGG / CAS / ChEBI
     route instead of the name hit) or ``smiles`` (a hand-written structure, used where every
     database record lacks stereo the label implies), each with its reason written next to it.
  2. A peptide built from its label -- stereochemistry is fixed by construction.
  3. The PubChem name hit.
  4. Otherwise the route most other routes agree with (KEGG, then ChEBI, then CAS).

Reducing sugars: the anomeric centre is left undefined unless the label names alpha/beta, for
every route alike (``open_anomer``), so records that fix a crystal anomer still compare equal.

Comparison is on the **parent** structure: largest organic fragment, uncharged, so that a salt
or hydrate reached through a CAS number is compared as the same molecule as its free acid.

Confidence, from the routes other than the chosen one:
  A   at least one independent route gives the identical parent structure (full InChIKey)
  B   independent routes agree on the skeleton only -- they differ in stereo or anomer detail
  C   no independent route reached a structure (single source)
  D   independent routes exist and none shares even the skeleton with the choice

The modelled structure (``model_smiles``) is the canonical isomeric SMILES of the parent. The
descriptor step then assigns the pH 7 species itself, exactly as the manuscript protocol does.

Outputs: out/compounds.csv       one row per distinct structure (plus one per excluded name)
         out/well_compound.csv   plate, well -> compound_id (every in-scope well)
         out/review_queue.csv    everything a person should look at, with the reason
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import pandas as pd
from rdkit import Chem, RDLogger
from rdkit.Chem import Descriptors, rdMolDescriptors
from rdkit.Chem.MolStandardize import rdMolStandardize

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _lib import (COMPOUNDS, ENC, MANUAL, MANUSCRIPT_STRUCTURES, RESOLVED_RAW, REVIEW_QUEUE, WELL_COMPOUND,  # noqa: E402
                  WELLS, safe_path, trace)

RDLogger.DisableLog("rdApp.*")
_CHOOSER = rdMolStandardize.LargestFragmentChooser(preferOrganic=True)
_UNCHARGER = rdMolStandardize.Uncharger(canonicalOrder=True)
OPEN_CARBONYL = Chem.MolFromSmarts("[CX3;H1,$(C([#6])[#6])](=O)")
HYDROXYL = Chem.MolFromSmarts("[CX4][OX2H]")
METALS = {"Fe", "Co", "Cu", "Zn", "Mg", "Mn", "Ni", "Mo"}
#: anomeric carbon of a cyclic reducing sugar (ring C with a free OH, bonded to the ring O)
HEMIACETAL = Chem.MolFromSmarts("[C;R;!$(C=O)]([OX2H1])[OX2;R][C;R]")
NAMED_ANOMER = re.compile(r"(^|[^A-Za-z])(α|β|ß)-")


def open_anomer(smiles: str, label: str) -> str:
    """Clear the anomeric stereo of a reducing sugar unless the label names alpha/beta.

    In water a reducing sugar is an equilibrium of both anomers, so a label without alpha/beta
    names neither; a database record that fixes one is recording a crystal form, not the well.
    """
    if NAMED_ANOMER.search(label):
        return smiles
    mol = Chem.MolFromSmiles(smiles)
    hits = mol.GetSubstructMatches(HEMIACETAL)
    if not hits:
        return smiles
    for hit in hits:
        mol.GetAtomWithIdx(hit[0]).SetChiralTag(Chem.ChiralType.CHI_UNSPECIFIED)
    return Chem.MolToSmiles(mol)


def parent(smiles: str):
    """(canonical parent SMILES, InChIKey) of the largest organic fragment, uncharged; (None, None) on failure."""
    mol = Chem.MolFromSmiles(smiles) if smiles else None
    if mol is None:
        return None, None
    try:
        mol = _UNCHARGER.uncharge(_CHOOSER.choose(mol))
        smi = Chem.MolToSmiles(mol)
        return smi, Chem.MolToInchiKey(Chem.MolFromSmiles(smi))
    except Exception:  # noqa: BLE001
        return None, None


def stereo_counts(mol):
    cc = Chem.FindMolChiralCenters(mol, includeUnassigned=True, useLegacyImplementation=False)
    return len(cc), sum(1 for _, c in cc if c == "?")


def adjudicate(rec: dict, props: dict, man: dict):
    """-> dict describing the chosen structure for one name."""
    cands = {}                                   # route -> (cid or None, registered SMILES)
    if rec["name_cids"] and str(rec["name_cids"][0]) in props:
        cands["name"] = (rec["name_cids"][0], props[str(rec["name_cids"][0])]["SMILES"])
    if rec["built_smiles"]:
        cands["built"] = (rec["built_cids"][0] if rec["built_cids"] else None, rec["built_smiles"])
    for route, cids in rec["routes"].items():
        if cids and str(cids[0]) in props:
            cands[route] = (cids[0], props[str(cids[0])]["SMILES"])
    m = man.get(rec["name"])
    if m is not None and m["action"] == "smiles":                # hand-written structure, reason recorded
        cands["manual"] = (None, m["value"])
    par = {r: parent(s) for r, (_, s) in cands.items()}
    par = {r: v for r, v in par.items() if v[1]}
    for r, (smi, _) in list(par.items()):                       # same anomer rule for every route
        smi = open_anomer(smi, rec["name"])
        par[r] = (smi, Chem.MolToInchiKey(Chem.MolFromSmiles(smi)))
    out = dict(name=rec["name"], route="", pubchem_cid=None, registered_smiles="", model_smiles="",
               inchikey="", confidence="", agreement="", n_routes=len(par), curated="no", curation_note="")
    if m is not None and m["action"] in ("route", "note", "query", "smiles"):
        out["curated"], out["curation_note"] = "yes", m["reason"]
    if m is not None and m["action"] == "exclude":
        out.update(route="excluded", curated="yes", curation_note=m["reason"], structure_class=m["structure_class"])
        return out
    chosen = None
    if m is not None and m["action"] == "smiles":
        chosen = "manual"
    elif m is not None and m["action"] == "route":
        hits = [r for r in par if r == m["value"] or r.startswith(m["value"] + ":")]
        if not hits:
            raise SystemExit(f"manual route '{m['value']}' for '{rec['name']}' reached no structure; fix data/manual_structures.csv")
        keys = {par[r][1] for r in hits}
        if len(keys) > 1:                                   # several ids on one route: take the one others agree with
            hits.sort(key=lambda r: -sum(par[o][1] == par[r][1] for o in par if o != r))
        chosen = hits[0]
    elif "built" in par:
        chosen = "built"
    elif "name" in par:
        chosen = "name"
    elif par:
        order = {"kegg": 0, "chebi": 1, "cas": 2}
        chosen = sorted(par, key=lambda r: (-sum(par[o][1] == par[r][1] for o in par if o != r),
                                            order.get(r.split(":")[0], 9), r))[0]
    if chosen is None:
        out.update(route="unresolved", structure_class="unresolved")
        return out
    smi, key = par[chosen]
    others = {r: v for r, v in par.items() if r != chosen and not (chosen == "built" and r == "built")}
    same = sorted(r for r, v in others.items() if v[1] == key)
    skel = sorted(r for r, v in others.items() if v[1] != key and v[1].split("-")[0] == key.split("-")[0])
    diff = sorted(r for r, v in others.items() if v[1].split("-")[0] != key.split("-")[0])
    conf = "A" if same else "B" if skel else "D" if diff else "C"
    parts = []
    if same:
        parts.append("identical: " + ", ".join(same))
    if skel:
        parts.append("same skeleton, different stereo/anomer: " + ", ".join(skel))
    if diff:
        parts.append("different compound: " + ", ".join(diff))
    out.update(route=chosen, pubchem_cid=cands[chosen][0], registered_smiles=cands[chosen][1], model_smiles=smi,
               inchikey=key, confidence=conf, agreement="; ".join(parts) or "no other route")
    return out


def main() -> int:
    wells = pd.read_csv(WELLS, encoding=ENC)
    raw = json.loads(RESOLVED_RAW.read_text(encoding="utf-8"))
    props = raw["props"]
    manual = pd.read_csv(MANUAL, encoding=ENC, dtype=str).fillna("")
    man = {}
    for r in manual.to_dict("records"):                         # a 'query' row (step 02) yields to any other action
        if r["name"] not in man or man[r["name"]]["action"] == "query":
            man[r["name"]] = r
    scope = wells[wells.in_model_scope == "yes"]
    names = list(dict.fromkeys(scope["compound"]))
    missing = [n for n in names if n not in raw["names"]]
    if missing:
        raise SystemExit(f"{len(missing)} in-scope names have not been looked up (run step 02): {missing[:5]}")
    stale = [n for n in man if n not in set(names)]
    if stale:
        raise SystemExit(f"manual_structures.csv names not on the in-scope plates: {stale}")

    picks = [adjudicate(raw["names"][n], props, man) for n in names]
    P = pd.DataFrame(picks)
    P["structure_class"] = P.get("structure_class", pd.Series(index=P.index, dtype=object))

    # ---- one row per distinct structure -------------------------------------------------
    rows, name_to_id, next_id = [], {}, 1
    by_key: dict = {}
    for p in picks:
        key = p["inchikey"] or f"NOSTRUCT::{p['name']}"
        if key not in by_key:
            by_key[key] = dict(compound_id=f"PMC{next_id:04d}", picks=[])
            next_id += 1
        by_key[key]["picks"].append(p)
        name_to_id[p["name"]] = by_key[key]["compound_id"]
    rank = {"A": 0, "B": 1, "C": 2, "D": 3, "": 4}
    for key, g in by_key.items():
        best = sorted(g["picks"], key=lambda p: rank[p["confidence"]])[0]
        gnames = [p["name"] for p in g["picks"]]
        gw = scope[scope["compound"].isin(gnames)]
        row = dict(compound_id=g["compound_id"], name=gnames[0], all_names=" | ".join(gnames),
                   wells=";".join(f"{r.plate_id}:{r.well}" for r in gw.itertuples()), n_wells=len(gw),
                   assay_categories=" | ".join(sorted(gw.assay_category.unique())))
        if best["inchikey"]:
            mol = Chem.MolFromSmiles(best["model_smiles"])
            n_st, n_und = stereo_counts(mol)
            elements = {a.GetSymbol() for a in mol.GetAtoms()}
            reg = Chem.MolFromSmiles(best["registered_smiles"])
            reg_el = {a.GetSymbol() for a in reg.GetAtoms()} if reg is not None else set()
            if (elements | reg_el) & METALS and "C" in elements and len(elements & METALS):
                sclass = "metal_complex"
            elif "C" not in elements:
                sclass = "inorganic"
            else:
                sclass = "organic"
            cid = best["pubchem_cid"]
            pr = props.get(str(cid), {}) if cid else {}
            row.update(structure_class=sclass, inchikey=best["inchikey"], model_smiles=best["model_smiles"],
                       registered_smiles=best["registered_smiles"],
                       pubchem_cid=int(cid) if cid else None, pubchem_title=pr.get("Title", ""),
                       iupac_name=pr.get("IUPACName", ""),
                       formula=rdMolDescriptors.CalcMolFormula(mol), mol_weight=round(Descriptors.MolWt(mol), 3),
                       heavy_atoms=mol.GetNumHeavyAtoms(), n_stereocentres=n_st, n_undefined_stereocentres=n_und,
                       route=best["route"], name_query=raw["names"][best["name"]]["name_query"] or "",
                       confidence=best["confidence"], agreement=best["agreement"],
                       curated="yes" if any(p["curated"] == "yes" for p in g["picks"]) else "no",
                       curation_note=" / ".join(dict.fromkeys(p["curation_note"] for p in g["picks"] if p["curation_note"])))
            row["descriptor_eligible"] = "yes" if sclass == "organic" else "no"
            row["exclusion_reason"] = "" if sclass == "organic" else (
                "inorganic ion: the organic-molecule descriptor protocol does not apply" if sclass == "inorganic"
                else "metal complex: the descriptor protocol is not valid for it")
        else:
            row.update(structure_class=best.get("structure_class") or "unresolved", inchikey="", model_smiles="",
                       registered_smiles="", pubchem_cid=None, pubchem_title="", iupac_name="", formula="",
                       mol_weight=None, heavy_atoms=None, n_stereocentres=None, n_undefined_stereocentres=None,
                       route=best["route"], name_query="", confidence="", agreement="", curated=best["curated"],
                       curation_note=best["curation_note"], descriptor_eligible="no",
                       exclusion_reason=best["curation_note"] or "no structure reached by any route")
        ids = {"kegg": set(), "cas": set(), "chebi": set()}
        for n in gnames:
            for r in raw["names"][n]["routes"]:
                kind, val = r.split(":", 1)
                ids[kind].add(val)
        row.update(kegg_ids=" | ".join(sorted(ids["kegg"])), cas_numbers=" | ".join(sorted(ids["cas"])),
                   chebi_ids=" | ".join(sorted(ids["chebi"])))
        rows.append(row)
    C = pd.DataFrame(rows)
    # same structure as a compound of the P. putida manuscript set? (read-only cross-reference)
    put = pd.read_csv(MANUSCRIPT_STRUCTURES)
    put_keys = {}
    for s in put.smiles_canonical:
        _, k = parent(s)
        if k:
            put_keys[k] = True
    C["in_putida_manuscript_set"] = C.inchikey.map(lambda k: "yes" if k and k in put_keys else "no")
    C["pubchem_cid"] = C.pubchem_cid.astype("Int64")
    for col in ("heavy_atoms", "n_stereocentres", "n_undefined_stereocentres"):
        C[col] = C[col].astype("Int64")
    cols = ["compound_id", "name", "all_names", "wells", "n_wells", "assay_categories", "structure_class",
            "descriptor_eligible", "exclusion_reason", "model_smiles", "inchikey", "pubchem_cid", "pubchem_title",
            "iupac_name", "formula", "mol_weight", "heavy_atoms", "n_stereocentres", "n_undefined_stereocentres",
            "kegg_ids", "cas_numbers", "chebi_ids", "registered_smiles", "route", "name_query", "confidence",
            "agreement", "curated", "curation_note", "in_putida_manuscript_set"]
    C = C[cols]
    C.to_csv(safe_path(COMPOUNDS), index=False, encoding=ENC)

    link = scope[["plate_id", "well", "compound", "assay_category"]].copy()
    link["compound_id"] = link["compound"].map(name_to_id)
    link = link.merge(C[["compound_id", "inchikey", "structure_class", "descriptor_eligible", "confidence"]],
                      on="compound_id", how="left")
    assert link.compound_id.notna().all() and len(link) == len(scope)
    link.to_csv(safe_path(WELL_COMPOUND), index=False, encoding=ENC)

    # ---- review queue ------------------------------------------------------------------
    q = []
    for r in C.itertuples():
        reasons = []
        if r.descriptor_eligible == "no":
            reasons.append(f"no descriptors: {r.structure_class}")
        if r.confidence in ("C", "D"):
            reasons.append({"C": "single source: no independent route confirms the structure",
                            "D": "independent routes point to a different compound"}[r.confidence])
        if r.confidence == "B":
            reasons.append("routes differ in stereo or anomer detail")
        if r.model_smiles:
            mol = Chem.MolFromSmiles(r.model_smiles)
            if mol.HasSubstructMatch(OPEN_CARBONYL) and len(mol.GetSubstructMatches(HYDROXYL)) >= 3 \
                    and not mol.HasSubstructMatch(Chem.MolFromSmarts("C(=O)[OH]")):
                reasons.append("sugar recorded in the open-chain form")
            if re.match(r"^(N-Acetyl-)?[DL]-", r.name) and r.n_stereocentres and \
                    r.n_undefined_stereocentres == r.n_stereocentres:
                reasons.append("label carries D-/L- but no stereocentre is defined")
        if r.curation_note and r.curated == "yes" and not reasons and "not found by name" not in r.curation_note \
                and "erratum" not in r.curation_note:
            reasons.append("hand-curated choice")
        if reasons:
            q.append(dict(compound_id=r.compound_id, name=r.all_names, wells=r.wells,
                          structure_class=r.structure_class, confidence=r.confidence,
                          why="; ".join(reasons), agreement=r.agreement, curation_note=r.curation_note,
                          model_smiles=r.model_smiles))
    Q = pd.DataFrame(q)
    Q.to_csv(safe_path(REVIEW_QUEUE), index=False, encoding=ENC)

    el = C[C.descriptor_eligible == "yes"]
    stats = dict(names=len(names), wells=len(scope), compound_rows=len(C), with_structure=int((C.inchikey != "").sum()),
                 eligible=len(el), confidence=el.confidence.value_counts().to_dict(),
                 classes=C.structure_class.value_counts().to_dict(),
                 wells_with_descriptor_eligible=int((link.descriptor_eligible == "yes").sum()),
                 shared_with_putida_set=int((el.in_putida_manuscript_set == "yes").sum()), review=len(Q))
    print(json.dumps(stats, indent=1))
    trace("Compound table (step 03)", "one adjudicated structure per compound, with route agreement",
          [RESOLVED_RAW, MANUAL, WELLS, (MANUSCRIPT_STRUCTURES, "cross-reference only")],
          "python template_biolog/scripts/03_compounds.py",
          [(COMPOUNDS, f"{len(C)} rows, {len(el)} descriptor-eligible"), (WELL_COMPOUND, f"{len(link)} wells"),
           (REVIEW_QUEUE, f"{len(Q)} rows")],
          f"Confidence among eligible: {stats['confidence']}. Classes: {stats['classes']}. "
          f"{stats['shared_with_putida_set']} eligible structures are also in the P. putida manuscript set.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
