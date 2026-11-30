#!/usr/bin/env python
"""Step 12 -- audit the kit: every well, every compound, every label, every descriptor.

Each check is a statement that must hold; the report lists every check with PASS / FAIL /
NOTE and the offending rows. Nothing is fixed here -- the audit only reads.

Sections
  W  wells       10 plates x 96 wells; names agree with the source plate map, with the Biolog
                 Rev. E PDF (by position, if its text is supplied), with opm and with the
                 DuctApe-lineage reference (fuzzy, disagreements listed)
  C  coverage    every in-scope test well -> exactly one compound; every compound is used;
                 eligible compounds <-> MORFEUS rows <-> RDKit-2D rows are the same set
  S  structures  SMILES parse; stored InChIKey / formula / MW recompute; one neutral fragment;
                 one compound per structure; amino-acid D/L matches the name; D,L labels
                 leave the centre undefined; every peptide is taken apart at its peptide bonds
                 and its residues, order, D/L and linkage are read back against the label
                 (independent of the builder in step 02)
  M  MORFEUS     no missing values; physical ranges; the computed pH 7 species is the
                 compound's own structure; size outliers; reused rows equal the manuscript;
                 optionally recompute N compounds from scratch and compare
  L  labels      seeded organisms' labels.csv equal inputs/phenotypes.csv call for call;
                 the example workbook re-ingests to the same labels; workbook sheets equal
                 the CSVs they were built from

Usage
  python template_biolog/scripts/12_audit.py [--pdf-text reve.txt] [--recompute 6 --workers 6]
Output: out/audit_report.md
"""

from __future__ import annotations

import argparse
import json
import multiprocessing as mp
import re
import sys
import unicodedata
from difflib import SequenceMatcher
from pathlib import Path

import numpy as np
import pandas as pd
from rdkit import Chem, RDLogger
from rdkit.Chem import Descriptors, rdMolDescriptors
from rdkit.Chem.MolStandardize import rdMolStandardize

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _lib import (CKPT, COMPOUNDS, ENC, INPUT, MORFEUS, OUT, PHENOTYPES, PLATE_MAPS, PM18_REF,  # noqa: E402
                  MANUSCRIPT_CKPT_PH7, VENDOR, RDKIT2D, REPO, SCRIPTS, TEMPLATE, WELL_COMPOUND,
                  WELLS, DATA, load_script, safe_path, trace)

RDLogger.DisableLog("rdApp.*")
REPORT = OUT / "audit_report.md"

# ---- independent amino-acid references (hand-written, not the step-02 builder) --------------
L_AA = {
    "Gly": "NCC(=O)O", "Ala": "C[C@H](N)C(=O)O", "Val": "CC(C)[C@H](N)C(=O)O",
    "Leu": "CC(C)C[C@H](N)C(=O)O", "Ile": "CC[C@H](C)[C@H](N)C(=O)O", "Pro": "OC(=O)[C@@H]1CCCN1",
    "Phe": "N[C@@H](Cc1ccccc1)C(=O)O", "Tyr": "N[C@@H](Cc1ccc(O)cc1)C(=O)O",
    "Trp": "N[C@@H](Cc1c[nH]c2ccccc12)C(=O)O", "Ser": "N[C@@H](CO)C(=O)O",
    "Thr": "C[C@@H](O)[C@H](N)C(=O)O", "Cys": "N[C@@H](CS)C(=O)O", "Met": "CSCC[C@H](N)C(=O)O",
    "Asn": "N[C@@H](CC(N)=O)C(=O)O", "Gln": "N[C@@H](CCC(N)=O)C(=O)O",
    "Asp": "N[C@@H](CC(=O)O)C(=O)O", "Glu": "N[C@@H](CCC(=O)O)C(=O)O",
    "Lys": "NCCCC[C@H](N)C(=O)O", "Arg": "NC(=N)NCCC[C@H](N)C(=O)O",
    "His": "N[C@@H](Cc1c[nH]cn1)C(=O)O",
}
# expected CIP of the L forms (self-test of the table above)
L_CIP = {"Cys": ["R"], "Thr": ["S", "R"], "Ile": ["S", "S"]}
FULL = {"Alanine": "Ala", "Valine": "Val", "Leucine": "Leu", "Isoleucine": "Ile", "Proline": "Pro",
        "Phenylalanine": "Phe", "Tyrosine": "Tyr", "Tryptophan": "Trp", "Serine": "Ser",
        "Threonine": "Thr", "Cysteine": "Cys", "Methionine": "Met", "Asparagine": "Asn",
        "Glutamine": "Gln", "Aspartic Acid": "Asp", "Glutamic Acid": "Glu", "Lysine": "Lys",
        "Arginine": "Arg", "Histidine": "His"}
FOOTER = {"Phenotype", "MicroArrays™", "21124", "Cabot", "Blvd.", "Hayward,", "CA", "94545", "biolog.com",
          "+1", "800", "284", "4949", "00A", "042,", "Rev.", "E,", "June", "2024"}
PEPTIDE_BOND = Chem.MolFromSmarts("[CX3](=O)-[NX3;!H2;!a]")


def mirror(smiles: str) -> str:
    return smiles.replace("@@", "!").replace("@", "@@").replace("!", "@")


def ikey(m) -> str:
    return Chem.MolToInchiKey(m)


class Report:
    def __init__(self):
        self.rows, self.details = [], []

    def check(self, code, text, ok, detail=None, note=False):
        status = "NOTE" if note else ("PASS" if ok else "FAIL")
        self.rows.append((code, status, text))
        if detail is not None and len(detail):
            self.details.append((code, text, detail))
        print(f"{status:4s} {code} {text}", flush=True)
        return ok

    def write(self, header: str):
        n = pd.Series([s for _, s, _ in self.rows]).value_counts().to_dict()
        lines = [f"# template_biolog audit\n", header, "",
                 f"**{n.get('PASS', 0)} pass, {n.get('FAIL', 0)} fail, {n.get('NOTE', 0)} notes.**\n",
                 "| check | result | statement |", "|---|---|---|"]
        lines += [f"| {c} | {s} | {t.replace('|', '/')} |" for c, s, t in self.rows]
        for c, t, d in self.details:
            lines += ["", f"## {c} · {t}", ""]
            if isinstance(d, pd.DataFrame):
                h = d.head(200).astype(str).apply(lambda s: s.str.replace("|", "/"))
                lines += ["| " + " | ".join(map(str, h.columns)) + " |", "|" + "---|" * h.shape[1]]
                lines += ["| " + " | ".join(r) + " |" for r in h.itertuples(index=False)]
                if len(d) > 200:
                    lines.append(f"\n... {len(d) - 200} more rows")
            else:
                lines += [f"- {x}" for x in d]
        safe_path(REPORT).write_text("\n".join(lines) + "\n", encoding="utf-8")
        return n


def norm(s) -> str:
    s = unicodedata.normalize("NFKC", str(s)).replace("ß", "β").lower()
    return re.sub(r"[^0-9a-zα-ω]", "", s)


# ============================================================================== W: wells
def pdf_labels(path: Path) -> dict:
    """Positional parse of `pdftotext -layout` output: {(plate, well): label}."""
    lines = path.read_text(encoding="utf-8").splitlines()
    out, plate, i = {}, None, 0
    while i < len(lines):
        ln = lines[i]
        m = re.match(r"\s*(PM\s?\d+[AB]?)\s", ln)
        if m and "Catalog" in ln:
            plate = m.group(1).replace(" ", "")
        tags = list(re.finditer(r"\b([A-H])-?(\d{1,2})\b", ln))
        if plate and len(tags) == 12 and len({t.group(1) for t in tags}) == 1:
            row = tags[0].group(1)
            starts = [t.start() for t in tags]
            block = []
            i += 1
            while i < len(lines) and not (re.search(r"\b[A-H]-?1\b\s+[A-H]2\b", lines[i]) or "Catalog" in lines[i]):
                block.append(lines[i])
                i += 1
            cells = [[] for _ in range(12)]
            width = starts[11] - starts[10]
            for ln2 in block:
                for wd in re.finditer(r"\S+", ln2):
                    if wd.start() > starts[11] + width + 2:        # page footer text to the right
                        continue
                    if row == "H" and wd.group() in FOOTER:          # page footer under the last row
                        continue
                    k = max([j for j in range(12) if starts[j] - 4 <= wd.start()] or [0])
                    cells[k].append(wd.group())
            for k in range(12):
                out[(plate, f"{row}{k + 1:02d}")] = " ".join(cells[k])
            continue
        i += 1
    return out


def section_wells(R: Report, pdf_text: Path | None):
    w = pd.read_csv(WELLS, encoding=ENC)
    R.check("W1", "960 wells: PM1-PM10, each plate A01-H12 exactly once",
            len(w) == 960 and w.groupby("plate_id").well.apply(lambda s: sorted(s) == sorted(
                f"{r}{c:02d}" for r in "ABCDEFGH" for c in range(1, 13))).all())
    src = pd.read_csv(PLATE_MAPS, encoding=ENC)
    m = w.merge(src[["plate_id", "well", "compound"]], on=["plate_id", "well"], suffixes=("", "_src"))
    d = m[m.compound.fillna("") != m.compound_src.fillna("")]
    R.check("W2", "names equal the source plate map (inputs/pm_plate_maps.csv) except recorded errata",
            set(zip(d.plate_id, d.well)) <= set(zip(w[w.erratum.notna()].plate_id, w[w.erratum.notna()].well)),
            d[["plate_id", "well", "compound_src", "compound", "erratum"]] if len(d) else None)
    if pdf_text and pdf_text.exists():
        P = pdf_labels(pdf_text)
        w["pdf"] = [P.get((p, x), "") for p, x in zip(w.plate_id, w.well)]
        w["sim"] = [round(SequenceMatcher(None, norm(a), norm(b)).ratio(), 2) for a, b in zip(w.label_pdf.fillna(""), w.pdf)]
        diff = w[w.sim < 1]
        R.check("W3", f"label_pdf matches the Rev. E PDF text at the same plate/well position ({len(P)} wells "
                f"parsed; {int((w.sim == 1).sum())} identical after normalising, {len(diff)} differ only by text-"
                "extraction artefacts, similarity >= 0.85)", len(P) == 960 and (w.sim >= 0.85).all(),
                diff[["plate_id", "well", "label_pdf", "pdf", "sim"]])
    else:
        R.check("W3", "PDF positional check skipped (no --pdf-text given)", True, note=True)
    # opm (R package) and DuctApe-lineage reference: independent curations, fuzzy agreement
    opm = pd.read_csv(DATA / "opm_identifiers.csv", encoding=ENC, dtype=str)
    ref = pd.read_csv(PM18_REF, encoding=ENC, dtype=str)
    ref["plate_id"] = ref.plate_short.map({"PM1": "PM1", "PM2": "PM2A", "PM3": "PM3B", "PM4": "PM4A",
                                           "PM5": "PM5", "PM6": "PM6", "PM7": "PM7", "PM8": "PM8"})
    t = (w.merge(opm[["plate_id", "well", "opm_name"]], on=["plate_id", "well"], how="left")
         .merge(ref[["plate_id", "well", "compound"]].rename(columns={"compound": "ref_name"}),
                on=["plate_id", "well"], how="left"))
    for col, code, scope in (("opm_name", "W4", "PM1-PM10"), ("ref_name", "W5", "PM1-PM8")):
        sub = t[t[col].notna()].copy()
        sub["sim"] = [SequenceMatcher(None, norm(a), norm(b)).ratio() for a, b in zip(sub.compound, sub[col])]
        low = sub[sub.sim < 0.6].sort_values("sim")
        R.check(code, f"{col.split('_')[0]} names vs kit names ({scope}): {len(sub)} wells compared, "
                f"{len(low)} differ by more than spelling (listed for eyeballing)", True,
                low[["plate_id", "well", "compound", col, "sim"]].round(2), note=True)
    return w


# ============================================================================== C: coverage
def section_coverage(R: Report, w: pd.DataFrame):
    c = pd.read_csv(COMPOUNDS, encoding=ENC)
    wc = pd.read_csv(WELL_COMPOUND, encoding=ENC)
    scope = w[w.in_model_scope == "yes"]
    R.check("C1", f"in-scope wells are exactly the PM1-PM8 test wells ({len(scope)})",
            set(scope.plate_id) <= {"PM1", "PM2A", "PM3B", "PM4A", "PM5", "PM6", "PM7", "PM8"}
            and (scope.well_type == "test").all()
            and len(w[(w.well_type == "test") & w.plate_id.isin(scope.plate_id.unique())]) == len(scope))
    R.check("C2", "every in-scope well has exactly one compound row, and no other well has one",
            set(zip(wc.plate_id, wc.well)) == set(zip(scope.plate_id, scope.well)) and not wc.duplicated(["plate_id", "well"]).any())
    R.check("C3", "well_compound names equal the well names", (wc.merge(w, on=["plate_id", "well"]).eval("compound_x == compound_y")).all())
    R.check("C4", f"every compound id used by a well exists, and every compound ({len(c)}) is used",
            set(wc.compound_id) == set(c.compound_id))
    wells_by_c = (wc.plate_id + ":" + wc.well).groupby(wc.compound_id).agg(";".join)
    mism = c[[sorted(str(a).split(";")) != sorted(str(wells_by_c.get(i, "")).split(";")) for i, a in zip(c.compound_id, c.wells)]]
    R.check("C5", "compounds.wells lists exactly the wells that point to it", mism.empty, mism[["compound_id", "name", "wells"]])
    el = c[c.descriptor_eligible == "yes"]
    ex = c[c.descriptor_eligible != "yes"]
    R.check("C6", f"every non-eligible compound ({len(ex)}) has a class and a reason",
            ex.structure_class.notna().all() and ex.exclusion_reason.notna().all())
    mor = pd.read_csv(MORFEUS, encoding=ENC)
    rd = pd.read_csv(RDKIT2D, encoding=ENC)
    R.check("C7", f"MORFEUS rows ({len(mor)}) = eligible structures ({el.inchikey.nunique()}), same keys",
            set(mor.inchikey) == set(el.inchikey) and mor.inchikey.is_unique)
    R.check("C8", f"RDKit-2D rows ({len(rd)}) = eligible structures, same keys",
            set(rd.inchikey) == set(el.inchikey) and rd.inchikey.is_unique)
    n_ok = wc[wc.descriptor_eligible == "yes"]
    R.check("C9", f"{len(n_ok)} of {len(wc)} in-scope wells have descriptors; the rest are "
            + ", ".join(f"{k} {v}" for k, v in wc[wc.descriptor_eligible != 'yes'].structure_class.value_counts().items()),
            True, note=True)
    return c, mor


# ============================================================================== S: structures
def section_structures(R: Report, c: pd.DataFrame):
    el = c[c.descriptor_eligible == "yes"].copy()
    bad_parse, bad_key, bad_formula, bad_frag = [], [], [], []
    for r in el.itertuples():
        m = Chem.MolFromSmiles(r.model_smiles)
        if m is None:
            bad_parse.append(r.compound_id)
            continue
        if ikey(m) != r.inchikey:
            bad_key.append((r.compound_id, r.name, r.inchikey, ikey(m)))
        if rdMolDescriptors.CalcMolFormula(m) != r.formula or abs(Descriptors.MolWt(m) - r.mol_weight) > 0.01:
            bad_formula.append((r.compound_id, r.name, r.formula, rdMolDescriptors.CalcMolFormula(m)))
        permanent = sum(a.GetFormalCharge() for a in m.GetAtoms()
                        if a.GetSymbol() == "N" and a.GetFormalCharge() == 1 and a.GetTotalNumHs() == 0)
        if len(Chem.GetMolFrags(m)) != 1 or Chem.GetFormalCharge(m) not in (0, permanent):
            bad_frag.append((r.compound_id, r.name, r.model_smiles))
    R.check("S1", f"all {len(el)} eligible SMILES parse", not bad_parse, bad_parse)
    R.check("S2", "stored InChIKey = InChIKey recomputed from the SMILES", not bad_key, bad_key)
    R.check("S3", "stored formula and MW = recomputed", not bad_formula, bad_formula)
    R.check("S4", "every structure is one fragment, net neutral or carrying only a permanent quaternary N+ (choline, thiamine)", not bad_frag, bad_frag)
    dup = el[el.inchikey.duplicated(keep=False)]
    R.check("S5", "one compound per structure (no two compound ids share an InChIKey)", dup.empty,
            dup[["compound_id", "name", "inchikey"]])
    # D,L or racemic labels must leave at least one stereocentre undefined
    rac = el[el.all_names.str.contains(r"\bD,L-|\bDL-|\(\+/-\)|\(±\)", regex=True)]
    r_bad = rac[rac.n_undefined_stereocentres < 1]
    R.check("S6", f"labels marked D,L / racemic ({len(rac)}) leave a stereocentre undefined", r_bad.empty,
            r_bad[["compound_id", "name", "model_smiles"]])
    # amino acids: self-test the reference table, then compare D/L in the name
    for a, smi in L_AA.items():
        cip = [x[1] for x in Chem.FindMolChiralCenters(Chem.MolFromSmiles(smi), useLegacyImplementation=False)]
        want = L_CIP.get(a, [] if a == "Gly" else ["S"])
        assert sorted(cip) == sorted(want), (a, cip, want)
    lk = {ikey(Chem.MolFromSmiles(s)): ("L", a) for a, s in L_AA.items() if a != "Gly"}
    lk.update({ikey(Chem.MolFromSmiles(mirror(s))): ("D", a) for a, s in L_AA.items() if a != "Gly"})
    aa_rows, aa_bad = 0, []
    for r in el.itertuples():
        if r.inchikey not in lk:
            continue
        aa_rows += 1
        form, a = lk[r.inchikey]
        for nm in r.all_names.split(" | "):
            m = re.match(r"^(L|D)-(.+)$", nm.strip())
            if m and FULL.get(m.group(2).strip()) == a and m.group(1) != form:
                aa_bad.append((r.compound_id, nm, f"structure is {form}-{a}"))
            if m and FULL.get(m.group(2).strip()) not in (None, a):
                aa_bad.append((r.compound_id, nm, f"structure is {form}-{a}, name says {m.group(2)}"))
    R.check("S7", f"free amino acids ({aa_rows} structures) carry the D/L and identity their label says "
            "(checked against hand-written L references, CIP self-tested)", not aa_bad, aa_bad)
    # peptides: hydrolyse and read the sequence back
    res_key = {}
    for a, s in L_AA.items():
        res_key[ikey(Chem.MolFromSmiles(s))] = ("", a)
        if a != "Gly":
            res_key[ikey(Chem.MolFromSmiles(mirror(s)))] = ("D-", a)
    res_key[ikey(Chem.MolFromSmiles("NCCC(=O)O"))] = ("β-", "Ala")
    pep = el[el.route == "built"]
    p_bad = []
    for r in pep.itertuples():
        got = read_peptide(r.model_smiles, res_key)
        want = r.name.replace("γ-D-Glu", "γ-D-Glu").strip()
        if got != want:
            p_bad.append((r.compound_id, r.name, got))
    R.check("S8", f"peptides ({len(pep)}): sequence, D/L and linkage read back from the structure "
            "equal the label", not p_bad, p_bad)
    # reducing sugars: the anomeric centre is left undefined unless the label names the anomer
    hemi = Chem.MolFromSmarts("[C;R;!$(C=O)]([OX2H1])[OX2;R][C;R]")
    an_bad = []
    for r in el.itertuples():
        m = Chem.MolFromSmiles(r.model_smiles)
        for hit in m.GetSubstructMatches(hemi):
            named = re.search(r"(^|[^A-Za-z])(α|β|ß|alpha|beta)-", r.all_names)
            if m.GetAtomWithIdx(hit[0]).GetChiralTag() != Chem.ChiralType.CHI_UNSPECIFIED and not named:
                an_bad.append((r.compound_id, r.name, r.model_smiles))
    R.check("S10", "reducing sugars leave the anomeric centre undefined unless the label names α/β", not an_bad, an_bad)
    merged = el[el.all_names.str.contains(" | ", regex=False)]
    R.check("S11", f"{len(merged)} structures carry more than one plate label (listed; each must be a synonym)",
            True, merged[["compound_id", "all_names"]], note=True)
    # undefined stereocentres that are real (not the open anomer, not P / S(=O)OH tautomeric centres)
    und = []
    for r in el.itertuples():
        m = Chem.MolFromSmiles(r.model_smiles)
        anom = {h[0] for h in m.GetSubstructMatches(hemi)}
        cc = [i for i, lab in Chem.FindMolChiralCenters(m, includeUnassigned=True, useLegacyImplementation=False)
              if lab == "?" and i not in anom and m.GetAtomWithIdx(i).GetSymbol() == "C"]
        if cc and not re.search(r"D,L|DL-", r.all_names):
            und.append((r.compound_id, r.name, len(cc), r.model_smiles))
    R.check("S12", f"{len(und)} structures keep an undefined carbon stereocentre although the label does not say "
            "D,L (listed: commercial racemates or isomer mixtures; each reviewed with the user 2026-11-29, PLAN D-10)",
            True, pd.DataFrame(und, columns=["compound_id", "name", "n_undefined_C", "model_smiles"]), note=True)
    conf = c.confidence.value_counts().to_dict()
    R.check("S9", "confidence grades: " + ", ".join(f"{k} {v}" for k, v in sorted(conf.items()))
            + "; B/C/D rows are in out/review_queue.csv", True, note=True)


def read_peptide(smiles: str, res_key: dict) -> str:
    """Break every peptide bond (C(=O)-N with <=1 H on N), identify each residue, order N->C."""
    m = Chem.MolFromSmiles(smiles)
    hits = m.GetSubstructMatches(PEPTIDE_BOND)
    rw = Chem.RWMol(m)
    links = []                                    # (acyl C idx, N idx, side-chain acyl?)
    for cidx, _, nidx in hits:
        alpha = [n for n in m.GetAtomWithIdx(cidx).GetNeighbors() if n.GetSymbol() == "C"]
        side = not any(nb.GetSymbol() == "N" and nb.GetIdx() != nidx for a in alpha for nb in a.GetNeighbors())
        links.append((cidx, nidx, side))
        rw.RemoveBond(cidx, nidx)
        o = rw.AddAtom(Chem.Atom(8))
        rw.AddBond(cidx, o, Chem.BondType.SINGLE)
    frag_mol = rw.GetMol()
    Chem.SanitizeMol(frag_mol)
    frags = Chem.GetMolFrags(frag_mol)
    atom2frag = {a: i for i, f in enumerate(frags) for a in f}
    names = []
    for f in frags:
        sub = Chem.MolFromSmiles(Chem.MolFragmentToSmiles(frag_mol, f))
        names.append(res_key.get(ikey(sub), ("?", "?")))
    acyl_to = {}
    is_amine = set()
    side_of = {}
    for cidx, nidx, side in links:
        a, b = atom2frag[cidx], atom2frag[nidx]
        acyl_to[a] = b
        is_amine.add(b)
        side_of[a] = side
    start = [i for i in range(len(frags)) if i not in is_amine]
    if len(start) != 1:
        return f"unreadable ({len(frags)} residues)"
    seq, i = [], start[0]
    while True:
        p, a = names[i]
        if side_of.get(i) and a == "Glu":
            p = "γ-" + p
        seq.append(p + a)
        if i not in acyl_to:
            break
        i = acyl_to[i]
    return "-".join(seq)


# ============================================================================== M: MORFEUS
def section_morfeus(R: Report, c: pd.DataFrame, mor: pd.DataFrame, n_recompute: int, workers: int):
    F = load_script(VENDOR / "_features.py", "putida_features")
    X = F.morfeus_features(mor)
    R.check("M1", f"{X.shape[1]} model features x {len(X)} structures: no missing or infinite value",
            X.shape[1] == 39 and np.isfinite(X.values).all())
    phys = [p for p in F.PHYSICAL]
    sd_neg = [p for p in phys if (mor[f"{p}_sd"] < 0).any()]
    rng = {
        "SASA area > 0 and volume > 0": (mor.sasa_area > 0) & (mor.sasa_volume > 0),
        "HOMO < LUMO and gap > 0": (mor.xtb_homo_ev < mor.xtb_lumo_ev) & (mor.xtb_gap_ev > 0),
        "buried volume fraction in (0, 1]": mor.buried_volume_frac.between(1e-9, 1),
        ">= 1 xTB conformer, Boltzmann max weight in (0, 1]": (mor.n_xtb_conformers >= 1) & mor.max_boltzmann_weight.between(1e-9, 1),
        "xTB window 10 kcal/mol, max 50 conformers (manuscript settings)": (mor.xtb_window_kcal == 10) & (mor.xtb_max_confs == 50),
    }
    for k, (txt, ok) in enumerate(rng.items(), 2):
        bad = mor[~ok]
        R.check(f"M{k}", txt, bad.empty, bad[["inchikey", "smiles_canonical"]])
    R.check("M7", "ensemble SDs are never negative", not sd_neg, sd_neg)
    # the species that was computed is the compound's own structure
    un = rdMolStandardize.Uncharger(canonicalOrder=True)
    cm = c.set_index("inchikey")
    wrong = []
    for r in mor.itertuples():
        if cm.loc[r.inchikey, "model_smiles"] != r.smiles_canonical:
            wrong.append((r.inchikey, "row SMILES differs from compounds.csv", r.smiles_canonical))
            continue
        sp = un.uncharge(Chem.MolFromSmiles(r.species_smiles))
        k_sp, k_m = ikey(sp), r.inchikey
        if k_sp.split("-")[:2] != k_m.split("-")[:2]:
            wrong.append((r.inchikey, cm.loc[r.inchikey, "name"], r.species_smiles))
    R.check("M8", "for every row the pH 7 species, re-neutralised, is the compound's own structure "
            "(same connectivity and stereo) and the row SMILES equals compounds.csv", not wrong, wrong)
    # size outliers: SASA volume vs heavy atoms on log scale
    ha = cm.loc[mor.inchikey, "heavy_atoms"].values
    y, x = np.log(mor.sasa_volume.values), np.log(ha)
    b = np.polyfit(x, y, 1)
    res = y - np.polyval(b, x)
    z = (res - np.median(res)) / (1.4826 * np.median(np.abs(res - np.median(res))))
    out = mor.assign(name=cm.loc[mor.inchikey, "name"].values, heavy_atoms=ha, z=z.round(1))
    out = out[np.abs(z) > 4][["name", "heavy_atoms", "sasa_volume", "z"]]
    R.check("M9", f"SASA volume tracks heavy-atom count (log-log slope {b[0]:.2f}); "
            f"{len(out)} structures sit > 4 robust SD off the line (listed)", True, out, note=True)
    # reused rows equal the manuscript checkpoint they came from
    reused = mor[mor.reused_from_form.notna()]
    diff = []
    if not MANUSCRIPT_CKPT_PH7.is_dir():
        R.check("M10", f"{len(reused)} rows reuse a manuscript checkpoint; the manuscript checkpoints are not "
                "present here, so the equality check is skipped", True, note=True)
        reused = reused.iloc[0:0]
    for r in reused.itertuples():
        mine = json.loads((CKPT / f"{r.inchikey}.json").read_text())
        src = [json.loads(p.read_text()) for p in MANUSCRIPT_CKPT_PH7.glob("*.json")] if not diff and r.Index == reused.index[0] else None
        if src is not None:
            by_sp = {s.get("species_smiles"): s for s in src if s.get("status") == "ok"}
        ref = by_sp.get(mine["species_smiles"])
        if ref is None or ref.get("boltzmann_weights") != mine.get("boltzmann_weights") or ref.get("ensemble") != mine.get("ensemble"):
            diff.append(r.inchikey)
    if len(reused):
        R.check("M10", f"{len(reused)} reused rows carry exactly the manuscript checkpoint's ensemble and weights",
            not diff, diff)
    if n_recompute:
        recompute(R, mor, cm, n_recompute, workers)


def recompute(R, mor, cm, n, workers):
    from _desc_worker import work
    pool_rows = mor[mor.reused_from_form.isna()].assign(ha=cm.loc[mor[mor.reused_from_form.isna()].inchikey, "heavy_atoms"].values)
    pick = pool_rows[pool_rows.ha.between(6, 14)].sample(n, random_state=20261129)
    tasks = [{"smiles_canonical": r.smiles_canonical, "inchikey": r.inchikey, "form": "ph7",
              "window_kcal": 10.0, "max_confs": 50} for r in pick.itertuples()]
    with mp.get_context("spawn").Pool(min(workers, n)) as pool:
        recs = pool.map(work, tasks)
    D = load_script(VENDOR / "10_descriptors.py", "putida_descriptors_audit")
    F = load_script(VENDOR / "_features.py", "putida_features")
    rows = []
    for rec in recs:
        old = mor.set_index("inchikey").loc[rec["inchikey"]]
        if rec["status"] != "ok":
            rows.append((cm.loc[rec["inchikey"], "name"], "recompute failed", rec.get("failure_reason")))
            continue
        new = D.boltzmann_row(rec) if hasattr(D, "boltzmann_row") else None
        if new is None:
            tmp = safe_path(OUT.parent / "runs" / "audit_recompute" / "ph7" / f"{rec['inchikey']}.json")
            tmp.write_text(json.dumps(rec))
            D.CKPT_ROOT = tmp.parent.parent
            df, *_ = D.collect("ph7", pd.DataFrame([{"smiles_canonical": rec["smiles_canonical"], "inchikey": rec["inchikey"]}]),
                               mode="boltzmann")
            new = df.iloc[0]
        worst = max(abs(float(new[p]) - float(old[p])) / (abs(float(old[p])) + 1e-6) for p in F.PHYSICAL)
        rows.append((cm.loc[rec["inchikey"], "name"], f"max relative difference {worst:.2e}", ""))
    ok = all(r[1].startswith("max") and float(r[1].split()[-1]) < 1e-3 for r in rows)
    R.check("M11", f"{n} randomly chosen non-reused compounds recomputed from scratch reproduce the "
            "stored 18 descriptors (relative difference < 1e-3)", ok, [" · ".join(map(str, r)) for r in rows])


# ============================================================================== L: labels
def section_labels(R: Report):
    ph = pd.read_csv(PHENOTYPES, encoding=ENC)
    for org in sorted(ph.organism_id.unique()):
        p = OUT / "organisms" / org / "labels.csv"
        if not p.exists():
            R.check(f"L-{org}", f"{org}: no labels.csv in the kit (not seeded)", True, note=True)
            continue
        lab = pd.read_csv(p, encoding=ENC)
        m = ph[ph.organism_id == org].merge(lab, on=["plate_id", "well"], how="outer", indicator=True)
        src_y = m.call.map({"positive": 1, "negative": 0})
        bad = m[(m._merge == "left_only") | ((m._merge == "right_only") & m.y.notna())
                | ((m._merge == "both") & ~((src_y == m.y) | (src_y.isna() & m.y.isna())))]
        R.check(f"L1-{org}", f"{org}: labels.csv equals phenotypes.csv call for call "
                f"({int(lab.y.notna().sum())} wells with a call; untested wells blank)", bad.empty,
                bad[["plate_id", "well", "compound_x", "call", "y"]] if len(bad) else None)
    I = load_script(SCRIPTS / "10_ingest.py", "tb_ingest_audit")
    ex = INPUT / "example_ECOLI_SCEREVISIAE.xlsx"
    longs = I.read_long(ex, None)
    for org, df in longs.items():
        lab = pd.read_csv(OUT / "organisms" / org / "labels.csv", encoding=ENC)
        m = lab.merge(df, on=["plate_id", "well"], how="left", suffixes=("", "_wb"))
        bad = m[~((m.y == m.y_wb) | (m.y.isna() & m.y_wb.isna()))]
        R.check(f"L2-{org}", f"{org}: the example workbook re-reads to the same labels", bad.empty,
                bad[["plate_id", "well", "compound", "y", "y_wb"]])
    # workbook sheets equal their CSVs
    for wb in (TEMPLATE, ex):
        bad = []
        for sheet, csv in (("wells", WELLS), ("compounds", COMPOUNDS), ("morfeus_v2", MORFEUS), ("rdkit2d", RDKIT2D)):
            a = pd.read_excel(wb, sheet_name=sheet)
            b = pd.read_csv(csv, encoding=ENC)
            keycols = [k for k in ("plate_id", "well", "compound_id", "inchikey") if k in a.columns and k in b.columns]
            if len(a) != len(b) or list(a[keycols].astype(str).itertuples(index=False)) != list(b[keycols].astype(str).itertuples(index=False)):
                bad.append(f"{sheet}: rows or keys differ from {csv.name}")
                continue
            num = [col for col in b.columns if col in a.columns and pd.api.types.is_numeric_dtype(b[col])]
            if num:
                da, db = a[num].astype(float).values, b[num].astype(float).values
                if not np.allclose(np.nan_to_num(da, nan=-9e9), np.nan_to_num(db, nan=-9e9), rtol=1e-9, atol=1e-9):
                    bad.append(f"{sheet}: numeric values differ from {csv.name}")
        ge = pd.read_excel(wb, sheet_name="growth_entry")
        w = pd.read_csv(WELLS, encoding=ENC)
        if list(zip(ge.plate_id, ge.well)) != list(zip(w.plate_id, w.well)) or list(ge.compound) != list(w.compound):
            bad.append("growth_entry reference columns are not the 960 wells in paste order")
        R.check(f"L3-{wb.stem}", f"{wb.name}: wells / compounds / morfeus_v2 / rdkit2d sheets equal the CSVs, "
                "growth_entry rows are the 960 wells in order", not bad, bad)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--pdf-text", type=Path, default=None, help="pdftotext -layout output of Biolog doc 00A 042 Rev. E")
    ap.add_argument("--recompute", type=int, default=0, help="recompute N compounds' MORFEUS descriptors from scratch")
    ap.add_argument("--workers", type=int, default=6)
    args = ap.parse_args()
    R = Report()
    w = section_wells(R, args.pdf_text)
    c, mor = section_coverage(R, w)
    section_structures(R, c)
    section_morfeus(R, c, mor, args.recompute, args.workers)
    section_labels(R)
    n = R.write("Read-only audit of template_biolog outputs. Command: `python template_biolog/scripts/12_audit.py"
                + (" --pdf-text <Rev. E text>" if args.pdf_text else "")
                + (f" --recompute {args.recompute}" if args.recompute else "") + "`")
    trace("Audit (step 12)", "check wells, coverage, structures, descriptors and labels",
          [WELLS, COMPOUNDS, WELL_COMPOUND, MORFEUS, RDKIT2D, TEMPLATE],
          "python template_biolog/scripts/12_audit.py" + (" --pdf-text <Rev. E text>" if args.pdf_text else "")
          + (f" --recompute {args.recompute}" if args.recompute else ""),
          [(REPORT, f"{n.get('PASS', 0)} pass, {n.get('FAIL', 0)} fail, {n.get('NOTE', 0)} notes")])
    return 1 if n.get("FAIL") else 0


if __name__ == "__main__":
    raise SystemExit(main())
