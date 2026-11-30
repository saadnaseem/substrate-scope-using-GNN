#!/usr/bin/env python
"""Step 07 -- the open-chain form of every reducing sugar, with its own descriptors.

Why both forms exist. In water a reducing sugar is almost entirely in its ring (hemiacetal)
form, so the kit's primary structure is cyclic -- the species the organism meets, in the same
spirit as computing descriptors on the pH 7 species. But the P. putida manuscript set records
several sugars as open-chain aldehydes or ketones (D-ribose, D-xylose, D-fructose, L-rhamnose,
glucose-6-phosphate ...), and 3D descriptors differ between the two forms. So the open-chain
form is kept as an **alternative feature set**, selected with ``11_model.py --sugar-form open``.
It is never mixed with the cyclic set in one model: the same compound in two forms would be
either a train/test leak (two rows) or columns that are empty for nine compounds in ten.

How the open-chain form is made. Not by a second database lookup (name lookups return a mix of
forms) but by opening the ring of the kit's own cyclic structure with one reaction:

    C(OH)-O(ring)-C   ->   C=O  +  HO-C          (hemiacetal or hemiketal carbon only)

Glycosides (anomeric O-R) and nucleosides (anomeric N) have no free anomeric OH and are left
alone, so a disaccharide opens only at its reducing end. Every other stereocentre is kept; the
anomeric centre stops being one. The result is checked against every open-chain record the
database lookup did reach for the same compound: they must be the identical structure.

Descriptors for the open-chain forms use the same code paths as steps 04 and 05, and reuse a
manuscript checkpoint wherever the pH 7 species is identical -- so for a manuscript sugar the
open-chain row carries exactly the manuscript's values.

Outputs: out/sugar_forms.csv                        one row per reducing sugar, both structures
         out/descriptors_morfeus_v2_openchain.csv   keyed on the open-chain InChIKey
         out/features_rdkit2d_openchain.csv

Usage:  python template_biolog/scripts/07_sugar_forms.py --workers 9
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import pandas as pd
from rdkit import Chem, RDLogger
from rdkit.Chem import AllChem

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _lib import (COMPOUNDS, ENC, MORFEUS_OPEN, MORFEUS_OPEN_FAILURES, MANUSCRIPT_STRUCTURES, RDKIT2D_OPEN,  # noqa: E402
                  RESOLVED_RAW, RUNS, SCRIPTS, SUGAR_FORMS, load_script, safe_path, trace)

RDLogger.DisableLog("rdApp.*")
#: A ring carbon carrying a free OH and bonded to the ring oxygen: the anomeric carbon of a
#: reducing sugar. ``!$(C=O)`` keeps lactones and acids out.
HEMIACETAL = Chem.MolFromSmarts("[C;R;!$(C=O)]([OX2H1])[OX2;R][C;R]")
RING_OPENING = AllChem.ReactionFromSmarts(
    "[C;R;!$(C=O):1]([OX2H1:2])[OX2;R:3][C;R:4]>>([C:1]=[O:2].[C:4][O:3])")
CKPT_ROOT = RUNS / "descriptors_openchain"


def open_chain(smiles: str):
    """Canonical SMILES of the open-chain form, or None if the molecule is not a cyclic reducing sugar.

    Raises if the molecule has more than one hemiacetal or opens to more than one product --
    neither occurs on PM1-PM8, and a silent choice between products would be a guess.
    """
    mol = Chem.MolFromSmiles(smiles)
    hits = mol.GetSubstructMatches(HEMIACETAL)
    if not hits:
        return None
    prods = set()
    for (p,) in RING_OPENING.RunReactants((mol,)):
        Chem.SanitizeMol(p)
        prods.add(Chem.MolToSmiles(p))
    if len(hits) != 1 or len(prods) != 1:
        raise ValueError(f"ambiguous ring opening for {smiles}: {len(hits)} hemiacetals, {len(prods)} products")
    return prods.pop()


def build_table() -> pd.DataFrame:
    C3 = load_script(SCRIPTS / "03_compounds.py", "tb_compounds")
    comp = pd.read_csv(COMPOUNDS, encoding=ENC)
    comp = comp[comp.descriptor_eligible == "yes"]
    raw = json.loads(RESOLVED_RAW.read_text(encoding="utf-8"))
    props = raw["props"]
    put = pd.read_csv(MANUSCRIPT_STRUCTURES)
    put_keys = {C3.parent(s)[1] for s in put.smiles_canonical}
    rows = []
    for r in comp.itertuples():
        smi = open_chain(r.model_smiles)
        if smi is None:
            continue
        key = Chem.MolToInchiKey(Chem.MolFromSmiles(smi))
        # every open-chain record the lookup reached for this compound must be this structure
        confirmed, conflict = [], []
        for name in r.all_names.split(" | "):
            rec = raw["names"][name]
            cands = {"name": rec["name_cids"][:1], **{k: v[:1] for k, v in rec["routes"].items()}}
            for route, cids in cands.items():
                if not cids or str(cids[0]) not in props:
                    continue
                ps, pk = C3.parent(props[str(cids[0])]["SMILES"])
                if pk is None or Chem.MolFromSmiles(ps).HasSubstructMatch(HEMIACETAL):
                    continue                                   # a cyclic record: not a check on this form
                if pk.split("-")[0] != key.split("-")[0]:
                    continue                                   # a different compound (already in review_queue)
                (confirmed if pk == key else conflict).append(route)
        if conflict:
            raise SystemExit(f"{r.name}: generated open-chain form disagrees with database route(s) {conflict}")
        rows.append(dict(compound_id=r.compound_id, name=r.name, wells=r.wells,
                         cyclic_smiles=r.model_smiles, cyclic_inchikey=r.inchikey,
                         open_chain_smiles=smi, open_chain_inchikey=key,
                         open_chain_confirmed_by=", ".join(sorted(set(confirmed))) or "generated only",
                         open_chain_in_putida_manuscript_set="yes" if key in put_keys else "no"))
    return pd.DataFrame(rows)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--retry-failed", action="store_true")
    ap.add_argument("--table-only", action="store_true", help="write sugar_forms.csv and stop")
    args = ap.parse_args()

    T = build_table()
    T.to_csv(safe_path(SUGAR_FORMS), index=False, encoding=ENC)
    n_conf = int((T.open_chain_confirmed_by != "generated only").sum())
    n_put = int((T.open_chain_in_putida_manuscript_set == "yes").sum())
    print(f"{len(T)} reducing sugars; open-chain form confirmed by a database record for {n_conf}; "
          f"{n_put} open-chain forms are structures of the P. putida manuscript set; "
          f"{T.open_chain_inchikey.nunique()} distinct open-chain structures")
    if args.table_only:
        return 0

    structures = (T.rename(columns={"open_chain_smiles": "smiles_canonical", "open_chain_inchikey": "inchikey"})
                  [["smiles_canonical", "inchikey"]].drop_duplicates("inchikey").reset_index(drop=True))
    D4 = load_script(SCRIPTS / "04_descriptors.py", "tb_descriptors")
    D4.run(structures, args.workers, args.retry_failed, None, ckpt=CKPT_ROOT / "ph7")
    stats = D4.assemble(structures, ckpt_root=CKPT_ROOT, out=MORFEUS_OPEN, out_fail=MORFEUS_OPEN_FAILURES)
    D5 = load_script(SCRIPTS / "05_rdkit2d.py", "tb_rdkit2d")
    M, version = D5.rdkit2d(structures.smiles_canonical.tolist(), structures.inchikey.tolist())
    M.to_csv(safe_path(RDKIT2D_OPEN), index=False, encoding=ENC)
    trace("Open-chain sugar forms (step 07)",
          "an alternative descriptor set with reducing sugars in their open-chain form",
          [(COMPOUNDS, "cyclic primary structures"), (RESOLVED_RAW, "database records used as the check")],
          f"python template_biolog/scripts/07_sugar_forms.py --workers {args.workers}",
          [(SUGAR_FORMS, f"{len(T)} sugars"), (MORFEUS_OPEN, f"{stats['ok']} rows, {stats['failed']} failed"),
           (RDKIT2D_OPEN, f"{len(M)} rows")],
          f"Ring opening at the single hemiacetal carbon; {n_conf}/{len(T)} confirmed against a database "
          f"open-chain record, none contradicted. {stats['reused']} MORFEUS rows reuse a manuscript checkpoint. "
          f"descriptastorus {version}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
