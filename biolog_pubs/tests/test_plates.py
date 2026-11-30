"""TG-01 checks: the plate reference and its key."""
from pmcurate import plates


def test_FR_001_plate_setup_shape(plate_setup):
    assert len(plate_setup) == 960
    assert sorted({r["plate_id"] for r in plate_setup}) == sorted(plates.PLATE_ORDER)
    for plate_id in plates.PLATE_ORDER:
        assert sum(1 for r in plate_setup if r["plate_id"] == plate_id) == 96


def test_FR_002_plate_setup_columns(plate_setup):
    required = {"compound", "compound_full", "assay_category", "well_type",
                "base_condition", "conc_pct", "conc_mM", "ph", "control_well",
                "kegg_id", "cas"}
    assert required <= set(plate_setup[0])


def test_FR_003_annotation_join_is_total():
    """768/768, or PLATE_ALIASES is wrong and every later join is misaligned."""
    plate_map = plates.load_plate_map()
    annotations = plates.load_annotations()
    assert len(annotations) == 768
    assert all(k in plate_map for k in annotations)


def test_FR_003_plate_alias_normalisation():
    assert plates.canon_plate("PM02") == "PM2A"
    assert plates.canon_plate("PM03") == "PM3B"
    assert plates.canon_plate("PM04") == "PM4A"
    assert plates.canon_plate("PM01") == "PM1"
    assert plates.canon_plate("pm10") == "PM10"


def test_well_canonicalisation():
    assert plates.canon_well("a2") == "A02"
    assert plates.canon_well("A02") == "A02"
    assert plates.canon_well("H12") == "H12"
    assert plates.canon_well("") == ""
    assert plates.canon_well("A13") == "A13"   # shape is valid; existence is checked elsewhere


def test_FR_004_disagreements_logged_not_applied(plate_setup):
    """The plate map's name always wins; disagreement is reported, not merged."""
    import csv
    from pmcurate import paths
    with open(paths.NAME_DISAGREEMENTS, encoding=paths.ENC) as fh:
        dis = list(csv.DictReader(fh))
    assert dis, "expected synonym disagreements to be reported"
    ps = {(r["plate_id"], r["well"]): r for r in plate_setup}
    for d in dis:
        row = ps[(d["plate_id"], d["well"])]
        assert row["compound_full"] == d["plate_map_name"]
        assert row["compound_full"] != d["annotation_name"]


def test_errata_pm2a_e09_applied(plate_setup):
    """PM2A E09: Rev. E duplicates PM1 F09; two sources say otherwise."""
    ps = {(r["plate_id"], r["well"]): r for r in plate_setup}
    assert ps[("PM2A", "E09")]["compound_full"] == "γ-Hydroxybutyric Acid"
    assert ps[("PM1", "F09")]["compound_full"] == "Glycolic Acid"


def test_control_wells_derived_match_independent_reference(plate_setup):
    """The derivation is cross-checked against a separately built reference."""
    ps = {(r["plate_id"], r["well"]): r for r in plate_setup}
    ref = plates.load_annotations()
    for key, ann in ref.items():
        want = plates.canon_well(ann["control_well"]) if ann["control_well"] else ""
        assert ps[key]["control_well"] == want, key


def test_pm4a_control_split_by_assay_category(plate_setup):
    """PM4A rows A-E are Phosphorus (A01), F-H are Sulfur (F01)."""
    ps = {(r["plate_id"], r["well"]): r for r in plate_setup}
    assert ps[("PM4A", "A05")]["control_well"] == "A01"
    assert ps[("PM4A", "G03")]["control_well"] == "F01"


def test_norm_compound_folds_notation_only():
    """Folds diacritics, Greek letters, case and punctuation -- nothing chemical."""
    assert plates.norm_compound("γ-Hydroxybutyric Acid") == \
        plates.norm_compound("g-hydroxybutyric acid")
    assert plates.norm_compound("β-Methyl-D-Glucoside") == \
        plates.norm_compound("ß-methyl-d-glucoside")
    assert plates.norm_compound("Tween 20") == plates.norm_compound("tween-20")


def test_norm_compound_preserves_stereochemistry():
    """The guard that exists because D-Serine must never match L-Serine."""
    assert plates.norm_compound("D-Serine") != plates.norm_compound("L-Serine")
    assert plates.norm_compound("D-Glucose") != plates.norm_compound("L-Glucose")
    assert plates.norm_compound("myo-Inositol") != plates.norm_compound("m-Inositol")


def test_CON_003_compound_names_are_not_a_key():
    """The same compound recurs across plates, so a name cannot identify a well."""
    import collections
    from pmcurate import paths
    import csv
    with open(paths.PLATE_SETUP, encoding=paths.ENC) as fh:
        rows = list(csv.DictReader(fh))
    counts = collections.Counter(plates.norm_compound(r["compound_full"]) for r in rows)
    assert any(n > 1 for n in counts.values()), (
        "if every compound name were unique the CON-003 rule would be moot; "
        "it is not -- names repeat across plates")


def test_FR_021_incomplete_join_aborts(monkeypatch):
    """The abort branch itself, not just the happy path.

    A silently partial join would misalign every downstream annotation, so this
    exercises the failure explicitly rather than inferring it from 768/768.
    """
    import pytest
    real = plates.load_annotations

    def one_bad_key():
        anns = real()
        anns[("PM99", "A01")] = {"compound": "Nonexistent", "kegg_compound": "",
                                 "cas": "", "nutrient_category": "",
                                 "control_well": ""}
        return anns

    monkeypatch.setattr(plates, "load_annotations", one_bad_key)
    with pytest.raises(SystemExit) as e:
        plates.build_plate_setup()
    assert "annotation join incomplete" in str(e.value)


def test_FR_022_plate_map_name_is_retained(plate_setup):
    """On disagreement the plate map wins -- asserted against the raw source."""
    src = plates.load_plate_map()
    ps = {(r["plate_id"], r["well"]): r for r in plate_setup}
    errata = {(e["plate_id"], e["well"]) for e in plates.ERRATA}
    for key, row in ps.items():
        if key in errata:
            continue
        assert row["compound_full"] == src[key]["compound_full"], key


def test_errata_guards_against_upstream_drift(monkeypatch):
    """If the upstream plate map ever changes PM2A E09, the erratum must fail
    loudly rather than silently overwrite a value it no longer understands."""
    import pytest
    real = plates.load_plate_map

    def drifted():
        m = real()
        m[("PM2A", "E09")] = dict(m[("PM2A", "E09")],
                                  compound_full="Something Else Entirely")
        return m

    monkeypatch.setattr(plates, "load_plate_map", drifted)
    with pytest.raises(SystemExit) as e:
        plates.build_plate_setup()
    assert "re-check the erratum" in str(e.value)
