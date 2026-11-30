#!/usr/bin/env python
"""Step 06 -- the Excel workbook: reference tables plus the two paste-in sheets.

Writes ``out/template_biolog_template.xlsx``. **Copy it to ``input/<name>.xlsx`` before filling it in**;
the template is regenerated on every run and your data must not live in it.

Sheets
  README                 how to paste and what the values mean
  growth_entry           one row per well, PM1-PM10 in plate order; add one column per organism
  grid_entry             the same wells as 8 x 12 plate grids, for one organism
  organisms              optional metadata for each organism column
  wells                  every well with its compound, SMILES, InChIKey, PubChem CID, KEGG, CAS
  compounds              one row per distinct structure, with confidence and curation notes
  morfeus_v2             MORFEUS/xTB descriptors per compound (manuscript protocol)
  rdkit2d                the 200 RDKit-2D columns per compound
  sugar_forms            every reducing sugar: cyclic (default) and open-chain structure
  morfeus_v2_openchain   MORFEUS descriptors of the open-chain sugar forms (alternative set)
  rdkit2d_openchain      RDKit-2D descriptors of the open-chain sugar forms (alternative set)
  descriptor_dictionary  what every feature column means
  review_queue           compounds a person should look at, and why

With ``--example`` it also writes ``input/example_ECOLI_SCEREVISIAE.xlsx``: the template with the
two organisms already held in ``inputs/phenotypes.csv`` pasted in, as a worked example.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd
from openpyxl import Workbook
from openpyxl.formatting.rule import CellIsRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _lib import (ALL_PLATES, COMPOUNDS, DICTIONARY, ENC, INPUT, MORFEUS, MORFEUS_FAILURES, MORFEUS_OPEN,  # noqa: E402
                  ORGANISMS, PHENOTYPES, RDKIT2D, RDKIT2D_OPEN, REVIEW_QUEUE, SUGAR_FORMS, TEMPLATE,
                  WELL_COMPOUND, WELLS, safe_path, trace)

GREY = PatternFill("solid", fgColor="E7E6E6")
HEAD = PatternFill("solid", fgColor="1F4E78")
ENTRY = PatternFill("solid", fgColor="FFF2CC")
BAND = PatternFill("solid", fgColor="F3F6FA")
GREEN = PatternFill("solid", fgColor="C6EFCE")
RED = PatternFill("solid", fgColor="F8CBAD")
WHITE_BOLD = Font(bold=True, color="FFFFFF")
THIN = Side(style="thin", color="BFBFBF")
BOX = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
REF_COLS = ["plate_id", "well", "well_order", "compound", "assay_category", "well_type", "in_model_scope",
            "has_descriptors", "compound_id"]
N_ENTRY_COLS = 6

README = [
    ("Biolog Phenotype MicroArray PM1–PM10 — compound, descriptor and growth-entry workbook", "title"),
    ("", None),
    ("What this is", "h"),
    ("Every well of PM1–PM10 (Biolog doc 00A 042 Rev. E) with its compound. For the nutrient plates PM1–PM8 each "
     "compound also has a checked structure (SMILES, InChIKey, PubChem CID) and precomputed descriptors: MORFEUS/xTB "
     "3D descriptors computed exactly as in the P. putida manuscript, and 200 RDKit-2D descriptors. Paste one "
     "organism's grow / no-grow calls and the scripts build a model-ready table and run models.", None),
    ("", None),
    ("How to add an organism", "h"),
    ("1.  Save a copy of this file as  template_biolog/input/<name>.xlsx . Never fill in the template itself — it is regenerated.", None),
    ("2.  Sheet growth_entry: type the organism id (letters, digits, _ . - ; no spaces) into the header of a yellow "
     "column, then paste the calls underneath. Rows are in plate order A01, A02 … H12, so one plate is one 96-cell paste. "
     "Add more yellow columns for more organisms.", None),
    ("     — or —  sheet grid_entry: put the organism id in cell B1 and paste each plate as an 8 × 12 block, laid out "
     "like the printed plate map.", None),
    ("3.  Optional: describe the organism on sheet organisms (strain, readout, how growth was called).", None),
    ("4.  Run:   python template_biolog/scripts/10_ingest.py template_biolog/input/<name>.xlsx", None),
    ("5.  Run:   python template_biolog/scripts/11_model.py --organism <id>            (add --automl for the AutoGluon portfolio)", None),
    ("", None),
    ("Values you can paste", "h"),
    ("growth:        1   +   growth   positive   pos   yes   true", None),
    ("no growth:   0   -   no growth   negative   neg   no   false", None),
    ("weak:          w   weak   +/-     → kept as unknown, never counted as a negative", None),
    ("not tested:   leave the cell blank.  A blank is NOT a negative.", None),
    ("Raw numbers (AUC, max OD, OmniLog units) are accepted only with  --threshold X  on the ingest command "
     "(growth = value > X). The threshold is never guessed for you.", None),
    ("", None),
    ("How papers turn kinetics into a call (for the organisms sheet, column call_rule)", "h"),
    ("• Fixed cut on maximum height A, e.g. 100 OmniLog units (Vaas et al. 2012, PLoS ONE).", None),
    ("• opm do_disc: k-means on A into negative / ambiguous / positive (Vaas et al. 2013, Bioinformatics).", None),
    ("• DuctApe Activity Index 0–9 from k-means on curve parameters; index ≥ 3 is commonly called growth "
     "(Galardini et al. 2014, Genomics).", None),
    ("• Test against the negative-control well (PMkbase: Krishnan et al. 2025, Microbiol Spectr).", None),
    ("These come from a literature pass, not a full review: check the paper before citing it. Whatever rule you use, "
     "write it down — two organisms called with different rules are not directly comparable.", None),
    ("", None),
    ("What gets modelled", "h"),
    ("• One nutrient role at a time (assay_category): Carbon (PM1, PM2A), Nitrogen (PM3B), Nitrogen (peptide) "
     "(PM6–PM8), Phosphorus and Sulfur (PM4A), Nutrient stimulation (PM5). The same compound as a carbon source "
     "and as a nitrogen source is two observations.", None),
    ("• Only wells marked has_descriptors = yes. Polymers (Tween, dextrin, pectin …), two-compound wells, metal "
     "complexes and inorganic salts have no single organic structure and are listed without descriptors.", None),
    ("• PM9 and PM10 are stress conditions (salt, pH), not single substrates: you can record calls for them here, "
     "but they are outside the structure-based models.", None),
    ("• Negative-control wells (A01, and F01 on PM4A) should be 0. If an organism is positive there, growth on that "
     "plate does not depend on the added compound — the ingest step warns about it.", None),
    ("", None),
    ("Reading the compound sheets", "h"),
    ("confidence   A = an independent database route gives the identical structure;  B = routes agree on the skeleton "
     "but differ in stereo or anomer detail;  C = single source;  D = routes disagree (see review_queue).", None),
    ("model_smiles   the structure descriptors were computed from: largest organic fragment, uncharged. The descriptor "
     "step then assigns the dominant pH 7 species (see morfeus_v2: species_smiles, net_charge).", None),
    ("Sugars are recorded in their cyclic form where a database route gives one. An undefined anomeric centre "
     "(n_undefined_stereocentres) means the label did not say α or β.", None),
    ("Both sugar forms are provided. Sheet sugar_forms lists every reducing sugar with its cyclic structure (the form "
     "in water, used by default) and its open-chain structure (as recorded in the P. putida manuscript set). Sheets "
     "morfeus_v2_openchain and rdkit2d_openchain hold the descriptors of the open-chain forms. To model with them: "
     "add  --sugar-form open  to the 11_model.py command. Use one form or the other, never both in one model.", None),
    ("", None),
    ("Do not rename or delete the grey reference columns, and do not sort growth_entry: ingest matches on plate + well, "
     "and refuses a sheet whose keys have been changed.", None),
]


def style_header(ws, ncols, row=1):
    for c in range(1, ncols + 1):
        cell = ws.cell(row=row, column=c)
        cell.fill, cell.font = HEAD, WHITE_BOLD
        cell.alignment = Alignment(vertical="center", wrap_text=True)
    ws.freeze_panes = ws.cell(row=row + 1, column=1)


def write_table(ws, df: pd.DataFrame, widths: dict | None = None, max_width=60):
    ws.append(list(df.columns))
    for row in df.itertuples(index=False):
        ws.append([None if (isinstance(v, float) and pd.isna(v)) or v is pd.NA else v for v in row])
    style_header(ws, len(df.columns))
    ws.auto_filter.ref = ws.dimensions
    for i, col in enumerate(df.columns, 1):
        if widths and col in widths:
            w = widths[col]
        else:
            sample = df[col].astype(str).head(200)
            w = min(max_width, max(len(str(col)), int(sample.str.len().quantile(0.9)) if len(sample) else 8) + 2)
        ws.column_dimensions[get_column_letter(i)].width = max(8, w)


def entry_frame() -> pd.DataFrame:
    wells = pd.read_csv(WELLS, encoding=ENC)
    link = pd.read_csv(WELL_COMPOUND, encoding=ENC)[["plate_id", "well", "compound_id", "inchikey"]]
    have = set(pd.read_csv(MORFEUS, encoding=ENC).inchikey) if MORFEUS.exists() else set()
    e = wells.merge(link, on=["plate_id", "well"], how="left")
    e["has_descriptors"] = e.inchikey.map(lambda k: "yes" if isinstance(k, str) and k in have else "no")
    return e


def build(path: Path, organisms: dict | None = None, org_meta: pd.DataFrame | None = None) -> dict:
    """organisms: {id: {(plate, well): value}} pasted into growth_entry (used for the example file)."""
    e = entry_frame()
    comp = pd.read_csv(COMPOUNDS, encoding=ENC)
    wb = Workbook()

    # ---- README ------------------------------------------------------------------------
    ws = wb.active
    ws.title = "README"
    ws.column_dimensions["A"].width = 130
    for text, kind in README:
        ws.append([text])
        cell = ws.cell(row=ws.max_row, column=1)
        cell.alignment = Alignment(wrap_text=True, vertical="top")
        if kind == "title":
            cell.font = Font(bold=True, size=14)
        elif kind == "h":
            cell.font = Font(bold=True, size=12, color="1F4E78")
    ws.sheet_view.showGridLines = False

    # ---- growth_entry ------------------------------------------------------------------
    ws = wb.create_sheet("growth_entry")
    org_ids = list(organisms) if organisms else []
    headers = REF_COLS + org_ids + [None] * (N_ENTRY_COLS - len(org_ids))
    ws.append(headers)
    for r in e[REF_COLS].itertuples(index=False):
        vals = [None if (isinstance(v, float) and pd.isna(v)) else v for v in r]
        key = (r.plate_id, r.well)
        ws.append(vals + [organisms[o].get(key) for o in org_ids])
    n_ref, last = len(REF_COLS), len(e) + 1
    style_header(ws, n_ref)
    ws.freeze_panes = ws.cell(row=2, column=n_ref + 1)
    plate_no = {p: i for i, p in enumerate(ALL_PLATES)}
    for i, r in enumerate(e.itertuples(index=False), start=2):
        fill = GREY if plate_no[r.plate_id] % 2 == 0 else BAND
        for c in range(1, n_ref + 1):
            ws.cell(row=i, column=c).fill = fill
        if r.well_type != "test":
            for c in range(1, n_ref + 1):
                ws.cell(row=i, column=c).font = Font(italic=True, color="7F7F7F")
    for c in range(n_ref + 1, n_ref + 1 + max(N_ENTRY_COLS, len(org_ids))):
        head = ws.cell(row=1, column=c)
        head.fill, head.font, head.border = ENTRY, Font(bold=True), BOX
        if head.value is None and c == n_ref + 1 + len(org_ids):
            head.value = None
        ws.column_dimensions[get_column_letter(c)].width = 16
        for i in range(2, last + 1):
            ws.cell(row=i, column=c).fill = ENTRY
    first, lastcol = get_column_letter(n_ref + 1), get_column_letter(n_ref + 40)
    rng = f"{first}2:{lastcol}{last}"
    ws.conditional_formatting.add(rng, CellIsRule(operator="equal", formula=["1"], fill=GREEN))
    ws.conditional_formatting.add(rng, CellIsRule(operator="equal", formula=["0"], fill=RED))
    for col, w in zip("ABCDEFGHI", (9, 7, 10, 38, 22, 17, 14, 15, 12)):
        ws.column_dimensions[col].width = w
    ws.cell(row=1, column=n_ref + 1).comment = None

    # ---- grid_entry --------------------------------------------------------------------
    ws = wb.create_sheet("grid_entry")
    ws["A1"], ws["A1"].font = "organism_id", Font(bold=True)
    ws["B1"].fill, ws["B1"].border = ENTRY, BOX
    ws["D1"] = "Paste each plate as 8 rows × 12 columns into the yellow block. Compound names are shown on the right for orientation."
    ws["D1"].font = Font(italic=True, color="595959")
    r0 = 3
    for plate in ALL_PLATES:
        sub = e[e.plate_id == plate].set_index("well")
        ws.cell(row=r0, column=1, value=plate).font = Font(bold=True)
        for c in range(1, 13):
            for off in (1, 15):
                h = ws.cell(row=r0, column=c + off, value=c)
                h.font, h.alignment, h.fill = WHITE_BOLD, Alignment(horizontal="center"), HEAD
        ws.cell(row=r0, column=15, value=f"{plate} map").font = Font(bold=True, color="595959")
        for i, letter in enumerate("ABCDEFGH", start=1):
            ws.cell(row=r0 + i, column=1, value=letter).font = Font(bold=True)
            ws.cell(row=r0 + i, column=15, value=letter).font = Font(bold=True, color="595959")
            for c in range(1, 13):
                cell = ws.cell(row=r0 + i, column=c + 1)
                cell.fill, cell.border = ENTRY, BOX
                w = sub.loc[f"{letter}{c:02d}"]
                ref = ws.cell(row=r0 + i, column=c + 15, value=w["compound"] if isinstance(w["compound"], str) else w["well_type"])
                ref.font = Font(size=8, color="595959")
                ref.alignment = Alignment(wrap_text=True, vertical="top")
        r0 += 11
    ws.column_dimensions["A"].width = 13
    for c in range(2, 14):
        ws.column_dimensions[get_column_letter(c)].width = 6
    ws.column_dimensions["N"].width = 3
    ws.column_dimensions["O"].width = 10
    for c in range(16, 28):
        ws.column_dimensions[get_column_letter(c)].width = 15
    grid_rng = f"B4:M{r0}"
    ws.conditional_formatting.add(grid_rng, CellIsRule(operator="equal", formula=["1"], fill=GREEN))
    ws.conditional_formatting.add(grid_rng, CellIsRule(operator="equal", formula=["0"], fill=RED))

    # ---- organisms ---------------------------------------------------------------------
    ws = wb.create_sheet("organisms")
    ocols = ["organism_id", "scientific_name", "strain", "ncbi_taxid", "readout", "call_rule", "source", "notes"]
    meta = org_meta if org_meta is not None else pd.DataFrame(columns=ocols)
    write_table(ws, meta.reindex(columns=ocols), widths=dict(organism_id=18, scientific_name=28, strain=16,
                ncbi_taxid=12, readout=22, call_rule=44, source=40, notes=60))
    ws["J1"] = ("readout: respiration_dye (tetrazolium, OmniLog) or OD. call_rule: how growth was called, "
                "e.g. 'A > 100 OmniLog units' or 'DuctApe AV >= 3'.")
    ws["J1"].font = Font(italic=True, color="595959")

    # ---- wells -------------------------------------------------------------------------
    cinfo = comp[["compound_id", "model_smiles", "pubchem_cid", "formula", "mol_weight", "kegg_ids",
                  "cas_numbers", "chebi_ids", "structure_class", "confidence"]]
    w = e.drop(columns=["inchikey"]).merge(comp[["compound_id", "inchikey"]], on="compound_id", how="left") \
         .merge(cinfo, on="compound_id", how="left")
    wcols = ["plate_id", "well", "well_order", "well_type", "assay_category", "compound", "compound_full",
             "label_pdf", "base_condition", "conc_pct", "conc_mM", "ph", "in_model_scope", "has_descriptors",
             "compound_id", "model_smiles", "inchikey", "pubchem_cid", "formula", "mol_weight", "kegg_ids",
             "cas_numbers", "chebi_ids", "structure_class", "confidence", "erratum"]
    write_table(wb.create_sheet("wells"), w[wcols], widths=dict(model_smiles=50, compound=34, compound_full=34,
                label_pdf=34, erratum=40))

    # ---- compounds, descriptors, dictionary, review -------------------------------------
    write_table(wb.create_sheet("compounds"), comp,
                widths=dict(model_smiles=50, registered_smiles=50, iupac_name=50, agreement=50, curation_note=60,
                            all_names=40, wells=30, exclusion_reason=50))
    names = comp.set_index("inchikey")[["compound_id", "name"]]
    n_m3 = n_rd = 0
    if MORFEUS.exists():
        m3 = pd.read_csv(MORFEUS, encoding=ENC)
        m3 = names.join(m3.set_index("inchikey"), how="right").reset_index()
        m3 = m3[["compound_id", "name", "inchikey"] + [c for c in m3.columns if c not in ("compound_id", "name", "inchikey")]]
        write_table(wb.create_sheet("morfeus_v2"), m3, widths=dict(smiles_canonical=40, species_smiles=40,
                    largest_fragment_smiles=40), max_width=24)
        n_m3 = len(m3)
    if RDKIT2D.exists():
        rd = pd.read_csv(RDKIT2D, encoding=ENC)
        rd = names.join(rd.set_index("inchikey"), how="right").reset_index()
        rd = rd[["compound_id", "name", "inchikey"] + [c for c in rd.columns if c not in ("compound_id", "name", "inchikey")]]
        write_table(wb.create_sheet("rdkit2d"), rd, max_width=22)
        n_rd = len(rd)
    n_sugar = 0
    if SUGAR_FORMS.exists():
        forms = pd.read_csv(SUGAR_FORMS, encoding=ENC)
        n_sugar = len(forms)
        write_table(wb.create_sheet("sugar_forms"), forms,
                    widths=dict(cyclic_smiles=46, open_chain_smiles=46, name=30, wells=18, open_chain_confirmed_by=34))
        ids = forms[["compound_id", "name", "open_chain_inchikey"]].rename(columns={"open_chain_inchikey": "inchikey"})
        for src, sheet, mw in ((MORFEUS_OPEN, "morfeus_v2_openchain", 24), (RDKIT2D_OPEN, "rdkit2d_openchain", 22)):
            if src.exists():
                t = ids.merge(pd.read_csv(src, encoding=ENC), on="inchikey", how="inner") \
                       .rename(columns={"inchikey": "open_chain_inchikey"})
                write_table(wb.create_sheet(sheet), t, widths=dict(smiles_canonical=40, species_smiles=40,
                            largest_fragment_smiles=40), max_width=mw)
    if DICTIONARY.exists():
        write_table(wb.create_sheet("descriptor_dictionary"), pd.read_csv(DICTIONARY, encoding=ENC),
                    widths=dict(meaning=90, source=44, feature=30))
    rq = pd.read_csv(REVIEW_QUEUE, encoding=ENC)
    if MORFEUS_FAILURES.exists():
        f = pd.read_csv(MORFEUS_FAILURES, encoding=ENC)
        if len(f):
            f = f.merge(comp[["inchikey", "compound_id", "all_names", "wells", "structure_class", "confidence"]],
                        on="inchikey", how="left")
            rq = pd.concat([rq, pd.DataFrame(dict(compound_id=f.compound_id, name=f.all_names, wells=f.wells,
                            structure_class=f.structure_class, confidence=f.confidence,
                            why="descriptor calculation: " + f.reason.astype(str), agreement="", curation_note="",
                            model_smiles=f.smiles_canonical))], ignore_index=True)
    write_table(wb.create_sheet("review_queue"), rq, widths=dict(why=60, agreement=50, curation_note=70,
                model_smiles=44, name=36))
    assert Path(path).suffix == ".xlsx", f"refusing to save a workbook to {path}"
    wb.save(safe_path(path))
    scope = e[e.in_model_scope == "yes"]
    return dict(wells=len(e), in_scope=len(scope), scope_with_descriptors=int((scope.has_descriptors == "yes").sum()),
                compounds=len(comp), morfeus_rows=n_m3, rdkit2d_rows=n_rd, review=len(rq), sugars_with_both_forms=n_sugar)


def example() -> Path:
    """The template with ECOLI and SCEREVISIAE from ``inputs/phenotypes.csv`` pasted in."""
    ph = pd.read_csv(PHENOTYPES, encoding=ENC)
    orgs = pd.read_csv(ORGANISMS, encoding=ENC)
    data = {}
    for org, g in ph.groupby("organism_id"):
        vals = {}
        for r in g.itertuples():
            if r.call == "positive":
                vals[(r.plate_id, r.well)] = 1
            elif r.call == "negative":
                vals[(r.plate_id, r.well)] = 0
        data[org] = vals
    meta = orgs[orgs.organism_id.isin(data)].rename(columns={"notes": "notes"})
    meta = meta.assign(readout="", call_rule="binary activity as recorded in the source table",
                       source="inputs/phenotypes.csv (provenance: inputs/organisms.csv notes)")
    path = INPUT / "example_ECOLI_SCEREVISIAE.xlsx"
    build(path, organisms=data, org_meta=meta)
    return path


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--example", action="store_true", help="also write the worked example into input/")
    args = ap.parse_args()
    stats = build(TEMPLATE)
    print(f"template: {stats}")
    outputs = [(TEMPLATE, f"{stats['wells']} wells; {stats['scope_with_descriptors']}/{stats['in_scope']} in-scope wells with descriptors")]
    if args.example:
        p = example()
        print(f"example: {p.name}")
        outputs.append((p, "ECOLI + SCEREVISIAE from inputs/phenotypes.csv"))
    trace("Workbook (step 06)", "the Excel deliverable: reference sheets plus paste-in sheets",
          [WELLS, WELL_COMPOUND, COMPOUNDS, MORFEUS, RDKIT2D, SUGAR_FORMS, MORFEUS_OPEN, RDKIT2D_OPEN, DICTIONARY,
           REVIEW_QUEUE],
          "python template_biolog/scripts/06_workbook.py" + (" --example" if args.example else ""), outputs,
          f"{stats['morfeus_rows']} MORFEUS rows, {stats['rdkit2d_rows']} RDKit-2D rows, {stats['review']} review rows.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
