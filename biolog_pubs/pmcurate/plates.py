"""The plate reference: PM1-PM10, 960 wells, and the key everything joins on.

`(plate_id, well)` is the primary key of this whole project. Compound names are
synonym soup -- the same substrate appears on several plates under several
spellings -- so nothing here ever joins on a name (CON-003). Names are compared
only to *report* disagreement, never to match.

Canonical source is `PM data/pm_plate_maps.csv` (ADR-003): 960 wells extracted
from the vendor PDF by two independent engines, visually read for 384 of them,
and held to 71 structural assertions. The PM1-PM8 file contributes annotations
(KEGG, CAS, nutrient category) and nothing else.
"""
import csv
import os
import re
import unicodedata

from . import paths

# The ten plates in scope, in canonical order. PM2A/PM3B/PM4A carry their
# revision letter because that is what the vendor prints and what PM data uses.
PLATE_ORDER = ["PM1", "PM2A", "PM3B", "PM4A", "PM5", "PM6", "PM7", "PM8", "PM9", "PM10"]

# The PM1-PM8 annotation file writes zero-padded ids without revision letters.
# PM02/PM03/PM04 *are* PM2A/PM3B/PM4A -- same physical plate, and the join is
# asserted total (768/768) so a wrong guess here cannot pass silently (FR-003).
PLATE_ALIASES = {
    "PM01": "PM1", "PM02": "PM2A", "PM02A": "PM2A", "PM03": "PM3B", "PM03B": "PM3B",
    "PM04": "PM4A", "PM04A": "PM4A", "PM05": "PM5", "PM06": "PM6", "PM07": "PM7",
    "PM08": "PM8", "PM09": "PM9",
    "PM2": "PM2A", "PM3": "PM3B", "PM4": "PM4A",
}

PLATE_SETUP_FIELDS = [
    "plate_id", "plate_number", "plate_name", "catalog_number", "assay_category",
    "well", "substrate_id", "compound", "compound_full", "label_pdf", "well_type",
    "control_well", "base_condition", "conc_pct", "conc_mM", "ph",
    "kegg_id", "cas", "nutrient_category",
]

# Corrections to the vendor PDF applied *in this tree*, with the reason. The
# plate map's own `label_pdf` stays verbatim -- that file is the immutable
# record of what Rev. E says (see PM data/README.md § Editing rules).
ERRATA = [
    {
        "plate_id": "PM2A", "well": "E09",
        "rev_e_label": "Glycolic Acid",
        "corrected_to": "γ-Hydroxybutyric Acid",
        "reason": (
            "Rev. E prints 'Glycolic Acid', duplicating PM1 F09. Two independent "
            "sources disagree: the DuctApe/PMkbase-derived PM1-PM8 reference says "
            "g-Hydroxybutyric acid, and PM data/README.md records the same value in "
            "ecoli_acitivity.xlsx. A duplicated substrate within one plate family is "
            "a revision copy-paste error, so the two agreeing independent sources win."
        ),
    },
]


def canon_plate(value):
    """'PM02' | 'pm2a' | 'PM2A' -> 'PM2A'. Unknown ids come back unchanged so
    the caller's join assertion is what reports the problem, not a silent None."""
    v = re.sub(r"[\s_-]+", "", str(value or "")).upper()
    return PLATE_ALIASES.get(v, v)


def canon_well(value):
    """'a2' | 'A2' | 'A02' -> 'A02'. Zero-padding is the whole point: it is what
    makes the key sortable and joinable."""
    m = re.match(r"^\s*([A-Ha-h])\s*0*(\d{1,2})\s*$", str(value or ""))
    if not m:
        return ""
    return "%s%02d" % (m.group(1).upper(), int(m.group(2)))


def norm_compound(value):
    """Fold a compound name for *comparison only* -- diacritics, Greek letters,
    case and punctuation. Never used to join (CON-003), only to decide whether
    two sources are saying the same thing or genuinely disagree."""
    s = str(value or "")
    for greek, latin in (("β", "b"), ("ß", "b"), ("α", "a"),
                         ("γ", "g"), ("δ", "d"), ("ε", "e"),
                         ("ω", "w"), ("µ", "u")):
        s = s.replace(greek, latin)
    s = unicodedata.normalize("NFKD", s)
    s = "".join(c for c in s if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]", "", s.lower())


def _read(path):
    with open(path, encoding=paths.ENC, newline="") as fh:
        return list(csv.DictReader(fh))


def load_plate_map():
    """The 960 canonical wells, keyed `(plate_id, well)`."""
    rows = _read(paths.PLATE_MAPS)
    out = {}
    for r in rows:
        key = (canon_plate(r["plate_id"]), canon_well(r["well"]))
        if key in out:
            raise SystemExit("duplicate plate-map key %s" % (key,))
        out[key] = r
    return out


def load_annotations():
    """PM1-PM8 KEGG / CAS / nutrient-category annotations, keyed the same way.

    The join is asserted total by the caller (FR-003): these 768 rows must all
    land on a real well, or the alias table above is wrong and the build stops.
    """
    out = {}
    for r in _read(paths.PM1_PM8_REF):
        out[(canon_plate(r["plate"]), canon_well(r["well"]))] = r
    return out


def derive_control_wells(plate_map):
    """Map each well to the baseline well it should be read against.

    Derived, not imported. Within one `(plate_id, assay_category)` block the
    `negative_control` -- or the `reference` well on the PM9/PM10 stress blocks --
    is the baseline. This is what makes PM4A come out right without a special
    case: rows A-E are Phosphorus and read against A01, rows F-H are Sulfur and
    read against F01, because they are different assay_category blocks.

    A block with no control well (PM9's NaCl dose series, PM10's pH dose series)
    gets a blank. Those series are their own baseline; inventing a control there
    would assert something the plate does not. A control well itself also gets a
    blank rather than pointing at itself.

    Cross-checked against the independently built PM1-PM8 reference: 768/768
    agree, which is why this is derived here rather than imported.
    """
    baseline = {}
    for (plate_id, well), r in plate_map.items():
        if r["well_type"] in ("negative_control", "reference"):
            baseline[(plate_id, r["assay_category"])] = well
    out = {}
    for (plate_id, well), r in plate_map.items():
        ctrl = baseline.get((plate_id, r["assay_category"]), "")
        out[(plate_id, well)] = "" if ctrl == well else ctrl
    return out


def build_plate_setup():
    """Assemble the `plate_setup` sheet. Returns (rows, disagreements).

    Aborts rather than degrading: an incomplete annotation join (FR-003) means
    the plate-id aliases are wrong, and every downstream join would be silently
    misaligned.
    """
    plate_map = load_plate_map()
    if len(plate_map) != 960:
        raise SystemExit("expected 960 wells, got %d" % len(plate_map))

    annotations = load_annotations()
    joined = sum(1 for k in annotations if k in plate_map)
    if joined != len(annotations):
        missing = sorted(k for k in annotations if k not in plate_map)[:10]
        raise SystemExit(
            "annotation join incomplete: %d/%d. Unjoined keys: %s\n"
            "This means PLATE_ALIASES is wrong -- fix it rather than relaxing "
            "the assertion (FR-003)." % (joined, len(annotations), missing))

    plate_meta = {canon_plate(r["plate_id"]): r for r in _read(paths.PLATES)}
    controls = derive_control_wells(plate_map)
    errata = {(e["plate_id"], e["well"]): e for e in ERRATA}

    rows, disagreements = [], []
    for plate_id in PLATE_ORDER:
        wells = sorted(w for (p, w) in plate_map if p == plate_id)
        for well in wells:
            src = plate_map[(plate_id, well)]
            ann = annotations.get((plate_id, well), {})
            compound_full = src["compound_full"]
            compound = src["compound"]

            # apply this tree's errata, keeping the reason auditable
            err = errata.get((plate_id, well))
            if err:
                if norm_compound(compound_full) != norm_compound(err["rev_e_label"]):
                    raise SystemExit(
                        "errata for %s %s expects Rev. E label %r but the plate map "
                        "says %r -- the upstream file changed, re-check the erratum"
                        % (plate_id, well, err["rev_e_label"], compound_full))
                compound_full = compound = err["corrected_to"]

            # names are compared, never joined on (CON-003). The plate map wins;
            # a disagreement is reported for review (FR-004).
            ann_name = ann.get("compound", "")
            if ann_name and norm_compound(ann_name) != norm_compound(compound_full):
                disagreements.append({
                    "plate_id": plate_id, "well": well,
                    "plate_map_name": compound_full,
                    "annotation_name": ann_name,
                    "resolution": "errata_applied" if err else "plate_map_wins",
                })

            rows.append({
                "plate_id": plate_id,
                "plate_number": src["plate_number"],
                "plate_name": src["plate_name"],
                "catalog_number": src["catalog_number"],
                "assay_category": src["assay_category"],
                "well": well,
                "substrate_id": src["substrate_id"],
                "compound": compound,
                "compound_full": compound_full,
                "label_pdf": src["label_pdf"],
                "well_type": src["well_type"],
                "control_well": controls[(plate_id, well)],
                "base_condition": src["base_condition"],
                "conc_pct": src["conc_pct"],
                "conc_mM": src["conc_mM"],
                "ph": src["ph"],
                "kegg_id": ann.get("kegg_compound", ""),
                "cas": ann.get("cas", ""),
                "nutrient_category": ann.get("nutrient_category", ""),
            })
    _ = plate_meta  # plate-level metadata already carried per well by the map
    return rows, disagreements


def well_index(plate_setup_rows):
    """`(plate_id, well) -> compound_full`, the validator's lookup."""
    return {(r["plate_id"], r["well"]): r["compound_full"] for r in plate_setup_rows}


def write_csv(path, fields, rows):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding=paths.ENC, newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
