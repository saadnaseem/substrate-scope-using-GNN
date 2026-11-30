"""Checks for template_biolog, named after the requirement ids in PLAN.md section 7.

Run:  ~/miniconda3/envs/substrate-gnn/bin/python -m pytest template_biolog/tests -q
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
import _lib as L  # noqa: E402

resolve = L.load_script(SCRIPTS / "02_resolve.py", "tb_resolve")
ingest = L.load_script(SCRIPTS / "10_ingest.py", "tb_ingest")
model = L.load_script(SCRIPTS / "11_model.py", "tb_model")


@pytest.fixture(scope="module")
def wells():
    return pd.read_csv(L.WELLS, encoding=L.ENC)


@pytest.fixture(scope="module")
def compounds():
    return pd.read_csv(L.COMPOUNDS, encoding=L.ENC)


@pytest.fixture(scope="module")
def link():
    return pd.read_csv(L.WELL_COMPOUND, encoding=L.ENC)


# ---- R-01 -----------------------------------------------------------------------------
def test_wells(wells):
    assert len(wells) == 960
    assert not wells.duplicated(["plate_id", "well"]).any()
    assert (wells.groupby("plate_id").size() == 96).all()
    assert list(wells[wells.plate_id == "PM1"].well.head(13)) == [f"A{i:02d}" for i in range(1, 13)] + ["B01"]
    e09 = wells[(wells.plate_id == "PM2A") & (wells.well == "E09")].iloc[0]
    assert e09["compound"] == "γ-Hydroxybutyric Acid" and e09.label_pdf == "Glycolic Acid"   # verbatim label kept


# ---- R-02 -----------------------------------------------------------------------------
def test_every_scope_well_accounted(wells, compounds, link):
    scope = wells[wells.in_model_scope == "yes"]
    assert set(scope.plate_id) == set(L.MODEL_PLATES)
    assert len(link) == len(scope) and not link.duplicated(["plate_id", "well"]).any()
    c = compounds.set_index("compound_id")
    assert set(link.compound_id) <= set(c.index)
    no_struct = c[c.inchikey.isna()]
    assert (no_struct.exclusion_reason.fillna("").str.len() > 10).all(), "a structure-less compound has no reason"
    assert ((c.descriptor_eligible == "yes") == (c.structure_class == "organic")).all()


# ---- R-03 -----------------------------------------------------------------------------
def test_structures_consistent(compounds):
    from rdkit import Chem
    s = compounds.dropna(subset=["inchikey"])
    assert not s.inchikey.duplicated().any()
    for r in s.itertuples():
        mol = Chem.MolFromSmiles(r.model_smiles)
        assert mol is not None, r.name
        assert Chem.MolToInchiKey(mol) == r.inchikey, r.name
        assert Chem.MolToSmiles(mol) == r.model_smiles, f"{r.name}: model_smiles is not canonical"
        assert len(Chem.GetMolFrags(mol)) == 1 and Chem.GetFormalCharge(mol) in (0, 1), r.name


# ---- R-04 -----------------------------------------------------------------------------
@pytest.mark.parametrize("label,expected", [
    ("Ala-Gln", "C[C@H](N)C(=O)N[C@@H](CCC(N)=O)C(=O)O"),
    ("D-Ala-D-Ala", "C[C@@H](N)C(=O)N[C@H](C)C(=O)O"),
    ("Gly-D-Ala", "C[C@@H](NC(=O)CN)C(=O)O"),
    ("β-Ala-His", "NCCC(=O)N[C@@H](Cc1c[nH]cn1)C(=O)O"),
    ("Met-β-Ala", "CSCC[C@H](N)C(=O)NCCC(=O)O"),
    ("γ-Glu-Gly", "N[C@@H](CCC(=O)NCC(=O)O)C(=O)O"),
    ("γ-D-Glu-Gly", "N[C@H](CCC(=O)NCC(=O)O)C(=O)O"),
])
def test_peptide_builder(label, expected):
    from rdkit import Chem
    assert Chem.CanonSmiles(resolve.build_peptide(label)) == Chem.CanonSmiles(expected)


def test_peptide_builder_rejects_non_peptides():
    for label in ("L-Alanine", "Glycine", "D-Glucose", "Tween 20", "Ala"):
        assert resolve.build_peptide(label) is None


def test_peptide_l_and_d_are_mirror_images():
    from rdkit import Chem
    ll, dd = resolve.build_peptide("Leu-Leu"), resolve.build_peptide("D-Leu-D-Leu")
    assert ll != dd
    assert Chem.MolToInchiKey(Chem.MolFromSmiles(ll)).split("-")[0] == Chem.MolToInchiKey(Chem.MolFromSmiles(dd)).split("-")[0]


# ---- R-05 -----------------------------------------------------------------------------
def test_review_queue_covers_low_confidence(compounds):
    q = pd.read_csv(L.REVIEW_QUEUE, encoding=L.ENC)
    need = compounds[(compounds.descriptor_eligible == "no") | compounds.confidence.isin(["B", "C", "D"])]
    assert set(need.compound_id) <= set(q.compound_id)
    el = compounds[compounds.descriptor_eligible == "yes"]
    assert (el.confidence == "A").mean() > 0.9, "most structures should be confirmed by an independent route"


# ---- R-06 -----------------------------------------------------------------------------
def test_reused_descriptors_match_manuscript():
    if not L.MORFEUS.exists():
        pytest.skip("descriptors not computed yet")
    ours = pd.read_csv(L.MORFEUS, encoding=L.ENC)
    reused = ours[ours.reused_from_form.notna()]
    if reused.empty:
        pytest.skip("no reused rows")
    if not L.MANUSCRIPT_CKPT_PH7.is_dir():
        pytest.skip("manuscript checkpoints not present (only inside the private manuscript repo)")
    theirs = {}
    for p in L.MANUSCRIPT_CKPT_PH7.glob("*.json"):
        r = json.loads(p.read_text())
        if r.get("status") == "ok":
            theirs[r["species_smiles"]] = r["ensemble"]
    checked = 0
    for r in reused.itertuples():
        ens = theirs[r.species_smiles]
        for d in ("sasa_area", "xtb_homo_ev", "xtb_dipole_debye", "disp_p_int"):
            assert getattr(r, d) == pytest.approx(ens[d], rel=1e-12), (r.inchikey, d)
        checked += 1
    assert checked == len(reused)


# ---- R-07 -----------------------------------------------------------------------------
def test_feature_whitelist():
    if not (L.MORFEUS.exists() and L.RDKIT2D.exists()):
        pytest.skip("features not computed yet")
    blocks = model.feature_blocks()
    banned = ("n_conformers", "n_xtb", "n_selected", "n_eff", "max_boltzmann", "rotatable_bonds", "window", "force_field")
    for col in blocks["morfeus"].columns:
        assert col.startswith("m3d_") and not any(b in col for b in banned), col
    assert blocks["morfeus"].shape[1] == 39
    assert blocks["rdkit2d"].shape[1] == 200
    assert blocks["combined"].shape[1] == 239
    assert blocks["combined"].index.is_unique


# ---- R-08 -----------------------------------------------------------------------------
@pytest.mark.parametrize("value,expected", [(1, 1), (0, 0), ("+", 1), ("-", 0), ("Growth", 1), ("no growth", 0),
                                            ("POS", 1), ("neg", 0), (True, 1), (False, 0), (1.0, 1), (0.0, 0)])
def test_ingest_values(value, expected):
    assert ingest.parse_value(value, None, "x")[0] == expected


@pytest.mark.parametrize("value", [None, "", "  ", float("nan"), "w", "weak", "+/-"])
def test_ingest_blank_and_weak_are_unknown_not_negative(value):
    assert ingest.parse_value(value, None, "x")[0] is None


def test_ingest_rejects_unknown_text_and_bare_numbers():
    with pytest.raises(ingest.EntryError):
        ingest.parse_value("maybe", None, "x")
    with pytest.raises(ingest.EntryError):
        ingest.parse_value(12345.0, None, "x")          # a raw number needs an explicit threshold
    assert ingest.parse_value(12345.0, 5000, "x")[0] == 1
    assert ingest.parse_value(120.0, 5000, "x")[0] == 0


# ---- R-09 -----------------------------------------------------------------------------
def test_folds_grouped():
    rng = np.random.default_rng(0)
    groups = np.repeat(np.arange(40), 2)                  # 40 stereo pairs
    y = rng.integers(0, 2, 40).repeat(2)
    y[::7] = 1 - y[::7]                                   # some pairs with conflicting labels
    folds = model.make_folds(y, groups, 5, 3, 1)
    for r in folds.repeat.unique():
        fr = folds[folds.repeat == r]
        assert sorted(fr.row) == list(range(80))          # every row tested exactly once per repeat
        assert (pd.Series(groups[fr.row.to_numpy()]).groupby(fr.fold.to_numpy()).apply(set)
                .pipe(lambda s: sum(len(a & b) for i, a in enumerate(s) for b in list(s)[i + 1:])) == 0)


def test_folds_shrink_when_data_is_small():
    y = np.array([1, 1, 1, 0, 0, 0, 0, 0])
    folds = model.make_folds(y, np.arange(8), 5, 1, 0)
    assert folds.fold.nunique() == 3
    with pytest.raises(SystemExit):
        model.make_folds(np.array([1, 0, 0, 0]), np.arange(4), 5, 1, 0)


# ---- R-10 -----------------------------------------------------------------------------
def test_write_isolation(tmp_path):
    with pytest.raises(PermissionError):
        L.safe_path(L.REPO / "outside_template_biolog.csv")
    with pytest.raises(PermissionError):
        L.safe_path(tmp_path / "x.csv")
    assert L.safe_path(L.OUT / "wells.csv") == (L.OUT / "wells.csv").resolve()


# ---- sugar forms (step 07) ------------------------------------------------------------
sugars = L.load_script(SCRIPTS / "07_sugar_forms.py", "tb_sugars")


@pytest.mark.parametrize("cyclic,expected_key", [
    ("OC[C@H]1O[C@H](O)[C@H](O)[C@@H](O)[C@@H]1O", "GZCGUPFRVQAUEE-SLPGGIOYSA-N"),   # alpha-D-glucose -> aldehydo-D-glucose
    ("OC[C@H]1OC(O)[C@H](O)[C@@H](O)[C@@H]1O", "GZCGUPFRVQAUEE-SLPGGIOYSA-N"),      # anomer unspecified: same open form
    ("OC1OC[C@@H](O)[C@@H](O)[C@H]1O", "PYMYPHUHKUWMLA-LMVFSUKVSA-N"),               # D-ribose (the manuscript's key)
    ("OCC1(O)OC[C@@H](O)[C@@H](O)[C@@H]1O", "BJHIKXHVCXFQLS-UYFOZJQFSA-N"),          # D-fructose, a ketose
])
def test_ring_opening_gives_the_known_open_chain_form(cyclic, expected_key):
    from rdkit import Chem
    assert Chem.MolToInchiKey(Chem.MolFromSmiles(sugars.open_chain(cyclic))) == expected_key


@pytest.mark.parametrize("smiles", [
    "OC[C@H]1O[C@@](CO)(O[C@H]2O[C@H](CO)[C@@H](O)[C@H](O)[C@H]2O)[C@@H](O)[C@@H]1O",   # sucrose: no free anomeric OH
    "CO[C@H]1O[C@H](CO)[C@@H](O)[C@H](O)[C@H]1O",                                        # methyl glucoside
    "Nc1ncnc2c1ncn2[C@@H]1O[C@H](CO)[C@@H](O)[C@H]1O",                                   # adenosine: anomeric N
    "O=C1O[C@H]([C@H](O)CO)[C@@H](O)[C@H]1O",                                            # a lactone
    "OC[C@@H](O)[C@@H](O)[C@H](O)[C@@H](O)CO",                                           # a sugar alcohol
    "C[C@H](N)C(=O)O",
])
def test_ring_opening_leaves_non_reducing_structures_alone(smiles):
    assert sugars.open_chain(smiles) is None


def test_sugar_forms_table(compounds):
    from rdkit import Chem
    if not L.SUGAR_FORMS.exists():
        pytest.skip("step 07 not run")
    f = pd.read_csv(L.SUGAR_FORMS, encoding=L.ENC)
    assert not f.compound_id.duplicated().any()
    assert set(f.cyclic_inchikey) <= set(compounds.inchikey.dropna())
    for r in f.itertuples():
        cyc, opn = Chem.MolFromSmiles(r.cyclic_smiles), Chem.MolFromSmiles(r.open_chain_smiles)
        assert Chem.rdMolDescriptors.CalcMolFormula(cyc) == Chem.rdMolDescriptors.CalcMolFormula(opn), r.name  # isomers
        assert cyc.HasSubstructMatch(sugars.HEMIACETAL) and not opn.HasSubstructMatch(sugars.HEMIACETAL), r.name
        assert Chem.MolToInchiKey(opn) == r.open_chain_inchikey
    # every reducing sugar among the compounds is in the table
    reducing = [r.compound_id for r in compounds[compounds.descriptor_eligible == "yes"].itertuples()
                if Chem.MolFromSmiles(r.model_smiles).HasSubstructMatch(sugars.HEMIACETAL)]
    assert sorted(reducing) == sorted(f.compound_id)


def test_sugar_form_switch_changes_only_sugar_rows():
    if not (L.MORFEUS_OPEN.exists() and L.RDKIT2D_OPEN.exists()):
        pytest.skip("open-chain descriptors not computed yet")
    cyc, opn = model.feature_blocks("cyclic"), model.feature_blocks("open")
    f = pd.read_csv(L.SUGAR_FORMS, encoding=L.ENC)
    for name in ("morfeus", "rdkit2d", "combined"):
        a, b = cyc[name], opn[name].loc[cyc[name].index]
        assert list(a.columns) == list(b.columns) and a.shape == b.shape
        changed = set(a.index[(a.fillna(-9e9).to_numpy() != b.fillna(-9e9).to_numpy()).any(axis=1)])
        assert changed <= set(f.cyclic_inchikey), "a non-sugar row changed"
        assert len(changed) == f.cyclic_inchikey.nunique(), "a sugar row did not change"
    with pytest.raises(ValueError):
        model.feature_blocks("both")


# ---- R-13 audit corrections (2026-11-29) ------------------------------------------------------
comp03 = L.load_script(SCRIPTS / "03_compounds.py", "tb_compounds_t")


def test_open_anomer_clears_only_unnamed_reducing_anomers():
    from rdkit import Chem
    beta_glc = "OC[C@H]1O[C@@H](O)[C@H](O)[C@@H](O)[C@@H]1O"
    opened = comp03.open_anomer(beta_glc, "D-Glucose")
    assert Chem.MolToInchiKey(Chem.MolFromSmiles(opened)) == "WQZGKKKJIJFFOK-GASJEMHNSA-N"   # D-glucopyranose
    assert comp03.open_anomer(beta_glc, "β-D-Glucose") == beta_glc                          # label names it
    me_glc = "CO[C@@H]1O[C@H](CO)[C@@H](O)[C@H](O)[C@H]1O"                                  # glycoside: no free OH
    assert comp03.open_anomer(me_glc, "Methyl-D-Glucoside") == me_glc


def test_reducing_sugars_have_open_anomers_unless_named(compounds):
    import re
    from rdkit import Chem
    for r in compounds[compounds.descriptor_eligible == "yes"].itertuples():
        if re.search(r"(^|[^A-Za-z])(α|β|ß)-", r.all_names):
            continue
        m = Chem.MolFromSmiles(r.model_smiles)
        for hit in m.GetSubstructMatches(comp03.HEMIACETAL):
            assert m.GetAtomWithIdx(hit[0]).GetChiralTag() == Chem.ChiralType.CHI_UNSPECIFIED, r.name


@pytest.mark.parametrize("name, key", [
    ("Adonitol", "HEBKCHPVOIAQTA-ZXFHETKHSA-N"),            # ribitol, not merged with xylitol
    ("Xylitol", "HEBKCHPVOIAQTA-SCDXWVJYSA-N"),
    ("myo-Inositol", "CDAISMWEOUEBRE-GPIVLXJGSA-N"),
    ("Inositol Hexaphosphate", "IMQLKJBTEOYOSI-GPIVLXJGSA-N"),
    ("Quinic Acid", "AAWZDTNXLSGCEK-WYWMIBKRSA-N"),
    ("D,L-α-Lipoic Acid (oxidized form)", "AGBQKNBQESQNJD-UHFFFAOYSA-N"),
])
def test_audit_corrections(compounds, name, key):
    row = compounds[compounds.all_names.str.split(" | ", regex=False).apply(lambda ns: name in ns)]
    assert len(row) == 1 and row.inchikey.iloc[0] == key


def test_racemic_labels_leave_stereo_open(compounds):
    rac = compounds[(compounds.descriptor_eligible == "yes") & compounds.all_names.str.contains(r"\bD,L-|\bDL-", regex=True)]
    assert len(rac) and (rac.n_undefined_stereocentres >= 1).all()


# ---- R-14 flat well table ------------------------------------------------------------------
def test_flat_table_matches_its_sources(compounds):
    flat = pd.read_csv(L.OUT / "biolog_pm_wells_smiles_morfeus_ph7.csv", encoding=L.ENC)
    mor = pd.read_csv(L.MORFEUS, encoding=L.ENC).set_index("inchikey")
    assert len(flat) == 960 and not flat.duplicated(["plate_id", "well"]).any()
    has = flat[flat.sasa_area.notna()]
    assert len(has) == 720
    assert (flat.sasa_area.isna() == flat.no_descriptor_reason.notna()).all()   # every gap is explained
    for col in ("sasa_area", "xtb_gap_ev", "xtb_dipole_debye_sd"):                # values equal the source table
        assert np.allclose(has[col].values, mor.loc[has.inchikey, col].values)
    rd = pd.read_csv(L.RDKIT2D, encoding=L.ENC).set_index("inchikey")
    rcols = [c for c in flat.columns if c.startswith("rdkit2d_")]
    assert len(rcols) == 200 and has[rcols].notna().all().all() and flat.loc[flat.sasa_area.isna(), rcols].isna().all().all()
    assert np.allclose(has["rdkit2d_MolWt"].values, rd.loc[has.inchikey, "rd_MolWt"].values)
    smi = compounds.set_index("compound_id").model_smiles
    assert (has.smiles.values == smi.loc[has.compound_id].values).all()
